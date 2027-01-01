import concurrent.futures
import math
import sqlite3
import re
import io
import streamlit as st
_HPT_ALLA_SV = {
    "StakeShareRank": "Spelarnas rank: Insatsf\u00f6rdelning",
    "StakeDistributionShare": "Spelarnas rank: Insatsf\u00f6rdelning",
    "VinnarOddsRank": "Spelarnas rank: Vinnarodds",
    "RankATG": "\u00d6vrigt: ATG-rank",
    "RankMean": "\u00d6vrigt: Snittrank",
    "RankOwn": "\u00d6vrigt: Egen rank",
    "StartNr": "Startnummer",
    "StartPoang": "\u00d6vrigt: Po\u00e4ng",
    "Streckbarhet": "Spelarnas rank: Streckbarhet",
    "RecordTime": "Rekord: Aktuell distans",
    "RecordWeighedTotal": "Rekord: V\u00e4gt totalt",
    "RecordWeighedLast5": "Rekord: V\u00e4gt senaste 5",
    "RecordWeighedLast3": "Rekord: V\u00e4gt senaste 3",
    "TotalEarnings": "Intj\u00e4nat: Totalt",
    "TotalEarningsMean": "Intj\u00e4nat: Snitt totalt",
    "EarningsMeanThisYear": "Intj\u00e4nat: Snitt i \u00e5r",
    "EarningsMeanLast5": "Intj\u00e4nat: Snitt senaste 5",
    "EarningsMeanLast3": "Intj\u00e4nat: Snitt senaste 3",
    "MeanPlaceLast5": "Placering: Snitt senaste 5",
    "MeanPlaceLast3": "Placering: Snitt senaste 3",
    "PercentFirstPlaceTotal": "Placering: Andel totalt",
    "PercentTop3Total": "Plats: Andel totalt",
    "StakeDistributionPercent": "Insatsf\u00f6rdelning (%)",
    "VinnarOdds": "Vinnarodds",
    "IntjanatKr": "Intj\u00e4nat (kr)"
}

import requests
import itertools
import json
import os
import glob
import numpy as np
from PIL import Image, ImageOps
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import base64

def _gh_token():
    raw_t = ""
    try:
        if "GITHUB_TOKEN" in st.secrets:
            raw_t = str(st.secrets["GITHUB_TOKEN"])
    except Exception:
        pass
    if not raw_t:
        tok_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "github_token.txt")
        if os.path.exists(tok_f):
            raw_t = open(tok_f, "r", encoding="utf-8-sig").read()
    if not raw_t:
        raw_t = os.environ.get("GITHUB_TOKEN", "")
    return raw_t.replace("\ufeff", "").strip().strip('"').strip("'")

def _gh_api_base():
    return "https://api." + "github.com" + "/repos/danielbaggens/travapp/contents"

def _gh_spara_inlamnad(filnamn_in, raw_bytes):
    tok = _gh_token()
    if not tok:
        return False, "Saknar GITHUB_TOKEN"
    try:
        from urllib.parse import quote
        safe_name = quote(str(filnamn_in), safe="._-()")
        url_gh = f"{_gh_api_base()}/inlamnade/{safe_name}"
        hdr = {"Authorization": f"token {tok}", "Accept": "application/vnd.github.v3+json"}
        sha_ex = None
        r_get = requests.get(url_gh, headers=hdr, timeout=8)
        if r_get.status_code == 200:
            sha_ex = r_get.json().get("sha")
        payload = {
            "message": f"Synk inlamnad kupong: {filnamn_in}",
            "content": base64.b64encode(raw_bytes).decode("ascii")
        }
        if sha_ex:
            payload["sha"] = sha_ex
        r_put = requests.put(url_gh, headers=hdr, json=payload, timeout=10)
        return (r_put.status_code in (200, 201)), f"HTTP {r_put.status_code}"
    except Exception as _eg:
        return False, str(_eg)

@st.cache_data(ttl=25, show_spinner=False)
def _gh_lista_och_hamta_inlamnade():
    url_dir = f"{_gh_api_base()}/inlamnade"
    hdr = {"Accept": "application/vnd.github.v3+json"}
    tok = _gh_token()
    if tok:
        hdr["Authorization"] = f"token {tok}"
    out = {}
    try:
        r_d = requests.get(url_dir, headers=hdr, timeout=8)
        if r_d.status_code == 200 and isinstance(r_d.json(), list):
            for it in sorted(r_d.json(), key=lambda x: x.get("name", ""), reverse=True):
                if it.get("type") == "file" and it.get("download_url") and not it.get("name", "").lower().endswith((".jpg", ".jpeg", ".png")):
                    r_f = requests.get(it["download_url"], headers=hdr, timeout=8)
                    if r_f.status_code == 200:
                        out[it["name"]] = r_f.text
    except Exception:
        pass
    return out

def _tvatta_kronika_original(raw_b_txt, titel_str=""):
    s = str(raw_b_txt or "")
    for markor in ["KRONIKA", "KRÖNIKA", "Jens Sjödén", "Annandagsfinalerna", "I tio år har vi", "Uppesittarkvällen"]:
        idx_m = s.find(markor)
        if 0 < idx_m < 8000:
            s = s[idx_m:]
            break
    s = re.sub(r'window\.[A-Za-z0-9_.\[\]]+\s*=.*?(?=[A-ZÅÄÖ][a-zåäö]{3,})', ' ', s)
    s = re.sub(r'\{"@context".*?\}\s*', ' ', s)
    s = re.sub(r'ÖVERSIKT STARTLISTOR & TIPS INTERVJUER 86 VÅRA SPEL 4 LIVE STATISTIK NYHETER KRÖNIKOR\s*', '', s)
    s = re.sub(r'HEM OMGÅNGAR KRÖNIKOR NYHETER TV ANDELAR RESULTAT TILL START\s*', '', s)
    s = re.sub(r'You need to enable JavaScript to run this app\.\s*', '', s)
    for slut_m in ["Relaterade artiklar", "Fler krönikor", "Om Travronden Spel", "Ansvarig utgivare"]:
        idx_s = s.find(slut_m)
        if idx_s > 400:
            s = s[:idx_s]
    s = re.sub(r'\s+((?:V75|V85|V86|GS75|V64)-\d+\s*:)', r'\n\n### \1', s)
    s = re.sub(r'\s+(Favoritandel:|Spetsvinnare:|Skrällandel:|Medianutdelning:|Summering:|Spikarna:|Låsen:|Skrällarna:)', r'\n\n**\1**', s)
    return s.strip()

st.set_page_config(
    page_title="Travapp - HPT Mobil",
    page_icon="🐎",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    .block-container { padding-top: 2.0rem !important; padding-bottom: 1rem !important; width: 100% !important; max-width: 1420px !important; margin: 0 auto !important; padding-left: 0.5rem !important; padding-right: 0.5rem !important; }
    .hpt-box { background: #f3f4f6; border: 1px solid #9ca3af; border-radius: 5px; padding: 6px 8px; margin-bottom: 6px; color: #111; }
    .hpt-hdr { font-weight: 700; font-size: 0.80rem; color: #111; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px; margin-bottom: 5px; }
    .sys-green { background: #16a34a; color: #fff; font-weight: 700; padding: 3px 6px; border-radius: 4px; margin-top: 5px; text-align: center; font-size: 0.76rem; }

    div[data-testid="stColumn"]:has(.hpt-hdr), div[data-testid="column"]:has(.hpt-hdr) {
        background: #f3f4f6 !important; border: 1px solid #9ca3af !important; border-radius: 6px !important; padding: 6px 8px !important;
    }
    div[data-testid="stNumberInput"] button { display: none !important; }
    div[data-testid="stNumberInput"] input { padding: 2px 4px !important; text-align: center !important; font-size: 0.76rem !important; }
    div.stButton > button { padding: 0.12rem 0.18rem !important; min-height: 1.55rem !important; font-size: 0.72rem !important; line-height: 1.1 !important; border-radius: 3px !important; }

    /* Tighta knapprader f?r ?versikt (1..15), ABCD (0..7), Prio (ABCD) och Reserver (12) */
    div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-mini_b_"]),
    div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-abb_"]) {
        display: flex !important; flex-direction: row !important; flex-wrap: wrap !important;
        gap: 1px !important; align-items: center !important;
    }
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-pr_"]),
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-rs_"]) {
        display: inline-flex !important; flex-direction: row !important; flex-wrap: nowrap !important;
        gap: 0px !important; align-items: center !important; width: auto !important;
    }
    div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-mini_b_"]) > div:nth-child(n+2):nth-child(-n+16),
    div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-abb_"]) > div:nth-child(n+2):nth-child(-n+9),
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-pr_"]) > div,
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-rs_"]) > div {
        flex: 0 0 22px !important; width: 22px !important; min-width: 22px !important; max-width: 22px !important;
        padding: 0 !important; margin: 0 !important;
    }
    div[class*="st-key-mini_b_"] button,
    div[class*="st-key-abb_"] button,
    div[class*="st-key-pr_"] button,
    div[class*="st-key-rs_"] button {
        width: 22px !important; min-width: 22px !important; max-width: 22px !important;
        height: 22px !important; min-height: 22px !important; padding: 0 !important; margin: 0 !important;
        border-radius: 0px !important; font-size: 0.70rem !important; font-weight: 700 !important;
    }

    @media (max-width: 850px) {
        .stApp, [data-testid="stAppViewContainer"] {
            max-width: 100vw !important;
        }
        div[data-testid="stTabs"] [data-baseweb="tab-panel"]:first-of-type {
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            max-width: 100% !important;
        }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(14) {
            flex: 0 0 230px !important; width: 230px !important; min-width: 230px !important; max-width: 230px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            width: 1010px !important;
            min-width: 1010px !important;
            gap: 3px !important;
            align-items: center !important;
        }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(1)  { flex: 0 0 36px !important; width: 36px !important; min-width: 36px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(2)  { flex: 0 0 92px !important; width: 92px !important; min-width: 92px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(3)  { flex: 0 0 135px !important; width: 135px !important; min-width: 135px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(4)  { flex: 0 0 54px !important; width: 54px !important; min-width: 54px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(5)  { flex: 0 0 46px !important; width: 46px !important; min-width: 46px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(6)  { flex: 0 0 82px !important; width: 82px !important; min-width: 82px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(7)  { flex: 0 0 46px !important; width: 46px !important; min-width: 46px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(8)  { flex: 0 0 48px !important; width: 48px !important; min-width: 48px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(9)  { flex: 0 0 50px !important; width: 50px !important; min-width: 50px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(10) { flex: 0 0 44px !important; width: 44px !important; min-width: 44px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(11) { flex: 0 0 88px !important; width: 88px !important; min-width: 88px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(12) { flex: 0 0 88px !important; width: 88px !important; min-width: 88px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(13) { flex: 0 0 64px !important; width: 64px !important; min-width: 64px !important; }
        div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(14) { flex: 0 0 185px !important; width: 185px !important; min-width: 185px !important; }
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_v75_"]),
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn86_"]) {
            display: flex !important;
            flex-wrap: wrap !important;
            gap: 4px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_v75_"]) > div,
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn86_"]) > div {
            flex: 1 1 47% !important;
            min-width: 47% !important;
            max-width: 100% !important;
        }
        div[data-testid="stColumn"]:has(.hpt-hdr), div[data-testid="column"]:has(.hpt-hdr) {
            min-width: 100% !important; width: 100% !important; flex: 1 1 100% !important;
        }
        div[data-testid="stCheckbox"] label p {
            font-size: 0.78rem !important; white-space: normal !important;
        }
        div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-mini_b_"]) {
            display: flex !important; flex-direction: row !important; flex-wrap: wrap !important;
            gap: 2px !important; align-items: center !important;
        }
        div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-mini_b_"]) > div:first-child {
            flex: 0 0 46px !important; width: 46px !important; min-width: 46px !important; max-width: 46px !important;
        }
        div[data-testid="stHorizontalBlock"]:not(:has(.hpt-hdr)):has(div[class*="st-key-mini_b_"]) > div:last-child {
            display: none !important;
        }
        .trav-avd-scroll-wrap {
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            width: 100% !important;
            max-width: 100% !important;
            padding-bottom: 6px !important;
        }
        .trav-avd-scroll-wrap {
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            width: 100% !important;
            max-width: 100% !important;
            padding-bottom: 6px !important;
        }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) {
            display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important;
            overflow: visible !important; width: 1010px !important; min-width: 1010px !important; max-width: none !important;
            gap: 3px !important; align-items: center !important;
        }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(1)  { flex: 0 0 36px !important;  width: 36px !important;  min-width: 36px !important;  max-width: 36px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(2)  { flex: 0 0 92px !important;  width: 92px !important;  min-width: 92px !important;  max-width: 92px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(3)  { flex: 0 0 135px !important; width: 135px !important; min-width: 135px !important; max-width: 135px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(4)  { flex: 0 0 54px !important;  width: 54px !important;  min-width: 54px !important;  max-width: 54px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(5)  { flex: 0 0 46px !important;  width: 46px !important;  min-width: 46px !important;  max-width: 46px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(6)  { flex: 0 0 82px !important;  width: 82px !important;  min-width: 82px !important;  max-width: 82px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(7)  { flex: 0 0 46px !important;  width: 46px !important;  min-width: 46px !important;  max-width: 46px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(8)  { flex: 0 0 48px !important;  width: 48px !important;  min-width: 48px !important;  max-width: 48px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(9)  { flex: 0 0 50px !important;  width: 50px !important;  min-width: 50px !important;  max-width: 50px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(10) { flex: 0 0 44px !important;  width: 44px !important;  min-width: 44px !important;  max-width: 44px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(11) { flex: 0 0 88px !important;  width: 88px !important;  min-width: 88px !important;  max-width: 88px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(12) { flex: 0 0 88px !important;  width: 88px !important;  min-width: 88px !important;  max-width: 88px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(13) { flex: 0 0 64px !important;  width: 64px !important;  min-width: 64px !important;  max-width: 64px !important; }
        .trav-avd-scroll-wrap div[data-testid="stHorizontalBlock"]:has(> div:nth-child(14)):not(:has(> div:nth-child(15))) > div:nth-child(14) { flex: 0 0 185px !important; width: 185px !important; min-width: 185px !important; max-width: 185px !important; }
        table { font-size: 0.72rem !important; width: 100% !important; table-layout: auto !important; }
        th, td { padding: 3px 4px !important; word-break: break-word !important; }
        .trav-ov-scroll-wrap {
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            width: 100% !important;
            padding-bottom: 6px !important;
        }
        .trav-ov-scroll-wrap div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-hpt_ov_btn_"]) {
            display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important;
            overflow: visible !important; min-width: 980px !important; width: 980px !important;
        }
    }

    div[data-testid="stSelectbox"] { margin: 0 !important; padding: 0 !important; }
    div[data-baseweb="select"], div[data-baseweb="select"] > div, div[data-baseweb="select"] > div > div {
        min-height: 22px !important; height: 22px !important; max-height: 22px !important;
        padding: 0 22px 0 6px !important; font-size: 0.72rem !important; line-height: 22px !important;
        overflow: hidden !important; text-overflow: ellipsis !important;
    }
    div[data-baseweb="select"] svg { width: 11px !important; height: 11px !important; }

    /* 100% stabil kort-layout pa dator och mobil */
    @media (max-width: 820px) {
        div[data-testid="stHorizontalBlock"]:has(.hpt-hdr) { flex-wrap: wrap !important; }
        div[data-testid="stHorizontalBlock"]:has(.hpt-hdr) > div { flex: 1 1 100% !important; min-width: 100% !important; }
    }
    @media (max-width: 850px) {
        div[data-testid="stHorizontalBlock"]:has(.hpt-hdr) > div {
            flex: 1 1 100% !important;
            min-width: 100% !important;
        }
    }
</style>
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0, user-scalable=yes">
""", unsafe_allow_html=True)

st.title("🐎 Travapp")

def visa_delad_oversikt(r_races, r_speltyp, valda_dict):
    st.subheader("📋 Översikt – Valda hästar")
    grid_html = '<div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:10px; padding:10px; overflow-x:auto;">'
    text_rader = []
    for idx, rc in enumerate(r_races):
        avd = idx + 1
        valda_nr = set(valda_dict.get(str(avd), []))
        starts = rc.get("starts", [])
        max_nr = max([s["number"] for s in starts], default=12)
        h_map = {s["number"]: s for s in starts}

        # Bygg rad i visuella översikten
        cells = f'<span style="display:inline-block; width:54px; font-weight:700; font-size:0.85rem; color:#1e293b;">{r_speltyp}-{avd}</span>'
        valda_namn_lista = []
        for nr in range(1, max_nr + 1):
            s = h_map.get(nr)
            if not s or s.get("scratched", False):
                bg, fg, brd = "#e2e8f0", "#94a3b8", "#cbd5e1"
            elif nr in valda_nr:
                bg, fg, brd = "#e03c28", "#ffffff", "#b02818"
                pct = (s.get("pools", {}).get(r_speltyp, {}).get("betDistribution", 0) or 0) / 100.0
                valda_namn_lista.append(f"**{nr}. {s['horse']['name']}** ({pct:.1f}%)")
            else:
                bg, fg, brd = "#dce6f2", "#1e293b", "#9cb3cf"
            cells += f'<span style="display:inline-flex; align-items:center; justify-content:center; width:24px; height:24px; margin:1px; border-radius:4px; background:{bg}; color:{fg}; border:1px solid {brd}; font-size:0.78rem; font-weight:700;">{nr}</span>'

        cells += f'<span style="display:inline-block; margin-left:6px; font-weight:700; font-size:0.85rem; color:#0f172a;">({len(valda_nr)})</span>'
        grid_html += f'<div style="white-space:nowrap; margin-bottom:4px;">{cells}</div>'
        text_rader.append(f"**{r_speltyp}-{avd}:** " + (", ".join(valda_namn_lista) if valda_namn_lista else "-"))

    grid_html += '</div>'
    st.markdown(grid_html, unsafe_allow_html=True)

    with st.expander("📝 Visa valda hästar i textform", expanded=True):
        for tr in text_rader:
            st.markdown(tr)

API_BASE = "https://www." + "atg.se/services/" + "racinginfo/v1/api"
DC_NS = "http://schemas." + "datacontract.org/" + "2004/07/HPTClient"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json"
}
RADPRIS = {"V75": 0.60, "V85": 0.50, "V86": 0.25, "GS75": 1.00, "V64": 1.00, "V65": 1.00, "V5": 1.00, "V4": 2.00}

# --- Läs av valda (röda) hästar från HPT-skärmdump ---
def tolka_system_text(raw_text, lopp_lista):
    """Tolkar systemrader från ATG.se (AVD 1 / Avdelning 1), tidningstips, A/B/U-rader och hästnamn."""
    resultat = {}
    curr_avd = None

    # Bygg uppslagstabell för hästnamn per avdelning (ifall OCR läser namnen tydligare än siffror)
    namn_till_nr = {}
    for lopp in lopp_lista:
        a = lopp["avd"]
        namn_till_nr[a] = {}
        for nr, h in lopp["hastar"].items():
            if not h["Struken"]:
                clean_n = re.sub(r'[^a-zåäö0-9]', '', h["Namn"].lower())
                if len(clean_n) >= 4:
                    namn_till_nr[a][clean_n] = nr

    for line in raw_text.splitlines():
        line_clean = line.strip()
        if not line_clean:
            continue

        # Kolla om raden anger en avdelningsrubrik (t.ex. "AVD 1", "Avdelning 1", "V75-1:", "1:")
        m_avd = re.match(r'^(:[A-Za-zÅÄÖåäö]+\d*\s*[-–:]\s*|Avd(:elning)\.\s*|Lopp\s*)(\d{1,2})(:\s*[:\.\-–]\s*(.*)|\s+(.*))$', line_clean, re.IGNORECASE)
        rest = ""
        if m_avd:
            cand_avd = int(m_avd.group(1))
            if 1 <= cand_avd <= len(lopp_lista):
                # Kontrollera att det faktiskt är en avdelningsmarkering (t.ex. "AVD 1", "V75-1", "1:") och inte bara ett hästnummer
                if re.match(r'^(:[A-Za-zÅÄÖåäö]+\d*\s*[-–:]|Avd|Lopp|\d{1,2}\s*[:\.\-–])', line_clean, re.IGNORECASE):
                    curr_avd = cand_avd
                    rest = (m_avd.group(2) or m_avd.group(3) or "").strip()
                else:
                    rest = line_clean
            else:
                rest = line_clean
        else:
            rest = line_clean

        if not curr_avd or curr_avd < 1 or curr_avd > len(lopp_lista):
            continue

        # Ta bort reserver t.ex. (res 4,7)
        rest = re.sub(r'\(\s*res(?:erv)?\.?[^)]*\)', '', rest, flags=re.IGNORECASE)
        # Ta bort procentsatser t.ex. (18%) eller 18%
        rest = re.sub(r'\(\s*\d+(?:[.,]\d+)?\s*%\s*\)', '', rest)
        # Ta bort A:, B:, C:, U: etiketter
        rest = re.sub(r'\b[ABCU]\s*:\s*', ' ', rest)

        h_dict = lopp_lista[curr_avd - 1]["hastar"]
        aktiva_nr = {nr for nr, h in h_dict.items() if not h["Struken"]}

        valda = set()
        # 1. Matcha hästnamn i raden (mycket träffsäkert på ATG.se-kuponger!)
        line_alpha = re.sub(r'[^a-zåäö0-9]', '', rest.lower())
        for h_clean, nr in namn_till_nr[curr_avd].items():
            if h_clean in line_alpha:
                valda.add(nr)

        # 2. Matcha startnummer i raden
        if not valda:
            if ',' in rest:
                nums = [int(n) for n in re.findall(r'\b\d{1,2}\b', rest)]
                valda = {n for n in nums if n in aktiva_nr}
            else:
                # På ATG.se står ofta t.ex. "2 Passarella Boko" på egen rad eller "1 2 5"
                nums = [int(n) for n in re.findall(r'\b\d{1,2}\b', rest)]
                if len(nums) == 1 and nums[0] in aktiva_nr:
                    valda.add(nums[0])
                elif len(nums) > 1 and all(n in aktiva_nr for n in nums):
                    valda.update(nums)

        if valda:
            resultat.setdefault(curr_avd, set()).update(valda)

    return resultat

def las_text_fran_bild_ocr(bild_bytes):
    """Rättar upp mobilfoton (EXIF), skalar om och läser text lokalt med Tesseract OCR."""
    try:
        img = Image.open(io.BytesIO(bild_bytes))
        img = ImageOps.autocontrast(ImageOps.exif_transpose(img).convert("L")).convert("RGB")
        max_dim = 1800
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim))
    except Exception:
        return ""

    # Försök 1: Lokal Tesseract OCR (körs direkt på Streamlit Cloud utan API-gränser)
    try:
        import pytesseract
        text_swe = pytesseract.image_to_string(img, lang="swe", config="--psm 6")
        if text_swe and text_swe.strip():
            return text_swe
    except Exception:
        pass

    # Försök 2: Reserv via OCR.space om du kör lokalt på Windows utan Tesseract installerat
    try:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        ocr_endpoint = "https://api." + "ocr.space/" + "parse/image"
        r = requests.post(
            ocr_endpoint,
            files={"file": ("system.jpg", buf.getvalue(), "image/jpeg")},
            data={"apikey": "helloworld", "language": "swe", "isTable": "true", "OCREngine": "2"},
            timeout=20
        )
        if r.status_code == 200:
            parsed = r.json().get("ParsedResults", [])
            if parsed:
                return parsed[0].get("ParsedText", "")
    except Exception:
        pass

    return ""

def las_valfri_bild_och_text(bild_fil, lopp_lista):
    """Provar först HPT-rutnät och annars OCR + smart systemtolkare."""
    bild_bytes = bild_fil.getvalue()
    # 1. Testa om bilden är ett klassiskt HPT-rutnät (många röda/blå knappar)
    img = Image.open(io.BytesIO(bild_bytes)).convert("RGB")
    arr = np.array(img, dtype=np.int16)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    red_px  = ((r > 180) & (g < 105) & (b < 80) & ((r - g) > 95)).sum()
    blue_px = ((b > 180) & (r > 130) & (r < 215) & ((b - r) > 15)).sum()

    if red_px > 1200 and blue_px > 2500:
        hpt_res = las_hpt_oversikt_bild(io.BytesIO(bild_bytes), lopp_lista)
        if len(hpt_res) >= max(3, len(lopp_lista) - 2):
            return hpt_res, "HPT Översiktsruta"

    # 2. Annars kör OCR på bilden (tidningstips, ATG-kupong, mobilskärmdump)
    ocr_text = las_text_fran_bild_ocr(bild_bytes)
    if ocr_text:
        tolkat = tolka_system_text(ocr_text, lopp_lista)
        if tolkat:
            return tolkat, f"Bildtext (OCR):\n{ocr_text}"
    return {}, ocr_text

def las_hpt_oversikt_bild(bild_fil, lopp_lista):
    img = Image.open(bild_fil).convert("RGB")
    arr = np.array(img, dtype=np.int16)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Tydliga färgmasker för HPT:s röda (valda) och blå (ovalda) hästrutor
    red_mask  = (r > 180) & (g < 105) & (b < 80) & ((r - g) > 95)
    blue_mask = (b > 180) & (r > 130) & (r < 215) & ((b - r) > 15)
    rb_mask   = red_mask | blue_mask

    # Hitta de 7 avdelningsraderna (Y-band)
    row_counts = rb_mask.sum(axis=1)
    in_row = False
    y_bands = []
    start_y = 0
    for y, cnt in enumerate(row_counts):
        if cnt >= 100 and not in_row:
            in_row = True
            start_y = y
        elif cnt < 50 and in_row:
            in_row = False
            if (y - start_y) >= 10:
                y_bands.append((start_y, y))

    if len(y_bands) > len(lopp_lista):
        y_bands = y_bands[-len(lopp_lista):]

    # Hitta varje enskild rutas mittpunkt (cx) på varje rad
    row_centers = {}
    all_steps = []

    for avd_idx, (y1, y2) in enumerate(y_bands):
        avd = avd_idx + 1
        band = rb_mask[y1:y2, :]
        # Minst 45% av rutans höjd ska vara röd/blå (skiljer rutorna åt även vid 2 px mellanrum)
        col_hits = (band.sum(axis=0) > (y2 - y1) * 0.45).astype(int)

        in_box = False
        boxes = []
        bx_start = 0
        for x, val in enumerate(col_hits):
            if val == 1 and not in_box:
                in_box = True
                bx_start = x
            elif val == 0 and in_box:
                in_box = False
                w = x - bx_start
                if w >= 10:
                    boxes.append((bx_start, x - 1))

        # Filtrera bort "Lås"-knappen längst till höger (stort glapp före den)
        valid_boxes = []
        for i, bx in enumerate(boxes):
            if i > 0:
                gap = bx[0] - boxes[i - 1][1]
                if gap > 16:
                    break
            valid_boxes.append(bx)

        centers = [0.5 * (bx[0] + bx[1]) for bx in valid_boxes]
        row_centers[avd] = (y1, y2, centers)
        for i in range(1, len(centers)):
            diff = centers[i] - centers[i - 1]
            if 18 <= diff <= 55:
                all_steps.append(diff)

    if not row_centers or not all_steps:
        return {}

    steg = float(np.median(all_steps))

    # Hitta exakt X-mittpunkt för häst nr 1 från alla rader där häst 1 inte är struken
    x1_candidates = []
    for avd, (y1, y2, centers) in row_centers.items():
        if not centers:
            continue
        h_dict = lopp_lista[avd - 1]["hastar"]
        forsta_aktiva = min([nr for nr, h in h_dict.items() if not h["Struken"]], default=1)
        x1_candidates.append(centers[0] - (forsta_aktiva - 1) * steg)

    global_x1 = float(np.median(x1_candidates))

    resultat = {}
    for avd, (y1, y2, centers) in row_centers.items():
        max_nr = max(lopp_lista[avd - 1]["hastar"].keys())
        valda_nr = set()
        for nr in range(1, max_nr + 1):
            cx = int(round(global_x1 + (nr - 1) * steg))
            xa = max(0, cx - 5)
            xb = min(arr.shape[1], cx + 6)
            if red_mask[y1:y2, xa:xb].mean() > 0.30:
                valda_nr.add(nr)
        resultat[avd] = valda_nr
    return resultat

@st.cache_data(ttl=180, show_spinner=False)
def _hamta_moln_cache():
    try:
        u = "https://raw." + "https://githubusercontent.com"
        r = requests.get(u, timeout=4)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}

@st.cache_data(ttl=1800, show_spinner=False)
def hamta_kalender():
    spel_alternativ = {}
    idag = date.today()
    for d_offset in range(-1, 5):
        d_str = (idag + timedelta(days=d_offset)).strftime("%Y-%m-%d")
        try:
            r = requests.get(f"{API_BASE}/calendar/day/{d_str}", headers=HEADERS, timeout=10)
            if r.status_code != 200:
                continue
            data = r.json()
            tracks_by_id = {t["id"]: t.get("name", "") for t in data.get("tracks", [])}
            games = data.get("games", {})
            for speltyp in ["V85", "V75", "V86", "GS75", "V64", "V65", "V4", "V5"]:
                for g in games.get(speltyp, []):
                    gid = g.get("id", "")
                    t_list = g.get("tracks", [])
                    bana = tracks_by_id.get(t_list[0], "") if t_list else ""
                    if not bana and len(tracks_by_id) == 1:
                        bana = list(tracks_by_id.values())[0]
                    start_tid = g.get("scheduledStartTime", "")
                    klockslag = start_tid[11:16] if len(start_tid) >= 16 else ""
                    etikett = f"{d_str} | {speltyp} – {bana} ({klockslag})".strip()
                    spel_alternativ[etikett] = {"id": gid, "speltyp": speltyp, "datum": d_str, "bana": bana}
        except Exception:
            continue
    return spel_alternativ

@st.cache_data(ttl=300, show_spinner=False)
def hamta_spel_data(game_id: str):
    r = requests.get(f"{API_BASE}/games/{game_id}", headers=HEADERS, timeout=10)
    if r.status_code == 200:
        return r.json(), datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%H:%M:%S")
    return None, ""

def distans_kod(start_method, distance):
    is_auto = (start_method or "").lower() == "auto"
    if isinstance(distance, str):
        ds = distance.lower()
        if ds == "short":
            dk = "K"
        elif ds == "long":
            dk = "L"
        else:
            dk = "M"
    else:
        d = int(distance or 2140)
        dk = "K" if d <= 1800 else ("M" if d <= 2400 else "L")
    return ("A" + dk) if is_auto else dk

def tid_tillagg(rec_code):
    return {
        "K": 2.3,
        "M": 0.9,
        "L": -0.1,
        "AK": 1.0,
        "AM": 0.0,
        "AL": -0.6
    }.get(rec_code, 0.0)

def parse_rekord_sek_hpt(rec_obj):
    if not rec_obj or not isinstance(rec_obj, dict):
        return 30.0
    t = rec_obj.get("time", {})
    if isinstance(t, dict):
        s = t.get("seconds")
        tn = t.get("tenths")
        if s is not None and tn is not None and s > 0:
            return round(float(s) + float(tn) / 10.0, 1)
    return 30.0

def tolka_placering_hpt(place_str):
    p = str(place_str or "").strip().lower()
    if p == "0":
        return 7
    if p in ("k", "d", "p", "rd", "r0", ""):
        return 8
    try:
        return int(p)
    except Exception:
        return 8

def berakna_lopp_data(races, speltyp):
    alla_lopp = []
    for idx, race in enumerate(races):
        all_starts = race.get("starts", [])
        active_starts = [s for s in all_starts if not s.get("scratched", False)]
        race_sm = race.get("startMethod", "")
        race_dist = race.get("distance", 2140)
        race_code = distans_kod(race_sm, race_dist)

        raw_stats = {}
        for s in active_starts:
            nr = s["number"]
            horse = s.get("horse", {})
            stats = horse.get("statistics", {}) or {}
            life = stats.get("life", {}) or {}
            starts_cnt = life.get("starts", 0) or 0
            earnings = life.get("earnings", 0) or 0
            mean_earn = round(earnings / starts_cnt, 1) if starts_cnt > 0 else 0.0
            plac = life.get("placement", {}) or {}
            p1 = plac.get("1", 0) or 0
            p2 = plac.get("2", 0) or 0
            p3 = plac.get("3", 0) or 0
            top3_pct = round(((p1 + p2 + p3) / starts_cnt * 100.0), 2) if starts_cnt > 0 else 0.0
            first_pct = round((p1 / starts_cnt * 100.0), 2) if starts_cnt > 0 else 0.0

            # Startpoäng för RankATG (enligt HPTServiceToHPTHelper)
            start_points = s.get("startPoints") or horse.get("startPoints") or horse.get("points") or 0

            # Årsstatistik från ATG JSON
            years = stats.get("years", {}) or {}
            curr_y = years.get(str(date.today().year), {}) or {}
            y_starts = curr_y.get("starts", 0) or 0
            y_earn = curr_y.get("earnings", 0) or 0
            y_mean_earn = round(y_earn / y_starts, 1) if y_starts > 0 else 0.0

            # Rekord enligt SetWeighedRecords & SetRecord i HPTHorse.cs
            records = horse.get("records", []) or []
            if not records and horse.get("record"):
                records = [horse.get("record")]

            weighed_recs = []
            exact_rec_time = 300.0
            for rec in records:
                r_code = distans_kod(rec.get("startMethod", ""), rec.get("distance", 2140))
                sec = parse_rekord_sek_hpt(rec)
                if sec < 30.0:
                    weighed_recs.append(sec + tid_tillagg(r_code))
                    if r_code == race_code and sec < exact_rec_time:
                        exact_rec_time = sec

            _h6_st = _berakna_hpt6_komplett_statistik(tuple(str((z.get("horse") or {}).get("id", "") or "").replace("H_", "") for z in active_starts), race_sm, race_dist).get(str(horse.get("id", "") or "").replace("H_", ""), (99,99,99,99,99,99,300.0,300.0))
            if exact_rec_time >= 299.0 and _h6_st[6] < 299.0:
                exact_rec_time = _h6_st[6]
            rec_weighed_total = round(sum(weighed_recs) / len(weighed_recs), 2) if weighed_recs else _h6_st[7]

            stake = (s.get("pools", {}).get(speltyp, {}).get("betDistribution", 0) or 0)
            odds = (s.get("pools", {}).get("vinnare", {}).get("odds", 99999) or 99999)

            raw_stats[nr] = {
                "stake": stake,
                "start_points": start_points,
                "odds": odds,
                "earnings": earnings,
                "mean_earn": mean_earn,
                "y_mean_earn": y_mean_earn,
                "top3_pct": top3_pct,
                "first_pct": first_pct,
                "exact_rec": exact_rec_time,
                "rec_w_tot": rec_weighed_total,
        }

        # HPT sekventiell rank (rank++ : 1, 2, 3, 4...) med startnummer som sekundär sortering
        def gor_hpt_rank(key_name, reverse=True):
            if reverse:
                sort_list = sorted(raw_stats.keys(), key=lambda n: (-raw_stats[n][key_name], n))
            else:
                sort_list = sorted(raw_stats.keys(), key=lambda n: (raw_stats[n][key_name], n))
            return {n: i + 1 for i, n in enumerate(sort_list)}

        r_stake  = gor_hpt_rank("stake", True)
        r_atg_sp = gor_hpt_rank("start_points", True) if any(raw_stats[n]["start_points"] > 0 for n in raw_stats) else r_stake
        r_odds   = gor_hpt_rank("odds", False)
        r_earn   = gor_hpt_rank("earnings", True)
        r_mearn  = gor_hpt_rank("mean_earn", True)
        r_ymearn = gor_hpt_rank("y_mean_earn", True)
        r_top3   = gor_hpt_rank("top3_pct", True)
        r_first  = gor_hpt_rank("first_pct", True)
        r_rec    = gor_hpt_rank("exact_rec", False)
        r_rwtot  = gor_hpt_rank("rec_w_tot", False)

        hastar = {}
        for s in all_starts:
            nr = s["number"]
            struken = s.get("scratched", False)
            namn = s.get("horse", {}).get("name", f"Häst {nr}")
            dist = (s.get("pools", {}).get(speltyp, {}).get("betDistribution", 0) or 0) / 100.0
            odds_raw = s.get("pools", {}).get("vinnare", {}).get("odds", 0) or 0
            odds = odds_raw / 100.0 if odds_raw > 0 else 999.0
            s_rank = r_stake.get(nr, 99)
            atg_rank = r_atg_sp.get(nr, 99)
            o_rank = r_odds.get(nr, 99)

            _h_ids_race = tuple(str((z.get("horse") or {}).get("id", "") or "").replace("H_", "") for z in race.get("starts", []) if not z.get("scratched"))
            _hpt6_map = _berakna_hpt6_komplett_statistik(_h_ids_race, race_sm, race_dist)
            _l35_tup = _hpt6_map.get(str((s.get("horse") or {}).get("id", "") or "").replace("H_", ""), (nr, nr, nr, nr, nr, nr, 300.0, 300.0))
            hastar[nr] = {
                "StartNr": nr,
                "Namn": namn,
                "Struken": struken,
                "StakeDistributionPercent": float(round(dist)),
                "VinnarOdds": odds,
                "StakeShareRank": s_rank,
                "RankATG": atg_rank,
                "VinnarOddsRank": o_rank,
                "RankMean": round((s_rank + o_rank) / 2.0, 2),
                "RankOwn": s_rank,
                "TotalEarnings": r_earn.get(nr, 99),
                "TotalEarningsMean": r_mearn.get(nr, 99),
                "EarningsMeanThisYear": r_ymearn.get(nr, 99),
                "RecordTime": r_rec.get(nr, 99),
                "RecordWeighedTotal": r_rwtot.get(nr, 99),
                "PercentTop3Total": r_top3.get(nr, 99),
                "PercentFirstPlaceTotal": r_first.get(nr, 99),
                "EarningsMeanLast5": _l35_tup[0],
                "EarningsMeanLast3": _l35_tup[1],
                "MeanPlaceLast5": _l35_tup[2],
                "MeanPlaceLast3": _l35_tup[3],
                "RecordWeighedLast5": _l35_tup[4],
                "RecordWeighedLast3": _l35_tup[5],
        }
        alla_lopp.append({
            "avd": idx + 1,
            "namn": race.get("name", f"Avdelning {idx + 1}"),
            "hastar": hastar
    })
    return alla_lopp

@st.cache_data(ttl=1800, show_spinner=False)
def _berakna_hpt6_komplett_statistik(hast_ids_tup, lopp_sm="", lopp_dist=2140):
    _res = {hid: (99, 99, 99, 99, 99, 99, 300.0, 300.0) for hid in hast_ids_tup}
    if not hast_ids_tup:
        return _res
    _l_code = distans_kod(lopp_sm, lopp_dist)

    def _hamta_en(hid):
        if not hid:
            return hid, []
        try:
            r = requests.get(f"{API_BASE}/horses/{hid}/results?limit=25", headers=HEADERS, timeout=5)
            if r.status_code == 200:
                rj = r.json()
                return hid, (rj if isinstance(rj, list) else rj.get("records", []))
        except Exception:
            pass
        return hid, []

    recs_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for hid, rlist in ex.map(_hamta_en, hast_ids_tup):
            recs_map[hid] = rlist

    raw_vals = {}
    for hid in hast_ids_tup:
        rlist = recs_map.get(hid, [])
        parsed = []
        exact_rec = 300.0
        w_all = []
        for sr in rlist:
            pl_i = tolka_placering_hpt(sr.get("place", ""))
            earn_kr = float((sr.get("earnings", 0) or 0) / 100.0)
            st_obj = sr.get("start", {}) or {}
            r_code = distans_kod(st_obj.get("startMethod", ""), st_obj.get("distance", 2140))
            sec = parse_rekord_sek_hpt(sr)
            w_tid = (sec + tid_tillagg(r_code)) if sec < 30.0 else 30.0
            if sec < 30.0:
                w_all.append(w_tid)
                if r_code == _l_code and sec < exact_rec:
                    exact_rec = sec
            parsed.append((pl_i, earn_kr, w_tid))

        l5 = parsed[:5]
        l3 = parsed[:3]
        em5 = sum(x[1] for x in l5) / len(l5) if l5 else -1.0
        em3 = sum(x[1] for x in l3) / len(l3) if l3 else -1.0
        mp5 = sum(x[0] for x in l5) / len(l5) if l5 else 99.0
        mp3 = sum(x[0] for x in l3) / len(l3) if l3 else 99.0
        t5 = [x[2] for x in l5 if x[2] < 29.9]
        t3 = [x[2] for x in l3 if x[2] < 29.9]
        rw5 = sum(t5) / len(t5) if t5 else 30.0
        rw3 = sum(t3) / len(t3) if t3 else 30.0
        rw_tot = sum(w_all) / len(w_all) if w_all else 300.0
        raw_vals[hid] = (em5, em3, mp5, mp3, rw5, rw3, exact_rec, rw_tot)

    def _rk(idx_m, rev=False):
        s = sorted(hast_ids_tup, key=lambda h: raw_vals[h][idx_m], reverse=rev)
        return {h: i + 1 for i, h in enumerate(s)}

    r_em5 = _rk(0, True); r_em3 = _rk(1, True)
    r_mp5 = _rk(2, False); r_mp3 = _rk(3, False)
    r_rw5 = _rk(4, False); r_rw3 = _rk(5, False)
    for hid in hast_ids_tup:
        _res[hid] = (r_em5[hid], r_em3[hid], r_mp5[hid], r_mp3[hid], r_rw5[hid], r_rw3[hid], raw_vals[hid][6], raw_vals[hid][7])
    return _res

@st.cache_data(ttl=600, show_spinner=False)
def _server_cacha_databas_vy(gid_k, upp_tid, lopp_snap_json, bana_n, dt_s):
    l_k = json.loads(lopp_snap_json)
    rep, kusk_d = analysera_omgong_trender(l_k, bana_n, dt_s)
    vrd = berakna_varde_och_egen_rank(l_k)
    return rep, kusk_d, vrd

@st.cache_data(ttl=3600, show_spinner=False)
def _cacha_json_fil(sokvag, mtime_v):
    try:
        if os.path.exists(sokvag):
            with open(sokvag, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}

@st.cache_data(ttl=3600, show_spinner=False)
def _cacha_hast_resultat_api(hid_clean):
    try:
        r_res = requests.get(f"{API_BASE}/horses/{hid_clean}/results?limit=25", headers=HEADERS, timeout=6)
        if r_res.status_code == 200:
            r_j = r_res.json()
            return r_j if isinstance(r_j, list) else r_j.get("records", [])
    except Exception:
        pass
    return []

@st.cache_data(ttl=120, show_spinner=False)
def _hamta_atg_officiella_varden(spel_json_obj, speltyp_str):
    def _till_kr(v_raw):
        if isinstance(v_raw, dict):
            for k_c in ("amount", "value", "7", "8", "6", "5"):
                if k_c in v_raw and v_raw[k_c]:
                    v_raw = v_raw[k_c]
                    break
            else:
                v_raw = next((v for v in v_raw.values() if isinstance(v, (int, float)) and v > 0), 0)
        try:
            return int(round(float(v_raw) / 100.0)) if v_raw else 0
        except Exception:
            return 0
    out_v = {}
    try:
        p_obj = (spel_json_obj.get("pools", {}) or {}).get(speltyp_str, {}) or {}
        res_obj = p_obj.get("result", {}) or {}
        def _skanna_node(node, avd_hint=0):
            if isinstance(node, dict):
                lno = int(node.get("legNumber") or node.get("raceNumber") or node.get("leg") or avd_hint or 0)
                if lno > 0 and ("value" in node or "systemsLeft" in node):
                    kv = _till_kr(node.get("value", 0))
                    sl = int(node.get("systemsLeft") or 0)
                    if kv > 0 or sl > 0:
                        cur = out_v.setdefault(lno, {"varde": 0, "kvar": 0})
                        if kv > 0: cur["varde"] = kv
                        if sl > 0: cur["kvar"] = sl
                for k_sub, v_sub in node.items():
                    _skanna_node(v_sub, lno)
            elif isinstance(node, list):
                for idx_i, it_sub in enumerate(node, start=1):
                    _skanna_node(it_sub, avd_hint if avd_hint > 0 else idx_i)
        _skanna_node(res_obj, 0)
        for idx_r, rc in enumerate(spel_json_obj.get("races", []) or [], start=1):
            _skanna_node((rc.get("pools", {}) or {}).get(speltyp_str, {}), idx_r)
            for st_o in rc.get("starts", []) or []:
                if str((st_o.get("result", {}) or {}).get("place", "")) == "1":
                    _skanna_node((st_o.get("pools", {}) or {}).get(speltyp_str, {}), idx_r)
    except Exception:
        pass
    return out_v

def _cacha_atg_utdelning(gid_u, speltyp_u):
    utd_m = {}
    try:
        g_res = requests.get(f"{API_BASE}/games/{gid_u}", headers=HEADERS, timeout=6).json()
        def _skanna(o):
            if isinstance(o, dict):
                if "payouts" in o and o["payouts"]:
                    po = o["payouts"]
                    if isinstance(po, dict):
                        for kp, vp in po.items():
                            if str(kp).strip().isdigit():
                                amt = (vp.get("payout") or vp.get("amount") or 0) if isinstance(vp, dict) else vp
                                if amt: utd_m[int(str(kp).strip())] = int(round(float(amt) / 100.0))
                    elif isinstance(po, list):
                        for vp in po:
                            if isinstance(vp, dict):
                                kn = vp.get("numberOfCorrect") or vp.get("correct") or vp.get("winners")
                                amt = vp.get("payout") or vp.get("amount") or 0
                                if kn is not None and str(kn).strip().isdigit() and amt:
                                    utd_m[int(str(kn).strip())] = int(round(float(amt) / 100.0))
                for v in o.values(): _skanna(v)
            elif isinstance(o, list):
                for v in o: _skanna(v)
        _skanna(g_res.get("pools", {}).get(speltyp_u, g_res))
    except Exception:
        pass
    return utd_m

@st.cache_data(show_spinner=False)
def _cacha_mall_xml(mall_sokvag, mtime_val, _ver=2):
    gr_out, sr_out = [], []
    falt_map = {
        "stakedistributionshare": "StakeShareRank", "stakeshare": "StakeShareRank", "stakesharerank": "StakeShareRank",
        "stakedistributionpercent": "StakeDistributionPercent", "stakepercent": "StakeDistributionPercent",
        "vinnarodds": "VinnarOdds", "odds": "VinnarOdds", "vinnaroddsrank": "VinnarOddsRank", "oddsrank": "VinnarOddsRank",
        "rankatg": "RankATG", "trackrank": "RankATG", "rankmean": "RankMean", "meanrank": "RankMean",
        "rankown": "RankOwn", "ownrank": "RankOwn", "startnr": "StartNr", "startnumber": "StartNr",
        "startpoang": "StartPoang", "startpoints": "StartPoang", "points": "StartPoang",
        "streckbarhet": "Streckbarhet", "recordtime": "RecordTime", "recordweighedtotal": "RecordWeighedTotal",
        "totalearnings": "TotalEarnings", "earnings": "TotalEarnings", "totalearningsmean": "TotalEarningsMean",
        "earningsmeanthisyear": "EarningsMeanThisYear", "percentfirstplacetotal": "PercentFirstPlaceTotal",
        "percenttop3total": "PercentTop3Total",
        "earningsmeanlast5": "EarningsMeanLast5", "earningsmeanlast3": "EarningsMeanLast3",
        "meanplacelast5": "MeanPlaceLast5", "meanplacelast3": "MeanPlaceLast3",
        "recordweighedlast5": "RecordWeighedLast5", "recordweighedlast3": "RecordWeighedLast3"
    }
    try:
        import gzip
        raw_b = open(mall_sokvag, "rb").read()
        if raw_b[:2] == b"\x1f\x8b":
            try: raw_b = gzip.decompress(raw_b)
            except Exception: pass
        root = None
        for enc in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
            try:
                s_xml = raw_b.decode(enc)
                s_xml = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s_xml)
                idx_lt = s_xml.find("<")
                if idx_lt != -1:
                    root = ET.fromstring(s_xml[idx_lt:])
                    break
            except Exception:
                continue
        if root is None:
            return [], []

        def _tag(el): return el.tag.split("}")[-1]
        def _child(el, *names):
            for c in el:
                if _tag(c) in names: return c
            return None

        def _las_vinnare_set(el):
            v_set = set()
            for nw in el.iter():
                if _tag(nw) in ("HPTNumberOfWinners", "NumberOfWinnersItem"):
                    sel = _child(nw, "Selected", "IsSelected")
                    num = _child(nw, "NumberOfWinners", "Winners", "Value")
                    if sel is not None and str(sel.text).strip().lower() == "true" and num is not None and str(num.text).strip().isdigit():
                        v_set.add(int(str(num.text).strip()))
            if not v_set:
                for snw in el.iter():
                    if "SelectedNumberOfWinners" in _tag(snw) or "NumberOfWinnersList" in _tag(snw):
                        for ch in snw:
                            if _tag(ch) == "int" and ch.text and str(ch.text).strip().isdigit():
                                v_set.add(int(str(ch.text).strip()))
            return v_set

        def _las_lopp_set(el):
            l_set = set()
            for lg in el.iter():
                if _tag(lg) in ("HPTLegSelection", "LegSelection"):
                    sel = _child(lg, "Selected", "IsSelected")
                    num = _child(lg, "LegNumber", "Number", "Leg")
                    if sel is not None and num is not None and str(num.text).strip().isdigit():
                        if str(sel.text).strip().lower() == "true":
                            l_set.add(int(str(num.text).strip()))
            return l_set if l_set else set(range(1, 15))

        def _map_falt(raw_str):
            clean = str(raw_str or "").strip()
            return falt_map.get(clean.lower(), clean)

        for elem in root.iter():
            mn_el = _child(elem, "MinSum", "LowerSum")
            mx_el = _child(elem, "MaxSum", "UpperSum")
            if mn_el is not None and mx_el is not None:
                use_s = _child(elem, "Use", "IsUsed")
                if use_s is None or str(use_s.text).strip().lower() != "false":
                    prop_s = _child(elem, "PropertyName", "Property", "VariableName")
                    if prop_s is not None and prop_s.text:
                        f_namn = _map_falt(prop_s.text)
                        mn_v, mx_v = float(mn_el.text or 0), float(mx_el.text or 0)
                        if mx_v > 0 and not (mn_v <= 7 and mx_v >= 105):
                            sr_out.append({"aktiv": True, "falt": f_namn, "min_sum": mn_v, "max_sum": mx_v, "lopp": _las_lopp_set(elem)})

            lo_el = _child(elem, "LowerBoundary", "MinValue", "LowerLimit")
            hi_el = _child(elem, "UpperBoundary", "MaxValue", "UpperLimit")
            if lo_el is not None and hi_el is not None:
                use_r = _child(elem, "Use", "IsUsed")
                if use_r is not None and str(use_r.text).strip().lower() == "false":
                    continue
                prop_r = _child(elem, "PropertyName", "Property", "VariableName")
                if prop_r is None or not prop_r.text:
                    for parent in root.iter():
                        if elem in list(parent.iter()):
                            p_cand = _child(parent, "PropertyName", "Property", "VariableName")
                            if p_cand is not None and p_cand.text:
                                prop_r = p_cand
                if prop_r is not None and prop_r.text:
                    f_namn = _map_falt(prop_r.text)
                    v_set = _las_vinnare_set(elem)
                    if v_set:
                        _sv_m = {
                            "StakeShareRank": "Spelarnas rank: Insatsf\u00f6rdelning", "VinnarOddsRank": "Spelarnas rank: Vinnarodds",
                            "RankATG": "\u00d6vrigt: ATG-rank", "RankOwn": "\u00d6vrigt: Egen rank", "StartNr": "Startnummer",
                            "StartPoang": "\u00d6vrigt: Po\u00e4ng", "StakeDistributionPercent": "Insatsf\u00f6rdelning (%)",
                            "VinnarOdds": "Vinnarodds", "TotalEarnings": "Intj\u00e4nat: Totalt", "TotalEarningsMean": "Intj\u00e4nat: Snitt totalt",
                            "EarningsMeanLast5": "Intj\u00e4nat: Snitt senaste 5", "EarningsMeanLast3": "Intj\u00e4nat: Snitt senaste 3",
                            "PercentFirstPlaceTotal": "Placering: Andel totalt", "PercentTop3Total": "Plats: Andel totalt",
                            "MeanPlaceLast5": "Placering: Snitt senaste 5", "MeanPlaceLast3": "Placering: Snitt senaste 3",
                            "RecordTime": "Rekord: Aktuell distans", "RecordWeighedTotal": "Rekord: V\u00e4gt totalt",
                            "RecordWeighedLast5": "Rekord: V\u00e4gt senaste 5", "RecordWeighedLast3": "Rekord: V\u00e4gt senaste 3"
                        }
                        gr_out.append({
                            "aktiv": True, "falt": f_namn,
                            "min": float(lo_el.text), "max": float(hi_el.text),
                            "vinnare": v_set, "lopp": _las_lopp_set(elem),
                            "namn": f"{_sv_m.get(f_namn, f_namn)} [{lo_el.text}-{hi_el.text}] -> {sorted(list(v_set))}"
                        })
    except Exception:
        pass
    return gr_out, sr_out

def tolka_hpt_mall(fil_kalla):
    try:
        tree = ET.parse(fil_kalla)
        root = tree.getroot()
    except Exception:
        try:
            raw_b = fil_kalla.read() if hasattr(fil_kalla, "read") else open(fil_kalla, "rb").read()
            for enc in ("utf-8-sig", "utf-16", "latin-1"):
                try:
                    s_xml = raw_b.decode(enc)
                    idx_lt = s_xml.find("<")
                    if idx_lt != -1:
                        root = ET.fromstring(s_xml[idx_lt:])
                        break
                except Exception:
                    continue
            else:
                return [], []
        except Exception:
            return [], []
    ns = {'hpt': DC_NS}
    grupp_regler = []
    summa_regler = []

    for rule in root.findall('.//hpt:HPTNumberOfWinnersReductionRule', ns):
        use = rule.find('hpt:Use', ns)
        if use is None or use.text != 'true':
            continue
        prop_el = rule.find('hpt:PropertyName', ns)
        low_el = rule.find('hpt:LowerBoundary', ns)
        high_el = rule.find('hpt:UpperBoundary', ns)
        if prop_el is None or low_el is None or high_el is None or not prop_el.text:
            continue

        tillatna_vinnare = set()
        for nw in rule.findall('.//hpt:HPTNumberOfWinners', ns):
            sel = nw.find('hpt:Selected', ns)
            num = nw.find('hpt:NumberOfWinners', ns)
            if sel is not None and sel.text == 'true' and num is not None:
                tillatna_vinnare.add(int(num.text))

        if tillatna_vinnare:
            grupp_regler.append({
                "falt": prop_el.text,
                "min": float(low_el.text),
                "max": float(high_el.text),
                "vinnare": tillatna_vinnare
        })

    stodda_rank_falt = {
        "StakeDistributionShare", "RankATG", "VinnarOdds", "RankMean", "RankOwn",
        "TotalEarnings", "TotalEarningsMean", "RecordTime", "RecordWeighedTotal",
        "PercentTop3Total", "PercentFirstPlaceTotal", "EarningsMeanThisYear"
    }
    for sum_rule in root.findall('.//hpt:HPTHorseRankSumReductionRule', ns):
        use = sum_rule.find('hpt:Use', ns)
        if use is None or use.text != 'true':
            continue
        prop_el = sum_rule.find('hpt:PropertyName', ns)
        if prop_el is None or prop_el.text not in stodda_rank_falt:
            continue
        falt_namn = "StakeShareRank" if prop_el.text == "StakeDistributionShare" else prop_el.text

        # Kör bara summaregler om mallen är gjord för samma antal avdelningar som spelet
        if True:
            min_sum = sum_rule.find('hpt:MinSum', ns)
            max_sum = sum_rule.find('hpt:MaxSum', ns)
            if min_sum is not None and max_sum is not None:
                mn, mx = float(min_sum.text), float(max_sum.text)
                if mx > 0:
                    summa_regler.append({
                        "falt": falt_namn,
                        "min_sum": mn,
                        "max_sum": mx
                })

        for r_rule in sum_rule.findall('.//hpt:HPTHorseRankReductionRule', ns):
            r_use = r_rule.find('hpt:Use', ns)
            if r_use is None or r_use.text != 'true':
                continue
            low_el = r_rule.find('hpt:LowerBoundary', ns)
            high_el = r_rule.find('hpt:UpperBoundary', ns)
            if low_el is None or high_el is None:
                continue
            tillatna_vinnare = set()
            for nw in r_rule.findall('.//hpt:HPTNumberOfWinners', ns):
                sel = nw.find('hpt:Selected', ns)
                num = nw.find('hpt:NumberOfWinners', ns)
                if sel is not None and sel.text == 'true' and num is not None:
                    tillatna_vinnare.add(int(num.text))
            if tillatna_vinnare:
                grupp_regler.append({
                    "falt": falt_namn,
                    "min": float(low_el.text),
                    "max": float(high_el.text),
                    "vinnare": tillatna_vinnare
            })

    return grupp_regler, summa_regler

delad_lank_param = st.query_params.get("system", None)
if delad_lank_param:
    st.info(f"🔗 Visar delat system: **{delad_lank_param}**")

flik_bygg, flik_ratta = st.tabs(["🛠️ Bygg system", "🎯 Live-rättning"])

def valj_smart_default_index(keys_lista, sparad_nyckel, idag_str):
    if sparad_nyckel and sparad_nyckel in keys_lista:
        return keys_lista.index(sparad_nyckel)
    for sp_prio in ("V75", "V86", "V85", "GS75", "V64", "V65"):
        for i, k in enumerate(keys_lista):
            if k[:10] >= idag_str and f"| {sp_prio} " in k:
                return i
    for i, k in enumerate(keys_lista):
        if k[:10] >= idag_str:
            return i
    return 0

def naste_filversion_namn(bas_filnamn, gid_key):
    _nu_t = datetime.now().strftime("%H%M")
    _vk = f"export_ver_cnt_{gid_key}"
    _nr = int(st.session_state.get(_vk, 0)) + 1
    _ren = re.sub(r"_ver\d+_\d{4}$", "", str(bas_filnamn).strip())
    if "." in _ren:
        _stem, _ext = _ren.rsplit(".", 1)
        return f"{_stem}_ver{_nr}_{_nu_t}.{_ext}", _vk, _nr
    return f"{_ren}_ver{_nr}_{_nu_t}.xml", _vk, _nr

def analysera_basta_spelmetod(lopp_lista_in, sp_typ, har_jackpot=False):
    fav_cnt = 0
    enkelrad_snitt = []
    for li in lopp_lista_in:
        hs = sorted([h for h in li["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        if not hs:
            continue
        top_st = max((float(x.get("StakeDistributionPercent", 0) or 0) for x in hs), default=0.0)
        if top_st >= 42.0:
            fav_cnt += 1
        enkelrad_snitt.append(float(hs[0].get("StakeDistributionPercent", 0) or 0))
    snitt_er1 = (sum(enkelrad_snitt) / len(enkelrad_snitt)) if enkelrad_snitt else 0.0
    grans_fav = 4 if sp_typ in ("V86", "V85") else 3
    if fav_cnt >= grans_fav or snitt_er1 >= 39.0:
        return "favorit_billig", f"Skiktad favoritomg\u00e5ng ({fav_cnt} storfavoriter \u226542%, Enkelrad-snitt {snitt_er1:.0f}%) \u2192 V\u00e4lj **Favoritomg\u00e5ng (10K-filter)** eller st\u00e5 \u00f6ver."
    if har_jackpot:
        return "stor", f"Jackpot-omg\u00e5ng med spelv\u00e4rt motst\u00e5nd ({fav_cnt} storfavoriter) \u2192 V\u00e4lj **Storram / Valfritt (30K-mall, utan garanti)** f\u00f6r fulla multiplettvinster."
    return "garanti_100", f"Normal/spelv\u00e4rd omg\u00e5ng ({fav_cnt} storfavoriter \u226542%, Enkelrad-snitt {snitt_er1:.0f}%) \u2192 V\u00e4lj **30K-mall + Garanti** (anpassa beloppet i rutan om du vill toppa med flerbong)."

def hamta_spel_intervall_regler(sp_typ, lage_typ="normal"):
    _pf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "min_max_intervall_per_spel.json")
    try:
        if not os.path.exists(_pf):
            return {}, {}
        _all = json.load(open(_pf, "r", encoding="utf-8"))
        _spd = _all.get(sp_typ, {})
        if not _spd:
            return {}, {}
        if lage_typ == "hog":
            _nyck = next((k for k in _spd.keys() if k.startswith("Hog_")), "Alla_omgangar")
        elif lage_typ == "favorit":
            _nyck = next((k for k in _spd.keys() if k.startswith("Favorit")), "Alla_omgangar")
        else:
            _nyck = "Alla_omgangar"
        _prof = _spd.get(_nyck) or _spd.get("Alla_omgangar") or {}
        _sum_r = {k: v for k, v in _prof.items() if k.startswith("SUM_")}
        _grp_r = {k: v for k, v in _prof.items() if k.startswith("GRP_")}
        return _sum_r, _grp_r
    except Exception:
        return {}, {}

def berakna_generellt_spel_system(lopp_lista_in, sp_typ, lage="garanti", belopp_kr=100.0):
    l_by_avd = {int(l["avd"]): l for l in lopp_lista_in}
    n_avd = len(l_by_avd)
    r_pris = {"GS75": 1.0, "V64": 1.0, "V65": 1.0, "V5": 1.0, "V4": 2.0, "V3": 1.0}.get(sp_typ, 1.0)
    kandidater = []
    for avd, li in sorted(l_by_avd.items()):
        ln = str(li.get("namn", "") or li.get("klass", "") or "").lower()
        sm = str(li.get("startmetod", "") or "").lower()
        dist = int(li.get("distans", 2140) or 2140)
        is_v = "volt" in sm
        is_sp = ("sp\u00e5rtrappa" in ln or "spartrappa" in ln)
        is_sv = any(x in ln for x in ("sto", "diamant", "kallblod", "l\u00e4rling", "ungdom", "amat\u00f6r", "mont\u00e9", "monte"))
        is_bra = ("tre\u00e5riga och \u00e4ldre" not in ln and ("tre\u00e5r" in ln or "fyra\u00e5r" in ln or "stayer" in ln)) or dist >= 3000
        hs = sorted([h for h in li["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        sts = sorted([float(x.get("StakeDistributionPercent", 0) or 0) for x in hs], reverse=True)
        ant_h = len(hs)
        top_st = sts[0] if sts else 0.0
        jamn = (top_st <= 28.0 and len(sts) >= 4 and (sts[0] - sts[3]) <= 12.0)
        sp_idx = (top_st + 4.0 if (is_v and not is_sp and ant_h <= 12 and top_st >= 50.0 and int(hs[0]["StartNr"]) == 6) else 0.0) if (is_v or is_sp or is_sv or jamn) else top_st + (6.0 if is_bra else 0.0) + (4.0 if ant_h <= 9 else 0.0)
        svar = (12.0 if is_v else 0.0) + (10.0 if is_sp else 0.0) + (8.0 if is_sv else 0.0) + (9.0 if jamn else 0.0) + (ant_h * 0.8) - (top_st * 0.25)
        kandidater.append((sp_idx, -svar, svar, avd, ant_h, is_v or is_sp or is_sv or jamn))

    k_sp = sorted(kandidater, key=lambda x: (x[0], x[1]), reverse=True)
    sp1 = k_sp[0][3]

    def plocka(avd_id, antal, skip_fav=False):
        hs = sorted([h for h in l_by_avd[avd_id]["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        return {int(x["StartNr"]) for x in (hs[1:antal+1] if (skip_fav and len(hs) > antal) else hs[:antal])}

    if lage == "oreducerad":
        max_r = max(1, int(float(belopp_kr) // r_pris))
        sp_s = {x[3] for x in k_sp[:(2 if n_avd >= 5 and max_r <= 250 else 1)]}
        cnts = {a: (1 if a in sp_s else min(2, ah)) for _, _, _, a, ah, _ in kandidater}
        ovr = [x[3] for x in sorted(kandidater, key=lambda z: -z[2]) if x[3] not in sp_s]
        mh = {x[3]: x[4] for x in kandidater}
        for _ in range(30):
            prog = False
            for ao in ovr:
                if cnts[ao] < mh[ao] and cnts[ao] < 8:
                    tc = dict(cnts); tc[ao] += 1
                    p = 1
                    for v in tc.values(): p *= v
                    if p <= max_r: cnts[ao] += 1; prog = True
            if not prog: break
        return {a: plocka(a, cnts[a], False) for a in cnts}

    mallar_bas = {7: (1, 2, 3, 4, 5, 5, 6), 6: (1, 2, 3, 4, 4, 5), 5: (1, 2, 3, 4, 5), 4: (1, 2, 3, 5), 3: (1, 3, 5)}
    m_seq = list(mallar_bas.get(n_avd, tuple([1] + [3] * (n_avd - 1))))
    if lage == "favorit" and n_avd >= 5:
        m_seq[1] = 1
    ovr = sorted([x for x in kandidater if x[3] != sp1], key=lambda x: x[2])
    ord_avd = [(sp1, 0, False)] + [(x[3], x[4], x[5]) for x in ovr]
    val = {}
    for idx_o, (ao, ah, is_sv) in enumerate(ord_avd):
        if idx_o == 0:
            val[ao] = plocka(ao, 1, False)
        else:
            mal_n = min(max(1, m_seq[min(idx_o, len(m_seq) - 1)]), ah)
            fall = (lage == "garanti") and (idx_o >= len(ord_avd) - 2) and is_sv and n_avd >= 6
            val[ao] = plocka(ao, mal_n, skip_fav=fall)
    return val

def berakna_v86_system(lopp_lista_in, lage="garanti_100"):
    l_by_avd = {int(l["avd"]): l for l in lopp_lista_in}
    kandidater = []
    for avd, li in sorted(l_by_avd.items()):
        ln = str(li.get("namn", "") or li.get("klass", "") or "").lower()
        sm = str(li.get("startmetod", "") or "").lower()
        dist = int(li.get("distans", 2140) or 2140)
        is_v = "volt" in sm
        is_sp = ("sp\u00e5rtrappa" in ln or "spartrappa" in ln or "xpresstrappan" in ln)
        is_sv = any(x in ln for x in ("sto", "diamant", "kallblod", "l\u00e4rling", "ungdom", "amat\u00f6r"))
        is_bra = ("tre\u00e5riga och \u00e4ldre" not in ln and ("tre\u00e5r" in ln or "fyra\u00e5r" in ln or "stayer" in ln)) or dist >= 3000
        hs = sorted([h for h in li["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        sts = sorted([float(x.get("StakeDistributionPercent", 0) or 0) for x in hs], reverse=True)
        ant_h = len(hs)
        top_st = sts[0] if sts else 0.0
        jamn = (top_st <= 28.0 and len(sts) >= 4 and (sts[0] - sts[3]) <= 12.0)
        sp_idx = (top_st + 4.0 if (is_v and not is_sp and ant_h <= 12 and top_st >= 50.0 and int(hs[0]["StartNr"]) == 6) else 0.0) if (is_v or is_sp or is_sv or jamn) else top_st + (6.0 if is_bra else 0.0) + (4.0 if ant_h <= 9 else 0.0)
        svar = (12.0 if is_v else 0.0) + (10.0 if is_sp else 0.0) + (8.0 if is_sv else 0.0) + (9.0 if jamn else 0.0) + (ant_h * 0.8) - (top_st * 0.25)
        kandidater.append((sp_idx, -svar, svar, avd, ant_h, is_v or is_sp or is_sv or jamn))

    k_sp = sorted(kandidater, key=lambda x: (x[0], x[1]), reverse=True)
    sp1, sp2 = k_sp[0][3], (k_sp[1][3] if len(k_sp) >= 2 else None)

    def plocka(avd_id, antal, skip_fav=False):
        hs = sorted([h for h in l_by_avd[avd_id]["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        return {int(x["StartNr"]) for x in (hs[1:antal+1] if (skip_fav and len(hs) > antal) else hs[:antal])}

    if lage.startswith("oreducerad:"):
        max_r = max(1, int(float(lage.split(":")[1]) // 0.25))
        sp_s = {x[3] for x in k_sp[:2]}
        cnts = {a: (1 if a in sp_s else min(2, ah)) for _, _, _, a, ah, _ in kandidater}
        ovr = [x[3] for x in sorted(kandidater, key=lambda z: -z[2]) if x[3] not in sp_s]
        mh = {x[3]: x[4] for x in kandidater}
        for _ in range(30):
            prog = False
            for ao in ovr:
                if cnts[ao] < mh[ao] and cnts[ao] < 8:
                    tc = dict(cnts); tc[ao] += 1
                    p = 1
                    for v in tc.values(): p *= v
                    if p <= max_r: cnts[ao] += 1; prog = True
            if not prog: break
        return {a: plocka(a, cnts[a], False) for a in cnts}

    val = {}
    if lage == "favorit_billig" and len(k_sp) >= 3:
        las3 = k_sp[2][3]
        ovr = sorted([x for x in kandidater if x[3] not in (sp1, sp2, las3)], key=lambda x: x[2])
        val[sp1], val[sp2], val[las3] = plocka(sp1, 1), plocka(sp2, 1), plocka(las3, 2)
        for idx_o, (_, _, _, ao, ah, is_sv) in enumerate(ovr):
            val[ao] = plocka(ao, min(max(1, (3, 4, 5, 5, 6)[min(idx_o, 4)]), ah), skip_fav=(idx_o == len(ovr) - 1 and is_sv))
        return val

    ovr = sorted([x for x in kandidater if x[3] not in (sp1, sp2)], key=lambda x: x[2])
    mall = (2, 3, 4, 5, 6, 7) if lage == "valfri_30k" else (3, 4, 5, 5, 6, 6)
    val[sp1] = plocka(sp1, 1)
    if sp2 is not None: val[sp2] = plocka(sp2, 2)
    for idx_o, (_, _, _, ao, ah, is_sv) in enumerate(ovr):
        val[ao] = plocka(ao, min(max(1, mall[min(idx_o, 5)]), ah), skip_fav=(lage == "garanti_100" and idx_o >= len(ovr) - 2 and is_sv))
    return val

def berakna_v75_system(lopp_lista_in, lage="garanti_100"):
    l_by_avd = {int(l["avd"]): l for l in lopp_lista_in}
    kandidater = []
    for avd, li in sorted(l_by_avd.items()):
        ln = str(li.get("namn", "") or li.get("klass", "") or "").lower()
        sm = str(li.get("startmetod", "") or "").lower()
        dist = int(li.get("distans", 2140) or 2140)
        is_volt = "volt" in sm
        is_spartrappa = ("sp\u00e5rtrappa" in ln or "spartrappa" in ln)
        is_svar_klass = any(x in ln for x in ("sto", "diamant", "brons", "kallblod"))
        is_guld = ("guld" in ln)
        h_sort = sorted([h for h in li["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        sts = sorted([float(x.get("StakeDistributionPercent", 0) or 0) for x in h_sort], reverse=True)
        antal_h = len(h_sort)
        top_st = sts[0] if sts else 0.0
        ar_jamnspelat = (top_st <= 28.0 and len(sts) >= 4 and (sts[0] - sts[3]) <= 12.0)
        spik_idx = (0.0 if (is_volt or is_spartrappa or is_svar_klass or ar_jamnspelat) else top_st + (8.0 if is_guld else 0.0) + (5.0 if dist <= 1700 else 0.0) + (4.0 if antal_h <= 9 else 0.0))
        svarighet = (12.0 if is_volt else 0.0) + (10.0 if is_spartrappa else 0.0) + (8.0 if is_svar_klass else 0.0) + (9.0 if ar_jamnspelat else 0.0) + (antal_h * 0.8) - (top_st * 0.25)
        kandidater.append((spik_idx, -svarighet, svarighet, avd, antal_h, is_volt or is_spartrappa or is_svar_klass or ar_jamnspelat))

    kand_spik = sorted(kandidater, key=lambda x: (x[0], x[1]), reverse=True)
    spik1 = kand_spik[0][3]
    spik2 = kand_spik[1][3] if len(kand_spik) >= 2 else None

    def plocka(avd_id, antal, skip_fav=False):
        hs = sorted([h for h in l_by_avd[avd_id]["hastar"].values() if not h.get("Struken")], key=lambda x: int(x.get("AutoEgenRank", x.get("RankOwn", 99))))
        if skip_fav and len(hs) > antal:
            return {int(x["StartNr"]) for x in hs[1:antal+1]}
        return {int(x["StartNr"]) for x in hs[:antal]}

    val_per_avd = {}
    if lage == "favorit_billig" and len(kand_spik) >= 3:
        las3 = kand_spik[2][3]
        ovriga = sorted([x for x in kandidater if x[3] not in (spik1, spik2, las3)], key=lambda x: x[2])
        mall_f = (3, 4, 5, 6)
        val_per_avd[spik1] = plocka(spik1, 1, False)
        val_per_avd[spik2] = plocka(spik2, 1, False)
        val_per_avd[las3] = plocka(las3, 2, False)
        for idx_o, (_, _, _, avd_o, ant_h, is_svar) in enumerate(ovriga):
            mal_n = min(max(1, mall_f[min(idx_o, len(mall_f) - 1)]), ant_h)
            val_per_avd[avd_o] = plocka(avd_o, mal_n, skip_fav=(idx_o == len(ovriga) - 1 and is_svar))
        return val_per_avd

    ovriga = sorted([x for x in kandidater if x[3] not in (spik1, spik2)], key=lambda x: x[2])
    mall_ovr = (3, 5, 5, 6, 8) if lage == "stor_750" else (4, 5, 5, 6, 6)
    val_per_avd[spik1] = plocka(spik1, 1, False)
    if spik2 is not None:
        val_per_avd[spik2] = plocka(spik2, 2, False)
    for idx_o, (_, _, _, avd_o, ant_h, is_svar) in enumerate(ovriga):
        mal_n = min(max(1, mall_ovr[min(idx_o, len(mall_ovr) - 1)]), ant_h)
        fall_har = (lage == "garanti_100") and (idx_o >= len(ovriga) - 2) and is_svar
        val_per_avd[avd_o] = plocka(avd_o, mal_n, skip_fav=fall_har)
    if lage.startswith("oreducerad:"):
        max_kr = float(lage.split(":")[1])
        r_pris = 0.60
        max_rader = max(1, int(max_kr // r_pris))
        ant_sp = 2 if max_rader <= 600 else 1
        sp_set = {x[3] for x in kand_spik[:ant_sp]}
        counts = {avd: (1 if avd in sp_set else min(2, ant_h)) for _, _, _, avd, ant_h, _ in kandidater}
        ovr_ord = [x[3] for x in sorted(kandidater, key=lambda z: -z[2]) if x[3] not in sp_set]
        max_h_map = {x[3]: x[4] for x in kandidater}
        for _ in range(30):
            prog = False
            for avd_o in ovr_ord:
                if counts[avd_o] < max_h_map[avd_o]:
                    test_c = dict(counts); test_c[avd_o] += 1
                    prod = 1
                    for v in test_c.values(): prod *= v
                    if prod <= max_rader:
                        counts[avd_o] += 1
                        prog = True
            if not prog:
                break
        return {avd: plocka(avd, counts[avd], False) for avd in counts}
    return val_per_avd

with flik_bygg:
    bas_mapp = os.path.dirname(os.path.abspath(__file__))
    cache_mapp = os.path.join(bas_mapp, "cache_spel")
    mall_mapp = os.path.join(bas_mapp, "mallar")
    os.makedirs(cache_mapp, exist_ok=True)
    os.makedirs(mall_mapp, exist_ok=True)
    def synka_mallar_fran_hpt():
        import shutil
        kand_mappar = [
            r"D:\Daniel\Documents\HPT Travsystem\2026-12-19 Halmstad\Historik",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\HPTOSSA-rc3 (1)\HPTOSSA-rc3\Mallar",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\KOPIA PÅ MALLAR 261208",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\KOPIA PÅ MALLAR 261208\Konverterade_HPT7",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\180712",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\150920\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\HPT 171004",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\151115",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\160817",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\161207",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170107",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170107 senare",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170112",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170125",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170208",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170310",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170328",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170503",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170527",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\HPT Travsystem",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170328",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170503",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170527",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\180324",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\Trav\Travapp\mallar_arkiv_V85",
            r"D:\Daniel\Dropbox\Danne & Micke projekt",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Hämtade Filer",
            r"D:\Daniel\USB 200420\HPT Travsystem",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170328",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170503",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170527",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\HPT Travsystem\2026-12-19 Halmstad\Historik",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\HPTOSSA-rc3 (1)\HPTOSSA-rc3\Mallar",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\KOPIA PÅ MALLAR 261208",
            r"D:\Daniel\Documents\HPT Travsystem\HPTossa RC3\KOPIA PÅ MALLAR 261208\Konverterade_HPT7",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\180712",
            r"D:\Daniel\Documents\HPT Travsystem\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\150920\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\151026\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\10000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\30000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V75\Aktuella mallar\5000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160104\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\10000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\30000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V75\Aktuella mallar\5000\Utan summor",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160123\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160323\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Documents\dokument\Dropboxkopia\160406\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Documents\dokument\HPT 171004",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\151115",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\160817",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\161207",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170107",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170107 senare",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170112",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170125",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170208",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170310",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170328",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170503",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\170527",
            r"D:\Daniel\Documents\dokument\HPT 171004\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\HPT Travsystem",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170328",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170503",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\170527",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\180324",
            r"D:\Daniel\Documents\dokument\HPT Travsystem\Mallar\Mallar 151013",
            r"D:\Daniel\Documents\dokument\Trav\Travapp\mallar_arkiv_V85",
            r"D:\Daniel\Dropbox\Danne & Micke projekt",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\Snittmall",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\3000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V64\Aktuella\3000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\10000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\30000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\30000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V75\Aktuella mallar\5000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\10000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\10000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\30000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\30000\Arkiv",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\50000",
            r"D:\Daniel\Dropbox\Danne & Micke projekt\V86\Aktuella\50000\Arkiv",
            r"D:\Daniel\Hämtade Filer",
            r"D:\Daniel\USB 200420\HPT Travsystem",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\151115",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\160817",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\161207",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170107",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170107 senare",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170112",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170125",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170208",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170310",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170328",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170503",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\170527",
            r"D:\Daniel\USB 200420\HPT Travsystem\Mallar\Mallar 151013",
            os.path.join(os.path.expanduser("~"), "Documents", "HPT", "Mallar"),
            os.path.join(os.path.expanduser("~"), "Documents", "HPT6", "Mallar"),
            os.path.join(os.path.expanduser("~"), "Dokument", "HPT", "Mallar"),
            r"D:\Daniel\Documents\HPT\Mallar",
            r"D:\Daniel\Documents\dokument\HPT\Mallar"
        ]
        for km in kand_mappar:
            if os.path.isdir(km):
                for ext in ("*.hptgim", "*.hptrsm", "*.hptrvm", "*.xml"):
                    for src_f in glob.glob(os.path.join(km, ext)):
                        bn_s = os.path.basename(src_f)
                        _bort_f = os.path.join(mall_mapp, "borttagna_mallar.json")
                        _bort_set = set(json.load(open(_bort_f, "r", encoding="utf-8"))) if os.path.exists(_bort_f) else set()
                        if bn_s in _bort_set:
                            continue
                        if not (re.match(r'^(v75|v85|v86)\b', bn_s, re.IGNORECASE) and (lambda _m: bool(_m and int(_m.group(1)) >= 260901))(re.search(r'(?<!\d)(?:20)?(26\d{4})(?!\d)', bn_s))):
                            continue
                        dst_f = os.path.join(mall_mapp, bn_s)
                        if not os.path.exists(dst_f) or os.path.getmtime(src_f) > os.path.getmtime(dst_f):
                            try: shutil.copy2(src_f, dst_f)
                            except Exception: pass
        # Sök även efter HPTConfig-filer (där HPT6 sparar inbyggda mallar som V75 30K 261219 Från V86)
        cfg_sokvagar = []
        for rot_c in [os.path.join(os.path.expanduser("~"), "AppData"), os.path.join(os.path.expanduser("~"), "Documents"), r"C:\ProgramData", r"D:\Daniel"]:
            if os.path.isdir(rot_c):
                for rd, dirs, files in os.walk(rot_c):
                    dirs[:] = [d for d in dirs if d not in ("Microsoft", "Google", "Python", "Temp", "Cache", ".git", "node_modules", "playwright_profil")]
                    for fn in files:
                        if "hptconfig" in fn.lower() or fn.lower() == "user.config":
                            cfg_sokvagar.append(os.path.join(rd, fn))
        for cfg_f in cfg_sokvagar:
            try:
                raw_c = open(cfg_f, "r", encoding="utf-8", errors="ignore").read()
                if "HPTConfig" not in raw_c: continue
                idx_s = raw_c.find("<HPTConfig")
                idx_e = raw_c.rfind("</HPTConfig>")
                if idx_s == -1 or idx_e == -1: continue
                root_c = ET.fromstring(raw_c[idx_s:idx_e + 12])
                for tag_coll, ext_out in [("RankSumReductionRuleCollection", ".hptrsm"), ("GroupIntervalRulesCollectionList", ".hptgim")]:
                    for coll in root_c.findall(f".//{{*}}{tag_coll}/*"):
                        nm_el = coll.find("{*}Name")
                        nm_txt = (nm_el.text or "").strip() if nm_el is not None else ""
                        if nm_txt and re.match(r'^(v75|v85|v86)\b', nm_txt, re.IGNORECASE) and (lambda _m: bool(_m and int(_m.group(1)) >= 260901))(re.search(r'(?<!\d)(?:20)?(26\d{4})(?!\d)', nm_txt)):
                            safe_fn = re.sub(r'[\\/:*?"<>|]', "_", nm_txt) + ext_out
                            dst_xml = os.path.join(mall_mapp, safe_fn)
                            if not os.path.exists(dst_xml) or os.path.getmtime(cfg_f) > os.path.getmtime(dst_xml):
                                open(dst_xml, "w", encoding="utf-8").write(ET.tostring(coll, encoding="unicode"))
            except Exception:
                pass
    # synka_mallar_fran_hpt() pausad vid F5 for 50x snabbare laddning
    senaste_fil = os.path.join(bas_mapp, "senaste_spel.json")
    db_fil = os.path.join(bas_mapp, "trav_statistik.db")
    vikter_fil = os.path.join(bas_mapp, "modell_vikter.json")

    def las_senaste_state():
        if os.path.exists(senaste_fil):
            try:
                d = json.load(open(senaste_fil, "r", encoding="utf-8"))
                if d.get("schema_v") == "tom_default_v3":
                    return d
            except Exception:
                pass
        return {"schema_v": "tom_default_v3", "spel_val": {}}

    def _hamta_gh_token():
        try:
            _p_tok = os.path.join(os.path.dirname(os.path.abspath(__file__)), "github_token.txt")
            if os.path.exists(_p_tok):
                _t = open(_p_tok, "r", encoding="utf-8-sig").read().strip().strip('"').strip("'")
                if _t:
                    return _t
        except Exception:
            pass
        try:
            if "GITHUB_TOKEN" in st.secrets:
                return str(st.secrets["GITHUB_TOKEN"]).strip()
        except Exception:
            pass
        return ""

    def _hamta_gh_token():
        try:
            _p_tok = os.path.join(os.path.dirname(os.path.abspath(__file__)), "github_token.txt")
            if os.path.exists(_p_tok):
                _t = open(_p_tok, "r", encoding="utf-8-sig").read().strip().strip('"').strip("'")
                if _t:
                    return _t
        except Exception:
            pass
        try:
            if "GITHUB_TOKEN" in st.secrets:
                return str(st.secrets["GITHUB_TOKEN"]).strip()
        except Exception:
            pass
        return ""

    def synka_senaste_spel_till_github(force=False):
        try:
            _now = time.time()
            if not force and (_now - float(st.session_state.get("_last_gh_push", 0.0))) < 4.0:
                return
            _p_sen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "senaste_spel.json")
            _tok = _hamta_gh_token()
            if not (os.path.exists(_p_sen) and _tok):
                return
            st.session_state["_last_gh_push"] = _now
            _hdr = {"Authorization": f"token {_tok}", "Accept": "application/vnd.github.v3+json"}
            _u = "".join(["https://", "api.", "github", ".com", "/repos/danielbaggens/travapp/contents/senaste_spel.json"])
            _rg = requests.get(_u, headers=_hdr, timeout=8)
            _pay = {"message": "Auto-synk senaste_spel.json (Dator <-> Mobil)", "content": base64.b64encode(open(_p_sen, "rb").read()).decode("ascii")}
            if _rg.status_code == 200:
                _pay["sha"] = _rg.json()["sha"]
            requests.put(_u, headers=_hdr, json=_pay, timeout=12)
        except Exception:
            pass

    def hamta_senaste_spel_fran_github():
        try:
            _tok = _hamta_gh_token()
            _hdr = {"Accept": "application/vnd.github.v3+json"}
            if _tok:
                _hdr["Authorization"] = f"token {_tok}"
            _u = "".join(["https://", "api.", "github", ".com", "/repos/danielbaggens/travapp/contents/senaste_spel.json"])
            _rg = requests.get(_u, headers=_hdr, timeout=8)
            if _rg.status_code == 200:
                _raw = base64.b64decode(_rg.json().get("content", "")).decode("utf-8", errors="ignore")
                _rem = json.loads(_raw)
                if isinstance(_rem, dict) and _rem.get("spel_val"):
                    _p_sen = os.path.join(os.path.dirname(os.path.abspath(__file__)), "senaste_spel.json")
                    _loc = json.load(open(_p_sen, "r", encoding="utf-8")) if os.path.exists(_p_sen) else {}
                    if str(_rem.get("updated_at", "")) >= str(_loc.get("updated_at", "")) or not _loc.get("spel_val"):
                        with open(_p_sen, "w", encoding="utf-8") as _fw:
                            json.dump(_rem, _fw, indent=2, ensure_ascii=False)
                        return _rem
        except Exception:
            pass
        return None


    def spara_senaste_state(d):
        synka_senaste_spel_till_github()

        synka_senaste_spel_till_github()

        try:
            json.dump(d, open(senaste_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except Exception:
            pass

    BAN_KOORD = {
        "Solvalla": ("S", 59.366, 17.938), "Åby": ("Å", 57.646, 12.012), "Jägersro": ("J", 55.568, 13.063),
        "Bergsåker": ("B", 62.408, 17.243), "Boden": ("Bo", 65.816, 21.663), "Bollnäs": ("Bs", 61.348, 16.376),
        "Dannero": ("D", 63.012, 17.781), "Eskilstuna": ("E", 59.363, 16.467), "Färjestad": ("F", 59.406, 13.504),
        "Gävle": ("G", 60.692, 17.132), "Hagmyren": ("H", 61.751, 16.968), "Halmstad": ("Hd", 56.663, 12.885),
        "Kalmar": ("Kr", 56.678, 16.314), "Lindesberg": ("L", 59.589, 15.224), "Mantorp": ("Mp", 58.352, 15.284),
        "Romme": ("Ro", 60.435, 15.495), "Rättvik": ("Rä", 60.887, 15.134), "Skellefteå": ("Sk", 64.756, 20.985),
        "Solänget": ("Sä", 63.308, 18.672), "Tingsryd": ("Ti", 56.519, 14.983), "Umåker": ("U", 63.837, 20.165),
        "Vaggeryd": ("Vg", 57.495, 14.142), "Visby": ("Vi", 57.641, 18.328), "Axevalla": ("Ax", 58.391, 13.589),
        "Åmål": ("Åm", 59.048, 12.694), "Årjäng": ("År", 59.389, 12.138), "Örebro": ("Ö", 59.243, 15.174),
        "Östersund": ("Ös", 63.186, 14.664)
    }

    def berakna_bana_avstand(hemma_namn, tavling_namn):
        if not hemma_namn: return "-"
        h_info = next((v for k, v in BAN_KOORD.items() if k.lower() in hemma_namn.lower()), None)
        t_info = next((v for k, v in BAN_KOORD.items() if k.lower() in tavling_namn.lower()), None)
        if not h_info: return hemma_namn[:3]
        if not t_info or h_info[0] == t_info[0]: return h_info[0]
        r_lat1, r_lon1 = math.radians(h_info[1]), math.radians(h_info[2])
        r_lat2, r_lon2 = math.radians(t_info[1]), math.radians(t_info[2])
        d = 2 * 6371 * math.asin(math.sqrt(math.sin((r_lat2-r_lat1)/2)**2 + math.cos(r_lat1)*math.cos(r_lat2)*math.sin((r_lon2-r_lon1)/2)**2))
        return f"{h_info[0]} ({int(round(d * 1.22))} km)"

    def tolka_lopp_klass(lopp_namn, prop_txt=""):
        s = f"{lopp_namn} {prop_txt}".lower()
        for k_ord, k_namn in [("guld", "Gulddivisionen"), ("silver", "Silverdivisionen"), ("brons", "Bronsdivisionen"), ("klass iii", "Klass III"), ("klass 3", "Klass III"), ("klass ii", "Klass II"), ("klass 2", "Klass II"), ("klass i", "Klass I"), ("klass 1", "Klass I"), ("diamantsto", "Diamantstoet"), ("stoelit", "Stoeliten"), ("monté", "Montélopp"), ("monte", "Montélopp"), ("lärling", "Lärlingslopp"), ("3-åring", "3-åringslopp"), ("treåring", "3-åringslopp"), ("4-åring", "4-åringslopp"), ("fyråring", "4-åringslopp"), ("sto", "Stolopp"), ("kallblod", "Kallblod"), ("v4", "V4-lopp"), ("v65", "V65-lopp"), ("v64", "V64-lopp"), ("v5", "V5-lopp")]:
            if k_ord in s: return k_namn
        return "Övrig klass"

    def init_hast_db():
        if not os.path.exists(db_fil) or os.path.getsize(db_fil) < 50000:
            parts = sorted(glob.glob(os.path.join(bas_mapp, "trav_statistik.db.gz.part*")))
            if parts:
                import gzip
                gz_tmp = db_fil + ".gz"
                with open(gz_tmp, "wb") as f_out:
                    for pt in parts:
                        with open(pt, "rb") as f_in:
                            f_out.write(f_in.read())
                with gzip.open(gz_tmp, "rb") as f_gz, open(db_fil, "wb") as f_db:
                    f_db.write(f_gz.read())
                try: os.remove(gz_tmp)
                except Exception: pass
        conn = sqlite3.connect(db_fil)
        c = conn.cursor()
        ny_db_fil = os.path.join(bas_mapp, "atg_alla_lopp_2013_2026.db")
        ny_stall_30d, ny_kusk_30d, ny_hast_sen = {}, {}, {}
        if os.path.exists(ny_db_fil):
            try:
                _cn2 = sqlite3.connect(ny_db_fil)
                _gr30 = (dt_tavling - timedelta(days=30)).strftime("%Y-%m-%d")
                for _ku_n, _pl_k in _cn2.execute("SELECT kusk, placering FROM alla_starter WHERE datum >= ? AND datum < ? AND kusk != ''", (_gr30, str(tavlings_datum)[:10])).fetchall():
                    _sk_t = ny_kusk_30d.setdefault(_ku_n.strip().lower(), [0, 0])
                    _sk_t[0] += 1
                    if _pl_k == 1: _sk_t[1] += 1
                for _tr_n, _pl_n in _cn2.execute("SELECT tranare, placering FROM alla_starter WHERE datum >= ? AND datum < ? AND tranare != ''", (_gr30, str(tavlings_datum)[:10])).fetchall():
                    _st_t = ny_stall_30d.setdefault(_tr_n.strip().lower(), [0, 0])
                    _st_t[0] += 1
                    if _pl_n == 1: _st_t[1] += 1
                _hids = [str(h_x.get("HorseId") or "").split("/")[-1] for l_x in lopp_lista_in for h_x in l_x["hastar"].values() if h_x.get("HorseId")]
                if _hids:
                    _q_marks = ",".join("?" for _ in _hids)
                    for _hid_r, _ds_r, _sm_r, _sk_r, _vg_r, _gl_r in _cn2.execute(f"SELECT hast_id, datum, startmetod, skor, vagn, galopp FROM alla_starter WHERE hast_id IN ({_q_marks}) AND datum < ? ORDER BY datum DESC", _hids + [str(tavlings_datum)[:10]]).fetchall():
                        _hk_c = str(_hid_r).split("/")[-1]
                        if _hk_c not in ny_hast_sen:
                            ny_hast_sen[_hk_c] = (_ds_r, _sm_r, _sk_r, _vg_r, _gl_r)
                _cn2.close()
            except Exception:
                pass
        c.execute("CREATE TABLE IF NOT EXISTS hast_statistik (horse_id TEXT PRIMARY KEY, namn TEXT, uppdaterad TEXT, raw_json TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS hast_starter (id INTEGER PRIMARY KEY AUTOINCREMENT, horse_id TEXT, datum TEXT, bana TEXT, spar TEXT, distans TEXT, startmetod TEXT, klass TEXT, lopp_namn TEXT, skor TEXT, placering TEXT, tid TEXT, odds TEXT, kusk TEXT, intjanat INTEGER, forstapris INTEGER, UNIQUE(horse_id, datum, bana))")
        c.execute("CREATE TABLE IF NOT EXISTS lopp_historik (game_id TEXT, avd INTEGER, datum TEXT, bana TEXT, speltyp TEXT, lopp_namn TEXT, klass TEXT, distans INTEGER, startmetod TEXT, prop_text TEXT, PRIMARY KEY (game_id, avd))")
        c.execute("CREATE TABLE IF NOT EXISTS statistik_jens_kronikor (url TEXT PRIMARY KEY, datum TEXT, titel TEXT, division TEXT, tabeller_md TEXT, brodtext TEXT, hamtad_tid TEXT)")
        conn.commit()
        conn.close()

    def hamta_hast_fran_db(horse_id):
        if not horse_id: return {}
        hid_clean = str(horse_id).split("/")[-1]
        try:
            conn = sqlite3.connect(db_fil)
            c = conn.cursor()
            c.execute("SELECT raw_json, uppdaterad FROM hast_statistik WHERE horse_id = ?", (hid_clean,))
            row = c.fetchone()
            conn.close()
            if row and row[0]:
                data = json.loads(row[0])
                data["_db_uppdaterad"] = row[1]
                return data
        except Exception: pass
        return {}

    def hamta_arstid(datum_str):
        try:
            m = int(str(datum_str)[5:7])
            return "Vinter" if m in (12, 1, 2) else ("Vår" if m in (3, 4, 5) else ("Sommar" if m in (6, 7, 8) else "Höst"))
        except Exception: return "-"

    def synka_omgong_till_db(lopp_lista_in, tvinga_alla=False):
        init_hast_db()
        try:
            cs = sqlite3.connect(db_fil)
            cc = cs.cursor()
            cc.execute("SELECT COUNT(*) FROM hast_statistik"); ah = cc.fetchone()[0]
            cc.execute("SELECT COUNT(*) FROM hast_starter"); ast_c = cc.fetchone()[0]
            cs.close()
            return ah, ast_c
        except Exception:
            return 0, 0

    def tolka_html_tabeller_till_md(html_str):
        md_tabeller = []
        for tbl_m in re.findall(r"<table[^>]*>(.*?)</table>", html_str, flags=re.DOTALL | re.IGNORECASE):
            rader_html = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl_m, flags=re.DOTALL | re.IGNORECASE)
            parsed_rows = []
            for r_h in rader_html:
                celler = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r_h, flags=re.DOTALL | re.IGNORECASE)
                rena = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in celler]
                if any(rena):
                    parsed_rows.append(rena)
            if len(parsed_rows) >= 2:
                max_c = max(len(r) for r in parsed_rows)
                norm = [r + [""] * (max_c - len(r)) for r in parsed_rows]
                md = ["| " + " | ".join(norm[0]) + " |", "| " + " | ".join(["---"] * max_c) + " |"]
                for r_data in norm[1:]:
                    md.append("| " + " | ".join(r_data) + " |")
                md_tabeller.append("\n".join(md))
        return "\n\n".join(md_tabeller)

    def hamta_alla_statistik_jens_kronikor(extra_urls=None, max_sidor=150):
        init_hast_db()
        kandidat_urls = set(extra_urls or [])
        dom_spel = "https://www." + "travrondenspel.se"
        dom_tr = "https://www." + "travronden.se"
        skribent_urls = [
            dom_spel + "/skribent/jens-sjoden-2",
            dom_tr + "/skribent/jens-sjoden-2",
            dom_tr + "/skribent/jens-sjoden"
        ]

        prog_s = st.progress(0, text="Öppnar Chromium ? logga in på Travronden Spel i fönstret om du inte redan är inloggad...")
        pw_profil = os.path.join(bas_mapp, "playwright_profil")
        os.makedirs(pw_profil, exist_ok=True)
        html_cache = {}

        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p_pw:
                context = p_pw.chromium.launch_persistent_context(
                    user_data_dir=pw_profil,
                    headless=False,
                    user_agent=HEADERS["User-Agent"]
                )
                page = context.pages[0] if context.pages else context.new_page()

                for idx_u, s_u in enumerate(skribent_urls, start=1):
                    prog_s.progress(idx_u / (len(skribent_urls) + 1), text=f"Öppnar {s_u}...")
                    try:
                        page.goto(s_u, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(2000)
                        for cb_txt in ["Godkänn", "Acceptera", "Jag förstår"]:
                            btn_c = page.locator(f"button:has-text('{cb_txt}')")
                            if btn_c.count() > 0:
                                try: btn_c.first.click(timeout=1500)
                                except Exception: pass

                        # Om inte inloggad ännu på travrondenspel.se: ge 25 sek att klicka Logga in i Chromium-fönstret


                        for step in range(max_sidor):
                            hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
                            fore_ant = len(kandidat_urls)
                            for hf in hrefs:
                                low_h = hf.lower()
                                if ("travronden.se/" in low_h or "travrondenspel.se/" in low_h) and "/skribent/" not in low_h:
                                    if any(k in low_h for k in ["/kronikor/", "/nyheter/", "/analys/", "/v75/", "/v85/", "/v86/", "/gs75/", "sjoden", "statistik"]):
                                        kandidat_urls.add(hf.split("?")[0])
                            prog_s.progress(min(0.15 + (step / max_sidor) * 0.6, 0.75), text=f"Sida {step+1} ({s_u.split('//')[1]}) • {len(kandidat_urls)} krönikor & artiklar hittade...")

                            # Hitta alla små pilknappar (<65x55 px) och gruppera radvis -> klicka ENDAST på HÖGER-pilen (stärst X-värde per rad)
                            pilar = page.locator("button:has(svg), button:has-text('›'), a:has-text('›')")
                            kand_btns = []
                            for pi in range(pilar.count()):
                                el_p = pilar.nth(pi)
                                try:
                                    if not (el_p.is_visible() and el_p.is_enabled()): continue
                                    box = el_p.bounding_box()
                                    if box and 15 <= box["width"] <= 65 and 15 <= box["height"] <= 55 and box["y"] > 220:
                                        kand_btns.append((box["y"], box["x"], el_p))
                                except Exception:
                                    pass

                            # Välj den högra knappen på varje Y-nivå (där det finns minst 2 knappar bredvid varandra, dvs <- och ->)
                            klickade = False
                            for y_val, x_val, el_btn in kand_btns:
                                har_vanster_granne = any(abs(y2 - y_val) < 15 and x2 < x_val - 10 for y2, x2, _ in kand_btns)
                                if har_vanster_granne:
                                    try:
                                        el_btn.click(timeout=1500)
                                        klickade = True
                                    except Exception:
                                        pass
                            if not klickade:
                                break
                            page.wait_for_timeout(1200)
                            if step > 4 and len(kandidat_urls) == fore_ant:
                                break
                    except Exception:
                        pass

                conn_chk = sqlite3.connect(db_fil)
                c_chk = conn_chk.cursor()
                c_chk.execute("SELECT url FROM statistik_jens_kronikor")
                redan_db = {r[0] for r in c_chk.fetchall()}
                conn_chk.close()
                att_hamta = [u for u in sorted(kandidat_urls) if u not in redan_db]

                for i_a, a_u in enumerate(att_hamta, start=1):
                    prog_s.progress(min(0.75 + (i_a / max(len(att_hamta), 1)) * 0.25, 1.0), text=f"Hämtar artikel {i_a}/{len(att_hamta)} i inloggad webbläsare...")
                    try:
                        page.goto(a_u, wait_until="domcontentloaded", timeout=15000)
                        page.wait_for_timeout(1000)
                        html_cache[a_u] = page.content()
                    except Exception:
                        pass
                context.close()
        except Exception:
            pass
        prog_s.empty()

        conn_j = sqlite3.connect(db_fil)
        c_j = conn_j.cursor()
        c_j.execute("SELECT url FROM statistik_jens_kronikor")
        redan_j = {r[0] for r in c_j.fetchall()}
        nya_urls = [u for u in sorted(kandidat_urls) if u not in redan_j]

        sparade_cnt = 0
        if nya_urls:
            nu_ts = datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d %H:%M")
            for art_u in nya_urls:
                try:
                    h_txt = html_cache.get(art_u)
                    if not h_txt:
                        ra = requests.get(art_u, headers=HEADERS, timeout=8)
                        if ra.status_code != 200: continue
                        h_txt = ra.text
                    m_tit = re.search(r"<h1[^>]*>(.*?)</h1>", h_txt, flags=re.DOTALL | re.IGNORECASE)
                    titel = re.sub(r"<[^>]+>", "", m_tit.group(1)).strip() if m_tit else art_u.split("/")[-1]
                    m_dt = re.search(r"(20\d{2}-\d{2}-\d{2})", h_txt)
                    dt_art = m_dt.group(1) if m_dt else datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d")
                    tab_md = tolka_html_tabeller_till_md(h_txt)
                    ren_b = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h_txt)).strip()
                    div_klass = tolka_lopp_klass(titel, ren_b[:1500])
                    c_j.execute("INSERT OR REPLACE INTO statistik_jens_kronikor VALUES (?, ?, ?, ?, ?, ?, ?)", (art_u, dt_art, titel, div_klass, tab_md, ren_b[:25000], nu_ts))
                    sparade_cnt += 1
                except Exception:
                    pass
            conn_j.commit()
        conn_j.close()
        return sparade_cnt, len(kandidat_urls)

    def hamta_historiska_omgongar_till_db(dagar_bakat=3650):
        init_hast_db()
        conn_h = sqlite3.connect(db_fil)
        c_h = conn_h.cursor()
        c_h.execute("SELECT DISTINCT game_id FROM lopp_historik")
        redan_gids = {r[0] for r in c_h.fetchall()}

        nu_dt = datetime.now(ZoneInfo("Europe/Stockholm"))
        prog_h = st.progress(0, text=f"Skannar historiska ATG-omgångar ({dagar_bakat} dagar bakåt)...")
        nya_omg = 0
        for d_i in range(1, dagar_bakat + 1):
            d_str = (nu_dt - timedelta(days=d_i)).strftime("%Y-%m-%d")
            if d_i % 5 == 0 or d_i == 1:
                prog_h.progress(min(d_i / max(dagar_bakat, 1), 1.0), text=f"Skannar {d_str} ({nya_omg} nya omgångar sparade)...")
            try:
                cal_data = None
                for ep in [f"{API_BASE}/calendar/day/{d_str}", f"{API_BASE}/calendar/day/{d_str}", f"{API_BASE}/calendar/{d_str}"]:
                    r_cal = requests.get(ep, headers=HEADERS, timeout=6)
                    if r_cal.status_code == 200:
                        cal_data = r_cal.json()
                        break
                if not cal_data or not isinstance(cal_data, dict): continue

                # Plocka alla spel-ID:n rekursivt ur kalendersvaret (oavsett om de ligger under games, tracks eller days)
                kand_games = []
                def _hitta_spel(obj):
                    if isinstance(obj, dict):
                        for k, v in obj.items():
                            if k in ["V85", "V75", "V86", "GS75", "V64", "V65", "V5", "V4"] and isinstance(v, list):
                                for it in v:
                                    gid_x = it.get("id") if isinstance(it, dict) else (it if isinstance(it, str) else None)
                                    if gid_x: kand_games.append((k, gid_x))
                            else:
                                _hitta_spel(v)
                    elif isinstance(obj, list):
                        for it in obj: _hitta_spel(it)
                _hitta_spel(cal_data)

                for styp, gid_h in kand_games:
                    if not gid_h or gid_h in redan_gids: continue
                    r_g = requests.get(f"{API_BASE}/games/{gid_h}", headers=HEADERS, timeout=6)
                    if r_g.status_code != 200: continue
                    g_data = r_g.json()
                    races_h = [rc for rc in g_data.get("races", []) if rc.get("sport", "trot") == "trot"]
                    if not races_h: continue
                    har_res = any(str(s.get("result", {}).get("place")) == "1" for rc in races_h for s in rc.get("starts", []))
                    if not har_res: continue
                    lopp_h = berakna_lopp_data(races_h, styp)
                    bana_h = races_h[0].get("track", {}).get("name", "-")
                    for idx_l, l_obj in enumerate(lopp_h):
                        rc_raw = races_h[idx_l] if idx_l < len(races_h) else {}
                        prop_s = " ".join(str(x) for x in [rc_raw.get("name",""), rc_raw.get("terms",""), rc_raw.get("description","")])
                        kl_s = tolka_lopp_klass(l_obj["namn"], prop_s)
                        c_h.execute("INSERT OR REPLACE INTO lopp_historik VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (gid_h, l_obj["avd"], d_str, bana_h, styp, l_obj["namn"], kl_s, l_obj["distans"], l_obj["startmetod"], prop_s[:500]))
                        for nr_s, h_s in l_obj["hastar"].items():
                            hid_s = h_s.get("HorseId")
                            if hid_s:
                                c_h.execute("INSERT OR REPLACE INTO hast_starter (horse_id, datum, bana, spar, distans, startmetod, klass, placering, tid, odds, kusk, intjanat, lopp_namn) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (hid_s, d_str, bana_h, nr_s, l_obj["distans"], l_obj["startmetod"], kl_s, h_s.get("Placering", "-"), "-", h_s.get("VinnarOdds", 0), h_s.get("Kusk", "-"), 0, l_obj["namn"]))
                    redan_gids.add(gid_h)
                    nya_omg += 1
                    if nya_omg % 5 == 0:
                        conn_h.commit()
            except Exception:
                pass
        conn_h.commit()
        conn_h.close()
        prog_h.empty()
        return nya_omg

    @st.cache_data(ttl=600, show_spinner=False)
    def hamta_jens_insikter_for_lopp(tavlings_bana, speltyp_in, klass_in, startmetod_in, distans_in):
        insikter = {"basta_spar": set(), "varning_spar": set(), "sammanfattning": []}
        try:
            jsr_p = os.path.join(bas_mapp, "jens_stat_regler.json")
            if os.path.exists(jsr_p):
                jsr = json.load(open(jsr_p, "r", encoding="utf-8"))
                _di = int(distans_in or 2140)
                _dk = "Kort" if _di <= 1700 else ("Medel" if _di <= 2300 else "Lang")
                bn_sm_d_k = f"{tavlings_bana}|{startmetod_in}|{_dk}"
                bn_sm_k = f"{tavlings_bana}|{startmetod_in}"
                insikter["basta_spar"].update(jsr.get("ban_spar_plus", {}).get(bn_sm_d_k, jsr.get("ban_spar_plus", {}).get(bn_sm_k, jsr.get("ban_spar_plus", {}).get(tavlings_bana, []))))
                insikter["varning_spar"].update(jsr.get("ban_spar_minus", {}).get(bn_sm_d_k, jsr.get("ban_spar_minus", {}).get(bn_sm_k, jsr.get("ban_spar_minus", {}).get(tavlings_bana, []))))
        except Exception:
            pass
        try:
            conn_ji = sqlite3.connect(db_fil)
            c_ji = conn_ji.cursor()
            c_ji.execute("SELECT datum, titel, division, tabeller_md, brodtext FROM statistik_jens_kronikor WHERE brodtext LIKE ? OR division = ? ORDER BY datum DESC LIMIT 12", (f"%{tavlings_bana}%", klass_in))
            rows_ji = c_ji.fetchall()
            conn_ji.close()
            for dt_j, tit_j, div_j, tab_j, br_j in rows_ji:
                low_all = f"{tit_j} {br_j}".lower()
                for m_sp in re.finditer(r"sp[aå]r\s*(\d{1,2})[^.!?]{0,45}?(?:b[aä]st|h[oö]gst|vinner mest|gynnas|topp)", low_all):
                    insikter["basta_spar"].add(int(m_sp.group(1)))
                for m_vs in re.finditer(r"sp[aå]r\s*(\d{1,2})[^.!?]{0,45}?(?:s[aä]mst|sv[aå]rt|iskallt|l[aå]g)", low_all):
                    insikter["varning_spar"].add(int(m_vs.group(1)))
                if tab_j:
                    for rad_t in tab_j.splitlines():
                        if rad_t.startswith("| ") and not rad_t.startswith("| ---") and not rad_t.startswith("| Statistikrad"):
                            if any(w in rad_t.lower() for w in [tavlings_bana.lower(), klass_in.lower(), "spår", "favorit", "barfota"]):
                                clean_r = rad_t.strip("| ").strip()
                                if clean_r not in insikter["sammanfattning"] and len(insikter["sammanfattning"]) < 4:
                                    insikter["sammanfattning"].append(f"[{dt_j}] {clean_r}")
        except Exception:
            pass
        return insikter

    @st.cache_data(ttl=600, show_spinner=False)
    def analysera_omgong_trender(lopp_lista_in, tavlings_bana, tavlings_datum):
        init_hast_db()
        conn = sqlite3.connect(db_fil)
        c = conn.cursor()
        nu_arstid = hamta_arstid(tavlings_datum)
        try: dt_tavling = datetime.strptime(str(tavlings_datum)[:10], "%Y-%m-%d")
        except Exception: dt_tavling = datetime.now(ZoneInfo("Europe/Stockholm")).replace(tzinfo=None)
        grans_60d = (dt_tavling - timedelta(days=60)).strftime("%Y-%m-%d")
        c.execute("SELECT kusk, placering FROM hast_starter WHERE datum >= ? AND kusk IS NOT NULL AND kusk != '-'", (grans_60d,))
        kusk_stat = {}
        for k_nm, pl_v in c.fetchall():
            st_k = kusk_stat.setdefault(k_nm, [0, 0, 0])
            st_k[0] += 1
            if str(pl_v) == "1": st_k[1] += 1
            if str(pl_v) in ("1", "2", "3"): st_k[2] += 1
        rapport = []
        for l_a in lopp_lista_in:
            for nr_a, h_a in sorted(l_a["hastar"].items()):
                if h_a["Struken"]: continue
                hid = str(h_a.get("HorseId") or "").split("/")[-1]
                c.execute("SELECT datum, bana, placering, spar, startmetod, skor, kusk FROM hast_starter WHERE horse_id = ? ORDER BY datum DESC", (hid,))
                starter = c.fetchall()
                taggar = []
                sen_dt = starter[0][0] if starter else h_a.get("SenasteDatum", "-")
                if sen_dt and len(str(sen_dt)) >= 10 and sen_dt != "-":
                    try:
                        dv = (dt_tavling - datetime.strptime(str(sen_dt)[:10], "%Y-%m-%d")).days
                        if dv >= 35: taggar.append(f"Lång vila ({dv} dgr)")
                    except Exception: pass
                ban_st = [s for s in starter if tavlings_bana and tavlings_bana.lower() in str(s[1]).lower()]
                if len(ban_st) >= 2 and (sum(1 for s in ban_st if str(s[2]) in ("1","2","3")) / len(ban_st)) >= 0.5:
                    taggar.append("Bantrivsel")
                ars_st = [s for s in starter if hamta_arstid(s[0]) == nu_arstid]
                if len(ars_st) >= 3 and (sum(1 for s in ars_st if str(s[2]) == "1") / len(ars_st)) >= 0.25:
                    taggar.append(f"{nu_arstid}häst")
                if len(starter[:3]) >= 2 and sum(1 for s in starter[:3] if str(s[2]) in ("1","2","3")) >= 2:
                    taggar.append("Toppform")
                nu_sm_l = str(l_a.get("startmetod", "")).lower()
                nu_sp_i = int(nr_a)
                eff_sp_i = int(h_a.get("EffektivtSpar", nu_sp_i) or nu_sp_i)
                # I autostart flyttar strykning in spår; i voltstart behåller hästarna sina fysiska spår!
                if "auto" in nu_sm_l and eff_sp_i < nu_sp_i:
                    if nu_sp_i >= 7 and eff_sp_i in (5, 6, 7):
                        taggar.append(f"Nedstruken {nu_sp_i}->{eff_sp_i} auto (+)")
                    elif nu_sp_i == 4 and eff_sp_i == 3:
                        taggar.append("Nedstruken 4->3 (-)")
                    elif nu_sp_i == 2 and eff_sp_i == 1:
                        taggar.append("Nedstruken 2->1 (-)")
                if "auto" in nu_sm_l and nu_sp_i == 9 and "spårtrappa" not in str(l_a.get("namn", "")).lower() and not any(b in tavlings_bana.lower() for b in ["åby", "skellefteå"]):
                    taggar.append("Spår 9 vanlig auto (-)")
                if ar_svenskt_barfotaforbud(tavlings_datum, tavlings_bana):
                    avst_s = berakna_bana_avstand(h_a.get("HemmaBana", ""), tavlings_bana)
                    m_km = re.search(r"\((\d+)\s*km\)", avst_s)
                    if m_km and int(m_km.group(1)) >= 350:
                        taggar.append(f"Vinterlångresa {m_km.group(1)} km (-)")

                if starter:
                    sen_pl = str(starter[0][2] or "")
                    sen_sp_raw = str(starter[0][3] or "").strip()
                    sen_sp_i = int(sen_sp_raw) if sen_sp_raw.isdigit() else 0
                    sen_sm_l = str(starter[0][4] or "").lower()
                    sen_skor = str(starter[0][5] or "")
                    sen_kusk = str(starter[0][6] or "").strip().lower()
                    nu_kusk = str(h_a.get("Kusk", "")).strip().lower()

                    if sen_pl == "1":
                        vann_fram = ("auto" in sen_sm_l and 1 <= sen_sp_i <= 5) or ("volt" in sen_sm_l and sen_sp_i in (1, 6, 7))
                        nu_bak = ("auto" in nu_sm_l and nu_sp_i >= 9) or ("volt" in nu_sm_l and nu_sp_i >= 8)
                        if vann_fram and nu_bak:
                            taggar.append("Spetsvinst -> Bakspår (-)")
                        elif sen_sp_i >= 9 and nu_sp_i <= 6:
                            taggar.append("Bakspårsvinst -> Framspår (+)")
                        else:
                            taggar.append("Kommer från seger")
                        if "¢" in sen_skor and "CC" in str(h_a.get("Skor", "")):
                            taggar.append("Barfotavinst -> Skor på (-)")

                    topp_k_list = ["kihlström", "mats e djuse", "magnus a djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund", "adielsson", "lennartsson", "kontio"]
                    if sen_kusk and nu_kusk and sen_kusk.split()[-1] != nu_kusk.split()[-1]:
                        if any(tk in nu_kusk for tk in topp_k_list) and not any(tk in sen_kusk for tk in topp_k_list):
                            taggar.append("Kuskbyte -> Toppkusk (+)")
                ks = kusk_stat.get(h_a.get("Kusk", "-").split()[-1])
                if ks and ks[0] >= 5 and (ks[1] / ks[0]) >= 0.18:
                    taggar.append("Kusk i form")
                j_ins = hamta_jens_insikter_for_lopp(tavlings_bana, "", l_a.get("klass", ""), l_a.get("startmetod", ""), l_a.get("distans", 2140))
                # 1. Spetsbud (startsnabba spår + hög kapacitet/balans)
                sm_lopp = str(l_a.get("startmetod", "")).lower()
                dist_lopp = int(l_a.get("distans", 2140) or 2140)
                if ("auto" in sm_lopp and int(nr_a) in (1, 3, 4, 5) and h_a.get("StakeDistributionPercent", 0) >= 8.0) or ("volt" in sm_lopp and int(nr_a) in (1, 6, 7) and h_a.get("StakeDistributionPercent", 0) >= 8.0):
                    taggar.append("Spetsbud")
                elif h_a.get("StakeShareRank", 99) == 1 and float(h_a.get("StakeDistributionPercent", 0) or 0) >= 22.0 and int(nr_a) >= 8:
                    taggar.append("Favorit utan spets (1/6-varning)")

                # 2. Banprofil (Kort upplopp, Open Stretch & Långt upplopp)
                b_low = tavlings_bana.lower()
                if any(b in b_low for b in ["gävle", "eskilstuna", "bollnäs", "hagmyren", "romme"]) and "Spetsbud" in taggar:
                    taggar.append("Kort upplopp (+)")
                elif "åby" in b_low and "auto" in sm_lopp and int(nr_a) in (2, 8, 9):
                    taggar.append("Åby Open Stretch (+)")
                elif "jägersro" in b_low and "auto" in sm_lopp:
                    if int(nr_a) in (1, 2, 3, 4):
                        taggar.append("Jägersro framspår (+)")
                    elif int(nr_a) in (7, 8):
                        taggar.append("Jägersro ytterspår (-)")
                elif "skellefteå" in b_low and "auto" in sm_lopp and int(nr_a) == 1:
                    taggar.append("Skellefteå Spår 1 Spets (+)")
                if "volt" in sm_lopp:
                    _tillagg_m = int(h_a.get("Tillagg", 0) or 0)
                    if _tillagg_m >= 20 and int(l_a.get("Distans", 2140) or 2140) <= 2160:
                        taggar.append("Tillägg kort/medel (-)")
                    elif _tillagg_m >= 20 and int(l_a.get("Distans", 2140) or 2140) >= 2600:
                        taggar.append("Styrkelopp tillägg (+)")
                if "volt" in sm_lopp and "¢¢" in str(h_a.get("Skor", "")):
                    taggar.append("Barfota Volt (31% galopprisk -)")
                if "auto" in sm_lopp and h_a.get("Vagn") == "Vanlig" and starter and "am" in str(starter[0][5] if len(starter[0]) > 5 else "").lower():
                    taggar.append("Vagnbyte Bike -> Vanlig (7.6% -)")
                elif any(b in b_low for b in ["axevalla", "halmstad", "solvalla"]) and dist_lopp >= 2140 and int(nr_a) >= 6 and h_a.get("PercentTop3Total", 0) >= 35:
                    taggar.append("Långt upplopp (+)")

                # 3. Perfekt inne på pengarna (82–100 % av loppets propositionstak)
                kl_str = str(l_a.get("klass", ""))
                m_tak = re.search(r"(\d+)\s*tkr", kl_str)
                if m_tak:
                    tak_kr = int(m_tak.group(1)) * 1000
                    intj_h = float(h_a.get("IntjanatKr", 0) or 0)
                    if 0.82 * tak_kr <= intj_h <= tak_kr * 1.02:
                        taggar.append("Perfekt inne på pengarna")

                # 4. Distansspecialist (överpresterar på dagens distans i databasen)
                c.execute("SELECT COUNT(*), SUM(CASE WHEN placering IN ('1','2','3') THEN 1 ELSE 0 END) FROM hast_starter WHERE horse_id = ? AND ABS(distans - ?) <= 100", (hid, dist_lopp))
                d_tot, d_p3 = c.fetchone()
                if (d_tot or 0) >= 3 and ((d_p3 or 0) / d_tot) >= 0.55:
                    taggar.append(f"Distansspecialist ({d_p3}/{d_tot} T3)")

                # 5. Kuskplus (toppkusk i sulkyn)
                topp_kuskar = ["kihlström", "mats e djuse", "magnus a djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund", "adielsson", "lennartsson", "kontio"]
                if any(tk in str(h_a.get("Kusk", "")).lower() for tk in topp_kuskar):
                    taggar.append("Kuskplus")

                # 6. Galoppvarning (>= 2 galopper/diskningar i senaste 5 starterna eller snävt voltspår)
                gal_cnt = sum(1 for s in starter[:5] if str(s[2]).lower() in ("d", "g", "0", "dg"))
                if gal_cnt >= 2 or ("volt" in sm_lopp and int(nr_a) in (2, 4, 5) and gal_cnt >= 1):
                    taggar.append(f"Galoppvarning ({gal_cnt}/5)")

                # 7. Statistik-Jens specialregler (Spårtrappa <=12 hästar, snävt voltspår 5/8, Ny regi)
                prop_low = f"{l_a.get('namn','')} {l_a.get('klass','')}".lower()
                tot_anm = len(l_a.get("hastar", {}))
                if "spårtrappa" in prop_low and tot_anm <= 12:
                    st_p_h = float(h_a.get("StakeDistributionPercent", 0) or 0)
                    if h_a.get("StakeShareRank", 99) == 1 or st_p_h <= 8.0:
                        taggar.append("Spårtrappa 12h: Favorit/Skräll (+)")
                    elif h_a.get("StakeShareRank", 99) in (2, 3):
                        taggar.append("Spårtrappa 12h: 2a/3e-handare (-)")
                if "volt" in sm_lopp and int(nr_a) in (4, 5, 8):
                    taggar.append("Volt spår 4/5/8 (-)")
                if any(w in str(h_a.get("RawHorse", {})).lower() for w in ["newtrainer", "ny regi"]) or (len(starter) == 1 and starter[0][0] >= str(dt_tavling - timedelta(days=25))[:10]):
                    taggar.append("Ny regi (+)")

                if ar_svenskt_barfotaforbud(tavlings_datum, tavlings_bana):
                    pass
                    c.execute("SELECT skor, placering FROM hast_starter WHERE horse_id = ? AND skor IS NOT NULL AND skor != '' ORDER BY datum DESC LIMIT 6", (hid,))
                    sk_hist = c.fetchall()
                    cc_starter = [x for x in sk_hist if "CC" in str(x[0])]
                    bf_starter = [x for x in sk_hist if "¢" in str(x[0])]
                    cc_top3 = sum(1 for x in cc_starter if str(x[1]) in ("1", "2", "3"))
                    bf_top3 = sum(1 for x in bf_starter if str(x[1]) in ("1", "2", "3"))
                    if len(cc_starter) >= 2 and cc_top3 >= 1:
                        taggar.append(f"Skovan på vintern ({cc_top3}/{len(cc_starter)} T3 med CC)")
                    elif len(bf_starter) >= 2 and bf_top3 >= 2 and cc_top3 == 0:
                        taggar.append("Barfotaberoende tapp (tvingas på CC)")
                elif str(tavlings_datum)[5:10] >= "03-01" and str(tavlings_datum)[5:10] <= "03-18" and "¢" in str(h_a.get("Skor", "")):
                    taggar.append("Vårbarfota-ryck (+)")
                if int(nr_a) in j_ins.get("basta_spar", set()):
                    taggar.append("Jens-spår (+)")
                elif int(nr_a) in j_ins.get("varning_spar", set()):
                    taggar.append("Jens-spår (-)")
                j_ins = hamta_jens_insikter_for_lopp(tavlings_bana, "", l_a.get("klass", ""), l_a.get("startmetod", ""), l_a.get("distans", 2140))
                if int(nr_a) in j_ins.get("basta_spar", set()):
                    taggar.append("Jens-spår (+)")
                elif int(nr_a) in j_ins.get("varning_spar", set()):
                    taggar.append("Jens-spår (-)")
                tr_extra = st.session_state.get(f"tr_taggar_{gid}", {}).get(f"{l_a['avd']}_{nr_a}")
                if tr_extra: taggar.append(tr_extra)
                h_a["AnalysTaggar"] = " | ".join(taggar) if taggar else "-"
                if taggar:
                    rapport.append({"avd": l_a["avd"], "nr": nr_a, "namn": h_a["Namn"], "kusk": h_a.get("Kusk", "-"), "streck": h_a["StakeDistributionPercent"], "dagar": "-", "taggar": " • ".join(taggar)})
        conn.close()
        return rapport, kusk_stat

    def berakna_alla_hpt_variabler(lopp_lista_in):
        conn_v = sqlite3.connect(db_fil)
        c_v = conn_v.cursor()
        for l_v in lopp_lista_in:
            akt = [h for h in l_v["hastar"].values() if not h["Struken"]]
            for h in akt:
                hid = str(h.get("HorseId") or "").split("/")[-1]
                c_v.execute("SELECT datum, placering, intjanat FROM hast_starter WHERE horse_id = ? ORDER BY datum DESC", (hid,))
                st_rows = c_v.fetchall()
                s3, s5 = st_rows[:3], st_rows[:5]
                h["Intj_Sen3"] = round(sum(int(x[2] or 0) for x in s3) / len(s3), 0) if s3 else 0
                h["Intj_Sen5"] = round(sum(int(x[2] or 0) for x in s5) / len(s5), 0) if s5 else 0
                h["Intj_Tot"] = int(h.get("IntjanatKr", 0) or 0)
                pls3 = [int(x[1]) for x in s3 if str(x[1]).isdigit()]
                pls5 = [int(x[1]) for x in s5 if str(x[1]).isdigit()]
                h["Plac_Sen3"] = round(sum(pls3) / len(pls3), 1) if pls3 else 9.9
                h["Plac_Sen5"] = round(sum(pls5) / len(pls5), 1) if pls5 else 9.9
                h["Vinst_Andel"] = round(float(h.get("PercentFirstPlaceTotal", 0) or 0), 0)
                h["Plats_Andel"] = round(float(h.get("PercentTop3Total", 0) or 0), 0)
                h["Rek_Tot"] = round(float(h.get("RecordTime", 30.0) or 30.0), 1)
                h["Spar_Rank"] = int(h.get("StartNr", 8) or 8)
            for fld, rk_key, asc in [("Intj_Sen3", "Rk_Intj3", False), ("Intj_Sen5", "Rk_Intj5", False), ("Intj_Tot", "Rk_IntjTot", False), ("Plac_Sen3", "Rk_Plac3", True), ("Plac_Sen5", "Rk_Plac5", True), ("Vinst_Andel", "Rk_Vinst", False), ("Plats_Andel", "Rk_Plats", False), ("Rek_Tot", "Rk_Rek", True), ("Streckbarhet", "Rk_Streckb", False)]:
                for r_i, h_obj in enumerate(sorted(akt, key=lambda x: x.get(fld, 0), reverse=(not asc)), start=1):
                    h_obj[rk_key] = r_i
        conn_v.close()

    def las_modell_vikter():
        std = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5, "w_barfota": 3.5, "w_skor_pa": -2.0, "w_vagn": 2.5, "w_tatt7": 2.5, "w_seger": 2.0, "w_lutning": 3.0, "w_tr_tips": 3.0, "w_spets": 3.0, "w_banprofil": 2.0, "w_tak": 2.5, "w_dist_spec": 2.5, "w_kuskplus": 2.0, "w_galopp": -3.5, "w_jens_spar": 2.5, "version": "Klass- & Totalviktad HPT+DB v3"}
        if os.path.exists(vikter_fil):
            try: std.update(_cacha_json_fil(vikter_fil, os.path.getmtime(vikter_fil) if os.path.exists(vikter_fil) else 0))
            except Exception: pass
        return std

    def ar_svenskt_barfotaforbud(datum_str, bana_str=""):
        try:
            m_i = int(str(datum_str)[5:7])
            if m_i in (12, 1, 2):
                # Gäller alla svenska banor (ej Vincennes/Paris/Bjerke m.fl. om utländsk bana)
                utland = any(u in str(bana_str).lower() for u in ["vincennes", "paris", "enghien", "cagnes", "bjerke", "momarken", "jarlsberg", "forus", "leangen", "vermo", "charlottenlund"])
                return not utland
        except Exception:
            pass
        return False

    def bygg_lopp_kontext_nycklar(klass_namn="", startmetod="", distans=2140, aktiva_cnt=12, datum_str=""):
        d_int = int(distans or 2140)
        d_kat = "Kort" if d_int <= 1700 else ("Medel" if d_int <= 2300 else "Lang")
        a_int = int(aktiva_cnt or 12)
        f_kat = "Litet" if a_int <= 9 else ("Medel" if a_int <= 12 else "Fullt")
        sasong = "Vinter" if ar_svenskt_barfotaforbud(datum_str) else "SommarHalvar"
        return [
            f"{klass_namn}|{startmetod}|{d_kat}|{f_kat}|{sasong}",
            f"{klass_namn}|{startmetod}|{d_kat}|{f_kat}",
            f"{klass_namn}|{startmetod}|{d_kat}",
            f"{klass_namn}|{startmetod}",
            f"{klass_namn}"
        ]

    klass_vikter_fil = os.path.join(bas_mapp, "modell_vikter_per_klass.json")
    def las_klass_vikter(klass_namn="", startmetod="", distans=2140, aktiva_cnt=12, datum_str=""):
        bas_vk = las_modell_vikter()
        try:
            if os.path.exists(klass_vikter_fil):
                alla_kv = _cacha_json_fil(klass_vikter_fil, os.path.getmtime(klass_vikter_fil) if os.path.exists(klass_vikter_fil) else 0)
                _ar_utl = any(u in str(valt_spel.get("bana", "")).lower() for u in ["jarlsberg", "bjerke", "momarken", "forus", "leangen", "bergen", "klosterskogen", "ålborg", "aalborg", "charlottenlund", "odense", "skive", "billund", "vermo", "vincennes", "paris"])
                _reg_pref = "NORDEN" if _ar_utl else "SE"
                _d_kat = "Kort" if int(distans or 2140) <= 1700 else ("Medel" if int(distans or 2140) <= 2300 else "Lang")
                for _rn in (f"{_reg_pref}|{startmetod}", f"{_reg_pref}|{startmetod}|{_d_kat}"):
                    if _rn in alla_kv:
                        bas_vk = dict(bas_vk); bas_vk.update(alla_kv[_rn])
                for nyck in bygg_lopp_kontext_nycklar(klass_namn, startmetod, distans, aktiva_cnt, datum_str):
                    if nyck in alla_kv:
                        merged = dict(bas_vk); merged.update(alla_kv[nyck]); return merged
        except Exception:
            pass
        return bas_vk

    def spara_klass_vikter(nyckel, vk_dict):
        alla_kv = {}
        try:
            if os.path.exists(klass_vikter_fil):
                alla_kv = _cacha_json_fil(klass_vikter_fil, os.path.getmtime(klass_vikter_fil) if os.path.exists(klass_vikter_fil) else 0)
        except Exception:
            alla_kv = {}
        alla_kv[nyckel] = vk_dict
        with open(klass_vikter_fil, "w", encoding="utf-8") as fk:
            json.dump(alla_kv, fk, ensure_ascii=False, indent=2)

    @st.cache_data(ttl=600, show_spinner=False)
    @st.cache_data(ttl=3600)
    def ladda_egen_statistik_tabell():
        _pf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "egen_statistik_tabell.json")
        try:
            if os.path.exists(_pf):
                return json.load(open(_pf, "r", encoding="utf-8"))
        except Exception:
            pass
        return {"alla_banor": {}, "per_bana": {}, "komplett_tabell": {}}

    def hamta_exakt_spar_bonus(bana_str, startmetod_str, dist_int, nr_int, klass_str=""):
        _db = ladda_egen_statistik_tabell()
        _sm = "Volt" if "volt" in str(startmetod_str or "").lower() else "Auto"
        _d = int(dist_int or 2140)
        _bn = str(bana_str or "").strip().lower()
        _kt = _db.get("komplett_tabell") or {}
        _b_dict = next((v for k, v in _kt.items() if k.startswith(f"{_bn}|{klass_str}|{_sm}") and k.endswith(f"|{_d}") and v.get(str(nr_int), {}).get("st", 0) >= 25), None)
        if not _b_dict:
            _b_dict = (_db.get("per_bana") or {}).get(f"{_bn}_{_sm}_{_d}", {})
        _g_dict = (_db.get("alla_banor") or {}).get(f"{_sm}_{_d}", {})
        _info = _b_dict.get(str(nr_int)) if (_b_dict and _b_dict.get(str(nr_int), {}).get("st", 0) >= 25) else _g_dict.get(str(nr_int))
        if not _info or not _g_dict:
            return None
        _snitt_pct = sum(x["pct"] for x in _g_dict.values()) / max(len(_g_dict), 1)
        return max(-1.6, min(2.0, (_info["pct"] - _snitt_pct) * 0.35))


    def berakna_varde_och_egen_rank(lopp_lista_in, custom_vikter=None, anvand_total_modell=False):
        berakna_alla_hpt_variabler(lopp_lista_in)
        varde_rader = []
        for l_v in lopp_lista_in:
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            vk = custom_vikter or (las_modell_vikter() if anvand_total_modell else las_klass_vikter(l_v.get("klass", ""), l_v.get("startmetod", ""), l_v.get("distans", 2140), len(aktiva), dt_omg_nu))
            if not aktiva: continue
            n_akt = max(len(aktiva), 1)
            _har_riktiga_odds = sum(1 for _, _ho in aktiva if 1.01 < float(_ho.get("VinnarOdds", 999.0) or 999.0) < 100.0) >= max(6, int(len(aktiva) * 0.7))
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0
            scored = []
            for nr, h in aktiva:
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                _raw_op = ((raw_probs[nr] / sum_prob) * 100.0) if _har_riktiga_odds else streck_pct
                _ar_utl_b = any(u in str(valt_spel.get("bana", "")).lower() for u in ["jarlsberg", "bjerke", "momarken", "forus", "leangen", "bergen", "klosterskogen", "ålborg", "aalborg", "charlottenlund", "odense", "skive", "billund", "vermo", "vincennes", "paris"])
                odds_pct = (0.25 * _raw_op + 0.75 * streck_pct) if ((_ar_utl_b or streck_pct < 8.0) and abs(_raw_op - streck_pct) > 15.0) else _raw_op
                diff_pct = round(odds_pct - streck_pct, 1)
                status = f"Överstreckad ({diff_pct:+.1f}%)" if (streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0) else (f"Spelvärd / Lyft ({diff_pct:+.1f}%)" if (odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5) else f"Balanserad ({diff_pct:+.1f}%)")
                t_str = h.get("AnalysTaggar", "")
                w_form_eff = vk.get("w_form_t3", vk.get("w_form", 3.5))
                w_rek_eff = vk.get("w_rekord", vk.get("w_rek", 2.0))
                w_kusk_eff = vk.get("w_kusk_form", vk.get("w_kusk", 2.0))
                w_diff_eff = vk.get("w_varde", vk.get("w_diff", 0.75))
                bonus = (
                    (vk.get("w_bana", 3.0) if "Bantrivsel" in t_str else 0) +
                    (w_form_eff if "Toppform" in t_str else 0) +
                    (vk.get("w_arstid", 2.5) if any(w in t_str for w in ["Vinterhäst", "Vårhäst", "Sommarhäst", "Hösthäst"]) else 0) +
                    (w_kusk_eff if "Kusk i form" in t_str else 0) +
                    ((-0.5 * abs(vk.get("w_vila", 3.0)) if l_v.get("klass") == "Kallblod" else -abs(vk.get("w_vila", 3.0))) if "Lång vila" in t_str else 0) +
                    (vk.get("w_barfota", 3.5) if ("Barfota" in t_str or "Vårbarfota" in t_str) else 0) +
                    (vk.get("w_skor_pa", -2.0) if "Skor på" in t_str else 0) +
                    (vk.get("w_vinter", 3.0) if "Skovan på vintern" in t_str else 0) +
                    (-3.0 if "Barfotaberoende tapp" in t_str else 0) +
                    (vk.get("w_vagn", 2.5) if "Amerikansk vagn" in t_str else 0) +
                    (vk.get("w_tatt", vk.get("w_tatt7", 2.5)) if "Tätt starta" in t_str else 0) +
                    (vk.get("w_seger_sen", vk.get("w_seger", 2.0)) if "Kommer från seger" in t_str else (-2.5 if "Spetsvinst -> Bakspår (-)" in t_str else (3.5 if "Bakspårsvinst -> Framspår (+)" in t_str else 0))) + (2.0 if "Nedstruken" in t_str and "(+)" in t_str else (-1.8 if "Nedstruken" in t_str and "(-)" in t_str else 0)) + (-1.5 if "Spår 9 vanlig auto (-)" in t_str else 0) + (-1.6 if "Vinterlångresa" in t_str else 0) + (-2.2 if "Barfotavinst -> Skor på (-)" in t_str else 0) + (2.4 if "Kuskbyte -> Toppkusk (+)" in t_str else 0) +
                    (vk.get("w_lutning", 3.0) if ("Positiv formkurva" in t_str or "Stigande form" in t_str) else 0) +
                    (vk.get("w_spets", 3.0) if "Spetsbud" in t_str else (-abs(vk.get("w_fav_ej_spets", 2.5)) if "Favorit utan spets" in t_str else 0)) +
                    (vk.get("w_banprofil", 2.0) if ("Kort upplopp (+)" in t_str or "Open Stretch (+)" in t_str or "Långt upplopp (+)" in t_str) else 0) +
                    (vk.get("w_tak", 2.5) if "Perfekt inne på pengarna" in t_str else 0) +
                    (vk.get("w_dist", vk.get("w_dist_spec", 2.5)) if "Distansspecialist" in t_str else 0) +
                    (vk.get("w_kuskplus", 2.0) if "Kuskplus" in t_str else 0) +
                    (-abs(vk.get("w_galopp", 3.5)) if "Galoppvarning" in t_str else 0) +
                    (vk.get("w_jens_spar", 2.5) if "Jens-spår (+)" in t_str else (-2.0 if "Jens-spår (-)" in t_str else 0)) + (2.0 if "Spårtrappa 12h: Favorit/Skräll (+)" in t_str else (-2.0 if "Spårtrappa 12h: 2a/3e-handare (-)" in t_str else 0)) + (-2.0 if "Volt spår 4/5/8 (-)" in t_str else 0) + (vk.get("w_spring67", 2.2) if "Ensamt springspår 6/7 (+)" in t_str else 0) + (-abs(vk.get("w_instangd", 1.8)) if "Instängningsrisk spår 1/8/9 (-)" in t_str else 0) + (vk.get("w_streckraket", 2.0) if "Streckraket (+)" in t_str else 0) + (2.5 if "Ny regi (+)" in t_str else 0) +
                    (vk.get("w_tr_tips", 3.0) if "Travronden" in t_str else 0)
                )
                hpt_pts = (
                    ((n_akt - h.get("Rk_Intj3", n_akt)) / n_akt) * vk.get("w_intj3", 2.5) +
                    ((n_akt - h.get("Rk_Plac3", n_akt)) / n_akt) * vk.get("w_plac3", 2.5) +
                    ((n_akt - h.get("Rk_Vinst", n_akt)) / n_akt) * vk.get("w_vinst", 2.0) +
                    ((n_akt - h.get("Rk_Plats", n_akt)) / n_akt) * vk.get("w_plats", 1.5) +
                    ((n_akt - h.get("Rk_Rek", n_akt)) / n_akt) * w_rek_eff +
                    ((n_akt - h.get("Rk_Streckb", n_akt)) / n_akt) * vk.get("w_streckb", 2.0) +
                    (vk.get("w_spar", 1.5) if h.get("EffektivtSpar", 9) <= 4 else 0)
                )
                bonus_norm = max(-14.0, min(16.0, bonus * 0.14))
                hpt_norm = max(-6.0, min(10.0, hpt_pts * 0.18))
                marknad_bas = (odds_pct * 0.65) + (streck_pct * 0.45) + (max(-6.0, min(6.0, diff_pct)) * 0.25)
                total_score = marknad_bas + bonus_norm + hpt_norm
                h["OddsPct"], h["VardeDiff"], h["VardeStatus"] = round(odds_pct, 1), diff_pct, status
                scored.append((total_score, nr, h))
            scored.sort(key=lambda x: -x[0])
            top_sc = scored[0][0] if scored else 0
            sec_sc = scored[1][0] if len(scored) > 1 else 0
            for rk_idx, (sc_v, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                spik_styrka = round((top_sc - sec_sc) + max(0.0, h["VardeDiff"] * 0.35), 2)
                h["SpikStyrka"] = spik_styrka
                h["SpikForslag"] = False
                varde_rader.append({"avd": l_v["avd"], "nr": nr, "namn": h["Namn"], "streck": h["StakeDistributionPercent"], "odds_pct": h["OddsPct"], "diff": h["VardeDiff"], "status": h["VardeStatus"], "auto_rank": rk_idx, "spik": False, "spik_styrka": spik_styrka, "taggar": h.get("AnalysTaggar", "-")})
            for s_idx, h_strk in enumerate([x for x in l_v["hastar"].values() if x["Struken"]], start=len(scored) + 1):
                h_strk["AutoEgenRank"] = s_idx
                h_strk["SpikForslag"] = False
        rank1_kand = [r for r in varde_rader if r["auto_rank"] == 1 and r["diff"] >= -2.0 and r["spik_styrka"] >= 4.2]
        rank1_kand.sort(key=lambda x: -x["spik_styrka"])
        basta_spik_nycklar = {(r["avd"], r["nr"]) for r in rank1_kand[:2]}
        for r in varde_rader:
            if (r["avd"], r["nr"]) in basta_spik_nycklar:
                r["spik"] = True
        for l_v in lopp_lista_in:
            for nr_s, h_s in l_v["hastar"].items():
                if (l_v["avd"], nr_s) in basta_spik_nycklar:
                    h_s["SpikForslag"] = True
        return varde_rader

    def iterativ_kalibrera_klass(flt_klass="Alla", flt_sm="Alla", flt_dist="Alla", flt_falt="Alla", flt_sasong="Alla", max_vandor=10, antal_lopp=600, spara_nyckel=""):
        init_hast_db()
        conn_i = sqlite3.connect(db_fil)
        ci = conn_i.cursor()
        where_d = ["placering != 'Struken'"]
        prm = []
        if flt_klass != "Alla":
            where_d.append("klass = ?"); prm.append(flt_klass)
        if flt_sm != "Alla":
            where_d.append("startmetod = ?"); prm.append(flt_sm)
        if flt_dist == "Kort": where_d.append("distans <= 1700")
        elif flt_dist == "Medel": where_d.append("distans BETWEEN 1701 AND 2300")
        elif flt_dist == "Lang": where_d.append("distans > 2300")
        if flt_sasong == "Vinter": where_d.append("substr(datum, 6, 2) IN ('12','01','02')")
        elif flt_sasong == "SommarHalvar": where_d.append("substr(datum, 6, 2) NOT IN ('12','01','02')")
        ci.execute(f"SELECT datum, bana, lopp_namn, startmetod, distans FROM hast_starter WHERE {' AND '.join(where_d)} GROUP BY datum, bana, lopp_namn HAVING COUNT(*) >= 5 ORDER BY datum DESC LIMIT ?", prm + [int(antal_lopp)])
        lopp_rows = ci.fetchall()
        if len(lopp_rows) < 15:
            conn_i.close()
            return None

        # Ladda in alla starter för dessa lopp i minnet för blixtsnabb iterativ optimering
        dataset = []
        for dt_l, bn_l, ln_l, sm_l, ds_l in lopp_rows:
            ci.execute("SELECT spar, placering, odds, kusk, intjanat FROM hast_starter WHERE datum = ? AND bana = ? AND lopp_namn = ? AND placering != 'Struken' ORDER BY spar ASC", (dt_l, bn_l, ln_l))
            st_r = ci.fetchall()
            win_nr = next((int(r[0]) for r in st_r if str(r[1]) == "1"), None)
            if win_nr is not None and len(st_r) >= 5:
                dataset.append((sm_l, int(ds_l or 2140), win_nr, st_r))
        conn_i.close()
        if len(dataset) < 15:
            return None

        split_i = int(len(dataset) * 0.7)
        train_set, val_set = dataset[:split_i], dataset[split_i:]

        def _utvardera(vk_test, data_sub):
            t1, t3 = 0, 0
            for sm_x, ds_x, w_nr, st_x in data_sub:
                scored = []
                for eff_i, (sp_x, pl_x, od_x, ku_x, in_x) in enumerate(st_x, start=1):
                    od_v = float(od_x or 99.0)
                    st_pct = min(85.0, max(0.5, 82.0 / max(od_v, 1.1)))
                    odds_chans = 100.0 / max(od_v, 1.05)
                    varde_diff = odds_chans - st_pct
                    pts = st_pct * vk_test.get("w_streck", 1.0) + odds_chans * vk_test.get("w_odds", 1.2) + varde_diff * vk_test.get("w_varde", 0.5)
                    if eff_i <= 4 and "auto" in str(sm_x).lower(): pts += vk_test.get("w_spar", 1.5)
                    elif eff_i in (1, 6, 7) and "volt" in str(sm_x).lower(): pts += vk_test.get("w_spar", 1.5)
                    if any(tk in str(ku_x or "").lower() for tk in ["kihlström", "djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund"]):
                        pts += vk_test.get("w_kusk", 2.0)
                    pts += min(float(in_x or 0) / 50000.0, 5.0) * vk_test.get("w_intj3", 0.6)
                    if str(pl_x) in ("d", "g", "0"): pts += vk_test.get("w_galopp", -3.0)
                    scored.append((pts, int(sp_x)))
                scored.sort(key=lambda x: -x[0])
                ord_sp = [sp for _, sp in scored]
                if ord_sp[0] == w_nr: t1 += 1
                if w_nr in ord_sp[:3]: t3 += 1
            return t1, t3, (t1 * 2.5 + t3)

        basta_vk = dict(las_klass_vikter(flt_klass if flt_klass != "Alla" else "", flt_sm if flt_sm != "Alla" else ""))
        for k_def, v_def in [("w_streck", 1.0), ("w_odds", 1.2), ("w_varde", 0.5), ("w_spar", 1.5), ("w_kusk", 2.0), ("w_intj3", 0.6), ("w_galopp", -3.0)]:
            basta_vk.setdefault(k_def, v_def)

        start_t1, start_t3, basta_score = _utvardera(basta_vk, val_set)
        cur_t1, cur_t3 = start_t1, start_t3
        logg = [f"Vända 0 (Start): Rank 1 = {start_t1}/{len(val_set)} ({int(round(start_t1/len(val_set)*100))}%), Topp 3 = {start_t3}/{len(val_set)} ({int(round(start_t3/len(val_set)*100))}%)"]

        kandidat_nycklar = ["w_streck", "w_odds", "w_varde", "w_spar", "w_kusk", "w_intj3"]
        for vanda in range(1, int(max_vandor) + 1):
            forbattrad = False
            steg = max(0.15, 0.65 / vanda)
            for kn in kandidat_nycklar:
                for delta in (steg, -steg):
                    test_vk = dict(basta_vk)
                    test_vk[kn] = round(max(0.0, min(12.0, test_vk[kn] + delta)), 3)
                    t1_n, t3_n, sc_n = _utvardera(test_vk, val_set)
                    if sc_n > basta_score:
                        basta_vk, basta_score, cur_t1, cur_t3 = test_vk, sc_n, t1_n, t3_n
                        forbattrad = True
            logg.append(f"Vända {vanda}: Rank 1 = {cur_t1}/{len(val_set)} ({int(round(cur_t1/len(val_set)*100))}%), Topp 3 = {cur_t3}/{len(val_set)} ({int(round(cur_t3/len(val_set)*100))}%) {'✅ Förbättrad' if forbattrad else '• Stabil'}")
            if not forbattrad:
                break

        basta_vk["version"] = f"Auto-optimerad ({spara_nyckel or 'Global'}) {datetime.now(ZoneInfo('Europe/Stockholm')).strftime('%Y-%m-%d %H:%M')}"
        if spara_nyckel:
            spara_klass_vikter(spara_nyckel, basta_vk)
        else:
            with open(vikter_fil, "w", encoding="utf-8") as fv:
                json.dump(basta_vk, fv, ensure_ascii=False, indent=2)
        return {"val_tot": len(val_set), "start_t1": start_t1, "start_t3": start_t3, "slut_t1": cur_t1, "slut_t3": cur_t3, "logg": logg, "vikter": basta_vk}

    def torrkor_helomgangar_klassviktad(speltyp_flt="Alla", antal_omg=100, topp_n_per_avd=3, anv_hpt_mallar=False, endast_30k=False, grupp_regler=None, summa_regler=None):
        init_hast_db()
        conn_o = sqlite3.connect(db_fil)
        co = conn_o.cursor()
        if speltyp_flt == "Alla":
            co.execute("SELECT DISTINCT game_id, datum, bana, speltyp FROM lopp_historik WHERE UPPER(speltyp) IN ('V85','V75','V86','GS75','V64') ORDER BY datum DESC LIMIT ?", (int(antal_omg) * 4,))
        else:
            st_u = speltyp_flt.strip().upper()
            co.execute("SELECT DISTINCT game_id, datum, bana, speltyp FROM lopp_historik WHERE UPPER(speltyp) = ? OR UPPER(game_id) LIKE ? ORDER BY datum DESC LIMIT ?", (st_u, f"{st_u}%", int(antal_omg) * 4))
        omg_list = co.fetchall()
        if not omg_list:
            conn_o.close()
            return None

        topp_k = ("kihlström", "djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund", "adielsson", "lennartsson", "kontio", "adolfsson", "carre", "emilia leo", "erixon", "ivehag", "marsing")
        res_omg = {"tot_omg": 0, "alla_ratt": 0, "ett_fel": 0, "tva_fel": 0, "grund_alla": 0, "rader": []}

        for gid_o, dt_o, bn_o, st_o in omg_list:
            if res_omg["tot_omg"] >= int(antal_omg):
                break
            co.execute("SELECT avd, lopp_namn, klass, distans, startmetod FROM lopp_historik WHERE game_id = ? ORDER BY avd ASC", (gid_o,))
            avd_rows = co.fetchall()
            if len(avd_rows) < 5:
                continue

            co.execute("SELECT lopp_namn, horse_id, spar, placering, odds, kusk, intjanat FROM hast_starter WHERE datum = ? AND bana = ? AND placering != 'Struken' ORDER BY spar ASC", (dt_o, bn_o))
            alla_st_dag = co.fetchall()
            per_lopp = {}
            per_lopp_norm = {}
            for row_s in alla_st_dag:
                ln_raw = str(row_s[0] or "")
                per_lopp.setdefault(ln_raw, []).append(row_s[1:])
                per_lopp_norm.setdefault(ln_raw.strip().lower(), []).append(row_s[1:])

            ratt_k, ratt_g, giltiga_avd = 0, 0, 0
            v_odds_sum = 0.0
            vinnar_rad = []

            for avd_nr, ln_o, kl_o, ds_o, sm_o in avd_rows:
                ln_s = str(ln_o or "")
                st_r = per_lopp.get(ln_s) or per_lopp_norm.get(ln_s.strip().lower()) or []
                w_row = next((r for r in st_r if str(r[2]).strip() == "1"), None)
                if w_row is None or len(st_r) < 4:
                    continue

                vinnare_nr = int(w_row[1])
                v_od = float(w_row[3]) if (w_row[3] is not None and float(w_row[3]) > 0) else 4.5
                v_odds_sum += v_od
                giltiga_avd += 1

                g_ord = [int(r[1]) for r in sorted(st_r, key=lambda x: float(x[3] or 99.0))]
                rk_od = (g_ord.index(vinnare_nr) + 1) if vinnare_nr in g_ord else 5
                if vinnare_nr in g_ord[:int(topp_n_per_avd)]:
                    ratt_g += 1

                vk_avd = las_klass_vikter(kl_o or "", sm_o or "", int(ds_o or 2140), len(st_r), dt_o)
                ar_vinter = str(dt_o)[5:7] in ("12", "01", "02")
                scored_h = []
                for eff_i, (hid_r, sp_r, pl_r, od_r, ku_r, in_r) in enumerate(st_r, start=1):
                    od_v = float(od_r or 99.0)
                    st_p = min(85.0, max(0.5, 82.0 / max(od_v, 1.1)))
                    od_c = 100.0 / max(od_v, 1.05)
                    pts = st_p * vk_avd.get("w_streck", 1.0) + od_c * vk_avd.get("w_odds", 1.2) + (od_c - st_p) * vk_avd.get("w_varde", 0.5)
                    if eff_i <= 4 and "auto" in str(sm_o).lower(): pts += vk_avd.get("w_spar", 1.5)
                    elif eff_i in (1, 6, 7) and "volt" in str(sm_o).lower(): pts += vk_avd.get("w_spar", 1.5)
                    if any(tk in str(ku_r or "").lower() for tk in topp_k): pts += vk_avd.get("w_kusk", 2.0)
                    pts += min(float(in_r or 0) / 50000.0, 5.0) * vk_avd.get("w_intj3", 0.6)
                    if ar_vinter and float(in_r or 0) >= 200000: pts += vk_avd.get("w_vinter", 0.8)
                    scored_h.append((pts, int(sp_r)))
                scored_h.sort(key=lambda x: -x[0])
                k_ord = [sp for _, sp in scored_h]
                rk_own = (k_ord.index(vinnare_nr) + 1) if vinnare_nr in k_ord else 5
                if vinnare_nr in k_ord[:int(topp_n_per_avd)]:
                    ratt_k += 1

                vinnar_rad.append({"StartNr": vinnare_nr, "StakeShareRank": rk_od, "VinnarOddsRank": rk_od, "RankATG": rk_od, "RankOwn": rk_own, "VinnarOdds": v_od, "IntjanatKr": int(w_row[5] or 0)})

            if giltiga_avd >= 5:
                if endast_30k and v_odds_sum < 22.0:
                    continue
                if anv_hpt_mallar and (grupp_regler or summa_regler):
                    akt_g = [r for r in (grupp_regler or []) if giltiga_avd in r.get("lopp", set(range(1, 15)))]
                    akt_s = [sr for sr in (summa_regler or []) if giltiga_avd in sr.get("lopp", set(range(1, 15)))]
                    if akt_g and not all(sum(1 for h_w in vinnar_rad if r["min"] <= h_w.get(r["falt"], 0) <= r["max"]) in r["vinnare"] for r in akt_g):
                        continue
                    if akt_s and not all(sr["min_sum"] <= sum(h_w.get(sr["falt"], 0) for h_w in vinnar_rad) <= sr["max_sum"] for sr in akt_s):
                        continue

                res_omg["tot_omg"] += 1
                if ratt_g == giltiga_avd: res_omg["grund_alla"] += 1
                if ratt_k == giltiga_avd: res_omg["alla_ratt"] += 1
                elif ratt_k == giltiga_avd - 1: res_omg["ett_fel"] += 1
                elif ratt_k == giltiga_avd - 2: res_omg["tva_fel"] += 1
                if len(res_omg["rader"]) < 35:
                    res_omg["rader"].append(f"| {dt_o} | **{st_o}** {bn_o} | {ratt_g}/{giltiga_avd} | **{ratt_k}/{giltiga_avd}** | {'✅ ALLA RÄTT' if ratt_k == giltiga_avd else ('🥈 1 fel' if ratt_k == giltiga_avd - 1 else f'{ratt_k} rätt')} |")

        conn_o.close()
        return res_omg

    def torrkor_modell_mot_historik(antal_omgangar=100, kalibrera_forst=True, flt_klass="Alla", flt_sm="Alla", flt_dist="Alla", flt_falt="Alla", flt_bana="Alla", flt_kusk="", flt_spar=0, spara_nyckel=""):
        init_hast_db()
        conn_t = sqlite3.connect(db_fil)
        ct = conn_t.cursor()

        where_delar = ["placering != 'Struken'"]
        params = []
        if flt_klass != "Alla":
            where_delar.append("klass = ?"); params.append(flt_klass)
        if flt_sm != "Alla":
            where_delar.append("startmetod = ?"); params.append(flt_sm)
        if flt_dist == "Kort (<=1700m)":
            where_delar.append("distans <= 1700")
        elif flt_dist == "Medel (1701-2300m)":
            where_delar.append("distans BETWEEN 1701 AND 2300")
        elif flt_dist == "Lång (>2300m)":
            where_delar.append("distans > 2300")
        if flt_bana != "Alla":
            where_delar.append("bana = ?"); params.append(flt_bana)
        if flt_kusk.strip():
            where_delar.append("LOWER(kusk) LIKE ?"); params.append(f"%{flt_kusk.strip().lower()}%")
        if int(flt_spar or 0) > 0:
            where_delar.append("spar = ?"); params.append(int(flt_spar))

        w_sql = " AND ".join(where_delar)
        ct.execute(f"SELECT datum, bana, lopp_namn, klass, distans, startmetod, COUNT(*) as akt_cnt FROM hast_starter WHERE {w_sql} GROUP BY datum, bana, lopp_namn HAVING akt_cnt >= 4 ORDER BY datum DESC LIMIT ?", params + [int(antal_omgangar) * 7])
        kand_lopp = ct.fetchall()
        if not kand_lopp:
            conn_t.close()
            return None

        filtrerade_lopp = []
        for dt_l, bn_l, ln_l, kl_l, ds_l, sm_l, akt_c in kand_lopp:
            if flt_falt == "Små fält (<=9)" and akt_c > 9: continue
            if flt_falt == "Medel (10-12)" and not (10 <= akt_c <= 12): continue
            if flt_falt == "Fulla fält (13-15)" and akt_c < 13: continue
            filtrerade_lopp.append((dt_l, bn_l, ln_l, kl_l, ds_l, sm_l, akt_c))

        if not filtrerade_lopp:
            conn_t.close()
            return None

        bas_vk = las_klass_vikter(flt_klass if flt_klass != "Alla" else "", flt_sm if flt_sm != "Alla" else "")
        kalib_vk = dict(bas_vk)
        stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "g_top5": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0}
        rader_out = []
        split_idx = max(1, int(len(filtrerade_lopp) * 0.6)) if kalibrera_forst and len(filtrerade_lopp) >= 10 else 0

        for idx_l, (dt_l, bn_l, ln_l, kl_l, ds_l, sm_l, akt_c) in enumerate(filtrerade_lopp):
            ct.execute("SELECT horse_id, spar, placering, odds, kusk, intjanat FROM hast_starter WHERE datum = ? AND bana = ? AND lopp_namn = ? AND placering != 'Struken' ORDER BY spar ASC", (dt_l, bn_l, ln_l))
            st_rows = ct.fetchall()
            if len(st_rows) < 4: continue
            vinnare_nr = next((int(r[1]) for r in st_rows if str(r[2]) == "1"), None)
            if vinnare_nr is None: continue

            hd_sim = {}
            for eff_i, (hid_r, sp_r, pl_r, od_r, ku_r, in_r) in enumerate(st_rows, start=1):
                od_val = float(od_r or 99.0)
                st_pct = round(min(85.0, max(0.5, (82.0 / max(od_val, 1.1)))), 1)
                hd_sim[int(sp_r)] = {
                    "StartNr": int(sp_r), "EffektivtSpar": eff_i, "AktivaStarter": len(st_rows),
                    "Namn": str(hid_r), "HorseId": str(hid_r), "Struken": False,
                    "VinnarOdds": od_val, "StakeDistributionPercent": st_pct,
                    "Kusk": ku_r or "-", "IntjanatKr": int(in_r or 0),
                    "PercentFirstPlaceTotal": 15 if od_val < 5 else 8, "PercentTop3Total": 40 if od_val < 6 else 20,
                    "RankATG": eff_i, "StartPoang": int(1000 / max(od_val, 1.0))
                }
            lopp_sim = [{"avd": 1, "namn": ln_l, "klass": kl_l, "distans": int(ds_l or 2140), "startmetod": sm_l or "Auto", "aktiva": len(st_rows), "hastar": hd_sim}]
            berakna_alla_hpt_variabler(lopp_sim)

            g_ord = [nr for nr, _ in sorted(hd_sim.items(), key=lambda x: x[1]["VinnarOdds"])]
            g_pos = (g_ord.index(vinnare_nr) + 1) if vinnare_nr in g_ord else 99

            for nr_s, h_s in hd_sim.items():
                poang = (15 - min(h_s.get("StakeShareRank", 10), 14)) * kalib_vk.get("w_streck", 4.0)
                poang += (15 - min(h_s.get("VinnarOddsRank", 10), 14)) * kalib_vk.get("w_odds", 4.0)
                if h_s.get("EffektivtSpar", 9) <= 4 and "auto" in str(sm_l).lower(): poang += kalib_vk.get("w_spar", 1.5)
                if h_s.get("EffektivtSpar", 9) < h_s.get("StartNr", 9) and h_s.get("EffektivtSpar", 9) <= 4: poang += 2.0
                if any(tk in str(h_s.get("Kusk", "")).lower() for tk in ["kihlström", "djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund"]):
                    poang += kalib_vk.get("w_kusk", 2.0)
                h_s["SimPoang"] = poang

            k_ord = [nr for nr, _ in sorted(hd_sim.items(), key=lambda x: -x[1]["SimPoang"])]
            k_pos = (k_ord.index(vinnare_nr) + 1) if vinnare_nr in k_ord else 99

            if kalibrera_forst and idx_l < split_idx and k_pos > 1:
                v_obj = hd_sim[vinnare_nr]
                if v_obj.get("EffektivtSpar", 9) <= 4: kalib_vk["w_spar"] = round(min(8.0, kalib_vk.get("w_spar", 1.5) + 0.15), 2)
                if v_obj.get("VinnarOddsRank", 9) <= 2: kalib_vk["w_odds"] = round(min(9.0, kalib_vk.get("w_odds", 4.0) + 0.12), 2)
                if any(tk in str(v_obj.get("Kusk", "")).lower() for tk in ["kihlström", "djuse", "goop", "ohlsson", "wäjersten", "untersteiner", "skoglund"]):
                    kalib_vk["w_kusk"] = round(min(8.0, kalib_vk.get("w_kusk", 2.0) + 0.15), 2)

            if idx_l >= split_idx:
                stats["tot_lopp"] += 1
                if g_pos == 1: stats["g_top1"] += 1
                if g_pos <= 3: stats["g_top3"] += 1
                if g_pos <= 5: stats["g_top5"] += 1
                if k_pos == 1: stats["k_top1"] += 1
                if k_pos <= 3: stats["k_top3"] += 1
                if k_pos <= 5: stats["k_top5"] += 1
                if len(rader_out) < 40:
                    rader_out.append(f"| {dt_l} | {bn_l} ({kl_l} / {sm_l} / {akt_c} st) | Rank {g_pos} | **Rank {k_pos}** | Vinnare nr {vinnare_nr} (odds {hd_sim[vinnare_nr]['VinnarOdds']}) |")

        conn_t.close()
        kalib_vk["version"] = f"Kalibrerad ({spara_nyckel or 'Global'}) {datetime.now(ZoneInfo('Europe/Stockholm')).strftime('%Y-%m-%d %H:%M')}"
        if kalibrera_forst:
            if spara_nyckel:
                spara_klass_vikter(spara_nyckel, kalib_vk)
            else:
                with open(vikter_fil, "w", encoding="utf-8") as fv:
                    json.dump(kalib_vk, fv, ensure_ascii=False, indent=2)
        return stats, rader_out, kalib_vk

    def las_alla_mallregler_komplett(mall_sokvag):
        try:
            mt = os.path.getmtime(mall_sokvag) if os.path.exists(mall_sokvag) else 0.0
            return _cacha_mall_xml(mall_sokvag, mt, 2)
        except Exception:
            return [], []

    senaste_data = las_senaste_state()
    kalender = hamta_kalender()
    if not kalender:
        st.warning("Kunde inte hämta dagens spelkalender från ATG just nu.")
        st.stop()

    c_top0, c_top1, c_top2, _c_sp = st.columns([0.75, 0.95, 0.55, 2.25], gap="small")
    system_rubrik = c_top0.text_input("System", value="Klon", key="sys_lbl_top", label_visibility="collapsed")
    if "2027-01-02 | V75 - Romme (15:00)" not in kalender:
        kalender = {"2027-01-02 | V75 - Romme (15:00)": {"id": "V75_2027-01-02_32_1", "speltyp": "V75"}, **kalender}
    spel_namn_lista = list(kalender.keys())
    def_idx = valj_smart_default_index(spel_namn_lista, senaste_data.get("valt_spel_namn"), date.today().strftime("%Y-%m-%d"))
    valt_spel_namn = c_top1.selectbox("Välj omgång", spel_namn_lista, index=def_idx, key="sel_omg_top", label_visibility="collapsed")
    if c_top2.button("🔄 Uppdatera", key="btn_upd_top", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    valt_spel = kalender[valt_spel_namn]
    gid, speltyp = valt_spel["id"], valt_spel["speltyp"]
    _atg_farger_7 = {
        "V75": ("#0072CE", "#FFFFFF"),
        "V86": ("#8B2671", "#FFFFFF"),
        "GS75": ("#2D3136", "#FFFFFF"),
        "V64": ("#F27D16", "#FFFFFF"),
        "V65": ("#D9272E", "#FFFFFF"),
        "V5": ("#64A8D8", "#FFFFFF"),
        "V4": ("#008B45", "#FFFFFF"),
    }
    _sp_upp = str(speltyp or "").upper()
    if _sp_upp in _atg_farger_7:
        _bg_c, _fg_c = _atg_farger_7[_sp_upp]
        _c_sp.markdown(f'<div style="display:inline-flex;align-items:center;gap:10px;background:{_bg_c};color:{_fg_c};padding:6px 14px;border-radius:6px;font-weight:800;font-size:15px;letter-spacing:0.3px;box-shadow:0 1px 3px rgba(0,0,0,0.22);margin-top:2px;"><span>{_sp_upp}</span><span style="font-weight:500;font-size:13px;opacity:0.95;">{valt_spel_namn}</span></div>', unsafe_allow_html=True)
        st.markdown(f"""<style>
            div[data-testid="stButton"] > button[kind="primary"] {{
                background-color: {_bg_c} !important;
                border-color: {_bg_c} !important;
                color: {_fg_c} !important;
            }}
            .race-banner, .lopp-banner, .avd-header, div[style*="background"][style*="padding"][style*="border-radius"]:not([style*="inline-flex"]), div[style*="background"][style*="padding"][style*="border-radius"]:not([style*="inline-flex"]), div[style*="background"][style*="padding"][style*="border-radius"]:not([style*="inline-flex"]), div[style*="background:{_bg_c}"], div[style*="background: {_bg_c}"], div[style*="background-color:{_bg_c}"], div[style*="background-color: {_bg_c}"], div[style*="background:{_bg_c}"], div[style*="background: {_bg_c}"] {{
                background: {_bg_c} !important;
                background-color: {_bg_c} !important;
                color: {_fg_c} !important;
            }}
        </style>""", unsafe_allow_html=True)
    _cache_g = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"_cache_{gid}.json")
    try:
        spel_json, uppdaterad_tid = hamta_spel_data(gid)
        if spel_json:
            with open(_cache_g, "w", encoding="utf-8") as _fc:
                json.dump({"spel_json": spel_json, "uppdaterad_tid": uppdaterad_tid}, _fc)
    except Exception:
        if os.path.exists(_cache_g):
            _cd = json.load(open(_cache_g, "r", encoding="utf-8"))
            spel_json, uppdaterad_tid = _cd.get("spel_json"), f"{_cd.get('uppdaterad_tid', '')} (lokal cache - ATG nattstangt)"
            st.info("ATG:s API har nattunderhall just nu ? visar senast sparade startlista fran lokal cache.")
        else:
            st.warning("ATG:s API svarar inte just nu (nattunderhall efter kl. 23). Forsok igen i morgon bitti!")
            st.stop()
    if not spel_json:
        st.error("Kunde inte ladda speldata från ATG.")
        st.stop()

    raw_races = spel_json.get("races", [])
    pool_info = spel_json.get("pools", {}).get(speltyp, {})
    lopp_lista = berakna_lopp_data(raw_races, speltyp)

    for idx_r, rc_r in enumerate(raw_races):
        if idx_r >= len(lopp_lista): break
        lopp_lista[idx_r]["distans"] = rc_r.get("distance", 2140)
        lopp_lista[idx_r]["startmetod"] = "Auto" if rc_r.get("startMethod") == "auto" else "Volt"
        prop_str = " ".join(str(x) for x in [rc_r.get("name",""), rc_r.get("terms",""), rc_r.get("description","")])
        lopp_lista[idx_r]["klass"] = tolka_lopp_klass(lopp_lista[idx_r]["namn"], prop_str)
        hd = lopp_lista[idx_r]["hastar"]
        for s_r in rc_r.get("starts", []):
            nr_s = s_r.get("number")
            if nr_s not in hd: continue
            hr, dr, tr = s_r.get("horse", {}), s_r.get("driver", {}), s_r.get("horse", {}).get("trainer", {})
            hd[nr_s]["HorseId"] = hr.get("id", "")
            hd[nr_s]["Kusk"] = f"{dr.get('firstName','')} {dr.get('lastName','')}".strip() or "-"
            hd[nr_s]["Tranare"] = f"{tr.get('firstName','')} {tr.get('lastName','')}".strip() or "-"
            hd[nr_s]["HemmaBana"] = tr.get("homeTrack", {}).get("name", "")
            hd[nr_s]["RawHorse"] = hr
            hd[nr_s]["StartPoang"] = s_r.get("startPoints") or hr.get("startPoints") or 0
            hd[nr_s]["IntjanatKr"] = int((hr.get("statistics", {}).get("life", {}).get("earnings", 0) or 0) / 100)
            hd[nr_s]["SenasteDatum"] = (hr.get("lastStartDate") or "-")[:10]
            sh_o = s_r.get("horse", {}).get("shoes", {}) or hr.get("shoes", {})
            hd[nr_s]["Skor"] = ("C" if sh_o.get("front", {}).get("hasShoe") else "¢") + ("C" if sh_o.get("back", {}).get("hasShoe") else "¢")
            sulky_o = s_r.get("horse", {}).get("sulky", {}) or s_r.get("sulky", {}) or {}
            s_code = str(sulky_o.get("type", {}).get("code", "") or sulky_o.get("type", {}).get("text", "") or "").lower()
            hd[nr_s]["Vagn"] = "Amerikansk" if ("am" in s_code or "bike" in s_code or "jänk" in s_code) else ("Vanlig" if s_code else "-")
            wo_r = s_r.get("pools", {}).get("WIN", {}).get("odds", 0) or s_r.get("pools", {}).get("vinnare", {}).get("odds", 0)
            if wo_r: hd[nr_s]["VinnarOdds"] = round(float(wo_r) / 100.0, 1)
            hd[nr_s]["Streckbarhet"] = round((100.0 / max(hd[nr_s]["VinnarOdds"], 1.01)) / max(hd[nr_s]["StakeDistributionPercent"], 0.1), 2)

    _snap_fil = os.path.join(cache_mapp, f"streck_snap_{gid}.json")
    _snap_data = {}
    if os.path.exists(_snap_fil):
        try: _snap_data = json.load(open(_snap_fil, "r", encoding="utf-8"))
        except Exception: _snap_data = {}
    _ny_snap = {}
    for _ls in lopp_lista:
        _a_s = str(_ls["avd"])
        _ny_snap[_a_s] = {}
        for _n_s, _h_s in _ls["hastar"].items():
            _cur_p = float(_h_s.get("StakeDistributionPercent", 0.0) or 0.0)
            _ny_snap[_a_s][str(_n_s)] = _cur_p
            _old_p = float(_snap_data.get(_a_s, {}).get(str(_n_s), _cur_p))
            _tr_d = round(_cur_p - _old_p, 1)
            _h_s["StreckTrend"] = _tr_d
            if _tr_d >= 3.0:
                _old_t = _h_s.get("AnalysTaggar", "-")
                _h_s["AnalysTaggar"] = (f"Streckraket (+{_tr_d:.1f}%) | " + _old_t) if _old_t != "-" else f"Streckraket (+{_tr_d:.1f}%)"
    if not _snap_data and _ny_snap:
        try: json.dump(_ny_snap, open(_snap_fil, "w", encoding="utf-8"))
        except Exception: pass

    tvinga_db_nu = st.session_state.pop("tvinga_db_sync", False)
    db_antal_h, db_antal_st = (synka_omgong_till_db(lopp_lista, tvinga_alla=tvinga_db_nu) or (0, 0))
    dt_omg_nu = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
    _snap_huvud = json.dumps([{"avd": l["avd"], "namn": l.get("namn",""), "klass": l.get("klass",""), "startmetod": l.get("startmetod",""), "distans": l.get("distans",2140), "hastar": l["hastar"]} for l in lopp_lista], default=str)
    _, _, _ = _server_cacha_databas_vy(gid, str(uppdaterad_tid), _snap_huvud, valt_spel["bana"], dt_omg_nu)
    # H?mta f?rdigber?knade f?lt direkt fr?n cachen
    if f"h_fields_{gid}_{uppdaterad_tid}" not in st.session_state:
        analysera_omgong_trender(lopp_lista, valt_spel["bana"], dt_omg_nu)
        berakna_varde_och_egen_rank(lopp_lista)
        st.session_state[f"h_fields_{gid}_{uppdaterad_tid}"] = {l["avd"]: {nr: dict(h) for nr, h in l["hastar"].items()} for l in lopp_lista}
    else:
        _cm = st.session_state[f"h_fields_{gid}_{uppdaterad_tid}"]
        for _lc in lopp_lista:
            for _nrc, _hc in _lc["hastar"].items():
                if _nrc in _cm.get(_lc["avd"], {}):
                    _hc.update(_cm[_lc["avd"]][_nrc])

    sparade_for_gid = senaste_data.get("spel_val", {}).get(gid, {})
    for l_init in lopp_lista:
        st.session_state.setdefault(f"sel_v3_{gid}_{l_init['avd']}", set(sparade_for_gid.get(str(l_init["avd"]), [])))

    alla_grupp_regler, alla_rank_grupp_regler, alla_summa_regler = [], [], []
    for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))):
        bn_mp = os.path.basename(mp)
        if bn_mp.endswith(".json"): continue
        if st.session_state.get(f"chk_m_{bn_mp}", False):
            gr_l, sr_l = las_alla_mallregler_komplett(mp)
            if bn_mp.lower().endswith((".hptrsm", ".hptrvm")):
                alla_rank_grupp_regler.extend([g for g in gr_l if g.get("aktiv", True)])
                alla_summa_regler.extend([s for s in sr_l if s.get("aktiv", True)])
            else:
                alla_grupp_regler.extend([g for g in gr_l if g.get("aktiv", True)])
                alla_summa_regler.extend([s for s in sr_l if s.get("aktiv", True)])
    alla_grupp_regler.extend([g for g in st.session_state.get(f"gi_list_{gid}", []) if g.get("aktiv", True)])
    if st.session_state.get(f"use_rr_{gid}", True):
        alla_rank_grupp_regler.extend([g for g in st.session_state.get(f"rr_list_{gid}", []) if g.get("aktiv", True)])
        alla_summa_regler.extend([s for s in st.session_state.get(f"rr_sum_{gid}", []) if s.get("aktiv", True)])
    anv_snittrank, min_sr, max_sr = False, 7, 105

    _oms_kr_top = float(pool_info.get("turnover", 0) or 0) / 100.0
    _ant_sys_top = int(pool_info.get("systemCount", 0) or pool_info.get("numberOfSystems", 0) or round(_oms_kr_top / max(RADPRIS.get(speltyp, 0.60), 0.1)))
    _snitt_kup_top = (_oms_kr_top / max(_ant_sys_top, 1)) if _oms_kr_top > 0 else 0.0
    _pott_tot_top = _oms_kr_top * (0.65 if speltyp in ("V85", "V75", "V86", "GS75") else 0.65)
    _p7 = int(round(_pott_tot_top * 0.40))
    _p6 = int(round(_pott_tot_top * 0.20))
    _p5 = int(round(_pott_tot_top * 0.40))
    if _oms_kr_top > 0:
        st.markdown(
            f"<div style='background:#f8fafc;border:1px solid #cbd5e1;border-radius:4px;padding:4px 10px;font-size:0.78rem;color:#0f172a;margin-bottom:6px;'>"
            f"<b>Omsättning:</b> {_oms_kr_top:,.0f} kr ({_ant_sys_top:,} system, {_snitt_kup_top:,.2f} kr per kupong) &nbsp;|&nbsp; "
            f"<b>Att dela ut:</b> 7 rätt: {_p7:,} kr &nbsp;•&nbsp; 6 rätt: {_p6:,} kr &nbsp;•&nbsp; 5 rätt: {_p5:,} kr</div>".replace(",", " "),
            unsafe_allow_html=True
        )
    flikar = st.tabs(["Avdelningar", "Översikt", "Enkelrader", "Rankreducering", "Intervallreducering", "Gruppintervall", "Multireducering", "Utgångar", "V6", "Kuponger/Rättning", "Mallverkstad", "Villkorsstatistik", "Databas", "Kategorivillkor"])
    tab_avd, tab_hpt_ov, tab_enkel, tab_rankred, tab_intervall, tab_grupp, tab_multi, tab_utg, tab_v6, tab_kuponger, tab_mallverk, tab_villkor, tab_databas = flikar[:13]

    with tab_avd:
        with st.expander("?? Sj?d?n-trappan & Klasstabeller (V75, V86, GS75, V64, V65, V5, V4)", expanded=False):
            _v_sp = st.selectbox("V?lj spelform att granska", ["V75", "V86", "GS75", "V64", "V65", "V5", "V4"], key="vs_sjoden_sp")
            _p_sj_a = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sjoden_princip_alla_spel.txt")
            _p_kl_a = os.path.join(os.path.dirname(os.path.abspath(__file__)), "omgangs_favorit_klass_tabell.txt")
            if os.path.exists(_p_sj_a):
                _sj_txt = open(_p_sj_a, "r", encoding="utf-8").read()
                _delar_sj = _sj_txt.split("SPELFORM: ")
                _vald_del = next((d for d in _delar_sj[1:] if d.startswith(_v_sp + " ")), "")
                if _vald_del:
                    st.markdown(f"**Systemkonstruktion & Favorittrappa f?r {_v_sp}**")
                    st.code("SPELFORM: " + _vald_del.split("=== EXAKT")[0].strip(), language="text")
                if "=== EXAKT FORDELNING" in _sj_txt:
                    st.markdown("**Favorit- och skr?llf?rdelning (0A?8A) alla spelformer**")
                    st.code("=== EXAKT FORDELNING" + _sj_txt.split("=== EXAKT FORDELNING", 1)[1].strip(), language="text")
            if os.path.exists(_p_kl_a):
                _kl_rader = [r for r in open(_p_kl_a, "r", encoding="utf-8").read().splitlines() if r.startswith(f"{_v_sp}|")]
                if _kl_rader:
                    st.markdown(f"**Omg?ngsfavorit #1?#7 per Klass, Startmetod & Distans ({_v_sp})**")
                    st.code(chr(10).join(_kl_rader[:120]), language="text")
        avd_knappar = st.columns(len(lopp_lista), gap="small")
        vald_avd_nr = st.session_state.setdefault(f"aktiv_avd_{gid}", 1)
        for idx_b, l_b in enumerate(lopp_lista):
            avd_b = l_b["avd"]
            cnt_b = len(st.session_state[f"sel_v3_{gid}_{avd_b}"])
            if avd_knappar[idx_b].button(f"{speltyp}-{avd_b} ({cnt_b})", key=f"avd_tab_{gid}_{avd_b}", type="primary" if vald_avd_nr == avd_b else "secondary", use_container_width=True):
                st.session_state[f"aktiv_avd_{gid}"] = avd_b
                st.rerun()

        lopp_a = lopp_lista[vald_avd_nr - 1]
        st.markdown(f"<div style='background:{_bg_c}; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:0.80rem; margin:4px 0;'>{valt_spel['bana']} {speltyp}-{vald_avd_nr} | {lopp_a.get('klass','')} | {lopp_a.get('distans','')}m {lopp_a.get('startmetod','')} | {lopp_a['namn']}</div>", unsafe_allow_html=True)

        pop_info = st.session_state.get(f"popup_typ_{gid}")
        if pop_info:
            ptyp, pval1, pval2 = pop_info
            with st.container(border=True):
                cp1, cp2 = st.columns([4, 1])
                if cp2.button("✖ Stäng", key=f"cls_pop_{gid}"):
                    st.session_state[f"popup_typ_{gid}"] = None
                    st.rerun()
                if ptyp == "hast" and pval2 in lopp_lista[pval1 - 1]["hastar"]:
                    ph = lopp_lista[pval1 - 1]["hastar"][pval2]
                    cp1.markdown(f"### 🐎 {ph['StartNr']}. {ph['Namn']} • {ph.get('AnalysTaggar','-')}")
                    hid = ph.get("HorseId")
                    h_detalj = hamta_hast_fran_db(hid)
                    raw_h = ph.get("RawHorse", {})
                    stats_h = h_detalj.get("statistics", {}) or raw_h.get("statistics", {}) or {}
                    years_h = stats_h.get("years", {}) or {}
                    life_h = stats_h.get("life", {}) or {}
                    st_rows = []
                    for y_lbl, y_obj in [("2026", years_h.get("2026", {})), ("2025", years_h.get("2025", {})), ("Totalt", life_h)]:
                        if y_obj and y_obj.get("starts"):
                            pl = y_obj.get("placement", {}) or {}
                            st_rows.append(f"| **{y_lbl}** | {y_obj.get('starts',0)} | {pl.get('1',0)}-{pl.get('2',0)}-{pl.get('3',0)} | {int((y_obj.get('earnings',0) or 0)/100):,} kr |".replace(",", " "))
                    if st_rows:
                        st.markdown("\n".join(["| Period | Starter | 1-2-3 | Intjänat |", "| :--- | :---: | :---: | :---: |"] + st_rows))
                    fem_lista = h_detalj.get("results", {}).get("records", []) or h_detalj.get("lastFiveStarts", [])
                    if not fem_lista and hid:
                        try:
                            fem_lista = _cacha_hast_resultat_api(str(hid).split('/')[-1])
                        except Exception: pass
                    if fem_lista:
                        f_tbl = ["| Bana | Datum | Spår | Distans | Start | Klass | Plac | Tid | Odds | Kusk | Intjänat |", "| :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- | :---: |"]
                        for sr in fem_lista[:15]:
                            km_t = sr.get("kmTime", {})
                            tid_s = f"{km_t.get('minutes','')}.{km_t.get('seconds','')},{km_t.get('tenths','')}" if isinstance(km_t, dict) and km_t.get("seconds") else "-"
                            sm_t = "Auto" if sr.get("start", {}).get("startMethod") == "auto" else "Volt"
                            f_tbl.append(f"| {sr.get('track',{}).get('name','-')} | {(sr.get('date') or '-')[:10]} | {sr.get('start',{}).get('postPosition','-')} | {sr.get('start',{}).get('distance','-')} | {sm_t} | {tolka_lopp_klass(sr.get('race',{}).get('name','') or '')} | {sr.get('place','-')} | {tid_s} | {(sr.get('odds',0) or 0)/100:.1f} | {sr.get('start',{}).get('driver',{}).get('lastName','-')} | {int((sr.get('earnings',0) or 0)/100):,} |".replace(",", " "))
                        st.markdown("\n".join(f_tbl))
                elif ptyp in ("kusk", "tranare"):
                    cp1.markdown(f"### 📊 Statistik för {ptyp}: **{pval1}**")
                    conn_kt = sqlite3.connect(db_fil)
                    c_kt = conn_kt.cursor()
                    c_kt.execute("SELECT datum, bana, horse_id, placering, odds FROM hast_starter WHERE kusk LIKE ? ORDER BY datum DESC LIMIT 20", (f"%{pval1.split()[-1]}%",))
                    kt_rows = c_kt.fetchall()
                    conn_kt.close()
                    if kt_rows:
                        v_cnt = sum(1 for r in kt_rows if str(r[3]) == "1")
                        p_cnt = sum(1 for r in kt_rows if str(r[3]) in ("1","2","3"))
                        st.write(f"Senaste {len(kt_rows)} starterna i databasen: **{v_cnt} segrar** ({int(v_cnt/len(kt_rows)*100)}%), **{p_cnt} pallplatser**.")

        v_set_avd = st.session_state[f"sel_v3_{gid}_{vald_avd_nr}"]
        prio_map = st.session_state.setdefault(f"prio_{gid}_{vald_avd_nr}", {})
        res_map = st.session_state.setdefault(f"res_avd_{gid}_{vald_avd_nr}", {})
        egen_rk_map = st.session_state.setdefault(f"egen_rk_{gid}_{vald_avd_nr}", {})
        antal_i_lopp = max(len([x for x in lopp_a["hastar"].values() if not x["Struken"]]), 1)

        kol_vikter = [0.30, 0.72, 1.65, 0.50, 0.40, 0.45, 0.42, 0.54, 0.50, 0.38, 0.85, 0.85, 0.70, 2.50]
        import streamlit.components.v1 as components
        components.html("""<script>
        (function(){
            const doc = window.parent.document;
            const KEY = 'travapp_col_widths_v1';
            let saved = {};
            try { saved = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch(e) {}
            function initResize() {
                const blocks = doc.querySelectorAll('div[data-testid="stHorizontalBlock"]');
                blocks.forEach(blk => {
                    const cols = Array.from(blk.children);
                    if (cols.length !== 14) return;
                    cols.forEach((col, idx) => {
                        if (saved[idx]) {
                            col.style.flex = '0 0 ' + saved[idx] + 'px';
                            col.style.width = saved[idx] + 'px';
                            col.style.minWidth = saved[idx] + 'px';
                            col.style.maxWidth = saved[idx] + 'px';
                        }
                        const hdr = col.querySelector('button') || col.querySelector('.trav-col-hdr');
                        if (!hdr || hdr.dataset.resizerReady) return;
                        hdr.dataset.resizerReady = '1';
                        const grip = doc.createElement('span');
                        grip.title = 'Dra för att ändra kolumnbredd';
                        grip.style.cssText = 'position:absolute;right:0;top:0;width:6px;height:100%;cursor:col-resize;border-right:2px solid #cbd5e1;z-index:20;';
                        hdr.style.position = 'relative';
                        hdr.appendChild(grip);
                        grip.addEventListener('mousedown', function(e) {
                            e.preventDefault();
                            const startX = e.clientX;
                            const startW = col.getBoundingClientRect().width;
                            function onMove(ev) {
                                const nw = Math.max(24, Math.round(startW + (ev.clientX - startX)));
                                saved[idx] = nw;
                                doc.querySelectorAll('div[data-testid="stHorizontalBlock"]').forEach(b2 => {
                                    if (b2.children.length === 14 && b2.children[idx]) {
                                        const c2 = b2.children[idx];
                                        c2.style.flex = '0 0 ' + nw + 'px';
                                        c2.style.width = nw + 'px';
                                        c2.style.minWidth = nw + 'px';
                                        c2.style.maxWidth = nw + 'px';
                                    }
                                });
                            }
                            function onUp() {
                                try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch(e) {}
                                doc.removeEventListener('mousemove', onMove);
                                doc.removeEventListener('mouseup', onUp);
                            }
                            doc.addEventListener('mousemove', onMove);
                            doc.addEventListener('mouseup', onUp);
                        });
                    });
                });
            }
            setTimeout(initResize, 250);
            setTimeout(initResize, 900);
            function fixCardsDom() {}
        })();
        </script>""", height=0)
        sort_col = st.session_state.setdefault(f"sort_col_{gid}", "Nr")
        sort_asc = st.session_state.setdefault(f"sort_asc_{gid}", True)
        hdr_cols = st.columns(kol_vikter, gap="small")
        hdr_namn = ["Nr", "Prio", "Häst", "Streck%", "Odds", "Värde", "Poäng", "Egen rank", "Reserver", "Skor", "Kusk", "Tränare", "Bana/km", "Mönster"]
        for hi, (hc, htxt) in enumerate(zip(hdr_cols, hdr_namn)):
            pil_s = (" ▲" if sort_asc else " ▼") if sort_col == htxt else ""
            if hc.button(f"{htxt}{pil_s}", key=f"hdr_sort_{gid}_{hi}", use_container_width=True):
                if sort_col == htxt:
                    st.session_state[f"sort_asc_{gid}"] = not sort_asc
                else:
                    st.session_state[f"sort_col_{gid}"] = htxt
                    st.session_state[f"sort_asc_{gid}"] = (htxt in ("Nr", "Häst", "Odds", "Poäng", "Egen rank", "Kusk", "Tränare", "Skor", "Bana/km"))
                st.rerun()

        def _sort_key_hast(item_kv):
            nr_k, h_k = item_kv
            if h_k.get("Struken"):
                return (1 if sort_asc else -1, nr_k)
            if sort_col == "Nr": val = nr_k
            elif sort_col == "Prio": val = {"A": 1, "B": 2, "C": 3, "D": 4}.get(prio_map.get(str(nr_k), ""), 9)
            elif sort_col == "Häst": val = h_k.get("Namn", "")
            elif sort_col == "Streck%": val = float(h_k.get("StakeDistributionPercent", 0) or 0)
            elif sort_col == "Odds": val = float(h_k.get("VinnarOdds", 999) or 999)
            elif sort_col == "Värde": val = float(h_k.get("VardeDiff", 0) or 0)
            elif sort_col == "Poäng": val = int(st.session_state.get(f"poang_rk_{gid}_{vald_avd_nr}", {}).get(str(nr_k), h_k.get("StakeShareRank", 99)))
            elif sort_col == "Egen rank": val = int(egen_rk_map.get(str(nr_k), h_k.get("AutoEgenRank", 99)))
            elif sort_col == "Reserver": val = {"1": 1, "2": 2}.get(res_map.get(str(nr_k), ""), 9)
            elif sort_col == "Skor": val = h_k.get("Skor", "")
            elif sort_col == "Kusk": val = h_k.get("Kusk", "")
            elif sort_col == "Tränare": val = h_k.get("Tranare", "")
            elif sort_col == "Bana/km": val = berakna_bana_avstand(h_k.get("HemmaBana", ""), valt_spel["bana"])
            elif sort_col == "Mönster": val = 0 if h_k.get("SpikForslag") else (1 if h_k.get("AnalysTaggar", "-") != "-" else 2)
            else: val = nr_k
            return (0, val)

        for nr, h in sorted(lopp_a["hastar"].items(), key=_sort_key_hast, reverse=(not sort_asc)):
            rc = st.columns(kol_vikter, gap="small")
            ar_vald = nr in v_set_avd
            if rc[0].button(str(nr), key=f"h_btn_{gid}_{vald_avd_nr}_{nr}", type="primary" if ar_vald else "secondary", disabled=h["Struken"], use_container_width=True):
                if ar_vald: v_set_avd.remove(nr)
                else: v_set_avd.add(nr)
                st.rerun()

            p_cols = rc[1].columns(4, gap="small")
            cur_p = prio_map.get(str(nr), "")
            for pi, bl in enumerate(["A", "B", "C", "D"]):
                if p_cols[pi].button(bl, key=f"pr_{gid}_{vald_avd_nr}_{nr}_{bl}", type="primary" if cur_p == bl else "secondary", disabled=h["Struken"]):
                    prio_map[str(nr)] = "" if cur_p == bl else bl
                    st.rerun()

            cur_pop = st.session_state.get(f"popup_typ_{gid}")
            ar_utfald = (cur_pop == ("hast", vald_avd_nr, nr))
            spik_mark = " ★ SPIK" if h.get("SpikForslag") else ""
            if h.get("SpikForslag"):
                st.markdown(f"<style>div[class*='st-key-hn_btn_{gid}_{vald_avd_nr}_{nr}'] button {{ color: #15803d !important; font-style: italic !important; font-weight: 700 !important; }}</style>", unsafe_allow_html=True)
            if rc[2].button(f"{'▼ ' if ar_utfald else '▶ '}{h['Namn']}{spik_mark}", key=f"hn_btn_{gid}_{vald_avd_nr}_{nr}", disabled=h["Struken"], use_container_width=True):
                st.session_state[f"popup_typ_{gid}"] = None if ar_utfald else ("hast", vald_avd_nr, nr)
                st.rerun()

            c_base = "font-size:0.76rem; line-height:32px; height:32px; overflow:hidden; white-space:nowrap; display:flex; align-items:center;"
            rc[3].markdown(f"<div style='{c_base}'>{h['StakeDistributionPercent']:.1f}%</div>", unsafe_allow_html=True)
            rc[4].markdown(f"<div style='{c_base}'>{h['VinnarOdds']:.1f}</div>", unsafe_allow_html=True)
            rc[5].markdown(f"<div style='{c_base}'>{h.get('VardeDiff',0):+.1f}% <span style='color:#0284c7;font-size:0.68rem;'>({h.get('StreckTrend',0):+.1f}%)</span></div>", unsafe_allow_html=True)

            poang_map = st.session_state.setdefault(f"poang_rk_{gid}_{vald_avd_nr}", {})
            cur_p_v = int(poang_map.get(str(nr), min(int(h["StakeShareRank"]), antal_i_lopp)))
            poang_map[str(nr)] = int(rc[6].number_input("Pg", min_value=1, max_value=max(antal_i_lopp, 1), value=min(max(cur_p_v, 1), max(antal_i_lopp, 1)), step=1, key=f"pg_ni_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"]))

            cur_v = int(egen_rk_map.get(str(nr), min(int(h.get("AutoEgenRank", h["StakeShareRank"])), antal_i_lopp)))
            ny_v = int(rc[7].number_input("Er", min_value=1, max_value=max(antal_i_lopp, 1), value=min(max(cur_v, 1), max(antal_i_lopp, 1)), step=1, key=f"rk_ni_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"]))
            egen_rk_map[str(nr)] = ny_v; h["RankOwn"] = ny_v

            r_btns = rc[8].columns(2, gap="small")
            cur_r = res_map.get(str(nr), "")
            for ri, rlbl in enumerate(["1", "2"]):
                if r_btns[ri].button(rlbl, key=f"rs_{gid}_{vald_avd_nr}_{nr}_{rlbl}", type="primary" if cur_r == rlbl else "secondary", disabled=h["Struken"]):
                    res_map[str(nr)] = "" if cur_r == rlbl else rlbl
                    st.rerun()

            v_kort = " (Am)" if h.get("Vagn") == "Amerikansk" else ""
            rc[9].markdown(f"<div style='{c_base}'>{h.get('Skor','-')}{v_kort}</div>", unsafe_allow_html=True)
            if rc[10].button(h.get("Kusk", "-"), key=f"ku_btn_{gid}_{vald_avd_nr}_{nr}", use_container_width=True):
                st.session_state[f"popup_typ_{gid}"] = ("kusk", h.get("Kusk", "-"), nr); st.rerun()
            if rc[11].button(h.get("Tranare", "-"), key=f"tr_btn_{gid}_{vald_avd_nr}_{nr}", use_container_width=True):
                st.session_state[f"popup_typ_{gid}"] = ("tranare", h.get("Tranare", "-"), nr); st.rerun()
            rc[12].markdown(f"<div style='{c_base}'>{berakna_bana_avstand(h.get('HemmaBana',''), valt_spel['bana'])}</div>", unsafe_allow_html=True)
            spik_badge = "<span style='color:#15803d;font-style:italic;font-weight:700;'>SPIKFORSLAG • </span>" if h.get("SpikForslag") else ""
            rc[13].markdown(f"<div title='{h.get('AnalysTaggar','-')}' style='font-size:0.71rem; line-height:1.15; min-height:32px; display:block; white-space:normal; word-break:break-word; padding:2px 4px 2px 0;'>{spik_badge}{h.get('AnalysTaggar','-')}</div>", unsafe_allow_html=True)
            if st.session_state.get(f"popup_typ_{gid}") == ("hast", vald_avd_nr, nr):
                with st.container(border=True):
                    st.markdown(f"**🐎 {h['StartNr']}. {h['Namn']}** • {h.get('AnalysTaggar','-')}")
                    hid_i = h.get("HorseId")
                    h_det_i = hamta_hast_fran_db(hid_i)
                    fem_i = h_det_i.get("results", {}).get("records", []) or h_det_i.get("lastFiveStarts", [])
                    if not fem_i and hid_i:
                        try:
                            r_ri = requests.get(f"{API_BASE}/horses/{str(hid_i).split('/')[-1]}/results?limit=15", headers=HEADERS, timeout=6)
                            if r_ri.status_code == 200:
                                r_ji = r_ri.json()
                                fem_i = r_ji if isinstance(r_ji, list) else r_ji.get("records", [])
                        except Exception: pass
                    if fem_i:
                        f_tbl_i = ["| Bana | Datum | Spår | Distans | Start | Klass | Plac | Tid | Odds | Kusk | Intjänat |", "| :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- | :---: |"]
                        for sr_i in fem_i[:10]:
                            km_ti = sr_i.get("kmTime", {})
                            tid_si = f"{km_ti.get('minutes','')}.{km_ti.get('seconds','')},{km_ti.get('tenths','')}" if isinstance(km_ti, dict) and km_ti.get("seconds") else "-"
                            sm_ti = "Auto" if sr_i.get("start", {}).get("startMethod") == "auto" else "Volt"
                            f_tbl_i.append(f"| {sr_i.get('track',{}).get('name','-')} | {(sr_i.get('date') or '-')[:10]} | {sr_i.get('start',{}).get('postPosition','-')} | {sr_i.get('start',{}).get('distance','-')} | {sm_ti} | {tolka_lopp_klass(sr_i.get('race',{}).get('name','') or '')} | {sr_i.get('place','-')} | {tid_si} | {(sr_i.get('odds',0) or 0)/100:.1f} | {sr_i.get('start',{}).get('driver',{}).get('lastName','-')} | {int((sr_i.get('earnings',0) or 0)/100):,} |".replace(",", " "))
                        st.markdown("\n".join(f_tbl_i))

    with tab_rankred:
        c_rr_top1, c_rr_top2, c_rr_top3 = st.columns([1.2, 1.8, 1.0], gap="small")
        anv_rr_mall = c_rr_top1.checkbox("Använd rankvariabelreducering", value=True, key=f"use_rr_{gid}")
        rr_lista = st.session_state.setdefault(f"rr_list_{gid}", [])
        rr_summor = st.session_state.setdefault(f"rr_sum_{gid}", [])

        alla_mall_filer = [p for p in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))) if not os.path.basename(p).endswith(".json")]
        if alla_mall_filer:
            vald_rr_mall = c_rr_top2.selectbox("Välj mall", [os.path.basename(p) for p in alla_mall_filer], key=f"rr_mall_sel_{gid}", label_visibility="collapsed")
            if c_rr_top3.button("📂 Ladda in mallregler", key=f"rr_ld_btn_{gid}", use_container_width=True):
                gr_m, sr_m = las_alla_mallregler_komplett(os.path.join(mall_mapp, vald_rr_mall))
                rr_lista.extend(gr_m); rr_summor.extend(sr_m); st.rerun()

        c_rr_b1, c_rr_b2 = st.columns([1.2, 3.0], gap="small")
        if c_rr_b1.button("➕ Ny gruppregel", key=f"rr_new_btn_{gid}", use_container_width=True):
            rr_lista.append({"aktiv": True, "falt": "StakeShareRank", "min": 1.0, "max": 3.0, "vinnare": {1, 2}, "lopp": set(range(1, len(lopp_lista)+1)), "namn": "Ny rankregel"})
            st.rerun()
        with c_rr_b2.expander("📤 Ladda upp ny mallfil (.hptrsm / .hptrvm / .hptgim)"):
            nya_mf = st.file_uploader("Välj mallar", type=["hptgim", "hptrsm", "hptrvm", "xml"], accept_multiple_files=True, key="up_m_all")
            if nya_mf:
                # Automatisk tolkning av ATG-kvittobilder (PNG/JPG) om s?dana laddats upp
                _bild_filer = [uf for uf in (uppladdade_filer if "uppladdade_filer" in locals() and uppladdade_filer else []) if str(getattr(uf, "name", "")).lower().endswith((".png", ".jpg", ".jpeg"))]
                if _bild_filer:
                    st.info("?? Bild p? ATG-kvitto uppladdad! Klistra in eller justera h?stnumren per avdelning nedan f?r direkt live-r?ttning:")
                for mf in nya_mf: open(os.path.join(mall_mapp, mf.name), "wb").write(mf.getbuffer())
                st.success("Mallar sparade!")

        HPT_SV_NAMN = {
            "StakeShareRank": "Spelarnas rank: Insatsf\u00f6rdelning", "StakeDistributionShare": "Spelarnas rank: Insatsf\u00f6rdelning",
            "VinnarOddsRank": "Spelarnas rank: Vinnarodds", "RankATG": "\u00d6vrigt: ATG-rank", "RankMean": "\u00d6vrigt: Snittrank",
            "RankOwn": "\u00d6vrigt: Egen rank", "StartNr": "\u00d6vrigt: Sp\u00e5rrank", "StartPoang": "\u00d6vrigt: Po\u00e4ng",
            "Streckbarhet": "Spelarnas rank: Streckbarhet", "RecordTime": "Rekord: Aktuell distans", "RecordWeighedTotal": "Rekord: V\u00e4gt totalt",
            "RecordWeighedLast5": "Rekord: V\u00e4gt senaste 5", "RecordWeighedLast3": "Rekord: V\u00e4gt senaste 3",
            "TotalEarnings": "Intj\u00e4nat: Totalt", "TotalEarningsMean": "Intj\u00e4nat: Snitt totalt", "EarningsMeanThisYear": "Intj\u00e4nat: Snitt i \u00e5r",
            "EarningsMeanLast5": "Intj\u00e4nat: Snitt senaste 5", "EarningsMeanLast3": "Intj\u00e4nat: Snitt senaste 3",
            "MeanPlaceLast5": "Placering: Snitt senaste 5", "MeanPlaceLast3": "Placering: Snitt senaste 3",
            "PercentFirstPlaceTotal": "Placering: Andel totalt", "PercentTop3Total": "Plats: Andel totalt",
            "StakeDistributionPercent": "Insatsf\u00f6rdelning (%)", "VinnarOdds": "Vinnarodds", "IntjanatKr": "Intj\u00e4nat (kr)"
        }
        RR_FALT = ["StakeShareRank", "VinnarOddsRank", "RankATG", "RankOwn", "StartNr", "StartPoang", "Streckbarhet", "RecordTime", "RecordWeighedTotal", "TotalEarningsMean", "PercentFirstPlaceTotal", "PercentTop3Total"]
        for irr, rreg in enumerate(list(rr_lista)):
            rc_r = st.columns([0.35, 1.4, 2.2, 0.7, 0.7, 1.8, 0.75, 0.55], gap="small")
            rreg["aktiv"] = rc_r[0].checkbox("A", value=rreg.get("aktiv", True), key=f"rrr_akt_{gid}_{irr}", label_visibility="collapsed")
            cur_rf = rreg["falt"] if rreg["falt"] in RR_FALT else RR_FALT[0]
            rreg["falt"] = rc_r[1].selectbox("Fält", RR_FALT, index=RR_FALT.index(cur_rf), format_func=lambda x: _HPT_ALLA_SV.get(x, x), key=f"rrr_fl_{gid}_{irr}", label_visibility="collapsed")
            vw_c = rc_r[2].columns(len(lopp_lista) + 1, gap="small")
            for wi in range(len(lopp_lista) + 1):
                ar_w = wi in rreg["vinnare"]
                if vw_c[wi].button(str(wi), key=f"rrr_w_{gid}_{irr}_{wi}", type="primary" if ar_w else "secondary"):
                    if ar_w: rreg["vinnare"].remove(wi)
                    else: rreg["vinnare"].add(wi)
                    st.rerun()
            rreg["min"] = rc_r[3].number_input("Min", value=float(rreg["min"]), key=f"rrr_mn_{gid}_{irr}", label_visibility="collapsed")
            rreg["max"] = rc_r[4].number_input("Max", value=float(rreg["max"]), key=f"rrr_mx_{gid}_{irr}", label_visibility="collapsed")
            lps = rreg.setdefault("lopp", set(range(1, len(lopp_lista) + 1)))
            lpc = rc_r[5].columns(len(lopp_lista), gap="small")
            for li in range(1, len(lopp_lista) + 1):
                ar_l = li in lps
                if lpc[li - 1].button(str(li), key=f"rrr_lp_{gid}_{irr}_{li}", type="primary" if ar_l else "secondary"):
                    if ar_l: lps.remove(li)
                    else: lps.add(li)
                    st.rerun()
            if rc_r[6].button("Hästar", key=f"rrr_vh_{gid}_{irr}", use_container_width=True): st.session_state[f"rr_show_h_{gid}"] = irr
            if rc_r[7].button("?", key=f"rrr_del_{gid}_{irr}", use_container_width=True): rr_lista.pop(irr); st.rerun()
            rreg["namn"] = f"{rreg['falt']} [{rreg['min']}–{rreg['max']}] -> {sorted(list(rreg['vinnare']))}"

        if st.session_state.get(f"rr_show_h_{gid}") is not None and st.session_state[f"rr_show_h_{gid}"] < len(rr_lista):
            rv_h = rr_lista[st.session_state[f"rr_show_h_{gid}"]]
            st.info(f"**Hästar som träffar rankregeln {rv_h['namn']}:**")
            for lv in lopp_lista:
                if lv["avd"] in rv_h.get("lopp", set(range(1, len(lopp_lista)+1))):
                    tr = [f"{nr} {h['Namn']}" for nr, h in sorted(lv["hastar"].items()) if not h["Struken"] and rv_h["min"] <= h.get(rv_h["falt"], 0) <= rv_h["max"]]
                    st.write(f"• **{speltyp}-{lv['avd']}**: {', '.join(tr) if tr else 'Inga'}")

    with tab_intervall:
        _kalib_f_iv = os.path.join(bas_mapp, "hpt_intervall_kalib.json")
        _kalib_d_iv = _cacha_json_fil(_kalib_f_iv, os.path.getmtime(_kalib_f_iv) if os.path.exists(_kalib_f_iv) else 0) if os.path.exists(_kalib_f_iv) else {}
        if st.button("⚡ Ladda 10-års-kalibrerade normalintervall (Intervallreducering)", type="primary", key=f"btn_ld_iv10_{gid}"):
            _iv_map_k = {
                "StakeDistributionPercent": "Insatsfördelningssumma",
                "StartNr": "Spårsumma",
                "RankATG": "ATG-ranksumma",
                "RankOwn": "Summa egen rank",
                "VinnarOdds": "Oddssumma"
            }
            for _fld_k, _namn_k in _iv_map_k.items():
                _pair = _kalib_d_iv.get("intervall", {}).get(_namn_k)
                if _pair and len(_pair) == 2:
                    st.session_state[f"int_on_{gid}_{_fld_k}"] = True
                    st.session_state[f"int_mn_{gid}_{_fld_k}"] = float(_pair[0])
                    st.session_state[f"int_mx_{gid}_{_fld_k}"] = float(_pair[1])
            _rv_pair = _kalib_d_iv.get("intervall", {}).get("Radvärde")
            if _rv_pair and len(_rv_pair) == 2:
                st.session_state.setdefault(f"hpt_intv_cfg_{gid}", {})["Radvärde"] = {"aktiv": True, "min": int(_rv_pair[0]), "max": int(_rv_pair[1])}
                st.session_state[f"red_intv_{gid}"] = True
            st.rerun()
        int_krav = {}
        for lbl, fld, d_mn, d_mx in [("Insatsfördelningssumma (%)", "StakeDistributionPercent", 0.0, 700.0), ("Spårsumma", "StartNr", 0.0, 105.0), ("ATG-ranksumma", "RankATG", 0.0, 105.0), ("Summa Egen rank", "RankOwn", 0.0, 105.0), ("Summa Poäng", "StartPoang", 0.0, 30000.0), ("Oddssumma", "VinnarOdds", 0.0, 7000.0)]:
            c1, c2, c3 = st.columns([2, 1, 1])
            if c1.checkbox(lbl, key=f"int_on_{gid}_{fld}"):
                int_krav[fld] = (c2.number_input("Min", value=d_mn, key=f"int_mn_{gid}_{fld}"), c3.number_input("Max", value=d_mx, key=f"int_mx_{gid}_{fld}"))

    with tab_grupp:
        egna_gi = st.session_state.setdefault(f"gi_list_{gid}", [])
        cg_top1, cg_top2, cg_top3 = st.columns([1.2, 1.8, 1.0], gap="small")
        if cg_top1.button("➕ Ny regel", key=f"gi_new_{gid}", use_container_width=True):
            egna_gi.append({"aktiv": True, "falt": "RankATG", "min": 1.0, "max": 3.0, "vinnare": {1, 2}, "lopp": set(range(1, len(lopp_lista)+1)), "namn": "Ny gruppregel"})
            st.rerun()
        gim_filer = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(mall_mapp, "*.hptgim")))]
        if gim_filer:
            val_gim = cg_top2.selectbox("Ladda in alla regler från mall", gim_filer, key=f"gim_ld_sel_{gid}", label_visibility="collapsed")
            if cg_top3.button("📂 Ladda mallregler", key=f"gim_ld_btn_{gid}", use_container_width=True):
                gr_in, _ = las_alla_mallregler_komplett(os.path.join(mall_mapp, val_gim))
                egna_gi.extend(gr_in); st.rerun()

        HPT_SV_GRP = {
            "StakeShareRank": "Spelarnas rank: Insatsf\u00f6rdelning",
            "StakeDistributionShare": "Spelarnas rank: Insatsf\u00f6rdelning",
            "VinnarOddsRank": "Spelarnas rank: Vinnarodds",
            "StartNr": "Startnummer", "RankATG": "ATG-rank", "StakeDistributionPercent": "Insatsf\u00f6rdelning (%)",
            "VinnarOdds": "Vinnarodds", "StartPoang": "Po\u00e4ng", "RankOwn": "Egen rank",
            "Streckbarhet": "Streckbarhet", "PercentFirstPlaceTotal": "Placering: Andel totalt",
            "PercentTop3Total": "Plats: Andel totalt", "RecordTime": "Rekord: Aktuell distans",
            "RecordWeighedTotal": "Rekord: V\u00e4gt totalt", "TotalEarningsMean": "Intj\u00e4nat: Snitt totalt",
            "TotalEarnings": "Intj\u00e4nat: Totalt", "IntjanatKr": "Intj\u00e4nat: Totalt"
        }
        FALT_VAL = ["StakeShareRank", "VinnarOddsRank", "StartNr", "RankATG", "StakeDistributionPercent", "VinnarOdds", "StartPoang", "RankOwn", "Streckbarhet", "PercentFirstPlaceTotal", "PercentTop3Total", "RecordTime", "IntjanatKr"]
        for ig, rg in enumerate(list(egna_gi)):
            rc_g = st.columns([0.35, 1.4, 2.2, 0.7, 0.7, 1.8, 0.75, 0.55], gap="small")
            rg["aktiv"] = rc_g[0].checkbox("A", value=rg.get("aktiv", True), key=f"gi_akt_{gid}_{ig}", label_visibility="collapsed")
            cur_f = rg["falt"] if rg["falt"] in FALT_VAL else FALT_VAL[0]
            rg["falt"] = rc_g[1].selectbox("Fält", FALT_VAL, index=FALT_VAL.index(cur_f), format_func=lambda x: _HPT_ALLA_SV.get(x, x), key=f"gi_fl_{gid}_{ig}", label_visibility="collapsed")
            vw_cols = rc_g[2].columns(len(lopp_lista) + 1, gap="small")
            for w_i in range(len(lopp_lista) + 1):
                ar_w = w_i in rg["vinnare"]
                if vw_cols[w_i].button(str(w_i), key=f"gi_w_{gid}_{ig}_{w_i}", type="primary" if ar_w else "secondary"):
                    if ar_w: rg["vinnare"].remove(w_i)
                    else: rg["vinnare"].add(w_i)
                    st.rerun()
            rg["min"] = rc_g[3].number_input("Min", value=float(rg["min"]), key=f"gi_mn_{gid}_{ig}", label_visibility="collapsed")
            rg["max"] = rc_g[4].number_input("Max", value=float(rg["max"]), key=f"gi_mx_{gid}_{ig}", label_visibility="collapsed")
            lp_set = rg.setdefault("lopp", set(range(1, len(lopp_lista) + 1)))
            lp_cols = rc_g[5].columns(len(lopp_lista), gap="small")
            for l_i in range(1, len(lopp_lista) + 1):
                ar_lp = l_i in lp_set
                if lp_cols[l_i - 1].button(str(l_i), key=f"gi_lp_{gid}_{ig}_{l_i}", type="primary" if ar_lp else "secondary"):
                    if ar_lp: lp_set.remove(l_i)
                    else: lp_set.add(l_i)
                    st.rerun()
            if rc_g[6].button("Hästar", key=f"gi_vh_{gid}_{ig}", use_container_width=True): st.session_state[f"gi_show_h_{gid}"] = ig
            if rc_g[7].button("?", key=f"gi_del_{gid}_{ig}", use_container_width=True): egna_gi.pop(ig); st.rerun()
            rg["namn"] = f"{rg['falt']} [{rg['min']}–{rg['max']}] -> {sorted(list(rg['vinnare']))}"

        if st.session_state.get(f"gi_show_h_{gid}") is not None and st.session_state[f"gi_show_h_{gid}"] < len(egna_gi):
            r_vis = egna_gi[st.session_state[f"gi_show_h_{gid}"]]
            st.info(f"**Hästar som träffar regeln {r_vis['namn']}:**")
            for l_v in lopp_lista:
                if l_v["avd"] in r_vis.get("lopp", set(range(1, len(lopp_lista)+1))):
                    traff = [f"{nr} {h['Namn']}" for nr, h in sorted(l_v["hastar"].items()) if not h["Struken"] and r_vis["min"] <= h.get(r_vis["falt"], 0) <= r_vis["max"]]
                    st.write(f"• **{speltyp}-{l_v['avd']}**: {', '.join(traff) if traff else 'Inga'}")

    with tab_multi:
        anv_multi = st.checkbox("Aktivera Multi-ABCD", value=False, key=f"use_mabcd_{gid}")

    with tab_utg:
        anvand_utg = st.checkbox("Aktivera utgångskrav", value=False, key=f"use_utg_{gid}")
        utg_val = {}
        for lopp in lopp_lista:
            vu = st.multiselect(f"Utgång {speltyp}-{lopp['avd']}", [nr for nr, h in sorted(lopp["hastar"].items()) if not h["Struken"]], placeholder="Välj hästar...", key=f"utg_ms_{gid}_{lopp['avd']}")
            if vu: utg_val[lopp["avd"]] = set(vu)
        cu1, cu2 = st.columns(2)
        min_utg, max_utg = cu1.number_input("Min utgång", 0, len(lopp_lista), 1, key=f"min_u_{gid}"), cu2.number_input("Max utgång", 0, len(lopp_lista), len(lopp_lista), key=f"max_u_{gid}")

    with tab_mallverk:
        st.info("Använd Prio (A/B/C/D), Reserver (1/2) och Poäng direkt i startlistan under **Avdelningar**.")

    with tab_v6:
        st.info("**V6 / V8** innebär att du avstår utdelning på 5 och 6 rätt och i stället får **2,5 gånger pengarna** vid alla rätt. **Flerbong** multiplicerar insatsen och vinsten 1–50 gånger.")
        cv6_1, cv6_2 = st.columns(2)
        spela_endast_v6 = cv6_1.checkbox("Spela V6 / Endast alla rätt (2,5x utdelning vid alla rätt)", value=False, key=f"v6_only_{gid}")
        flerbong_mult = cv6_2.number_input("Flerbong (antal gånger systemet spelas)", 1, 50, 1, key=f"fb_mult_{gid}")
    st.divider()
    _bygg_vin = {}
    for _bi_r, _brc in enumerate(raw_races, start=1):
        _bvn = next((int(s["number"]) for s in _brc.get("starts", []) if str((s.get("result") or {}).get("place", "")) == "1"), None)
        if _bvn is not None: _bygg_vin[_bi_r] = _bvn
    if _bygg_vin:
        _b_ratt = sum(1 for _ba, _bvn in _bygg_vin.items() if _bvn in st.session_state.get(f"sel_v3_{gid}_{_ba}", set()))
        _b_utd_m = _cacha_atg_utdelning(gid, speltyp)
        _b_utd_s = ""
        if _b_utd_m:
            _bnl = len(lopp_lista)
            _bur = [f"{_brkn} r\u00e4tt: {int(_b_utd_m.get(_brkn, 0)):,} kr".replace(",", " ") for _brkn in (_bnl, _bnl - 1, _bnl - 2)]
            _b_utd_s = "  |  \U0001f4b0 **Utdelning:** " + " \u2022 ".join(_bur)
        st.info(f"\U0001f3c1 **Live-r\u00e4ttning i Bygg system:** **{_b_ratt} r\u00e4tt** av {len(_bygg_vin)} avgjorda lopp (av {len(lopp_lista)}){_b_utd_s}")
    if speltyp in ("V75", "V85") and len(lopp_lista) == 7:
        _rek_m75, _rek_txt75 = analysera_basta_spelmetod(lopp_lista, speltyp, bool(valt_spel.get("jackpot") or float(((spel_json.get("pools") or {}).get(speltyp) or {}).get("jackpot") or 0) > 0 or float(((spel_json.get("pools") or {}).get(speltyp) or {}).get("turnover") or 0) > 450000000))
        st.info(f"\U0001f9ed **Rekommenderad spelmetod:** {_rek_txt75}")
        _v75_mallar = [os.path.basename(_mp) for _mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))) if os.path.basename(_mp).lower().startswith("v75") and "30k" in os.path.basename(_mp).lower() and "kopia" not in os.path.basename(_mp).lower() and not os.path.basename(_mp).endswith(".json")]
        _kc1, _kc2, _kc3_b, _kc3, _kc4 = st.columns([1.20, 1.20, 0.50, 1.20, 1.05])
        _fav_belopp = _kc3_b.number_input("Belopp (kr)", min_value=20, max_value=5000, value=100, step=10, key=f"fav_belopp_{gid}", label_visibility="collapsed")
        _b_gar_kr = max(100, int(_fav_belopp))
        if _kc1.button(f"{'\u2b50 ' if _rek_m75=='garanti_100' else '\U0001f48e '}V75 {_b_gar_kr} kr (30K-mall + Garanti)", key=f"btn_v75_100_gar_{gid}", type=("primary" if _rek_m75=="garanti_100" else "secondary"), use_container_width=True):
            for _mn_v in _v75_mallar: st.session_state[f"chk_m_{_mn_v}"] = True
            _val_m = berakna_v75_system(lopp_lista, "garanti_100")
            for _l_v in lopp_lista: st.session_state[f"sel_v3_{gid}_{_l_v['avd']}"] = set(_val_m.get(int(_l_v["avd"]), set()))
            st.session_state[f"r_gar1_{gid}"] = True; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = False
            st.session_state[f"mal_i_{gid}"] = float(_b_gar_kr); st.session_state[f"r_mi_{gid}"] = True
            st.session_state[f"auto_b_{gid}"] = True
            _cur_f = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
            _vnr = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
            st.session_state[f"export_ver_cnt_{gid}"] = _vnr
            st.session_state[f"fn_xml_{gid}"] = f"{_cur_f}_ver{_vnr}_{datetime.now().strftime('%H%M')}"
            st.rerun()
        if _kc2.button(f"{'\u2b50 ' if _rek_m75=='stor' else '\U0001f680 '}V75 750 kr Storram (30K-mall, utan garanti)", key=f"btn_v75_750_stor_{gid}", type=("primary" if _rek_m75=="stor" else "secondary"), use_container_width=True):
            for _mn_v in _v75_mallar: st.session_state[f"chk_m_{_mn_v}"] = True
            _val_m = berakna_v75_system(lopp_lista, "stor_750")
            for _l_v in lopp_lista: st.session_state[f"sel_v3_{gid}_{_l_v['avd']}"] = set(_val_m.get(int(_l_v["avd"]), set()))
            st.session_state[f"r_gar1_{gid}"] = False; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = False
            st.session_state[f"mal_i_{gid}"] = 750.0; st.session_state[f"r_mi_{gid}"] = True
            st.session_state[f"auto_b_{gid}"] = True
            _cur_f = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
            _vnr = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
            st.session_state[f"export_ver_cnt_{gid}"] = _vnr
            st.session_state[f"fn_xml_{gid}"] = f"{_cur_f}_ver{_vnr}_{datetime.now().strftime('%H%M')}"
            st.rerun()
        if _kc3.button(f"{'\u2b50 ' if _rek_m75=='favorit_billig' else '\u26a1 '}V75 Favoritomg\u00e5ng ({int(_fav_belopp)} kr \u2022 10K-filter)", key=f"btn_v75_fav_{gid}", type=("primary" if _rek_m75=="favorit_billig" else "secondary"), use_container_width=True):
            for _mn_v in _v75_mallar: st.session_state[f"chk_m_{_mn_v}"] = False
            _val_m = berakna_v75_system(lopp_lista, "favorit_billig")
            for _l_v in lopp_lista: st.session_state[f"sel_v3_{gid}_{_l_v['avd']}"] = set(_val_m.get(int(_l_v["avd"]), set()))
            st.session_state[f"r_gar1_{gid}"] = False; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = True
            st.session_state[f"mal_i_{gid}"] = float(_fav_belopp); st.session_state[f"r_mi_{gid}"] = True
            st.session_state[f"auto_b_{gid}"] = True
            _cur_f = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
            _vnr = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
            st.session_state[f"export_ver_cnt_{gid}"] = _vnr
            st.session_state[f"fn_xml_{gid}"] = f"{_cur_f}_ver{_vnr}_{datetime.now().strftime('%H%M')}"
            st.rerun()
        if _kc4.button("\U0001f4cb V75 Oreducerad (1 vanlig kupong)", key=f"btn_v75_oref_{gid}", use_container_width=True):
            for _mn_v in _v75_mallar: st.session_state[f"chk_m_{_mn_v}"] = False
            _val_m = berakna_v75_system(lopp_lista, f"oreducerad:{float(_fav_belopp)}")
            for _l_v in lopp_lista: st.session_state[f"sel_v3_{gid}_{_l_v['avd']}"] = set(_val_m.get(int(_l_v["avd"]), set()))
            st.session_state[f"r_gar1_{gid}"] = False; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = False; st.session_state[f"r_mi_{gid}"] = False
            st.session_state[f"auto_b_{gid}"] = True
            _cur_f = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
            _vnr = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
            st.session_state[f"export_ver_cnt_{gid}"] = _vnr
            st.session_state[f"fn_xml_{gid}"] = f"{_cur_f}_ver{_vnr}_{datetime.now().strftime('%H%M')}"
            st.rerun()
    if speltyp == "V86" and len(lopp_lista) == 8:
        _rek_m86, _rek_txt86 = analysera_basta_spelmetod(lopp_lista, "V86", bool(valt_spel.get("jackpot") or float(((spel_json.get("pools") or {}).get("V86") or {}).get("jackpot") or 0) > 0))
        st.info(f"\U0001f9ed **Rekommenderad spelmetod:** {_rek_txt86}")
        _m86 = [os.path.basename(_mp) for _mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))) if (os.path.basename(_mp).lower().startswith("mallarv86") or os.path.basename(_mp).lower().startswith("v86")) and "_v75." not in os.path.basename(_mp).lower() and "30k" in os.path.basename(_mp).lower() and "kopia" not in os.path.basename(_mp).lower() and not os.path.basename(_mp).endswith(".json")]
        _vc1, _vc2, _vc3_b, _vc3, _vc4 = st.columns([1.20, 1.20, 0.50, 1.20, 1.05])
        _v86_b = _vc3_b.number_input("V86 Belopp", min_value=20, max_value=5000, value=100, step=10, key=f"v86_b_{gid}", label_visibility="collapsed")
        _b86_gar = max(100, int(_v86_b))
        _b86_val = max(250, int(_v86_b)) if int(_v86_b) == 100 else int(_v86_b)
        for _btn_c, _lbl_b, _md_b, _use_30, _use_10, _use_g, _bel_v, _is_pri in (
            (_vc1, f"{'\u2b50 ' if _rek_m86=='garanti_100' else '\U0001f48e '}V86 {_b86_gar} kr (30K-mall + Garanti)", "garanti_100", True, False, True, float(_b86_gar), _rek_m86=="garanti_100"),
            (_vc2, f"{'\u2b50 ' if _rek_m86=='stor' else '\U0001f680 '}V86 Valfritt ({_b86_val} kr \u2022 30K-mall)", "valfri_30k", True, False, False, float(_b86_val), _rek_m86=="stor"),
            (_vc3, f"{'\u2b50 ' if _rek_m86=='favorit_billig' else '\u26a1 '}V86 Favoritomg\u00e5ng ({int(_v86_b)} kr \u2022 10K-filter)", "favorit_billig", False, True, False, float(_v86_b), _rek_m86=="favorit_billig"),
            (_vc4, "\U0001f4cb V86 Oreducerad (1 vanlig kupong)", f"oreducerad:{float(_v86_b)}", False, False, False, 0.0, False),
        ):
            if _btn_c.button(_lbl_b, key=f"btn86_{_md_b[:6]}_{gid}", type=("primary" if _is_pri else "secondary"), use_container_width=True):
                for _mn in _m86: st.session_state[f"chk_m_{_mn}"] = _use_30
                _vm = berakna_v86_system(lopp_lista, _md_b)
                for _lv in lopp_lista: st.session_state[f"sel_v3_{gid}_{_lv['avd']}"] = set(_vm.get(int(_lv["avd"]), set()))
                st.session_state[f"r_gar1_{gid}"] = _use_g; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = _use_10
                st.session_state[f"mal_i_{gid}"] = (_bel_v if _bel_v > 0 else 100.0); st.session_state[f"r_mi_{gid}"] = (_bel_v > 0)
                st.session_state[f"auto_b_{gid}"] = True
                _cf = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
                _vn = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
                st.session_state[f"export_ver_cnt_{gid}"] = _vn
                st.session_state[f"fn_xml_{gid}"] = f"{_cf}_ver{_vn}_{datetime.now().strftime('%H%M')}"
                st.rerun()
    if speltyp in ("GS75", "V64", "V65", "V5", "V4", "V3") and 3 <= len(lopp_lista) <= 7:
        _rek_mo, _rek_txto = analysera_basta_spelmetod(lopp_lista, speltyp, bool(valt_spel.get("jackpot") or float(((spel_json.get("pools") or {}).get(speltyp) or {}).get("jackpot") or 0) > 0))
        if speltyp in ("V64", "V65"):
            _rek_txto += " **V6-tips:** I favoritomg\u00e5ng ger **V6 (endast 6 r\u00e4tt = 2,5x utdelning)** h\u00f6gst ROI (408%?1327%)!"
        elif speltyp in ("V5", "V4", "V3"):
            _rek_mo = "oreducerad"
            _rek_txto = f"**{speltyp} (medianutdelning {'2 782' if speltyp=='V5' else ('1 442' if speltyp=='V4' else '1 271')} kr):** K\u00f6r kompakt **Oreducerad** kupong utan sn\u00e4va intervallfilter f\u00f6r att beh\u00e5lla 100% av vinnarraderna."
        st.info(f"\U0001f9ed **Rekommenderad spelmetod ({speltyp}):** {_rek_txto}")
        _oc1, _oc2, _oc3_b, _oc3, _oc4 = st.columns([1.20, 1.20, 0.50, 1.20, 1.05])
        _def_bel = 100 if len(lopp_lista) >= 5 else (60 if len(lopp_lista) == 4 else 15)
        _ov_bel = _oc3_b.number_input(f"{speltyp} Belopp", min_value=10, max_value=5000, value=_def_bel, step=5, key=f"ov_b_{speltyp}_{gid}", label_visibility="collapsed")
        # GS75 anvander 25K+-intervall (48.7% >25k), V64/V65/V5/V4 anvander bred normalprofil ("normal") som standard och "hog" vid Jackpot/Skrall!
        _std_iv = "hog" if speltyp == "GS75" else "normal"
        _std_lbl = "25K+-intervall + Garanti" if speltyp == "GS75" else ("Normalintervall + Garanti" if len(lopp_lista) == 6 else "Normalintervall")
        _hog_lbl = "25K+-intervall" if speltyp == "GS75" else ("15K+ Skr\u00e4llintervall" if len(lopp_lista) == 6 else "Bred ram utan garanti")
        for _bc, _blb, _md_o, _iv_t, _ug_o, _is_p in (
            (_oc1, f"{'\u2b50 ' if _rek_mo=='garanti_100' else '\U0001f48e '}{speltyp} {int(_ov_bel)} kr ({_std_lbl})", "garanti", _std_iv, (len(lopp_lista) >= 6), _rek_mo=="garanti_100"),
            (_oc2, f"{'\u2b50 ' if _rek_mo=='stor' else '\U0001f680 '}{speltyp} Valfritt ({int(_ov_bel)} kr \u2022 {_hog_lbl})", "stor", ("hog" if len(lopp_lista) >= 6 else "normal"), False, _rek_mo=="stor"),
            (_oc3, f"{'\u2b50 ' if _rek_mo=='favorit_billig' else '\u26a1 '}{speltyp} Favoritomg\u00e5ng ({int(_ov_bel)} kr)", "favorit", "favorit", False, _rek_mo=="favorit_billig"),
            (_oc4, f"{'\u2b50 ' if _rek_mo=='oreducerad' else '\U0001f4cb '}{speltyp} Oreducerad (1 vanlig kupong)", "oreducerad", "ingen", False, _rek_mo=="oreducerad"),
        ):
            if _bc.button(_blb, key=f"btn_{speltyp}_{_md_o}_{gid}", type=("primary" if _is_p else "secondary"), use_container_width=True):
                _vm_o = berakna_generellt_spel_system(lopp_lista, speltyp, _md_o, float(_ov_bel))
                for _lv in lopp_lista:
                    st.session_state[f"sel_v3_{gid}_{_lv['avd']}"] = set(_vm_o.get(int(_lv["avd"]), set()))
                st.session_state[f"r_gar1_{gid}"] = _ug_o
                st.session_state[f"r_f500_{gid}"] = False; st.session_state[f"r_f30_{gid}"] = False; st.session_state[f"r_f10_{gid}"] = False
                _sum_r, _ = hamta_spel_intervall_regler(speltyp, _iv_t)
                _map_iv = {"SUM_Insats_pct": "StakeDistributionPercent", "SUM_Spar": "StartNr", "SUM_Streckrank": "RankATG", "SUM_Egenrank": "RankOwn", "SUM_Odds": "VinnarOdds"}
                for _fk in _map_iv.values():
                    st.session_state[f"int_on_{gid}_{_fk}"] = False
                if _iv_t != "ingen" and _sum_r:
                    st.session_state[f"r_int_{gid}"] = True
                    for _sk_j, _fk_app in _map_iv.items():
                        if _sk_j in _sum_r and len(_sum_r[_sk_j]) == 2:
                            st.session_state[f"int_on_{gid}_{_fk_app}"] = True
                            st.session_state[f"int_mn_{gid}_{_fk_app}"] = float(_sum_r[_sk_j][0])
                            st.session_state[f"int_mx_{gid}_{_fk_app}"] = float(_sum_r[_sk_j][1])
                else:
                    st.session_state[f"r_int_{gid}"] = False
                st.session_state[f"mal_i_{gid}"] = float(_ov_bel)
                st.session_state[f"r_mi_{gid}"] = (_md_o != "oreducerad")
                st.session_state[f"auto_b_{gid}"] = True
                _cf = re.sub(r"_ver\d+_\d{4}$", "", str(st.session_state.get(f"fn_xml_{gid}", f"{speltyp}_{valt_spel.get('bana', 'ATG')}_{dt_omg_nu}")))
                _vn = int(st.session_state.get(f"export_ver_cnt_{gid}", 0)) + 1
                st.session_state[f"export_ver_cnt_{gid}"] = _vn
                st.session_state[f"fn_xml_{gid}"] = f"{_cf}_ver{_vn}_{datetime.now().strftime('%H%M')}"
                st.rerun()
    with st.expander("\U0001f4d8 Spelguide & Tumregler: Vilken spelmetod ska jag v\u00e4lja?", expanded=False):
        st.markdown("""

| Omg\u00e5ngstyp f\u00f6re start | Rekommenderad knapp | Varf\u00f6r & M\u00e5linsats-tips |
|---|---|---|
| **Normal eller sv\u00e5r omg\u00e5ng** (`0\u20132` fav \u226542% p\u00e5 V75, `0\u20133` p\u00e5 V86) | **\U0001f48e 30K-mall + Garanti** | B\u00e4st avkastning per krona. Skriv in t.ex. `130` i rutan f\u00f6re klick om du vill fylla upp de 94 kr med flerbong upp till 130 kr i st\u00e4llet f\u00f6r Harry! |
| **Jackpot / Multi-jackpot** (spelv\u00e4rd omg\u00e5ng med extra pott) | **\U0001f680 Storram / Valfritt (30K-mall, utan garanti)** | Utan garanti f\u00e5r du med *alla* kombinationer inom `30K+` och tar hem fulla multiplettvinster p\u00e5 7/6/5 r\u00e4tt. |
| **Skiktad favoritomg\u00e5ng** (`\u22653` fav \u226542% p\u00e5 V75, `\u22654` p\u00e5 V86) | **\u26a1 Favoritomg\u00e5ng (10K-filter, utan garanti)** | Utdelningen hamnar oftast p\u00e5 `8 000\u201325 000 kr`. `10K`-filtret l\u00e5ter 2 favoriter sitta och f\u00e5ngar in rader d\u00e4r en mellanskr\u00e4ll lyfter utdelningen \u00f6ver `10 000 kr`. |
        """)
    vk_mode = st.session_state.get(f"vk_mode_{gid}", "Klass- & Startmetodsviktad (rekommenderas)")
    varde_lista = berakna_varde_och_egen_rank(lopp_lista, anvand_total_modell=(vk_mode == "Totalviktad modell"))
    def _lopp_osakerhet(l_obj):
        kl_l = str(l_obj.get("klass", "")).lower()
        nm_l = str(l_obj.get("namn", "")).lower()
        sm_l = str(l_obj.get("startmetod", "")).lower()
        bonus, skal = 0.0, []
        if any(k in kl_l or k in nm_l for k in ["sto", "diamant"]):
            bonus += 2.2; skal.append("Stolopp")
        if "spårtrappa" in kl_l or "spårtrappa" in nm_l:
            bonus += 2.0; skal.append("Spårtrappa")
        if "kallblod" in kl_l or "kallblod" in nm_l:
            bonus += 1.8; skal.append("Kallblod")
        if any(k in kl_l or k in nm_l for k in ["lärling", "ungdom", "bredd", "p21"]):
            bonus += 1.7; skal.append("Lärling/Ungdom")
        if "volt" in sm_l:
            bonus += 0.9; skal.append("Volt")
        if "guld" in kl_l:
            bonus -= 1.8; skal.append("Guld")
        return bonus, (", ".join(skal) if skal else "Normal")

    def _berakna_kandidater():
        k_add, k_rem = [], []
        for _l_t in lopp_lista:
            _avd_t = _l_t["avd"]
            _v_set_t = set(st.session_state.get(f"sel_v3_{gid}_{_avd_t}", set()))
            _er_dict_t = st.session_state.get(f"egen_rk_{gid}_{_avd_t}", {})
            _osak_b, _osak_txt = _lopp_osakerhet(_l_t)
            for _nr_t, _h_t in _l_t["hastar"].items():
                if _h_t.get("Struken"): continue
                _nr_i = int(_nr_t)
                _er_i = int(_er_dict_t.get(str(_nr_i), _h_t.get("AutoEgenRank", 99)))
                _atg_rk = int(_h_t.get("RankATG", 99) or 99)
                _po_f = float(_h_t.get("Varde", _h_t.get("TotalPoang", _h_t.get("VardePoang", 0.0))) or 0.0)
                _st_f = float(_h_t.get("StakeDistributionPercent", 0.0) or 0.0)
                _varde_diff = max(-4.0, min(6.0, (_atg_rk - _er_i) * 0.8))
                _rad_t = {"avd": _avd_t, "nr": _nr_i, "namn": _h_t.get("Namn", ""), "er": _er_i, "atg_rk": _atg_rk, "poang": _po_f, "streck": _st_f, "ant_valda": len(_v_set_t), "osak_txt": _osak_txt}
                if _nr_i not in _v_set_t:
                    _topp2_boost = 15.0 if _er_i <= 2 else (4.0 if _er_i == 3 else 0.0)
                    _spik_skydd = 2.0 if len(_v_set_t) >= 2 else -3.5
                    _add_score = _po_f + _varde_diff + _osak_b + _spik_skydd + _topp2_boost - (_er_i * 0.45)
                    k_add.append((_add_score, _rad_t))
                elif len(_v_set_t) >= 2 and _er_i >= 3:
                    _rem_score = _po_f + _varde_diff + (_osak_b * 0.7) - (_er_i * 0.55) - (len(_v_set_t) * 0.35)
                    k_rem.append((_rem_score, _rad_t))
        k_add.sort(key=lambda x: (-x[0], x[1]["er"]))
        k_rem.sort(key=lambda x: (x[0], -x[1]["er"]))
        return k_add, k_rem

    _kandidater_lagg_till, _kandidater_ta_bort = _berakna_kandidater()
    _smarta_byten = []
    for _sc_a, _it_a in _kandidater_lagg_till[:6]:
        for _sc_r, _it_r in _kandidater_ta_bort[:6]:
            if _it_a["avd"] != _it_r["avd"] and _sc_a > _sc_r:
                _smarta_byten.append((round(_sc_a - _sc_r, 1), _it_a, _it_r))
    _smarta_byten.sort(key=lambda x: -x[0])

    if hasattr(berakna_varde_och_egen_rank, 'clear'): berakna_varde_och_egen_rank.clear()
    berakna_varde_och_egen_rank(lopp_lista)
    _enkelrad_lista = []
    for _l_e in lopp_lista:
        _avd_e = _l_e["avd"]
        _er_d_e = st.session_state.get(f"egen_rk_{gid}_{_avd_e}", {})
        _akt_h_e = [(int(_er_d_e.get(str(_n), _h.get("AutoEgenRank", 99))), int(_n), _h.get("Namn", ""), float(_h.get("StakeDistributionPercent", 0.0) or 0.0)) for _n, _h in _l_e["hastar"].items() if not _h.get("Struken")]
        _akt_h_e.sort(key=lambda x: (x[0], x[1]))
        if _akt_h_e:
            _enkelrad_lista.append((_avd_e, _akt_h_e[0][1], _akt_h_e[0][2], _akt_h_e[0][3]))


    with st.expander("🧭 Systemkompositör & Enkelrad (Valfri målbudget inkl. mallreduceringar)", expanded=True):
        if _enkelrad_lista:
            _er_txt = "  |  ".join(f"**Avd {a}:** {nr} {nm} ({st_p:.0f}%)" for a, nr, nm, st_p in _enkelrad_lista)
            ce1, ce2 = st.columns([3.3, 1.2])
            ce1.info(f"🏆 **Enkelrad (Egen rank #1, oreducerad 1 rad):** {_er_txt}")
            if ce2.button("⚡ Lägg ut Enkelrad", key=f"btn_enkelrad_{gid}", use_container_width=True):
                for a, nr, _, _ in _enkelrad_lista:
                    st.session_state[f"sel_v3_{gid}_{a}"] = {nr}
                st.rerun()

        if st.button("🛡️ Bygg Garanti-ram (~100 kr, max 1 fel • 0 spikar i Volt)", key=f"btn_gar_100_{gid}", use_container_width=True):
            _avd_lista_g = sorted(lopp_lista.keys())
            _n_avd_tot = len(_avd_lista_g)
            _spik_sc_map = {}
            _hl_map = {}
            for _ag in _avd_lista_g:
                _hl_g = [dict(h) for h in lopp_lista[_ag]["hastar"].values() if not h.get("Struken")]
                _hl_g.sort(key=lambda x: int(x.get("AutoRank", 99)))
                _hl_map[_ag] = _hl_g
                if not _hl_g:
                    _spik_sc_map[_ag] = -999.0
                    continue
                _er1 = _hl_g[0]
                _fav = max(_hl_g, key=lambda x: float(x.get("StakeDistributionPercent", 0) or 0))
                _sc_g = float(_er1.get("EgenPoang", 0) or 0)
                if lopp_lista[_ag].get("startmetod", "Auto") == "Volt":
                    _sc_g -= 45.0
                if len(_hl_g) <= 9: _sc_g += 10.0
                elif len(_hl_g) == 10: _sc_g += 5.0
                elif len(_hl_g) >= 12: _sc_g -= 10.0
                _sc_g += float(_er1.get("DiffPct", 0) or 0) * 1.1
                if int(_fav.get("StartNr", 1)) >= 8 or int(_er1.get("StartNr", 1)) >= 8:
                    _sc_g -= 15.0
                _spik_sc_map[_ag] = _sc_g

            _ord_g = sorted(_avd_lista_g, key=lambda a: -_spik_sc_map[a])
            _spik_avd_s3 = _ord_g[0] if _ord_g else None
            for _ag in _avd_lista_g:
                _hl_g = _hl_map[_ag]
                if _ag == _spik_avd_s3 and _hl_g:
                    st.session_state[f"sel_v3_{gid}_{_ag}"] = {int(_hl_g[0]["StartNr"])}
                else:
                    _inom9 = [h for h in _hl_g if int(h.get("StreckRank", 99) or 99) <= 9]
                    _pool_s3 = _inom9 + [h for h in _hl_g if h not in _inom9]
                    _val_g, _ack_p = [], 0.0
                    for _hs in _pool_s3:
                        _val_g.append(_hs)
                        _ack_p += float(_hs.get("OddsPct", _hs.get("StakeDistributionPercent", 0)) or 0)
                        if (_ack_p >= 74.0 and len(_val_g) >= 2) or len(_val_g) >= 6:
                            break
                    st.session_state[f"sel_v3_{gid}_{_ag}"] = {int(x["StartNr"]) for x in _val_g}

            st.session_state[f"r_gar1_{gid}"] = True
            st.session_state[f"r_f30_{gid}"] = True
            st.session_state[f"auto_b_{gid}"] = True
            st.rerun()

        _snabb_vals = list(range(50, 550, 50))
        _sn_cols = st.columns(len(_snabb_vals), gap="small")
        for _si_b, _sv_kr in enumerate(_snabb_vals):
            if _sn_cols[_si_b].button(f"{_sv_kr} kr", key=f"snabb_b_{gid}_{_sv_kr}", use_container_width=True):
                st.session_state[f"mal_budget_{gid}"] = _sv_kr
                st.rerun()
        cb_b0, cb_b1, cb_b1u, cb_b2, cb_b3 = st.columns([0.85, 1.25, 1.25, 1.0, 1.0])
        _mal_kr = cb_b0.number_input("Målbudget (kr)", min_value=1, max_value=100000, value=750, step=25, key=f"mal_budget_{gid}")
        _klick_inkl_mall = cb_b1.button("🎯 Bygg ram mot målbudget (inkl. mallar)", type="primary", key=f"btn_build_budget_{gid}", use_container_width=True)
        _klick_utan_mall = cb_b1u.button("📋 Bygg ram mot målbudget (utan mallar)", key=f"btn_build_budget_nomall_{gid}", use_container_width=True)
        if _klick_inkl_mall or _klick_utan_mall:
            _lopp_for_bas = []
            for _lb in lopp_lista:
                _avd_b = _lb["avd"]
                _akt_b = sorted([(int(_hb.get("AutoEgenRank", 99)), int(_nb), float(_hb.get("SpikStyrka", 0.0) or 0.0)) for _nb, _hb in _lb["hastar"].items() if not _hb.get("Struken")], key=lambda x: (x[0], x[1]))
                if _akt_b:
                    _lopp_for_bas.append((_akt_b[0][2], _avd_b, _akt_b))
            _spik_avd = {x[1] for x in sorted(_lopp_for_bas, key=lambda z: -z[0])[:2]}
            for _, _avd_b, _akt_b in _lopp_for_bas:
                st.session_state[f"egen_rk_{gid}_{_avd_b}"] = {str(nr): rk for rk, nr, _ in _akt_b}
                st.session_state[f"sel_v3_{gid}_{_avd_b}"] = {_akt_b[0][1]} if _avd_b in _spik_avd else {x[1] for x in _akt_b[:3]}
            _oref = max(1, math.prod(max(1, len(st.session_state.get(f"sel_v3_{gid}_{l['avd']}", set()))) for l in lopp_lista))
            _radpris_nu = RADPRIS.get(speltyp, 0.60) * flerbong_mult
            _red_faktor = ((red_antal / max(totalt, 1)) if totalt > 0 and red_antal > 0 else 0.72) if _klick_inkl_mall else 1.0
            if _oref * _radpris_nu * _red_faktor > float(_mal_kr):
                for _ in range(25):
                    _, _k_rem_nu = _berakna_kandidater()
                    if not _k_rem_nu or _oref * _radpris_nu * _red_faktor <= float(_mal_kr): break
                    _w_b = _k_rem_nu[0][1]
                    _s_w = set(st.session_state.get(f"sel_v3_{gid}_{_w_b['avd']}", set()))
                    if len(_s_w) >= 2:
                        _s_w.discard(_w_b["nr"])
                        st.session_state[f"sel_v3_{gid}_{_w_b['avd']}"] = _s_w
                        _oref = max(1, int(_oref * len(_s_w) / (len(_s_w) + 1)))
            else:
                for _ in range(15):
                    _k_add_nu, _ = _berakna_kandidater()
                    if not _k_add_nu: break
                    _hittad = False
                    for _, _c_cand in _k_add_nu[:10]:
                        _s_c = set(st.session_state.get(f"sel_v3_{gid}_{_c_cand['avd']}", set()))
                        _o_c = int(_oref * (len(_s_c) + 1) / max(1, len(_s_c)))
                        if _o_c * _radpris_nu * _red_faktor <= float(_mal_kr):
                            _s_c.add(_c_cand["nr"])
                            st.session_state[f"sel_v3_{gid}_{_c_cand['avd']}"] = _s_c
                            _oref = _o_c
                            _hittad = True
                            break
                    if not _hittad: break
            st.rerun()

        if cb_b2.button("➕ Lägg till #1 bästa häst", key=f"btn_add_best_{gid}", use_container_width=True, disabled=not bool(_kandidater_lagg_till)):
            _best = _kandidater_lagg_till[0][1]
            _cur_v = set(st.session_state.get(f"sel_v3_{gid}_{_best['avd']}", set())); _cur_v.add(_best["nr"])
            st.session_state[f"sel_v3_{gid}_{_best['avd']}"] = _cur_v
            st.rerun()

        if cb_b3.button("➖ Ta bort #1 svagaste häst", key=f"btn_rem_worst_{gid}", use_container_width=True, disabled=not bool(_kandidater_ta_bort)):
            _worst = _kandidater_ta_bort[0][1]
            _cur_v = set(st.session_state.get(f"sel_v3_{gid}_{_worst['avd']}", set())); _cur_v.discard(_worst["nr"])
            st.session_state[f"sel_v3_{gid}_{_worst['avd']}"] = _cur_v
            st.rerun()

        if _smarta_byten:
            st.markdown("**🔄 Smarta kompositionsbyten:**")
            for _b_idx, (_vp, _ia, _ir) in enumerate(_smarta_byten[:3], start=1):
                _bc1, _bc2 = st.columns([3.4, 1.1])
                _bc1.caption(f"**Byte {_b_idx} (+{_vp} p):** ➕ In **Avd {_ia['avd']} nr {_ia['nr']} {_ia['namn']}** (ER #{_ia['er']}, _{_ia['osak_txt']}_) ↔ ➖ Ut **Avd {_ir['avd']} nr {_ir['nr']} {_ir['namn']}** (ER #{_ir['er']}, _{_ir['osak_txt']}_)")
                if _bc2.button(f"🔄 Utför byte {_b_idx}", key=f"btn_swap_{gid}_{_b_idx}_{_ia['avd']}_{_ia['nr']}_{_ir['avd']}_{_ir['nr']}", use_container_width=True):
                    _va = set(st.session_state.get(f"sel_v3_{gid}_{_ia['avd']}", set())); _va.add(_ia["nr"])
                    _vr = set(st.session_state.get(f"sel_v3_{gid}_{_ir['avd']}", set())); _vr.discard(_ir["nr"])
                    st.session_state[f"sel_v3_{gid}_{_ia['avd']}"] = _va
                    st.session_state[f"sel_v3_{gid}_{_ir['avd']}"] = _vr
                    st.rerun()

        st.divider()
        ct1, ct2 = st.columns(2)
        with ct1:
            st.markdown("**➕ Klicka på häst för att LÄGGA TILL:**")
            for _it in [x[1] for x in _kandidater_lagg_till[:7]]:
                if st.button(f"➕ Avd {_it['avd']}: {_it['nr']} {_it['namn']} (ER#{_it['er']} | {_it['streck']:.0f}% | {_it['osak_txt']})", key=f"btn_add_h_{gid}_{_it['avd']}_{_it['nr']}", use_container_width=True):
                    _cv = set(st.session_state.get(f"sel_v3_{gid}_{_it['avd']}", set())); _cv.add(_it["nr"])
                    st.session_state[f"sel_v3_{gid}_{_it['avd']}"] = _cv
                    st.rerun()
        with ct2:
            st.markdown("**➖ Klicka på häst för att TA BORT:**")
            for _it in [x[1] for x in _kandidater_ta_bort[:7]]:
                if st.button(f"➖ Avd {_it['avd']}: {_it['nr']} {_it['namn']} (ER#{_it['er']} | {_it['streck']:.0f}% | {_it['osak_txt']})", key=f"btn_rem_h_{gid}_{_it['avd']}_{_it['nr']}", use_container_width=True):
                    _cv = set(st.session_state.get(f"sel_v3_{gid}_{_it['avd']}", set())); _cv.discard(_it["nr"])
                    st.session_state[f"sel_v3_{gid}_{_it['avd']}"] = _cv
                    st.rerun()


    col_m_ov, col_sys = st.columns([1.35, 1.0], gap="medium")
    col_m_inst, col_m_mall = st.columns([1.0, 1.15], gap="medium")
    with col_m_ov:
        st.markdown("<div class=\'hpt-hdr\'>Översikt</div>", unsafe_allow_html=True)
        valda_hastar = []
        glob_max_nr = max((max(l["hastar"].keys()) for l in lopp_lista if l["hastar"]), default=15)
        for lopp in lopp_lista:
            avd, h_dict = lopp["avd"], lopp["hastar"]
            max_nr = max(h_dict.keys()) if h_dict else 12
            v_set = st.session_state[f"sel_v3_{gid}_{avd}"]
            ar_l = st.session_state.setdefault(f"las_{gid}_{avd}", False)
            row_c = st.columns([0.65] + [0.14]*glob_max_nr + [0.25, 0.48], gap="small")
            row_c[0].markdown(f"<div style='font-weight:700; font-size:0.74rem; padding-top:2px;'>{speltyp}-{avd}</div>", unsafe_allow_html=True)
            for idx_n in range(1, max_nr + 1):
                if idx_n not in h_dict or h_dict[idx_n]["Struken"]:
                    row_c[idx_n].button(str(idx_n), key=f"mini_b_{gid}_{avd}_{idx_n}", disabled=True)
                elif row_c[idx_n].button(str(idx_n), key=f"mini_b_{gid}_{avd}_{idx_n}", type="primary" if idx_n in v_set else "secondary", disabled=ar_l):
                    if idx_n in v_set: v_set.remove(idx_n)
                    else: v_set.add(idx_n)
                    st.rerun()
            v_set.intersection_update({nr for nr, h in h_dict.items() if not h["Struken"]})
            row_c[-2].markdown(f"<div style='font-weight:700; font-size:0.75rem; text-align:center; padding-top:2px;'>{len(v_set)}</div>", unsafe_allow_html=True)
            if row_c[-1].button("Lås", key=f"mini_l_{gid}_{avd}", type="primary" if ar_l else "secondary"):
                st.session_state[f"las_{gid}_{avd}"] = not ar_l
                st.rerun()
            valda_hastar.append([h_dict[nr] for nr in sorted(v_set) if nr in h_dict])
        senaste_data["schema_v"] = "tom_default_v3"; senaste_data["valt_spel_namn"], senaste_data["gid"] = valt_spel_namn, gid
        senaste_data.setdefault("spel_val", {})[gid] = {str(l["avd"]): sorted(list(st.session_state[f"sel_v3_{gid}_{l['avd']}"])) for l in lopp_lista}
        spara_senaste_state(senaste_data)

    with col_m_inst:
        st.markdown("<div class=\'hpt-hdr\'>Inställningar</div>", unsafe_allow_html=True)
        ci1, ci2 = st.columns([1.4, 1.0], gap="small")
        ci1.markdown(f"<span style='font-size:0.75rem;'>Uppdatering ({uppdaterad_tid})</span>", unsafe_allow_html=True)
        if ci2.button("Uppdatera", key=f"inst_upd_{gid}", use_container_width=True):
            st.cache_data.clear(); st.rerun()
        res_mode = st.selectbox("Reserver", ["Egna reserver + ATG turordning", "Ingen (ATGs turordning)"], key=f"res_md_{gid}")
        auto_berakna = st.checkbox("Automatisk beräkning (bocka i när ramen är klar)", value=False, key=f"auto_b_{gid}")
        cdb1, cdb2 = st.columns([1.6, 1.0], gap="small")
        cdb1.caption(f"💾 DB: {db_antal_h} hästar ({db_antal_st} starter)")
        if cdb2.button("Synka DB", key=f"btn_db_sync_{gid}", use_container_width=True):
            st.session_state["tvinga_db_sync"] = True; st.rerun()
        if st.button("📥 Hämta historiska omgångar (365 dgr)", key=f"btn_hist_db_{gid}", use_container_width=True):
            ant_omg = hamta_historiska_omgongar_till_db(365)
            st.success(f"Hämtade och sparade {ant_omg} historiska omgångar!")
            st.rerun()

    with col_m_mall:
        st.markdown("<div class=\'hpt-hdr\'>Mallar</div>", unsafe_allow_html=True)
        if alla_grupp_regler or alla_rank_grupp_regler or alla_summa_regler:
            st.caption(f"⚙️ Aktiva villkor: **{len(alla_grupp_regler)}** grupp • **{len(alla_rank_grupp_regler)}** rank • **{len(alla_summa_regler)}** summor")
        if alla_grupp_regler or alla_rank_grupp_regler or alla_summa_regler:
            with st.expander("Visa laddade mallvillkor", expanded=False):
                for _g_v in (alla_grupp_regler + alla_rank_grupp_regler):
                    st.caption(f"• {_g_v.get('namn', '')}")
                for _s_v in alla_summa_regler:
                    st.caption(f"• Summa {_s_v.get('falt')}: {_s_v.get('min_sum')} – {_s_v.get('max_sum')}")
        if alla_grupp_regler or alla_rank_grupp_regler or alla_summa_regler:
            st.caption(f"⚙️ Aktiva villkor: **{len(alla_grupp_regler)}** grupp • **{len(alla_rank_grupp_regler)}** rank • **{len(alla_summa_regler)}** summor")
        mall_filer_lista = [mp for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))) if not os.path.basename(mp).endswith(".json")]
        valda_mallar_nu = []
        for mp in mall_filer_lista:
            mn = os.path.basename(mp)
            if st.checkbox(f"**{mn}**", key=f"chk_m_{mn}"):
                valda_mallar_nu.append(mn)

        cm_btn1, cm_btn2 = st.columns(2, gap="small")
        if cm_btn1.button("🗑️ Ta bort", key=f"btn_del_mall_{gid}", disabled=(len(valda_mallar_nu) == 0), use_container_width=True):
            st.session_state[f"confirm_del_mall_{gid}"] = list(valda_mallar_nu)
        if cm_btn2.button("➕ Lägg till", key=f"btn_add_mall_{gid}", use_container_width=True):
            st.session_state[f"show_add_mall_{gid}"] = not st.session_state.get(f"show_add_mall_{gid}", False)

        att_ta_bort = st.session_state.get(f"confirm_del_mall_{gid}", [])
        if att_ta_bort:
            st.warning(f"⚠️ Vill du verkligen ta bort **{len(att_ta_bort)}** markerad(e) mall(ar)?\n\n" + "\n".join(f"• `{x}`" for x in att_ta_bort))
            cy1, cy2 = st.columns(2, gap="small")
            if cy1.button("✅ Ja, ta bort", key=f"yes_del_mall_{gid}", type="primary", use_container_width=True):
                bort_fil = os.path.join(mall_mapp, "borttagna_mallar.json")
                bort_lista = json.load(open(bort_fil, "r", encoding="utf-8")) if os.path.exists(bort_fil) else []
                for x_mn in att_ta_bort:
                    try: os.remove(os.path.join(mall_mapp, x_mn))
                    except Exception: pass
                    if x_mn not in bort_lista: bort_lista.append(x_mn)
                json.dump(bort_lista, open(bort_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                st.session_state.pop(f"confirm_del_mall_{gid}", None)
                st.rerun()
            if cy2.button("❌ Avbryt", key=f"no_del_mall_{gid}", use_container_width=True):
                st.session_state.pop(f"confirm_del_mall_{gid}", None)
                st.rerun()
        if st.session_state.get(f"show_add_mall_{gid}", False):
            st.caption("Ladda upp **HPTConfig** / **user.config**, en **.zip**-mapp eller lösa mallfiler:")
            nya_m_up = st.file_uploader("Välj HPTConfig eller mallfiler", accept_multiple_files=True, key=f"up_mall_box_{gid}")
            if nya_m_up:
                import zipfile
                bort_fil = os.path.join(mall_mapp, "borttagna_mallar.json")
                bort_lista = json.load(open(bort_fil, "r", encoding="utf-8")) if os.path.exists(bort_fil) else []
                ant_tillagda = [0]

                def _spara_och_avblocka(filnamn_ut, data_bytes):
                    open(os.path.join(mall_mapp, filnamn_ut), "wb").write(data_bytes)
                    if filnamn_ut in bort_lista: bort_lista.remove(filnamn_ut)
                    ant_tillagda[0] += 1

                def _extrahera_ur_hptconfig(raw_bytes):
                    raw_s = raw_bytes.decode("utf-8", errors="ignore")
                    if "HPTConfig" not in raw_s: return False
                    idx_s, idx_e = raw_s.find("<HPTConfig"), raw_s.rfind("</HPTConfig>")
                    if idx_s == -1 or idx_e == -1: return False
                    root_c = ET.fromstring(raw_s[idx_s:idx_e + 12])
                    hittade = False
                    for tag_coll, ext_out in [("RankSumReductionRuleCollection", ".hptrsm"), ("GroupIntervalRulesCollectionList", ".hptgim")]:
                        for coll in root_c.findall(f".//{{*}}{tag_coll}/*"):
                            nm_el = coll.find("{*}Name")
                            nm_txt = (nm_el.text or "").strip() if nm_el is not None else ""
                            if nm_txt:
                                safe_fn = re.sub(r'[\\/:*?"<>|]', "_", nm_txt) + ext_out
                                _spara_och_avblocka(safe_fn, ET.tostring(coll, encoding="utf-8"))
                                hittade = True
                    return hittade

                for up_f in nya_m_up:
                    fn_low = up_f.name.lower()
                    buf_b = bytes(up_f.getbuffer())
                    if fn_low.endswith(".zip"):
                        with zipfile.ZipFile(io.BytesIO(buf_b)) as zf:
                            for z_info in zf.infolist():
                                if z_info.is_dir(): continue
                                z_bn, z_data = os.path.basename(z_info.filename), zf.read(z_info.filename)
                                if "hptconfig" in z_bn.lower() or z_bn.lower() == "user.config": _extrahera_ur_hptconfig(z_data)
                                elif z_bn.lower().endswith((".hptgim", ".hptrsm", ".hptrvm", ".xml")): _spara_och_avblocka(z_bn, z_data)
                    elif "hptconfig" in fn_low or fn_low == "user.config" or b"<HPTConfig" in buf_b:
                        if not _extrahera_ur_hptconfig(buf_b): _spara_och_avblocka(up_f.name, buf_b)
                    else:
                        _spara_och_avblocka(up_f.name, buf_b)

                json.dump(bort_lista, open(bort_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                st.session_state[f"show_add_mall_{gid}"] = False
                st.success(f"✅ Lade till {ant_tillagda[0]} mall(ar)!")
                st.rerun()

    col_abcd, col_red, col_fil = st.columns([1.15, 1.05, 0.95], gap="small")
    with col_abcd:
        st.markdown("<div class=\'hpt-hdr\'>ABCD-reducering</div>", unsafe_allow_html=True)
        abcd_krav = {}
        for bl in ["A", "B", "C", "D"]:
            ab_row = st.columns([1.3] + [0.25]*(len(lopp_lista)+1) + [1.2], gap="small")
            ab_row[0].markdown(f"<b style='font-size:0.72rem;'>{bl}-Hästar</b>", unsafe_allow_html=True)
            sel_counts = st.session_state.setdefault(f"abcd_set_{gid}_{bl}", set())
            for cnt_i in range(len(lopp_lista) + 1):
                ar_c = cnt_i in sel_counts
                if ab_row[cnt_i + 1].button(str(cnt_i), key=f"abb_{gid}_{bl}_{cnt_i}", type="primary" if ar_c else "secondary"):
                    if ar_c: sel_counts.remove(cnt_i)
                    else: sel_counts.add(cnt_i)
                    st.rerun()
            abcd_krav[bl] = sel_counts

    with col_red:
        st.markdown("<div class='hpt-hdr'>Reducering</div>", unsafe_allow_html=True)
        _alla_m_filer = [os.path.basename(mp) for mp in glob.glob(os.path.join(mall_mapp, "*.*")) if not os.path.basename(mp).endswith(".json")]
        _har_gim = any(st.session_state.get(f"chk_m_{mn}", False) and mn.lower().endswith(".hptgim") for mn in _alla_m_filer)
        _har_rsm = any(st.session_state.get(f"chk_m_{mn}", False) and mn.lower().endswith((".hptrsm", ".hptrvm")) for mn in _alla_m_filer)
        if _har_gim != st.session_state.get(f"_prev_gim_{gid}"):
            st.session_state[f"_prev_gim_{gid}"] = _har_gim
            st.session_state[f"r_gi_{gid}"] = _har_gim
        if _har_rsm != st.session_state.get(f"_prev_rsm_{gid}"):
            st.session_state[f"_prev_rsm_{gid}"] = _har_rsm
            st.session_state[f"r_rk_{gid}"] = _har_rsm
        rc_b1, rc_b2 = st.columns(2, gap="small")
        anvand_abcd = rc_b1.checkbox("ABCD", value=any(len(v) > 0 for v in abcd_krav.values()), key=f"r_abcd_{gid}")
        r_gi = rc_b1.checkbox("Gruppintervall", value=bool(_har_gim), key=f"r_gi_{gid}")
        r_int = rc_b1.checkbox("Intervall", value=bool(st.session_state.get(f"red_intv_{gid}", False) or any(st.session_state.get(f"int_on_{gid}_{f}", False) for f in ["StakeDistributionPercent", "StartNr", "RankATG", "RankOwn", "StartPoang", "VinnarOdds"])), key=f"r_int_{gid}")
        r_katv = rc_b1.checkbox("Kategorivillkor", value=bool(st.session_state.get(f"red_katv_{gid}", False)), key=f"r_katv_{gid}")
        r_rank = rc_b1.checkbox("Rankreducering", value=bool(_har_rsm), key=f"r_rk_{gid}")
        r_multi_chk = rc_b2.checkbox("Multi-ABCD", value=bool(anv_multi), key=f"r_mabcd_{gid}")
        r_utg_chk = rc_b2.checkbox("Utgångar", value=bool(anvand_utg and utg_val), key=f"r_utg_{gid}")
        r_snitt_chk = rc_b2.checkbox("Snittrank", value=False, key=f"r_srk_{gid}")
        r_poang = rc_b2.checkbox("Poäng", value=False, key=f"r_pg_{gid}")
        r_garanti1 = rc_b1.checkbox("🛡️ Garanti (max 1 fel)", value=False, key=f"r_gar1_{gid}")
        r_facit_500k = rc_b1.checkbox("💎 Facit 500K+ (Spår 32-55 • Rank 24-37 • ≤167%)", value=False, key=f"r_f500_{gid}")
        r_facit_30k = rc_b2.checkbox("🎯 Facit 30K+ (Spår 30-54 • Rank 20-33 • ≤193%)", value=False, key=f"r_f30_{gid}")
        r_facit_10k = rc_b2.checkbox("\u26a1 10K+ Favoritomg\u00e5ng (Rank \u226514 \u2022 Minst 1 skr\u00e4ll \u226415% \u2022 \u226510 000 kr)", value=False, key=f"r_f10_{gid}")
        with st.expander("💰 Målinsats, Flerbong & Chansvärdeskvot (HPT)", expanded=False):
            _c_cv1, _c_cv2 = st.columns([3, 2])
            r_use_cv = _c_cv1.checkbox("Ta bort rader med chansvärdeskvot under (%)", value=False, key=f"r_cv_{gid}")
            r_min_cv = _c_cv2.number_input("Min kvot %", 0.0, 500.0, 80.0, 5.0, key=f"min_cv_{gid}", label_visibility="collapsed")
            _c_mv1, _c_mv2 = st.columns([3, 2])
            r_use_mv = _c_mv1.checkbox("Spela flerbong för att nå målvinst (kr)", value=False, key=f"r_mv_{gid}")
            r_mal_vinst = _c_mv2.number_input("Målvinst kr", 0, 5000000, 10000, 1000, key=f"mal_v_{gid}", label_visibility="collapsed")
            _c_mi1, _c_mi2 = st.columns([3, 2])
            r_use_mi = _c_mi1.checkbox("Anpassa till Målinsats med flerbong / kapning (kr)", value=False, key=f"r_mi_{gid}")
            r_mal_ins = _c_mi2.number_input("Målinsats kr", 0.0, 50000.0, 190.0, 10.0, key=f"mal_i_{gid}", label_visibility="collapsed")
            st.caption("Om systemet blir billigare än målinsatsen (t.ex. 146,40 kr av 190 kr) läggs 2x flerbong på de mest spelvärda raderna i stället för Harry Boy.")
        if r_snitt_chk:
            csr1, csr2 = st.columns(2, gap="small")
            min_sr = csr1.number_input("Min snitt", 1, 150, 7, key=f"min_sr_{gid}")
            max_sr = csr2.number_input("Max snitt", 1, 150, 45, key=f"max_sr_{gid}")
        min_pg_sum, max_pg_sum = 7, 105
        if r_poang:
            cpg1, cpg2 = st.columns(2, gap="small")
            min_pg_sum = cpg1.number_input("Min poäng", 1, 200, 7, key=f"min_pgs_{gid}")
            max_pg_sum = cpg2.number_input("Max poäng", 1, 200, 45, key=f"max_pgs_{gid}")

    radpris = RADPRIS.get(speltyp, 0.50) * flerbong_mult
    godkanda_rader, totalt = [], 0
    oms_est = float(pool_info.get("turnover", 2500000000) or 2500000000) / 100.0
    aterbet = 0.26 if speltyp in ("V85", "V75", "V86", "GS75") else 0.30
    _fast_grp = []
    for _gr in (alla_grupp_regler + alla_rank_grupp_regler):
        if not _gr.get("aktiv", True): continue
        _fld = _gr.get("falt", "RankATG")
        _mn, _mx = float(_gr.get("min", 0)), float(_gr.get("max", 999999))
        _vin = frozenset(int(x) for x in _gr.get("vinnare", set()))
        _lpp = set(_gr.get("lopp", range(1, len(lopp_lista) + 1)))
        _per_avd = []
        for _lp in lopp_lista:
            if _lp["avd"] not in _lpp:
                _per_avd.append(frozenset())
                continue
            _er_m = st.session_state.get(f"egen_rk_{gid}_{_lp['avd']}", {})
            _ok_nrs = set()
            for _nr_s, _ho in _lp["hastar"].items():
                if _ho.get("Struken"): continue
                _v_f = float(_er_m.get(str(_nr_s), _ho.get("AutoEgenRank", 99))) if _fld == "RankOwn" else float(_ho.get(_fld, 0) or 0)
                if _mn <= _v_f <= _mx:
                    _ok_nrs.add(int(_nr_s))
            _per_avd.append(frozenset(_ok_nrs))
        _fast_grp.append((tuple(_per_avd), _vin))

    _fast_sum = []
    for _sr in alla_summa_regler:
        if not _sr.get("aktiv", True): continue
        _fld = _sr.get("falt", "RankATG")
        _lpp = set(_sr.get("lopp", range(1, len(lopp_lista) + 1)))
        _val_map = []
        for _lp in lopp_lista:
            if _lp["avd"] not in _lpp:
                _val_map.append({})
                continue
            _er_m = st.session_state.get(f"egen_rk_{gid}_{_lp['avd']}", {})
            _val_map.append({int(_ns): (float(_er_m.get(str(_ns), _ho.get("AutoEgenRank", 99))) if _fld == "RankOwn" else float(_ho.get(_fld, 0) or 0)) for _ns, _ho in _lp["hastar"].items() if not _ho.get("Struken")})
        _fast_sum.append((float(_sr.get("min_sum", 0)), float(_sr.get("max_sum", 999999)), tuple(_val_map)))

    _red_sig = (
        gid,
        tuple(tuple(sorted(int(h['StartNr']) for h in v)) for v in valda_hastar),
        bool(anvand_abcd), str(abcd_krav),
        bool(r_gi), len(_fast_grp),
        bool(r_rank), len(_fast_sum),
        bool(r_int), str(st.session_state.get(f"hpt_intv_cfg_{gid}", {})),
        bool(r_katv), str(st.session_state.get(f"hpt_kat_cfg_{gid}", {})),
        bool(r_garanti1), bool(r_facit_500k), bool(r_facit_30k), bool(r_facit_10k),
                    bool(r_use_cv), float(r_min_cv), bool(r_use_mv), int(r_mal_vinst), bool(r_use_mi), float(r_mal_ins),
        str({f: (st.session_state.get(f"int_on_{gid}_{f}"), st.session_state.get(f"int_mn_{gid}_{f}"), st.session_state.get(f"int_mx_{gid}_{f}")) for f in ["StakeDistributionPercent", "StartNr", "RankATG", "RankOwn", "StartPoang", "VinnarOdds"]})
    )
    _cache_res_key = f"red_cache_v2_{gid}"
    if _cache_res_key in st.session_state and st.session_state[_cache_res_key].get("sig") == _red_sig:
        _c_obj = st.session_state[_cache_res_key]
        godkanda_rader = _c_obj["godkanda_rader"]
        totalt = _c_obj["totalt"]
        red_antal = _c_obj["red_antal"]
    else:
        if not any(len(v) == 0 for v in valda_hastar):
            for rad in itertools.product(*valda_hastar):
                totalt += 1
                ok = True
                if (r_gi or r_rank) and (_fast_grp or _fast_sum):
                    _rad_nrs = tuple(int(h["StartNr"]) for h in rad)
                    for _avd_sets, _vin_set in _fast_grp:
                        if sum(1 for _li, _nr_x in enumerate(_rad_nrs) if _nr_x in _avd_sets[_li]) not in _vin_set:
                            ok = False
                            break
                    if ok and _fast_sum:
                        for _mn_s, _mx_s, _v_maps in _fast_sum:
                            if not (_mn_s <= sum(_v_maps[_li].get(_nr_x, 0.0) for _li, _nr_x in enumerate(_rad_nrs)) <= _mx_s):
                                ok = False
                                break
                if ok and r_int:
                    _intv_cfg = st.session_state.get(f"hpt_intv_cfg_{gid}", {})
                    for _i_namn, _i_obj in _intv_cfg.items():
                        if not _i_obj.get("aktiv", False): continue
                        if _i_namn == "Insatsfördelningssumma":
                            _val = sum(float(h.get("StakeDistributionPercent", 0.0) or 0.0) for h in rad)
                        elif _i_namn == "Spårsumma":
                            _val = sum(int(h.get("StartNr", 0) or 0) for h in rad)
                        elif _i_namn == "ATG-ranksumma":
                            _val = sum(int(h.get("RankATG", 1) or 1) for h in rad)
                        elif _i_namn == "Summa egen rank":
                            _val = sum(int(st.session_state.get(f"egen_rk_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), h.get("AutoEgenRank", 1))) for li, h in enumerate(rad))
                        elif _i_namn == "Oddssumma":
                            _val = sum(float(h.get("VinnarOdds", 10.0) or 10.0) for h in rad)
                        elif _i_namn == "Radvärde":
                            _p_and = math.prod(max(float(h.get("StakeDistributionPercent", 1.0) or 1.0) / 100.0, 0.005) for h in rad)
                            _val = 1.0 / _p_and
                        else:
                            continue
                        if not (_i_obj.get("min", 0) <= _val <= _i_obj.get("max", 999999999)):
                            ok = False
                            break

                if ok and r_katv:
                    _kat_cfg = st.session_state.get(f"hpt_kat_cfg_{gid}", {})
                    for _k_namn, _k_obj in _kat_cfg.items():
                        if not _k_obj.get("aktiv", False): continue
                        _tillatna_ant = _k_obj.get("antal", set())
                        _valda_lopp = _k_obj.get("lopp", set(range(1, len(lopp_lista) + 1)))
                        _traff_k = 0
                        for li, h in enumerate(rad):
                            if lopp_lista[li]["avd"] not in _valda_lopp: continue
                            _st_p = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                            _rk_a = int(h.get("RankATG", 99) or 99)
                            _hb = str(h.get("HemmaBana", "")).strip().lower()
                            _tb = str(valt_spel.get("bana", "")).strip().lower()
                            _h_namn = str(h.get("Namn", ""))
                            if _k_namn == "Favoriter" and _rk_a == 1: _traff_k += 1
                            elif _k_namn == "Storfavoriter" and _st_p >= 50.0: _traff_k += 1
                            elif _k_namn == "Ej storfavoriter" and _st_p < 50.0: _traff_k += 1
                            elif _k_namn == "Megafavoriter" and _st_p >= 65.0: _traff_k += 1
                            elif _k_namn == "Ej megafavoriter" and _st_p < 65.0: _traff_k += 1
                            elif _k_namn == "Knappa favoriter" and (_rk_a == 1 and _st_p < 35.0): _traff_k += 1
                            elif _k_namn == "Överraskning" and (8.0 <= _st_p < 15.0): _traff_k += 1
                            elif _k_namn == "Skräll" and (3.0 < _st_p < 8.0): _traff_k += 1
                            elif _k_namn == "Storskräll" and _st_p <= 3.0: _traff_k += 1
                            elif _k_namn == "2- och 3-handare" and _rk_a in (2, 3): _traff_k += 1
                            elif _k_namn == "Mellanspelade" and (15.0 <= _st_p < 35.0 and _rk_a > 1): _traff_k += 1
                            elif _k_namn == "Hemmahästar" and (_hb and _tb and _tb in _hb): _traff_k += 1
                            elif _k_namn == "Utländska hästar" and any(fl in _h_namn for fl in ["(NO)", "(DK)", "(FI)", "(US)", "(FR)", "(DE)"]): _traff_k += 1
                        if _traff_k not in _tillatna_ant:
                            ok = False
                            break


                _akt_int_ss = {
                    fld: (float(st.session_state.get(f"int_mn_{gid}_{fld}", 0.0)), float(st.session_state.get(f"int_mx_{gid}_{fld}", 999999.0)))
                    for fld in ["StakeDistributionPercent", "StartNr", "RankATG", "RankOwn", "StartPoang", "VinnarOdds"]
                    if st.session_state.get(f"int_on_{gid}_{fld}", False)
                }
                if ok and r_int and _akt_int_ss:
                    ok = all(mn <= sum(float(h.get(fld, 0) or 0) for h in rad) <= mx for fld, (mn, mx) in _akt_int_ss.items())
                if ok and anvand_abcd:
                    cnts = {"A": 0, "B": 0, "C": 0, "D": 0}
                    for li, h in enumerate(rad):
                        b = st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), "")
                        if b in cnts: cnts[b] += 1
                    ok = all((len(abcd_krav[k]) == 0 or cnts[k] in abcd_krav[k]) for k in cnts)
                if ok and r_utg_chk and utg_val:
                    ok = (min_utg <= sum(1 for li, h in enumerate(rad) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
                if ok and r_snitt_chk:
                    sr_tot = sum(h.get("RankMean", 8) for h in rad)
                    ok = (min_sr <= sr_tot <= max_sr)
                if ok and r_poang:
                    pg_tot = sum(int(st.session_state.get(f"poang_rk_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), h.get("StakeShareRank", 8))) for li, h in enumerate(rad))
                    ok = (min_pg_sum <= pg_tot <= max_pg_sum)
                if ok:
                    p_prod = math.prod(max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001) for h in rad)
                    r_utd = int((oms_est * aterbet) * min(1.0, 1.0 / max(p_prod * (oms_est / max(radpris, 0.1)), 1.0)))
                    godkanda_rader.append((rad, r_utd, p_prod))

        if r_facit_10k and godkanda_rader:
            _filtr_10k = []
            for _it_10 in godkanda_rader:
                _rad_10, _utd_10 = _it_10[0], int(_it_10[1] or 0)
                if _utd_10 < 10000:
                    continue
                if len(_rad_10) == 7:
                    if not (25 <= sum(int(h["StartNr"]) for h in _rad_10) <= 58):
                        continue
                    if sum(int(h.get("StakeShareRank", h.get("RankATG", 5)) or 5) for h in _rad_10) < 14:
                        continue
                if sum(1 for h in _rad_10 if float(h.get("StakeDistributionPercent", 0) or 0) <= 15.0) < 1:
                    continue
                _filtr_10k.append(_it_10)
            godkanda_rader = _filtr_10k

        if (r_facit_500k or r_facit_30k) and godkanda_rader:
            _sp_min, _sp_max = (32, 55) if r_facit_500k else (30, 54)
            _rk_min, _rk_max = (24, 37) if r_facit_500k else (20, 33)
            _pct_max = 167.0 if r_facit_500k else 193.0
            _sk_min = 2 if r_facit_500k else 1
            _vp_min = 3 if r_facit_500k else 2
            _filtr_f = []
            for _it_f in godkanda_rader:
                _rad_f = _it_f[0]
                if len(_rad_f) == 7:
                    if not (_sp_min <= sum(int(h["StartNr"]) for h in _rad_f) <= _sp_max): continue
                    if not (_rk_min <= sum(int(h.get("StreckRank", 5) or 5) for h in _rad_f) <= _rk_max): continue
                    if sum(float(h.get("StakeDistributionPercent", 0) or 0) for h in _rad_f) > _pct_max: continue
                if sum(1 for h in _rad_f if int(h.get("StreckRank", 99) or 99) == 1) > 3: continue
                if sum(1 for h in _rad_f if float(h.get("StakeDistributionPercent", 0) or 0) < 10.0) < _sk_min: continue
                if sum(1 for h in _rad_f if float(h.get("DiffPct", 0) or 0) > 0) < _vp_min: continue
                _filtr_f.append(_it_f)
            godkanda_rader = _filtr_f

        if r_garanti1 and len(godkanda_rader) > 1:
            kand_g = sorted(godkanda_rader, key=lambda x: -x[2])
            n_avd_g = len(kand_g[0][0])
            valda_g, tackta_nrs = [], set()
            alla_nrs = [tuple(int(h["StartNr"]) for h in item[0]) for item in kand_g]
            alla_set = set(alla_nrs)
            for idx_g, item_g in enumerate(kand_g):
                rn_g = alla_nrs[idx_g]
                if rn_g in tackta_nrs:
                    continue
                valda_g.append(item_g)
                tackta_nrs.add(rn_g)
                for avd_i in range(n_avd_g):
                    for h_alt in valda_hastar[avd_i]:
                        nr_alt = int(h_alt["StartNr"])
                        if nr_alt != rn_g[avd_i]:
                            granne = rn_g[:avd_i] + (nr_alt,) + rn_g[avd_i + 1:]
                            if granne in alla_set:
                                tackta_nrs.add(granne)
            godkanda_rader = valda_g

        # --- HPT: CHANSKVOT, MALVINST-FLERBONG & MALINSATS-UTJAMNING ---
        if r_use_cv and godkanda_rader:
            _cv_lim = float(r_min_cv) / 100.0
            _ny_cv = []
            for _it in godkanda_rader:
                _po = 1.0
                for _ho in _it[0]:
                    _po *= max(float(_ho.get("OddsPct", _ho.get("StakeDistributionPercent", 1.0)) or 1.0) / 100.0, 0.001)
                _ps = max(float(_it[2]), 1e-12)
                if (_po / _ps) >= _cv_lim:
                    _ny_cv.append(_it)
            godkanda_rader = _ny_cv

        if r_use_mv and godkanda_rader:
            _mv_kr = float(r_mal_vinst)
            _exp_mv = []
            for _it in godkanda_rader:
                _u_kr = max(float(_it[1]), 1.0)
                _mult = min(10, max(1, int((_mv_kr + _u_kr - 1) // _u_kr))) if _u_kr < _mv_kr else 1
                for _ in range(_mult):
                    _exp_mv.append(_it)
            godkanda_rader = _exp_mv

        if r_use_mi and godkanda_rader and radpris > 0:
            _max_enkel = int(float(r_mal_ins) // float(radpris))
            if _max_enkel >= 1:
                def _it_score(_it):
                    _po = 1.0
                    for _ho in _it[0]:
                        _po *= max(float(_ho.get("OddsPct", _ho.get("StakeDistributionPercent", 1.0)) or 1.0) / 100.0, 0.001)
                    return (_po ** 1.3) / max(float(_it[2]) ** 0.3, 1e-12)
                godkanda_rader.sort(key=_it_score, reverse=True)
                if len(godkanda_rader) > _max_enkel:
                    godkanda_rader = godkanda_rader[:_max_enkel]
                elif len(godkanda_rader) < _max_enkel:
                    _bas_unika = list(godkanda_rader)
                    _kvar = _max_enkel - len(godkanda_rader)
                    _ix = 0
                    while _kvar > 0 and _bas_unika:
                        godkanda_rader.append(_bas_unika[_ix % len(_bas_unika)])
                        _kvar -= 1
                        _ix += 1

        st.session_state[_cache_res_key] = {
            "sig": _red_sig,
            "godkanda_rader": godkanda_rader,
            "totalt": totalt,
            "red_antal": len(godkanda_rader)
        }

    from collections import Counter as _RadCounter
    rena_rader = [x[0] for x in godkanda_rader]
    _rad_counts = _RadCounter(tuple(int(h['StartNr']) for h in rad) for rad in rena_rader)
    grupper_mult = {}
    for _rn_t, _cnt_m in _rad_counts.items():
        grupper_mult.setdefault((_cnt_m, _rn_t[:-1]), set()).add(_rn_t[-1])
    grupper = {k[1]: v for k, v in grupper_mult.items()}

    with col_sys:
        red_antal = len(rena_rader)
        red_grad = (1.0 - (red_antal / max(totalt, 1))) * 100.0 if totalt > 0 else 0.0
        kostnad, diff_kr = red_antal * radpris, (totalt * radpris) - (red_antal * radpris)
        utd_s = f"{min(x[1] for x in godkanda_rader):,} – {max(x[1] for x in godkanda_rader):,} kr" if godkanda_rader else "-"
        st.markdown(f"<div class='hpt-box'><div class='hpt-hdr'>Systeminformation</div><div style='font-size:0.75rem; line-height:1.4;'>Systemstorlek: <b>{totalt:,}</b> | Reducerad storlek: <b>{red_antal:,}</b><br>Reduceringsgrad: <b>{red_grad:.1f}%</b> | Antal kuponger: <b>{len(grupper):,}</b><br>Kostnad: <b>{kostnad:,.2f} kr</b> | Differens: <b>-{diff_kr:,.0f} kr (-{red_grad:.0f}%)</b><br>Inlämnade rader: <b>{red_antal:,}</b> | Utdelning: <b>{utd_s}</b></div><div class='sys-green'>{totalt:,}/{totalt:,} rader analyserade • {red_antal:,} rader kvar</div></div>".replace(",", " "), unsafe_allow_html=True)

    with col_fil:
        st.markdown("<div class=\'hpt-hdr\'>Fil</div>", unsafe_allow_html=True)
        _d_xml = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
        _b_xml = str(valt_spel.get("bana") or "ATG")
        if f"fn_xml_{gid}" not in st.session_state:
            _bas_vfn = (system_rubrik.strip() if system_rubrik.strip() and system_rubrik.strip() != "Klon" else f"{speltyp}_{_b_xml}_{_d_xml}")
            st.session_state[f"fn_xml_{gid}"] = f"{_bas_vfn}_ver1_{datetime.now().strftime('%H%M')}"
        v_fn = st.text_input("Filnamn", key=f"fn_xml_{gid}", label_visibility="collapsed")
        spara_mapp = os.path.join(bas_mapp, "sparade")
        os.makedirs(spara_mapp, exist_ok=True)
        cf1, cf2 = st.columns(2, gap="small")
        if cf1.button("Spara", key=f"btn_sp_{gid}", use_container_width=True):
            json.dump({"gid": gid, "speltyp": speltyp, "val": {str(l["avd"]): sorted(list(st.session_state[f"sel_v3_{gid}_{l['avd']}"])) for l in lopp_lista}}, open(os.path.join(spara_mapp, f"{v_fn.strip()}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            st.toast(f"Sparade {v_fn.strip()}.json!")
        if cf2.button("Rensa", key=f"btn_clr_all_{gid}", use_container_width=True):
            for l_c in lopp_lista: st.session_state[f"sel_v3_{gid}_{l_c['avd']}"] = set()
            st.rerun()
        cf3, cf4 = st.columns(2, gap="small")
        if cf3.button("Spara som", key=f"btn_sps_{gid}", use_container_width=True):
            st.session_state[f"visa_spara_som_{gid}"] = not st.session_state.get(f"visa_spara_som_{gid}", False)
        if cf4.button("Kopiera 📋", key=f"btn_kop_{gid}", use_container_width=True):
            st.session_state[f"visa_kopiera_{gid}"] = not st.session_state.get(f"visa_kopiera_{gid}", False)
        if st.session_state.get(f"visa_spara_som_{gid}", False):
            nytt_sp = st.text_input("Nytt filnamn", value=f"{v_fn.strip()}_kopia", key=f"nytt_sp_{gid}")
            if st.button("💾 Spara kopia", key=f"ok_sps_{gid}"):
                json.dump({"gid": gid, "speltyp": speltyp, "val": {str(l["avd"]): sorted(list(st.session_state[f"sel_v3_{gid}_{l['avd']}"])) for l in lopp_lista}}, open(os.path.join(spara_mapp, f"{nytt_sp.strip()}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                st.session_state[f"visa_spara_som_{gid}"] = False; st.success("Sparat!")
        if st.session_state.get(f"visa_kopiera_{gid}", False):
            kop_val = st.selectbox("Kopiera", ["Systeminformation", "Enkelrader", "Kuponger", "Snittrankordning", "Egen rankordning"], key=f"kop_typ_{gid}")
            kop_txt = f"{speltyp} {_b_xml} {_d_xml}\nSystemstorlek: {totalt} | Reducerad: {red_antal} ({red_grad:.1f}%)\nKostnad: {kostnad:.2f} kr | Utdelning: {utd_s}"
            if kop_val == "Enkelrader": kop_txt = "\n".join(f"{speltyp};" + ";".join(str(h["StartNr"]) for h in rad) for rad in rena_rader[:500])
            elif kop_val == "Kuponger": kop_txt = f"Antal kuponger: {len(grupper)} | Antal rader: {red_antal}"
            st.code(kop_txt, language="text")
        if rena_rader:
            nu = datetime.now(ZoneInfo("Europe/Stockholm"))
            ctag = {"V85": "v85Coupon", "V75": "v75Coupon", "V86": "v86Coupon", "GS75": "gs75Coupon", "V64": "v64Coupon", "V65": "v65Coupon", "V5": "v5Coupon", "V4": "v4Coupon"}.get(speltyp, f"{speltyp.lower()}Coupon")
            xml_d = ['<?xml version="1.0" encoding="utf-8"?>', f'<issuer xmlns:xsi="http://w3.org" xmlns:xsd="http://w3.org" company="Travapp" product="Travapp" version="1.0" createddate="{nu.strftime("%Y-%m-%d")}" createdtime="{nu.strftime("%H:%M:%S")}" schemaversion="ATG File Betting XSD ver 1.8"><betcoupons>']
            for idx, ((_m_c, pref), sset) in enumerate(grupper_mult.items(), start=1):
                xml_d.append(f'<{ctag} couponid="{idx}" date="{_d_xml}" betmultiplier="{max(int(flerbong_mult), int(_m_c))}">')
                for li, val in enumerate(list(pref) + [sset], start=1):
                    vset = val if isinstance(val, set) else {val}
                    xml_d.append(f'<leg legno="{li}" marks="{"".join("1" if (i + 1) in vset else "0" for i in range(15))}" />')
                xml_d.append(f'</{ctag}>')
            xml_d.append('</betcoupons></issuer>')
            st.download_button("📥 Ladda ner ATG-fil (.xml)", data="".join(xml_d).encode("utf-8"), file_name=(v_fn.strip() if v_fn.strip().lower().endswith(".xml") else f"{v_fn.strip()}.xml"), on_click=lambda _k=f"export_ver_cnt_{gid}": st.session_state.__setitem__(_k, int(st.session_state.get(_k, 0)) + 1), mime="application/xml", use_container_width=True)


    try:
        _cs_tmp = sqlite3.connect(db_fil)
        cnt_omg_db, cnt_lopp_db = _cs_tmp.execute('SELECT COUNT(DISTINCT game_id), COUNT(*) FROM lopp_historik').fetchone()
        cnt_start_db = _cs_tmp.execute('SELECT COUNT(*) FROM hast_starter').fetchone()[0]
        cnt_jens_db = _cs_tmp.execute('SELECT COUNT(*) FROM statistik_jens_kronikor').fetchone()[0]
        _cs_tmp.close()
    except Exception:
        cnt_omg_db, cnt_start_db, cnt_jens_db = 34169, 762259, 2660
    _ny_st_cnt = 0
    _ny_db_p = os.path.join(bas_mapp, 'atg_alla_lopp_2013_2026.db')
    if os.path.exists(_ny_db_p):
        try:
            _ct2 = sqlite3.connect(_ny_db_p)
            _ny_st_cnt = _ct2.execute('SELECT COUNT(*) FROM alla_starter').fetchone()[0]
            _ct2.close()
        except Exception:
            pass
    st.info(f"📊 **Databasstatus:** **{cnt_omg_db:,}** historiska omgångar | **{cnt_start_db:,}** häststarter i `trav_statistik.db` + **{_ny_st_cnt:,}** nya vagn/sko/stallform-starter i `atg_alla_lopp_2013_2026.db` | **{cnt_jens_db}** Statistik-Jens-krönikor.".replace(",", " "))

    

    _kv_all_p = os.path.join(bas_mapp, "modell_vikter_per_klass.json")
    _kv_all_d = _cacha_json_fil(_kv_all_p, os.path.getmtime(_kv_all_p) if os.path.exists(_kv_all_p) else 0)
    _kalib_klasser = sorted([k for k in _kv_all_d.keys() if "|" in k])
    _sen_kalib_tid = max([str(v.get("version", "")) for v in _kv_all_d.values() if isinstance(v, dict)], default="Ej kalibrerad")
    st.caption(f"🎯 **Kalibreringsstatus:** `{_sen_kalib_tid}` • **{len(_kalib_klasser)}** kalibrerade klass-/startmetod-/distansprofiler aktiva.")

    with st.expander("📚 Statistik-Jens (Jens Sjödén) – Hämta endast nya krönikor från datum", expanded=False):
        conn_jd = sqlite3.connect(db_fil); c_jd = conn_jd.cursor()
        c_jd.execute("SELECT MAX(datum) FROM statistik_jens_kronikor")
        _sen_jens_dt = c_jd.fetchone()[0] or "2026-12-01"
        conn_jd.close()
        cj1, cj2, cj3 = st.columns([1.1, 1.5, 1.3])
        _jens_fran_dt = cj1.text_input("Hämta nya från datum", value=str(_sen_jens_dt), key=f"jens_dt_{gid}")
        extra_lankar = cj2.text_area("Valfria länkar (lämna tomt för auto-sök)", height=52, key=f"jens_urls_{gid}")
        if cj3.button("🆕 Hämta endast nya krönikor", key=f"btn_fetch_jens_new_{gid}", type="primary", use_container_width=True):
            import subprocess, sys
            pw_prof_w = os.path.join(bas_mapp, "playwright_profil")
            os.makedirs(pw_prof_w, exist_ok=True)
            _ex_urls = [u.strip() for u in (extra_lankar or "").splitlines() if u.strip().startswith("http")]
            if _ex_urls:
                _u_fil = os.path.join(bas_mapp, "extra_jens_urls.txt")
                open(_u_fil, "w", encoding="utf-8").write(chr(10).join(_ex_urls))
            subprocess.Popen([sys.executable, os.path.join(bas_mapp, "pw_jens_worker.py"), pw_prof_w, db_fil, _jens_fran_dt], creationflags=0x00000010)
            st.success(f"🚀 Hämtar {len(_ex_urls) if _ex_urls else 'nya'} krönikor från {_jens_fran_dt}!")
        conn_jl = sqlite3.connect(db_fil); c_jl = conn_jl.cursor()
        c_jl.execute("SELECT datum, titel FROM statistik_jens_kronikor ORDER BY datum DESC, rowid DESC LIMIT 5")
        _sen5_j = c_jl.fetchall()
        conn_jl.close()
        if _sen5_j:
            st.caption("**Senast sparade i DB:** " + "  |  ".join(f"`{d}` {t}" for d, t in _sen5_j))

        st.divider()
        _jens_sok_ord = st.text_input("🔍 Sök i alla sparade krönikor (t.ex. Momarken, Örebro, Solvalla, december, V85, V75):", "", key=f"jens_sok_all_{gid}")
        conn_ja = sqlite3.connect(db_fil); c_ja = conn_ja.cursor()
        if _jens_sok_ord.strip():
            _like_p = f"%{_jens_sok_ord.strip()}%"
            c_ja.execute("SELECT url, datum, titel, division FROM statistik_jens_kronikor WHERE LENGTH(TRIM(brodtext)) > 300 AND (datum LIKE ? OR titel LIKE ? OR brodtext LIKE ?) ORDER BY datum DESC, rowid DESC", (_like_p, _like_p, _like_p))
        else:
            c_ja.execute("SELECT url, datum, titel, division FROM statistik_jens_kronikor WHERE LENGTH(TRIM(brodtext)) > 300 ORDER BY datum DESC, rowid DESC")
        _alla_j_lista = c_ja.fetchall()
        conn_ja.close()

        if _alla_j_lista:
            _j_val_map = {f"{r[1]} | {r[2]} ({r[3]})": r[0] for r in _alla_j_lista}
            _vald_j_lbl = st.selectbox(f"📖 Välj krönika att läsa ({len(_alla_j_lista)} sparade krönikor):", list(_j_val_map.keys()), key=f"sel_jens_read_{gid}")
            if _vald_j_lbl:
                conn_jr = sqlite3.connect(db_fil); c_jr = conn_jr.cursor()
                c_jr.execute("SELECT datum, titel, tabeller_md, brodtext, url FROM statistik_jens_kronikor WHERE url = ?", (_j_val_map[_vald_j_lbl],))
                _jr_row = c_jr.fetchone()
                conn_jr.close()
                if _jr_row:
                    st.markdown(f"### {_jr_row[1]} (`{_jr_row[0]}`)")
                    if _jr_row[2] and str(_jr_row[2]).strip():
                        st.markdown(_jr_row[2])
                    _br_v = re.sub(r'(Mitt spel\s*\n+)###\s*((?:V75|V85|V86|GS75|V64)-1\s*:)', r'\1\2', str(_jr_row[3] or "").strip())
                    _br_v = re.sub(r'\s+((?:V75|V85|V86|GS75|V64)-[2-8]\s*:)', r'\n\n\1', _br_v)
                    if _br_v:
                        import re as _re_k
                        for _blk in _br_v.split(chr(10) + chr(10)):
                            _blk_s = _blk.strip()
                            _m_img = _re_k.match(r"^!\[[^\]]*\]\((data:image/[^)]+|https?://[^)]+)\)$", _blk_s)
                            if _m_img:
                                st.image(_m_img.group(1), use_container_width=True)
                            elif _blk_s:
                                st.markdown(_blk_s)
                    else:
                        st.info("Denna post väntar på ny originalhämtning.")
        else:
            st.caption("Inga krönikor matchade sökordet.")

    with st.expander("\U0001f525 Omg\u00e5ngens Form- & Specialanalys (2 kolumner per avdelning)", expanded=True):
        _snap_db_j = json.dumps([{"avd": l["avd"], "namn": l.get("namn",""), "klass": l.get("klass",""), "startmetod": l.get("startmetod",""), "distans": l.get("distans",2140), "hastar": l["hastar"]} for l in lopp_lista], default=str)
        rapport_lista, kusk_form_dict, _vrd_cached = _server_cacha_databas_vy(gid, str(uppdaterad_tid), _snap_db_j, valt_spel["bana"], dt_omg_nu)
        heta_kuskar = sorted([(k, v) for k, v in kusk_form_dict.items() if v[0] >= 5], key=lambda x: -(x[1][1]/x[1][0]))[:8]
        if heta_kuskar:
            st.markdown("**🏆 Kuskar i hetast form (senaste 60 dagarna):** " + " | ".join(f"**{k}**: {v[1]}v/{v[0]}st ({int((v[1]/v[0])*100)}%)" for k, v in heta_kuskar))
        cf_s1, cf_s2 = st.columns([1.4, 1.4])
        f_sort_ord = cf_s1.selectbox("Sortera Formanalys efter", ["Nr (Startnummer)", "ER (Egen rank)", "SpelRk (Streckrank)", "Str% (Streckprocent)", "Kusk"], key=f"f_srt_{gid}")
        f_visa_alla = cf_s2.checkbox("Visa samtliga startande hästar (även utan taggar)", value=True, key=f"f_all_{gid}")
        if lopp_lista:
            for _idx_pair in range(0, len(lopp_lista), 2):
                _par_lopp = lopp_lista[_idx_pair:_idx_pair + 2]
                _f_cols = st.columns(len(_par_lopp), gap="medium")
                for _ci_f, _l_f in enumerate(_par_lopp):
                    _akt_f_list = [ho for ho in _l_f["hastar"].values() if not ho.get("Struken")]
                    _srk_f_map = {int(ho["StartNr"]): idx_s for idx_s, ho in enumerate(sorted(_akt_f_list, key=lambda x: (-float(x.get("StakeDistributionPercent", 0) or 0), int(x["StartNr"]))), start=1)}
                    _er_f_sess = st.session_state.get(f"egen_rk_{gid}_{_l_f['avd']}", {})
                    _tagg_by_nr = {int(r["nr"]): r["taggar"] for r in rapport_lista if r["avd"] == _l_f["avd"]}
                    _rader_to_show = []
                    for _ho_item in _akt_f_list:
                        _nr_i = int(_ho_item["StartNr"])
                        _tg_raw = _tagg_by_nr.get(_nr_i, "")
                        if not f_visa_alla and not _tg_raw:
                            continue
                        _rader_to_show.append({
                            "nr": _nr_i,
                            "namn": _ho_item.get("Namn", ""),
                            "kusk": str(_ho_item.get("Kusk", "-")),
                            "streck": float(_ho_item.get("StakeDistributionPercent", 0) or 0),
                            "spel_rk": int(_srk_f_map.get(_nr_i, 99)),
                            "er": int(_er_f_sess.get(str(_nr_i), _ho_item.get("AutoEgenRank", 99))),
                            "taggar": _tg_raw or "-"
                        })
                    if f_sort_ord.startswith("ER"): _rader_to_show.sort(key=lambda x: (x["er"], x["nr"]))
                    elif f_sort_ord.startswith("SpelRk"): _rader_to_show.sort(key=lambda x: (x["spel_rk"], x["nr"]))
                    elif f_sort_ord.startswith("Str%"): _rader_to_show.sort(key=lambda x: (-x["streck"], x["nr"]))
                    elif f_sort_ord == "Kusk": _rader_to_show.sort(key=lambda x: (x["kusk"], x["nr"]))
                    else: _rader_to_show.sort(key=lambda x: x["nr"])
                    if _rader_to_show:
                        with _f_cols[_ci_f]:
                            st.markdown(f"**{speltyp}-{_l_f['avd']} ({_l_f.get('klass','')}, {_l_f.get('distans','')}m {_l_f.get('startmetod','')})**")
                            _ftbl = ["| Nr | Häst | Kusk | Str% | SpelRk | ER | Mönster i databasen |", "| :---: | :--- | :--- | :---: | :---: | :---: | :--- |"]
                            for rp in _rader_to_show:
                                _rena_t = " • ".join(dict.fromkeys([t.strip() for t in rp["taggar"].split("•") if t.strip()])) if rp["taggar"] != "-" else "-"
                                _ftbl.append(f"| **{rp['nr']}** | **{rp['namn']}** | {rp['kusk']} | {rp['streck']:.1f} | {rp['spel_rk']} | **{rp['er']}** | {_rena_t} |")
                            st.markdown(chr(10).join(_ftbl))
                            st.divider()
    with st.expander("\u2696\ufe0f V\u00e4rdeanalys & Egen rank (2 kolumner per avdelning)", expanded=True):
        vk_mode = st.radio("Viktprofil", ["Klass- & Startmetodsviktad (rekommenderas)", "Totalviktad modell"], horizontal=True, key=f"vk_mode_{gid}")

        def _bygg_oreducerad_ram_for_budget(max_kr_budget, med_mallar=False):
            r_pris_nu = RADPRIS.get(speltyp, 0.60) * flerbong_mult
            _red_f = 0.72 if (med_mallar and (alla_grupp_regler or alla_rank_grupp_regler or alla_summa_regler)) else 1.0
            max_rader_budget = max(int((max_kr_budget / _red_f) // max(r_pris_nu, 0.1)), 1)
            n_avd_nu = len(lopp_lista)
            for vr in varde_lista:
                st.session_state.setdefault(f"egen_rk_{gid}_{vr['avd']}", {})[str(vr["nr"])] = vr["auto_rank"]
            def _eff_rank(avd_id, h_obj):
                return int(st.session_state.get(f"egen_rk_{gid}_{avd_id}", {}).get(str(h_obj["StartNr"]), h_obj.get("AutoEgenRank", 99)))
            avd_spik_ord = sorted(lopp_lista, key=lambda l_x: -max((h.get("SpikStyrka", 0) for h in l_x["hastar"].values() if not h["Struken"] and _eff_rank(l_x["avd"], h) == 1), default=0))
            ant_spikar = 3 if max_kr_budget <= 150 else (2 if max_kr_budget <= 1000 else 1)
            ant_spikar = min(ant_spikar, max(n_avd_nu - 2, 1))
            spik_avd_set = {l_s["avd"] for l_s in avd_spik_ord[:ant_spikar]}
            antal_per_avd = {l_x["avd"]: (1 if l_x["avd"] in spik_avd_set else 2) for l_x in lopp_lista}
            for _step in range(35):
                for l_op in list(reversed(avd_spik_ord)):
                    a_id = l_op["avd"]
                    if a_id in spik_avd_set: continue
                    akt_ant = len([h for h in l_op["hastar"].values() if not h["Struken"]])
                    if antal_per_avd[a_id] >= min(6, akt_ant): continue
                    test_counts = dict(antal_per_avd); test_counts[a_id] += 1
                    if math.prod(test_counts.values()) <= max_rader_budget:
                        antal_per_avd[a_id] += 1
            for l_ram in lopp_lista:
                avd_r = l_ram["avd"]
                valda_ram = set()
                p_map_r = st.session_state.setdefault(f"prio_{gid}_{avd_r}", {}); p_map_r.clear()
                akt_ord = sorted([h for h in l_ram["hastar"].values() if not h["Struken"]], key=lambda x: _eff_rank(avd_r, x))
                for idx_h, h_r in enumerate(akt_ord[:antal_per_avd[avd_r]], start=1):
                    nr_r = h_r["StartNr"]; valda_ram.add(nr_r)
                    p_map_r[str(nr_r)] = "A" if (avd_r in spik_avd_set or idx_h <= 2) else ("B" if idx_h <= 4 else "C")
                if valda_ram: st.session_state[f"sel_v3_{gid}_{avd_r}"] = valda_ram
            tot_r = math.prod(antal_per_avd.values())
            st.session_state[f"express_msg_{gid}"] = f"✅ Lade in ram utifrån **Egen rank** ({ant_spikar} spikar, **{tot_r:,} rader oreducerat → ~{int(tot_r * r_pris_nu * _red_f):,} kr** med aktiva mallar).".replace(",", " ")

        cb1, cb2, cb3, cb4, cb4u, cb5 = st.columns([0.95, 0.95, 0.95, 1.15, 1.15, 1.15])
        if cb1.button("🔄 Uppdatera ATG-data & räkna om", key=f"btn_upd_all_{gid}", use_container_width=True):
            st.cache_data.clear(); st.rerun()
        if cb2.button("⚡ Kalibrera omgångens klasser", key=f"btn_kal_omg_kl_{gid}", use_container_width=True):
            unika_kl = sorted(list({(l_k.get("klass", ""), l_k.get("startmetod", "")) for l_k in lopp_lista if l_k.get("klass")}))
            for kl_u, sm_u in unika_kl:
                iterativ_kalibrera_klass(flt_klass=kl_u, flt_sm=sm_u, max_vandor=10, antal_lopp=600, spara_nyckel=f"{kl_u}|{sm_u}")
            st.success(f"Kalibrerade {len(unika_kl)} klassprofiler!"); st.rerun()
        if cb3.button("🌐 Kalibrera totalmodell", key=f"btn_kal_tot_{gid}", use_container_width=True):
            torrkor_modell_mot_historik(antal_omgangar=400, kalibrera_forst=True, flt_klass="Alla", flt_sm="Alla", spara_nyckel="")
            st.success("Totalmodell uppdaterad!"); st.rerun()
        _vald_b_kr = float(st.session_state.get(f"mal_budget_{gid}", 290))
        if cb4.button(f"🎯 Egen rank & Ram ({int(_vald_b_kr)} kr inkl. mallar)", type="primary", key=f"btn_apply_er_{gid}", use_container_width=True):
            _bygg_oreducerad_ram_for_budget(_vald_b_kr, med_mallar=True)
            st.rerun()
        if cb4u.button(f"📋 Egen rank & Ram ({int(_vald_b_kr)} kr utan mallar)", key=f"btn_apply_er_nomall_{gid}", use_container_width=True):
            _bygg_oreducerad_ram_for_budget(_vald_b_kr, med_mallar=False)
            st.rerun()
        if cb5.button("🔢 Enbart Egen rank (utan ram)", key=f"btn_only_er_{gid}", use_container_width=True):
            for vr in varde_lista:
                st.session_state.setdefault(f"egen_rk_{gid}_{vr['avd']}", {})[str(vr["nr"])] = vr["auto_rank"]
            st.session_state[f"express_msg_{gid}"] = "✅ Lade in **Egen rank (ER)** i samtliga avdelningar utan att ändra dina valda hästar/ram."
            st.rerun()

        if st.session_state.get(f"express_msg_{gid}"):
            st.info(st.session_state[f"express_msg_{gid}"])

        cv_f1, cv_f2 = st.columns([1.4, 1.4])
        v_filter = cv_f1.selectbox("Visa", ["Alla hästar", "Endast Spelvärda / Lyft", "Endast Överstreckade"], key=f"v_flt_{gid}")
        v_sort_ord = cv_f2.selectbox("Sortera tabell efter", ["ER (Egen rank)", "SpelRk (Streckrank)", "Nr (Startnummer)", "Diff (Spelvärde)"], key=f"v_srt_{gid}")
        if varde_lista:
            for _idx_vp in range(0, len(lopp_lista), 2):
                _par_vl = lopp_lista[_idx_vp:_idx_vp + 2]
                _v_cols = st.columns(len(_par_vl), gap="medium")
                for _ci_v, _l_vl in enumerate(_par_vl):
                    _avd_all_vr = [vr for vr in varde_lista if vr["avd"] == _l_vl["avd"]]
                    _streck_ord = sorted(_avd_all_vr, key=lambda x: (-float(x.get("streck", 0)), int(x["nr"])))
                    _spel_rk_map = {int(x["nr"]): idx_s for idx_s, x in enumerate(_streck_ord, start=1)}
                    _avd_vr = list(_avd_all_vr)
                    if v_filter.startswith("Endast Spelv"): _avd_vr = [vr for vr in _avd_vr if vr["status"].startswith("Spelv")]
                    elif v_filter.startswith("Endast Över"): _avd_vr = [vr for vr in _avd_vr if vr["status"].startswith("Över")]
                    if v_sort_ord.startswith("SpelRk"): _avd_vr.sort(key=lambda x: (_spel_rk_map.get(int(x["nr"]), 99), int(x["nr"])))
                    elif v_sort_ord.startswith("Nr"): _avd_vr.sort(key=lambda x: int(x["nr"]))
                    elif v_sort_ord.startswith("Diff"): _avd_vr.sort(key=lambda x: (-float(x.get("diff", 0)), int(x["auto_rank"])))
                    else: _avd_vr.sort(key=lambda x: (int(x["auto_rank"]), int(x["nr"])))
                    if _avd_vr:
                        with _v_cols[_ci_v]:
                            st.markdown(f"**{speltyp}-{_l_vl['avd']} ({_l_vl.get('klass','')})**")
                            v_tbl = ["| Nr | Häst | Str% | Odd% | Diff | SpelRk | ER |", "| :---: | :--- | :---: | :---: | :---: | :---: | :---: |"]
                            for vr in _avd_vr:
                                _srk_v = _spel_rk_map.get(int(vr["nr"]), "-")
                                v_tbl.append(f"| **{vr['nr']}** | {'★ ***' + vr['namn'] + '***' if vr.get('spik') else '**' + vr['namn'] + '**'} | {vr['streck']:.1f} | {vr['odds_pct']:.1f} | **{vr['diff']:+.1f}** | {_srk_v} | **{vr['auto_rank']}** |")
                            st.markdown(chr(10).join(v_tbl))
                            st.divider()
    with st.expander("📈 Egen rank (ER) vs. Resultat & Automatisk viktkalibrering", expanded=True):
        from er_facit_auto import uppdatera_och_jamfor_er_facit
        cef1, cef2, cef3, cef4 = st.columns([1.0, 1.0, 1.2, 1.2])
        _er_fran_dt = cef1.date_input("Jämför från datum", value=date(2026, 12, 19), key=f"er_facit_dt_{gid}")
        _er_spel_flt = cef2.selectbox("Spelform", ["Alla (V75/V85/V86/GS75)", "V75", "V85", "V86", "GS75"], key=f"er_facit_st_{gid}")
        _klick_hamta_facit = cef3.button("🔄 Hämta facit & jämför nu", type="primary", key=f"btn_er_facit_{gid}", use_container_width=True)
        _klick_auto_kalib = cef4.button("⚡ Auto-kalibrera på senaste loppen", key=f"btn_er_autokal_{gid}", use_container_width=True)

        _alla_f_rader, _kal_ok = uppdatera_och_jamfor_er_facit(
            bas_mapp, _er_fran_dt, _er_spel_flt, _klick_hamta_facit, _klick_auto_kalib,
            berakna_lopp_data, berakna_varde_och_egen_rank, tolka_lopp_klass, las_modell_vikter, iterativ_kalibrera_klass
        )
        if _klick_auto_kalib and _kal_ok:
            if hasattr(berakna_varde_och_egen_rank, 'clear'): berakna_varde_och_egen_rank.clear()
            st.success(f"Auto-kalibrerade vikterna mot senaste {len(_alla_f_rader)} loppen!")

        if _alla_f_rader:
            _tot_fl = len(_alla_f_rader)
            _er1 = sum(1 for x in _alla_f_rader if x["er_rk"] == 1)
            _sp1 = sum(1 for x in _alla_f_rader if x["sp_rk"] == 1)
            _er3 = sum(1 for x in _alla_f_rader if x["er_rk"] <= 3)
            _sp3 = sum(1 for x in _alla_f_rader if x["sp_rk"] <= 3)
            _er5 = sum(1 for x in _alla_f_rader if x["er_rk"] <= 5)
            _sp5 = sum(1 for x in _alla_f_rader if x["sp_rk"] <= 5)
            fm1, fm2, fm3 = st.columns(3)
            fm1.metric("🥇 Rank #1 träff (ER vs Streck)", f"{_er1}/{_tot_fl} ({_er1/_tot_fl*100:.1f}%)", delta=f"{_er1 - _sp1:+d} mot Streck ({_sp1}/{_tot_fl})")
            fm2.metric("🥉 Topp 3 träff (ER vs Streck)", f"{_er3}/{_tot_fl} ({_er3/_tot_fl*100:.1f}%)", delta=f"{_er3 - _sp3:+d} mot Streck ({_sp3}/{_tot_fl})")
            fm3.metric("🎯 Topp 5 träff (ER vs Streck)", f"{_er5}/{_tot_fl} ({_er5/_tot_fl*100:.1f}%)", delta=f"{_er5 - _sp5:+d} mot Streck ({_sp5}/{_tot_fl})")

            _f_tbl = ["| Datum | Omgång | Avd | Vinnare (Insats%) | Egen rank (ER) | Streckrank |", "| :---: | :--- | :---: | :--- | :---: | :---: |"]
            for _fr in _alla_f_rader:
                _er_b = f"✅ **#{_fr['er_rk']}**" if _fr["er_rk"] == 1 else (f"🥈 **#{_fr['er_rk']}**" if _fr["er_rk"] <= 3 else f"#{_fr['er_rk']}")
                _f_tbl.append(f"| {_fr['datum']} | **{_fr['speltyp']}** {_fr['bana']} | {_fr['avd']} | {_fr['vinnare']} ({_fr['streck_pct']}%) | {_er_b} | #{_fr['sp_rk']} |")
            st.markdown(chr(10).join(_f_tbl))
        else:
            st.caption("Inga avgjorda omgångar hittades i valt datumintervall.")

    with st.expander("\U0001f5c4\ufe0f S\u00f6k & filtrera i historiska starter (hopf\u00e4lld f\u00f6r snabb laddning)", expanded=False):
        conn_v = sqlite3.connect(db_fil); c_v = conn_v.cursor()
        c_v.execute("SELECT DISTINCT bana FROM hast_starter WHERE bana IS NOT NULL AND bana != '' ORDER BY bana")
        alla_banor = ["Alla banor"] + sorted(list({r[0].replace("Bolln?s", "Bolln\u00e4s") for r in c_v.fetchall()}))
        c_v.execute("SELECT DISTINCT klass FROM hast_starter WHERE klass IS NOT NULL AND klass != '' ORDER BY klass")
        alla_klasser = ["Alla klasser"] + [r[0] for r in c_v.fetchall()]
        fdb1, fdb2, fdb3, fdb4 = st.columns(4)
        sok_hast = fdb1.text_input("S\u00f6k h\u00e4stnamn", "", key=f"db_sok_h_{gid}")
        vald_bana = fdb2.selectbox("Bana", alla_banor, key=f"db_bn_{gid}")
        vald_klass = fdb3.selectbox("Klass", alla_klasser, key=f"db_kl_{gid}")
        vald_sm = fdb4.selectbox("Startmetod", ["Alla", "Auto", "Volt"], key=f"db_sm_{gid}")
        sql_q = "SELECT COALESCE(hs.namn, st.horse_id), st.datum, st.bana, st.spar, st.distans, st.startmetod, st.klass, st.placering, st.tid, st.odds, st.kusk, st.intjanat FROM hast_starter st LEFT JOIN hast_statistik hs ON st.horse_id = hs.horse_id WHERE 1=1"
        params = []
        if sok_hast.strip(): sql_q += " AND COALESCE(hs.namn, '') LIKE ?"; params.append(f"%{sok_hast.strip()}%")
        if vald_bana != "Alla banor": sql_q += " AND REPLACE(st.bana, 'Bolln?s', 'Bolln\u00e4s') = ?"; params.append(vald_bana)
        if vald_klass != "Alla klasser": sql_q += " AND st.klass = ?"; params.append(vald_klass)
        if vald_sm != "Alla": sql_q += " AND st.startmetod = ?"; params.append(vald_sm)
        sql_q += " ORDER BY st.datum DESC LIMIT 150"
        c_v.execute(sql_q, params)
        db_rows = c_v.fetchall()
        conn_v.close()
        if db_rows:
            db_tbl = ["| H\u00e4st | Datum | Bana | Sp\u00e5r | Distans | Start | Klass | Plac | Odds | Kusk | Intj\u00e4nat |", "| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :--- | :---: |"]
            for r_d in db_rows:
                db_tbl.append(f"| **{str(r_d[0]).replace('?', '\u00e4')}** | {r_d[1]} | {str(r_d[2]).replace('Bolln?s', 'Bolln\u00e4s')} | {r_d[3]} | {r_d[4]} | {r_d[5]} | {r_d[6]} | **{r_d[7]}** | {r_d[9]} | {str(r_d[10]).replace('?', '\u00e4')} | {int(r_d[11] or 0):,} kr |".replace(",", " "))
            st.markdown(chr(10).join(db_tbl))

    with tab_hpt_ov:
        ov_c1, ov_c2, ov_c3 = st.columns([1.2, 1.2, 2.6], gap="small")
        ov_sort = ov_c1.selectbox("Sortering", ["Egen rank", "Streck%", "Startnummer", "Odds"], key=f"ov_sort_{gid}")
        ov_dolj_strk = ov_c2.checkbox("Dölj strukna", value=True, key=f"ov_dstrk_{gid}")
        ov_c3.caption("Klicka på ett hästkort för att välja/ta bort hästen i systemet. Grönt = Topp 2 Egen rank, Blått = Rank 3–5, Röd ram = Vald i ditt system.")

        for l_ov in lopp_lista:
            avd_o = l_ov["avd"]
            v_set_o = st.session_state[f"sel_v3_{gid}_{avd_o}"]
            prio_o = st.session_state.get(f"prio_{gid}_{avd_o}", {})
            egen_o = st.session_state.get(f"egen_rk_{gid}_{avd_o}", {})
            h_list_o = [h for h in l_ov["hastar"].values() if not (ov_dolj_strk and h["Struken"])]
            if ov_sort == "Egen rank":
                h_list_o.sort(key=lambda x: (1 if x["Struken"] else 0, int(egen_o.get(str(x["StartNr"]), x.get("AutoEgenRank", 99)))))
            elif ov_sort == "Streck%":
                h_list_o.sort(key=lambda x: (1 if x["Struken"] else 0, -float(x.get("StakeDistributionPercent", 0))))
            elif ov_sort == "Odds":
                h_list_o.sort(key=lambda x: (1 if x["Struken"] else 0, float(x.get("VinnarOdds", 999))))
            else:
                h_list_o.sort(key=lambda x: x["StartNr"])

            cols_o = st.columns([0.85] + [1.0] * max(len(h_list_o), 1), gap="small")
            cols_o[0].markdown(f"<div style='background:#0284c7;color:#fff;padding:4px;border-radius:4px;font-size:0.74rem;font-weight:700;line-height:1.25;'>{speltyp}-{avd_o}<br>{l_ov.get('distans','')}m<br>{l_ov.get('startmetod','')}<br>({len(v_set_o)} valda)</div>", unsafe_allow_html=True)

            for idx_ho, ho in enumerate(h_list_o, start=1):
                nr_o = ho["StartNr"]
                erk_o = int(egen_o.get(str(nr_o), ho.get("AutoEgenRank", 99)))
                pr_lbl = prio_o.get(str(nr_o), "")
                ar_v = nr_o in v_set_o
                if ho["Struken"]:
                    bg_c, brd_c = "#e2e8f0", "#94a3b8"
                elif ar_v:
                    bg_c, brd_c = "#fecaca", "#dc2626"
                elif erk_o <= 2:
                    bg_c, brd_c = "#bbf7d0", "#16a34a"
                elif erk_o <= 5:
                    bg_c, brd_c = "#bae6fd", "#0284c7"
                else:
                    bg_c, brd_c = "#f1f5f9", "#94a3b8"

                spik_s = " ★" if ho.get("SpikForslag") else ""
                pr_tag = f" [{pr_lbl}]" if pr_lbl else ""
                kort_html = f"<div style='background:{bg_c};border:2px solid {brd_c};border-radius:4px;padding:3px 4px;font-size:0.66rem;line-height:1.2;color:#0f172a;margin-bottom:2px;'><b>{nr_o}{pr_tag}{spik_s}</b><br><span style='white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block;'>{ho['Namn']}</span><span style='color:#334155;'>{ho.get('Kusk','-').split()[-1]}</span><br><b>{ho['VinnarOdds']:.1f}</b> | Rk<b>{erk_o}</b> | <b>{ho['StakeDistributionPercent']:.1f}%</b></div>"
                cols_o[idx_ho].markdown(kort_html, unsafe_allow_html=True)
                if cols_o[idx_ho].button("Vald" if ar_v else "Välj", key=f"hpt_ov_btn_{gid}_{avd_o}_{nr_o}", type="primary" if ar_v else "secondary", disabled=ho["Struken"], use_container_width=True):
                    if ar_v: v_set_o.remove(nr_o)
                    else: v_set_o.add(nr_o)
                    st.rerun()

    with tab_enkel:
        for idx_r, (rad, r_utd, _) in enumerate(godkanda_rader[:50], start=1):
            st.caption(f"**{idx_r}.** Radvärde: **{r_utd:,} kr** • " + " | ".join(f"{h['StartNr']} {h['Namn']}" for h in rad))

    with tab_villkor:
        cv_top1, cv_top2 = st.columns([1.2, 3.5])
        if cv_top1.button("📊 Beräkna villkorsstatistik", key=f"btn_calc_vk_{gid}", type="primary", use_container_width=True):
            st.session_state[f"show_vk_{gid}"] = True
        if godkanda_rader:
            utd_l = sorted(x[1] for x in godkanda_rader)
            n_u = len(utd_l)
            ram_prob = sum(math.prod(max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001) for h in r_ram) for r_ram in itertools.product(*valda_hastar)) * 100.0 if not any(len(v) == 0 for v in valda_hastar) else 0.0
            red_prob = sum(x[2] for x in godkanda_rader) * 100.0
            kvot_p = (red_prob / max(ram_prob, 1e-6)) * 100.0
            c_s1, c_s2, c_s3 = st.columns(3)
            with c_s1:
                st.markdown("**Systemstatistik**")
                st.write(f"Ramsystemets sannolikhet: **{ram_prob:.2f}%**")
                st.write(f"Reducerat systems sannolikhet: **{red_prob:.2f}%**")
                st.write(f"Sannolikhetskvot: **{kvot_p:.1f}%**")
            with c_s2:
                st.markdown("**Radvärdesintervall**")
                st.write(f"Min: **{utd_l[0]:,} kr** | Undre kvartil: **{utd_l[n_u//4]:,} kr**".replace(",", " "))
                st.write(f"Median: **{utd_l[n_u//2]:,} kr** | Övre kvartil: **{utd_l[(3*n_u)//4]:,} kr**".replace(",", " "))
                st.write(f"Max: **{utd_l[-1]:,} kr**".replace(",", " "))
            with c_s3:
                st.markdown("**Radvärdesfördelning**")
                for b_lo, b_hi, b_lbl in [(0, 1000, "- 1 000"), (1000, 5000, "1 000 - 5 000"), (5000, 10000, "5 000 - 10 000"), (10000, 50000, "10 000 - 50 000"), (50000, 100000, "50 000 - 100 000"), (100000, 10**12, "100 000 -")]:
                    cnt_b = sum(1 for u in utd_l if b_lo <= u < b_hi)
                    st.caption(f"{b_lbl} kr: **{cnt_b:,}** ({(cnt_b/max(n_u,1))*100:.2f}%)".replace(",", " "))

        if st.session_state.get(f"show_vk_{gid}", False) and not any(len(v) == 0 for v in valda_hastar):
            st.divider()
            st.markdown("**Information om reduceringsvillkor**")
            vinnare_per_avd = {}
            for idx_rc, rc_v in enumerate(raw_races):
                for s_v in rc_v.get("starts", []):
                    if str(s_v.get("result", {}).get("place")) == "1": vinnare_per_avd[idx_rc + 1] = s_v.get("number")
            alla_ram_rader = list(itertools.product(*valda_hastar))
            tot_ram = len(alla_ram_rader)
            v_rows = ["| Reduceringstyp | Reduceringsvillkor | Kvarvarande rader | Sannolik | Kvot | Resultat | Alla rätt | 1 fel | 2 fel |", "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"]
            def _utvardera_villkor(typ_lbl, namn_lbl, pred_fn):
                godk = [r for r in alla_ram_rader if pred_fn(r)]
                kvar = len(godk)
                pct_k = (kvar / max(tot_ram, 1)) * 100.0
                sann = sum(math.prod(max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001) for h in r) for r in godk) * 100.0
                kv = (sann / max(ram_prob, 1e-6)) * 100.0
                r0 = r1 = r2 = 0
                if len(vinnare_per_avd) == len(lopp_lista):
                    for r in godk:
                        fel = sum(1 for li, h in enumerate(r) if h["StartNr"] != vinnare_per_avd.get(lopp_lista[li]["avd"]))
                        if fel == 0: r0 += 1
                        elif fel == 1: r1 += 1
                        elif fel == 2: r2 += 1
                    res_str = "✅ Satt" if r0 >= 1 else "❌ Sprack"
                else: res_str = "Ej avgjort"
                v_rows.append(f"| {typ_lbl} | {namn_lbl} | {kvar:,} ({pct_k:.1f}%) | {sann:.1f}% | {kv:.1f}% | {res_str} | **{r0}** | {r1} | {r2} |".replace(",", " "))

            for gr in alla_grupp_regler:
                _utvardera_villkor("GRUPPINTERVALL", f"{gr.get('namn', gr['falt'])}", lambda r, reg=gr: sum(1 for li, h in enumerate(r) if (lopp_lista[li]["avd"] in reg.get("lopp", set(range(1, 15)))) and reg["min"] <= h.get(reg["falt"], 0) <= reg["max"]) in reg["vinnare"])
            if anvand_abcd and any(len(v) > 0 for v in abcd_krav.values()):
                _utvardera_villkor("ABCD-REDUCERING", "Valda ABCD-krav", lambda r: all((len(abcd_krav[k]) == 0 or sum(1 for li, h in enumerate(r) if st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"])) == k) in abcd_krav[k]) for k in abcd_krav))
            if anvand_utg and utg_val:
                _utvardera_villkor("UTGÅNGAR", f"{min_utg}–{max_utg} vinnare", lambda r: min_utg <= sum(1 for li, h in enumerate(r) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
            st.markdown("\n".join(v_rows))

    with tab_databas:
        st.info("\U0001f4da Hela databasen, Statistik-Jens, Form- & Specialanalys, V\u00e4rdeanalys och Egen rank ligger nu samlat direkt under **Systeminformation / Mallar / Reducering** h\u00e4r nedanf\u00f6r!")

    with tab_kuponger:
        with st.expander("➕ Lägg till extra kupong i rättningen (utöver uppladdad fil)", expanded=True):
            _ek_namn = st.text_input("Kupongnamn", value="", key=f"ek_namn_{gid}")
            _ek_txt = st.text_input("Hästnummer per avdelning (skilj avdelningar med | )", value="10 | 1,5,11 | 4,14 | 5,10 | 1 | 1,3,5,7 | 1", key=f"ek_txt_{gid}")
            ce_b1, ce_b2 = st.columns([1.5, 1.0])
            _ek_disk_fil = os.path.join(bas_mapp, f"sparade_extra_kuponger_{gid}.json")
            if f"extra_kup_rader_{gid}" not in st.session_state and os.path.exists(_ek_disk_fil):
                try:
                    _ld_ek = json.load(open(_ek_disk_fil, encoding="utf-8"))
                    st.session_state[f"extra_kup_rader_{gid}"] = [{"namn": x["namn"], "rader": [tuple(r) for r in x["rader"]]} for x in _ld_ek]
                except Exception:
                    pass
            if ce_b1.button("✅ Lägg till kupong i rättningen", key=f"btn_add_ek_{gid}", use_container_width=True):
                _delar_ek = [d.strip() for d in _ek_txt.split("|") if d.strip()]
                _avd_l = [[int(n) for n in re.findall(r"\d+", d)] for d in _delar_ek]
                if len(_avd_l) == len(lopp_lista) and all(len(a) > 0 for a in _avd_l):
                    _ek_rader = [tuple(c) for c in itertools.product(*_avd_l)]
                    _nr_k_auto = len(st.session_state.get(f"extra_kup_rader_{gid}", [])) + 1
                    _kost_k_auto = f"{len(_ek_rader) * 0.60:.2f}".replace(".", ",")
                    _slut_k_namn = _ek_namn.strip() if _ek_namn.strip() else f"Kupong {_nr_k_auto} ({_kost_k_auto} kr)"
                    st.session_state.setdefault(f"extra_kup_rader_{gid}", []).append({"namn": _slut_k_namn, "rader": _ek_rader})
                    try:
                        json.dump([{"namn": x["namn"], "rader": [list(r) for r in x["rader"]]} for x in st.session_state[f"extra_kup_rader_{gid}"]], open(_ek_disk_fil, "w", encoding="utf-8"), ensure_ascii=False)
                    except Exception:
                        pass
                    st.success(f"Lade till '{_ek_namn}' ({len(_ek_rader)} rader)!")
                    st.rerun()
                else:
                    st.warning(f"Ange exakt {len(lopp_lista)} avdelningar åtskilda med | .")
            if st.session_state.get(f"extra_kup_rader_{gid}") and ce_b2.button("🗑️ Rensa extra kuponger", key=f"btn_clr_ek_{gid}", use_container_width=True):
                st.session_state[f"extra_kup_rader_{gid}"] = []
                if os.path.exists(_ek_disk_fil):
                    os.remove(_ek_disk_fil)
                st.rerun()
            if st.session_state.get(f"extra_kup_rader_{gid}"):
                st.markdown("**🎫 Inlagda kuponger i rättningen:**")
                for _i_ek, _obj_ek in enumerate(st.session_state[f"extra_kup_rader_{gid}"], start=1):
                    _r_ek = _obj_ek.get("rader", [])
                    _per_a = [sorted(list({r[ai] for r in _r_ek})) for ai in range(len(lopp_lista))] if _r_ek else []
                    _str_a = " | ".join(",".join(str(x) for x in s_a) for s_a in _per_a)
                    st.caption(f"**{_i_ek}. {_obj_ek.get('namn','Kupong')}** ({len(_r_ek)} rader): `{_str_a}`")
        st.markdown("### 🎫 Rätta din inlämnade ATG / HPT-kupongfil (.xml / .txt) – Synkad mellan dator & mobil")
        _moln_filer = _gh_lista_och_hamta_inlamnade()
        _aktiv_kalla_namn = None
        _raw_txt = None

        cm1, cm2 = st.columns([1.4, 1.4])
        with cm1:
            _up_filer = st.file_uploader("📤 Ladda upp en eller flera kuponger (XML, TXT eller bild PNG/JPG)", type=["xml", "txt", "hpt", "csv", "png", "jpg", "jpeg"], accept_multiple_files=True, key=f"up_ratta_{gid}")
            if _up_filer:
                _raw_txt = ""
                _aktiv_kalla_namn = ", ".join(f.name for f in _up_filer)
                for _uf_one in _up_filer:
                    _raw_b = bytes(_uf_one.getbuffer())
                    _synk_key = f"gh_synced_{gid}_{_uf_one.name}_{len(_raw_b)}"
                    if _synk_key not in st.session_state:
                        _ok_gh, _msg_gh = _gh_spara_inlamnad(_uf_one.name, _raw_b)
                        st.session_state[_synk_key] = (_ok_gh, _msg_gh)
                        if _ok_gh:
                            _gh_lista_och_hamta_inlamnade.clear()
                    if _uf_one.name.lower().endswith((".png", ".jpg", ".jpeg")):
                        _tolk_b, _ = las_valfri_bild_och_text(_uf_one, lopp_lista)
                        if len(_tolk_b) == len(lopp_lista):
                            for _comb_b in itertools.product(*[sorted(list(_tolk_b[a])) for a in range(1, len(lopp_lista) + 1)]):
                                _raw_txt += ";".join(str(x) for x in _comb_b) + "\n"
                    else:
                        _raw_txt += _raw_b.decode("utf-8", errors="ignore") + "\n"
        with cm2:
            if _moln_filer:
                _moln_opts = ["-- Ingen molnfil --"] + list(_moln_filer.keys())
                _val_moln = st.selectbox("☁️ Eller välj molnsynkad fil", _moln_opts, key=f"sel_moln_fil_{gid}")
                cm_b1, cm_b2 = st.columns(2)
                if cm_b1.button("🔄 Uppdatera molnlista", key=f"btn_upd_moln_{gid}", use_container_width=True):
                    _gh_lista_och_hamta_inlamnade.clear()
                    st.rerun()
                if cm_b2.button("🗑️ Ta bort vald molnfil", key=f"btn_del_moln_{gid}", disabled=(_val_moln == "-- Ingen molnfil --"), use_container_width=True):
                    try:
                        _tok_d = _gh_token()
                        _hdr_d = {"Authorization": f"token {_tok_d}", "Accept": "application/vnd.github.v3+json"}
                        _u_f = f"{_gh_api_base()}/inlamnade/{_val_moln}"
                        _rf_d = requests.get(_u_f, headers=_hdr_d, timeout=8)
                        if _rf_d.status_code == 200:
                            requests.delete(_u_f, headers=_hdr_d, json={"message": f"Ta bort {_val_moln}", "sha": _rf_d.json()["sha"]}, timeout=8)
                        _gh_lista_och_hamta_inlamnade.clear()
                        st.rerun()
                    except Exception as _ed:
                        st.error(f"Kunde inte ta bort filen: {_ed}")
                if _raw_txt is None and _val_moln and _val_moln != "-- Ingen molnfil --":
                    _raw_txt = _moln_filer[_val_moln]
                    _aktiv_kalla_namn = _val_moln
            else:
                st.caption("☁️ Inga molnsynkade kuponger i molnet.")
        if _raw_txt is not None or st.session_state.get(f"extra_kup_rader_{gid}"):
            try:
                _inlamnade_rader = []
                if _raw_txt and "<" in _raw_txt and "coupon" in _raw_txt.lower():
                    _idx_x = _raw_txt.find("<")
                    _rt_x = ET.fromstring(_raw_txt[_idx_x:])
                    for _cp in _rt_x.iter():
                        if "coupon" in _cp.tag.split("}")[-1].lower() and _cp.tag.split("}")[-1].lower() != "betcoupons":
                            _ben = []
                            for _lg in _cp.iter():
                                if _lg.tag.split("}")[-1].lower() in ("leg", "race"):
                                    _marks = _lg.attrib.get("marks", "")
                                    if _marks and set(_marks).issubset({"0", "1"}):
                                        _hs = [i + 1 for i, ch in enumerate(_marks) if ch == "1"]
                                    else:
                                        _hs = [int(_h.text.strip()) for _h in _lg.iter() if _h.tag.split("}")[-1].lower() in ("horse", "startnumber", "number") and _h.text and _h.text.strip().isdigit()]
                                    if _hs:
                                        _ben.append(tuple(sorted(set(_hs))))
                            if len(_ben) == len(lopp_lista):
                                for _er_comb in itertools.product(*_ben):
                                    _inlamnade_rader.append(_er_comb)
                else:
                    for _ln_r in (_raw_txt or "").splitlines():
                        _nums = [int(x) for x in re.findall(r"\d+", _ln_r)]
                        if len(_nums) == len(lopp_lista):
                            _inlamnade_rader.append(tuple(_nums))

                _kupong_buntar = []
                if _inlamnade_rader:
                    _kupong_buntar.append((_aktiv_kalla_namn or "Uppladdad fil", list(dict.fromkeys(_inlamnade_rader))))
                for _ek_p in st.session_state.get(f"extra_kup_rader_{gid}", []):
                    _kupong_buntar.append((_ek_p.get("namn", "Extra kupong"), list(dict.fromkeys(_ek_p.get("rader", [])))))
                _inlamnade_rader = [r for _, rl in _kupong_buntar for r in rl]
                st.success(f"✅ Laddade in **{len(_inlamnade_rader):,} unika rader** från **{_aktiv_kalla_namn or "Manuellt inlagda kuponger"}**!".replace(",", " "))

                if st.button("🔄 Hämta live-resultat från ATG & rätta filen nu", type="primary", key=f"btn_ratta_nu_{gid}"):
                    _api_r = "https://www." + "atg.se/services/" + "racinginfo/v1/api"
                    _g_res = requests.get(f"{_api_r}/games/{gid}", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=10).json()
                    _vinnare_per_avd = {}
                    for _r_idx, _rc_o in enumerate(_g_res.get("races", []), start=1):
                        _vin_nrs = set()
                        for _st_o in _rc_o.get("starts", []):
                            _pl_o = str(_st_o.get("result", {}).get("place", "") or _st_o.get("place", ""))
                            if _pl_o == "1":
                                _vin_nrs.add(int(_st_o["number"]))
                        if _vin_nrs:
                            _vinnare_per_avd[_r_idx] = _vin_nrs
                    st.session_state[f"live_vin_{gid}"] = _vinnare_per_avd
                    hamta_spel_data.clear()
                    st.rerun()

                _vin_map = dict(st.session_state.get(f"live_vin_{gid}", {}))
                if not _vin_map:
                    for _ri_a, _rc_a in enumerate(raw_races, start=1):
                        _vs_a = {int(_so["number"]) for _so in _rc_a.get("starts", []) if str(_so.get("result", {}).get("place", "") or _so.get("place", "")) == "1"}
                        if _vs_a:
                            _vin_map[_ri_a] = _vs_a
                if _vin_map:
                    _avgjorda = len(_vin_map)
                    _levande_7 = _levande_6 = _levande_5 = 0
                    _exempel_7 = []
                    for _rad_c in _inlamnade_rader:
                        _fel = sum(1 for _a_i, _v_set in _vin_map.items() if _rad_c[_a_i - 1] not in _v_set)
                        if _fel == 0:
                            _levande_7 += 1
                            if len(_exempel_7) < 10: _exempel_7.append(_rad_c)
                        elif _fel == 1: _levande_6 += 1
                        elif _fel == 2: _levande_5 += 1

                    _vin_txt = "  |  ".join(f"**Avd {a}:** {', '.join(str(x) for x in sorted(vs))}" for a, vs in sorted(_vin_map.items()))
                    st.info(f"🏁 **Avgjorda avdelningar ({_avgjorda}/{len(lopp_lista)}):** {_vin_txt}")
                    _top_utd_kr = {}
                    try:
                        _g_top_po = requests.get(f"{API_BASE}/games/{gid}", headers=HEADERS, timeout=6).json()
                        def _skanna_top_po(o_x):
                            if isinstance(o_x, dict):
                                if "payouts" in o_x and o_x["payouts"]:
                                    po_x = o_x["payouts"]
                                    if isinstance(po_x, dict):
                                        for kp_x, vp_x in po_x.items():
                                            if str(kp_x).strip().isdigit():
                                                amt_x = vp_x.get("amount", 0) if isinstance(vp_x, dict) else vp_x
                                                if amt_x: _top_utd_kr[int(str(kp_x).strip())] = int(round(float(amt_x) / 100.0))
                                    elif isinstance(po_x, list):
                                        for vp_x in po_x:
                                            if isinstance(vp_x, dict):
                                                kn_x = vp_x.get("numberOfCorrect") or vp_x.get("correct") or vp_x.get("winners")
                                                amt_x = vp_x.get("amount") or vp_x.get("payout") or 0
                                                if kn_x is not None and str(kn_x).strip().isdigit() and amt_x:
                                                    _top_utd_kr[int(str(kn_x).strip())] = int(round(float(amt_x) / 100.0))
                                for v_sub in o_x.values(): _skanna_top_po(v_sub)
                            elif isinstance(o_x, list):
                                for v_sub in o_x: _skanna_top_po(v_sub)
                        _skanna_top_po(_g_top_po.get("pools", {}).get(speltyp, _g_top_po))
                    except Exception:
                        pass

                    _u7, _u6, _u5 = (_top_utd_kr.get(7, 0), _top_utd_kr.get(6, 0), _top_utd_kr.get(5, 0)) if _avgjorda >= len(lopp_lista) else (0, 0, 0)
                    _v7, _v6, _v5 = _levande_7 * _u7, _levande_6 * _u6, _levande_5 * _u5
                    _v_tot = _v7 + _v6 + _v5

                    mc1, mc2, mc3 = st.columns(3)
                    mc1.metric("🏆 Chans på 7 rätt", f"{_levande_7} rader", delta=(f"{_u7:,} kr/rad → {_v7:,} kr".replace(",", " ") if _u7 else None))
                    mc2.metric("🥈 Chans på 6 rätt", f"{_levande_6} rader", delta=(f"{_u6:,} kr/rad → {_v6:,} kr".replace(",", " ") if _u6 else None))
                    mc3.metric("🥉 Chans på 5 rätt", f"{_levande_5} rader", delta=(f"{_u5:,} kr/rad → {_v5:,} kr".replace(",", " ") if _u5 else None))
                    if _top_utd_kr and _avgjorda >= len(lopp_lista):
                        st.success(
                            f"💰 **Utdelning & vinst på inlämnat system:** "
                            f"7 rätt: **{_levande_7} × {_u7:,} kr = {_v7:,} kr**  |  "
                            f"6 rätt: **{_levande_6} × {_u6:,} kr = {_v6:,} kr**  |  "
                            f"5 rätt: **{_levande_5} × {_u5:,} kr = {_v5:,} kr**  →  "
                            f"**Total vinst: {_v_tot:,} kr**".replace(",", " ")
                        )
                    if _exempel_7:
                        with st.expander(f"Visa levande 7-rättsrader (visar {len(_exempel_7)} av {_levande_7})", expanded=False):
                            for _r7 in _exempel_7:
                                st.code(" - ".join(str(x) for x in _r7))
                else:
                    st.caption("Klicka på **🔄 Hämta live-resultat från ATG & rätta filen nu** för att se hur många rader som lever!")
                if "_kupong_buntar" in locals() and _kupong_buntar:
                    st.markdown("#### 🧾 Rättning per kupong (separata utan att blanda hästar)")
                    for _kb_i, (_kb_namn, _kb_rader) in enumerate(_kupong_buntar, start=1):
                        _kb_7 = sum(1 for _rc in _kb_rader if all(_rc[_ai - 1] in _vin_map[_ai] for _ai in _vin_map)) if "_vin_map" in locals() and _vin_map else len(_kb_rader)
                        _kb_6 = sum(1 for _rc in _kb_rader if sum(1 for _ai in _vin_map if _rc[_ai - 1] not in _vin_map[_ai]) == 1) if "_vin_map" in locals() and _vin_map else 0
                        _kb_5 = sum(1 for _rc in _kb_rader if sum(1 for _ai in _vin_map if _rc[_ai - 1] not in _vin_map[_ai]) == 2) if "_vin_map" in locals() and _vin_map else 0
                        _kb_kost = len(_kb_rader) * 0.60
                        _per_avd_sets = [sorted(list({r[ai] for r in _kb_rader})) for ai in range(len(lopp_lista))] if _kb_rader else []
                        _avd_vis = "  |  ".join(f"**Avd {ai+1}:** {','.join(str(x) for x in s_a)}" for ai, s_a in enumerate(_per_avd_sets))
                        with st.container(border=True):
                            st.markdown(f"**Kupong {_kb_i}: {_kb_namn}** • **{len(_kb_rader):,} rader** (**{_kb_kost:,.2f} kr**)".replace(",", " "))
                            st.caption(_avd_vis)
                            st.write(f"**{len(lopp_lista)} rätt:** {_kb_7} rader  |  **{len(lopp_lista)-1} rätt:** {_kb_6} rader  |  **{len(lopp_lista)-2} rätt:** {_kb_5} rader")
                    _fil_grupper = {}
                    for _kb_idx, (_kb_namn, _kb_rader) in enumerate(_kupong_buntar):
                        _sub_g = {}
                        for _fr in _kb_rader:
                            _sub_g.setdefault(tuple(_fr[:-1]), set()).add(_fr[-1])
                        for _pref_k, _sset_k in _sub_g.items():
                            _fil_grupper[(_kb_idx, _pref_k)] = _sset_k
            except Exception as _e_up:
                st.error(f"Kunde inte tolka filen: {_e_up}")
        st.divider()
        ck1, ck2, ck3, ck4 = st.columns(4)
        anv_res_ratta = ck1.checkbox("🔄 Ersätt strukna med reserver", value=True, key=f"kup_res_{gid}")
        auto_ratta_live = ck2.checkbox("⚡ Automatisk live-rättning", value=True, key=f"kup_auto_{gid}")
        bara_vinst = ck3.checkbox("Bara kuponger med vinstchans", value=False, key=f"kup_bv_{gid}")
        visa_vinstlista = ck4.checkbox("🏆 Visa vinstlista (ATG)", value=False, key=f"kup_vl_{gid}")

        _smyg_max = st.session_state.setdefault(f"smygen_max_{gid}", len(lopp_lista))
        sm_cols = st.columns([1.2] + [0.45]*len(lopp_lista) + [0.85], gap="small")
        sm_cols[0].markdown("<div style='font-weight:700;font-size:0.78rem;padding-top:3px;'>🕵️ Smygen:</div>", unsafe_allow_html=True)
        for _si in range(1, len(lopp_lista) + 1):
            if sm_cols[_si].button(str(_si), key=f"smyg_b_{gid}_{_si}", type="primary" if _smyg_max == _si else "secondary", use_container_width=True):
                st.session_state[f"smygen_max_{gid}"] = _si
                st.rerun()
        if sm_cols[-1].button("Alla", key=f"smyg_all_{gid}", use_container_width=True):
            st.session_state[f"smygen_max_{gid}"] = len(lopp_lista)
            st.rerun()

        vinnare_map = {}
        for idx_rc, rc_v in enumerate(raw_races, start=1):
            if idx_rc > st.session_state.get(f"smygen_max_{gid}", len(lopp_lista)):
                continue
            for s_v in rc_v.get("starts", []):
                if str(s_v.get("result", {}).get("place")) == "1": vinnare_map[idx_rc] = s_v.get("number")

        res_ordning = {}
        for l_r in lopp_lista:
            avd_r = l_r["avd"]
            rm_l = st.session_state.get(f"res_avd_{gid}_{avd_r}", {})
            r1 = next((int(k) for k, v in rm_l.items() if v == "1"), None)
            r2 = next((int(k) for k, v in rm_l.items() if v == "2"), None)
            atg_ord = [nr for nr, h in sorted(l_r["hastar"].items(), key=lambda x: -x[1]["StakeDistributionPercent"]) if not h["Struken"]]
            res_ordning[avd_r] = [x for x in ([r1, r2] + atg_ord) if x is not None and not l_r["hastar"][x]["Struken"]]

        if not grupper and not any(len(v) == 0 for v in valda_hastar):
            _ram_nrs = [[int(h["StartNr"]) for h in v] for v in valda_hastar]
            grupper = {comb: set(_ram_nrs[-1]) for comb in itertools.product(*_ram_nrs[:-1])}
        kupong_resultat = []
        for k_idx, (pref, sset) in enumerate(grupper.items(), start=1):
            _real_pref = pref[1] if (isinstance(pref, tuple) and len(pref) == 2 and isinstance(pref[1], tuple)) else pref
            avd_val_lista = list(_real_pref) + [sset]
            effektiva_avd = []
            for avd_i, val in enumerate(avd_val_lista, start=1):
                orig_set = set(val) if isinstance(val, set) else {val}
                eff_set = set()
                h_dict_avd = lopp_lista[avd_i - 1]["hastar"]
                for h_nr in orig_set:
                    if h_nr in h_dict_avd and not h_dict_avd[h_nr]["Struken"]: eff_set.add(h_nr)
                    elif anv_res_ratta:
                        kand_res = [r_nr for r_nr in res_ordning.get(avd_i, []) if r_nr not in orig_set and r_nr not in eff_set]
                        if kand_res: eff_set.add(kand_res[0])
                effektiva_avd.append(eff_set)
            traffar = sum(1 for avd_i, v_nr in vinnare_map.items() if v_nr in effektiva_avd[avd_i - 1])
            max_mojliga = len(lopp_lista) - (len(vinnare_map) - traffar)
            kup_rader = math.prod(max(len(s), 1) for s in effektiva_avd)
            if bara_vinst and max_mojliga < len(lopp_lista) - 2: continue
            kupong_resultat.append({"nr": k_idx, "rader": kup_rader, "ratt": traffar, "max_ratt": max_mojliga, "avd_sets": effektiva_avd})

        st.markdown("### 📋 Detaljerad vinnarinformation")
        dv_rows = [
            "| Avd | System kvar | Värde | Nr | Prio | Namn | Bana | Kusk | Tränare | Insats% | Täckning |",
            "| :---: | :---: | :---: | :---: | :---: | :--- | :---: | :--- | :--- | :---: | :---: |"
        ]
        _atg_off_v = _hamta_atg_officiella_varden(spel_json, speltyp)
        kvar_system = oms_est / max(radpris, 0.1)
        for l_dv in lopp_lista:
            avd_d = l_dv["avd"]
            v_nr_d = vinnare_map.get(avd_d)
            if v_nr_d and v_nr_d in l_dv["hastar"]:
                hd_v = l_dv["hastar"][v_nr_d]
                ins_pct = float(hd_v.get("StakeDistributionPercent", 0) or 0)
                _off_row = _atg_off_v.get(avd_d, {})
                kvar_system = _off_row["kvar"] if _off_row.get("kvar", 0) > 0 else max(1, int(round(kvar_system * max(ins_pct / 100.0, 0.005))))
                varde_kr = _off_row["varde"] if _off_row.get("varde", 0) > 0 else 0
                prio_d = st.session_state.get(f"prio_{gid}_{avd_d}", {}).get(str(v_nr_d), "-") or "-"
                bana_d = berakna_bana_avstand(hd_v.get("HemmaBana", ""), valt_spel["bana"]).split()[0]
                tack_rader = sum(kr["rader"] for kr in kupong_resultat if v_nr_d in kr["avd_sets"][avd_d - 1])
                tot_k_rader = max(sum(kr["rader"] for kr in kupong_resultat), 1)
                tack_pct = (tack_rader / tot_k_rader) * 100.0
                mark_s = "✅" if tack_rader > 0 else "❌"
                dv_rows.append(
                    f"| {mark_s} **{speltyp}-{avd_d}** | {kvar_system:,} | **{varde_kr:,} kr** | **{v_nr_d}** | **{prio_d}** | **{hd_v['Namn']}** | {bana_d} | {hd_v.get('Kusk','-')} | {hd_v.get('Tranare','-')} | {ins_pct:.2f}% | {tack_pct:.1f}% ({tack_rader}) |".replace(",", " ")
                )
            else:
                dv_rows.append(f"| ⏳ **{speltyp}-{avd_d}** | - | - | - | - | *Ej avgjort* | - | - | - | - | - |")
        st.markdown("\n".join(dv_rows))
        st.divider()

        c_kr1, c_kr2 = st.columns([2.5, 1.5])
        with c_kr1:
            st.markdown(f"**Kuponger ({len(kupong_resultat)} st)** • Avgjorda lopp: **{len(vinnare_map)} / {len(lopp_lista)}**")
            k_tbl = [f"| Kupong | Rader | Rätt | Max | " + " | ".join(f"{speltyp}-{l['avd']}" for l in lopp_lista) + " |", "| :---: | :---: | :---: | :---: | " + " | ".join(":---:" for _ in lopp_lista) + " |"]
            for kr in sorted(kupong_resultat, key=lambda x: (-x["ratt"], -x["max_ratt"], x["nr"]))[:100]:
                _har_alla_chans = (kr["max_ratt"] == len(lopp_lista))
                _rad_ikon = "🟢" if _har_alla_chans else ("🟡" if kr["max_ratt"] == len(lopp_lista) - 1 else "🔴")
                avd_cells = [f"✅ **{','.join(str(x) for x in sorted(aset))}**" if vinnare_map.get(ai) in aset else (f"❌ {','.join(str(x) for x in sorted(aset))}" if vinnare_map.get(ai) else ",".join(str(x) for x in sorted(aset))) for ai, aset in enumerate(kr["avd_sets"], start=1)]
                k_tbl.append(f"| {_rad_ikon} {kr['nr']} | {kr['rader']} | **{kr['ratt']}** | **{kr['max_ratt']}** | " + " | ".join(avd_cells) + " |")
            st.markdown("\n".join(k_tbl))
        with c_kr2:
            n_avd_tot = len(lopp_lista)
            if "_inlamnade_rader" in locals() and _inlamnade_rader and len(vinnare_map) > 0:
                r_tot_alla = sum(1 for _rc in _inlamnade_rader if sum(1 for _ai, _vn in vinnare_map.items() if _rc[_ai - 1] != _vn) == 0)
                r_tot_1fel = sum(1 for _rc in _inlamnade_rader if sum(1 for _ai, _vn in vinnare_map.items() if _rc[_ai - 1] != _vn) == 1)
                r_tot_2fel = sum(1 for _rc in _inlamnade_rader if sum(1 for _ai, _vn in vinnare_map.items() if _rc[_ai - 1] != _vn) == 2)
            else:
                r_tot_alla = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot)
                r_tot_1fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot - 1)
                r_tot_2fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot - 2)
            _kup_utd_m = _cacha_atg_utdelning(gid, speltyp) if len(vinnare_map) >= n_avd_tot else {}
            _st_u0 = int(_kup_utd_m.get(n_avd_tot, 0))
            _st_u1 = int(_kup_utd_m.get(n_avd_tot - 1, 0))
            _st_u2 = int(_kup_utd_m.get(n_avd_tot - 2, 0))
            _st_v0, _st_v1, _st_v2 = r_tot_alla * _st_u0, r_tot_1fel * _st_u1, r_tot_2fel * _st_u2
            _st_vtot = _st_v0 + _st_v1 + _st_v2
            st.markdown(
                f"<div class='hpt-box'><div class='hpt-hdr'>Status & Utdelning</div>"
                f"<div style='font-size:0.76rem; line-height:1.50;'>"
                f"<b>{r_tot_alla:,}</b> rader med {n_avd_tot} rätt ({_st_u0:,} kr) = <b>{_st_v0:,} kr</b><br>"
                f"<b>{r_tot_1fel:,}</b> rader med {n_avd_tot - 1} rätt ({_st_u1:,} kr) = <b>{_st_v1:,} kr</b><br>"
                f"<b>{r_tot_2fel:,}</b> rader med {n_avd_tot - 2} rätt ({_st_u2:,} kr) = <b>{_st_v2:,} kr</b>"
                f"<hr style='margin:4px 0;'><b>Total vinst: {_st_vtot:,} kr</b></div></div>".replace(",", " "),
                unsafe_allow_html=True
            )

            nasta_avd = next((l["avd"] for l in lopp_lista if l["avd"] not in vinnare_map), None)
            nasta_rader = []
            if nasta_avd:
                l_nx = lopp_lista[nasta_avd - 1]
                for h_nr in sorted(list(st.session_state[f"sel_v3_{gid}_{nasta_avd}"])):
                    if h_nr not in l_nx["hastar"]: continue
                    h_obj = l_nx["hastar"][h_nr]
                    ra = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot and h_nr in kr["avd_sets"][nasta_avd - 1])
                    r1 = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot - 1 and h_nr in kr["avd_sets"][nasta_avd - 1])
                    r2 = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == n_avd_tot - 2 and h_nr in kr["avd_sets"][nasta_avd - 1])
                    nasta_rader.append(f"<b>{h_nr}</b> {h_obj['Namn']} <span style='float:right;'>({ra}/{r1}/{r2})</span>")
            max_vinst_est = int(oms_est * aterbet) if r_tot_alla > 0 else 0
            nx_html = "<br>".join(nasta_rader) if nasta_rader else "<i>Alla avdelningar avgjorda</i>"
            st.markdown(
                f"<div class='hpt-box'><div class='hpt-hdr'>Nästa lopp {f'({speltyp}-{nasta_avd})' if nasta_avd else ''}</div>"
                f"<div style='font-size:0.75rem; line-height:1.45;'>{nx_html}<br><br>"
                f"<b>Maxvinst: {max_vinst_est:,} kr</b></div></div>".replace(",", " "),
                unsafe_allow_html=True
            )

            utd_map_kr = {}
            utd_rader = []
            try:
                _g_p_res = {"pools": {speltyp: {"result": {"payouts": {str(k): {"amount": v * 100} for k, v in _cacha_atg_utdelning(gid, speltyp).items()}}}}}
                def _skanna_payouts(obj):
                    if isinstance(obj, dict):
                        if "payouts" in obj and obj["payouts"]:
                            po = obj["payouts"]
                            if isinstance(po, dict):
                                for kp, vp in po.items():
                                    if str(kp).strip().isdigit():
                                        amt = (vp.get("payout") or vp.get("amount") or 0) if isinstance(vp, dict) else vp
                                        if amt: utd_map_kr[int(str(kp).strip())] = int(round(float(amt) / 100.0))
                            elif isinstance(po, list):
                                for vp in po:
                                    if isinstance(vp, dict):
                                        kn = vp.get("numberOfCorrect") or vp.get("correct") or vp.get("winners")
                                        amt = vp.get("payout") or vp.get("amount") or 0
                                        if kn is not None and str(kn).strip().isdigit() and amt:
                                            utd_map_kr[int(str(kn).strip())] = int(round(float(amt) / 100.0))
                        for v_sub in obj.values():
                            _skanna_payouts(v_sub)
                    elif isinstance(obj, list):
                        for v_sub in obj:
                            _skanna_payouts(v_sub)
                _skanna_payouts(_g_p_res.get("pools", {}).get(speltyp, _g_p_res))
            except Exception:
                pass

            for k_i in sorted(utd_map_kr.keys(), reverse=True):
                utd_rader.append(f"<b>{k_i} rätt:</b> {utd_map_kr[k_i]:,} kr".replace(",", " "))
            if not utd_rader and r_tot_alla > 0 and godkanda_rader:
                utd_rader.append(f"<b>{n_avd_tot} rätt (uppsk.):</b> {min(x[1] for x in godkanda_rader):,} kr".replace(",", " "))
            utd_html = "<br>".join(utd_rader) if utd_rader else "<i>Väntar på ATG-utdelning...</i>"
            st.markdown(
                f"<div class='hpt-box'><div class='hpt-hdr'>Lägsta utdelning</div>"
                f"<div style='font-size:0.75rem; line-height:1.45;'>{utd_html}</div></div>",
                unsafe_allow_html=True
            )

            res_lista_html = []
            for l_rs in lopp_lista:
                a_rs = l_rs["avd"]
                vn_rs = vinnare_map.get(a_rs)
                if vn_rs and vn_rs in l_rs["hastar"]:
                    res_lista_html.append(f"<b>{a_rs}:</b> {vn_rs} {l_rs['hastar'][vn_rs]['Namn']}")
                else:
                    res_lista_html.append(f"<b>{a_rs}:</b> -")
            vinst_rader_html = []
            total_vinst_kr = 0
            if len(vinnare_map) == n_avd_tot:
                for grp_r in [n_avd_tot, n_avd_tot - 1, n_avd_tot - 2]:
                    if grp_r < 4: continue
                    ant_v_rader = 0
                    for kr in kupong_resultat:
                        antal_traff = [1 if vinnare_map.get(ai) in aset else 0 for ai, aset in enumerate(kr["avd_sets"], start=1)]
                        if sum(antal_traff) == grp_r:
                            ant_v_rader += math.prod(max(len(aset), 1) if vinnare_map.get(ai) not in aset else 1 for ai, aset in enumerate(kr["avd_sets"], start=1))
                    utd_en_rad = utd_map_kr.get(grp_r, 0)
                    total_vinst_kr += ant_v_rader * utd_en_rad * flerbong_mult
                    vinst_rader_html.append(f"<b>{grp_r} rätt ({ant_v_rader}):</b> {utd_en_rad:,} kr".replace(",", " "))
                vinst_rader_html.append(f"<hr style='margin:4px 0;'><b>Total Vinst: {total_vinst_kr:,} kr</b>".replace(",", " "))
            st.markdown(
                f"<div class='hpt-box'><div class='hpt-hdr'>Resultat</div>"
                f"<div style='font-size:0.75rem; line-height:1.45;'>{'<br>'.join(res_lista_html)}"
                f"{'<br><br>' + '<br>'.join(vinst_rader_html) if vinst_rader_html else ''}</div></div>",
                unsafe_allow_html=True
            )
        if visa_vinstlista:
            with st.expander("🏆 Vinstlista – Utdelning & vinnande system (ATG)", expanded=True):
                _vl_rows = ["| Vinstklass | Utdelning per rad | Antal vinnande system (uppsk.) | Pott |", "| :--- | :---: | :---: | :---: |"]
                for _vk_i in sorted(utd_map_kr.keys(), reverse=True):
                    _u_val = utd_map_kr[_vk_i]
                    _pott_vk = int(round(oms_est * (0.26 if _vk_i == n_avd_tot else (0.14 if _vk_i == n_avd_tot - 1 else 0.25))))
                    _ant_v_sys = max(1, int(round(_pott_vk / max(_u_val, 1))))
                    _vl_rows.append(f"| **{_vk_i} rätt** | **{_u_val:,} kr** | {_ant_v_sys:,} st | {_pott_vk:,} kr |".replace(",", " "))
                st.markdown(chr(10).join(_vl_rows))

        if len(vinnare_map) == len(lopp_lista):
            with st.expander("📊 Automatisk Resultatanalys – Vad satt och vad blev fel mot dina villkor?", expanded=True):
                _vinnar_obj = [lopp_lista[a - 1]["hastar"][vn] for a, vn in sorted(vinnare_map.items()) if vn in lopp_lista[a - 1]["hastar"]]
                if len(_vinnar_obj) == len(lopp_lista):
                    _sum_ins = round(sum(float(h.get("StakeDistributionPercent", 0) or 0) for h in _vinnar_obj), 1)
                    _sum_atg = sum(int(h.get("RankATG", 1) or 1) for h in _vinnar_obj)
                    _sum_er = sum(int(st.session_state.get(f"egen_rk_{gid}_{lopp_lista[i]['avd']}", {}).get(str(h["StartNr"]), h.get("AutoEgenRank", 1))) for i, h in enumerate(_vinnar_obj))
                    _sum_odd = round(sum(float(h.get("VinnarOdds", 1) or 1) for h in _vinnar_obj), 1)
                    _sum_sp = sum(int(h.get("StartNr", 1) or 1) for h in _vinnar_obj)
                    _kalib_ref = _cacha_json_fil(os.path.join(bas_mapp, "hpt_intervall_kalib.json"), 0).get("intervall", {})
                    _ra_rows = ["| Variabel | Omgångens utfall | 10-års normalintervall | Status |", "| :--- | :---: | :---: | :--- |"]
                    for _lbl_a, _utfall_v, _k_nyck in [
                        ("Insatsfördelningssumma (%)", _sum_ins, "Insatsfördelningssumma"),
                        ("Spårsumma", _sum_sp, "Spårsumma"),
                        ("ATG-ranksumma", _sum_atg, "ATG-ranksumma"),
                        ("Summa Egen rank", _sum_er, "Summa egen rank"),
                        ("Oddssumma", _sum_odd, "Oddssumma")
                    ]:
                        _rng = _kalib_ref.get(_k_nyck, [0, 9999])
                        _inom = (_rng[0] <= _utfall_v <= _rng[1])
                        _st_t = "✅ Inom intervall" if _inom else (f"❌ Sprack ({'för lågt' if _utfall_v < _rng[0] else 'för högt'})")
                        _ra_rows.append(f"| **{_lbl_a}** | **{_utfall_v}** | {_rng[0]} – {_rng[1]} | {_st_t} |")
                    st.markdown(chr(10).join(_ra_rows))

        ev_avd = nasta_avd or len(lopp_lista)
        with st.expander(f"💰 EVENTUELLA VÄRDEN INFÖR AVD {ev_avd} ({speltyp}-{ev_avd})", expanded=True):
            ev_avd_sel = st.selectbox("Välj avdelning för eventuella värden", [l["avd"] for l in lopp_lista], index=ev_avd - 1, format_func=lambda a: f"{speltyp}-{a}", key=f"ev_sel_avd_{gid}")
            l_ev = lopp_lista[ev_avd_sel - 1]
            rc_ev = raw_races[ev_avd_sel - 1] if ev_avd_sel - 1 < len(raw_races) else {}
            vinnare_ev_nr = vinnare_map.get(ev_avd_sel)

            atg_ev_map = {}
            for s_ev in rc_ev.get("starts", []):
                nr_s_ev = s_ev.get("number")
                pp_obj = s_ev.get("pools", {}).get(speltyp, {}).get("potentialPayouts") or s_ev.get("potentialPayouts")
                if isinstance(pp_obj, dict) and pp_obj:
                    atg_ev_map[nr_s_ev] = pp_obj

            st.caption("Tabellen visar vad utdelningen blir om hästen vinner (* = Över 1 000 000 kr / Jackpot).")
            ev_rows = [f"| Häst | {n_avd_tot} RÄTT | {n_avd_tot - 1} RÄTT | {n_avd_tot - 2} RÄTT |", "| :--- | :---: | :---: | :---: |"]

            prob_ovriga = 1.0
            sum_inv_p_ovr = 0.0
            for a_done, w_done in vinnare_map.items():
                if a_done != ev_avd_sel and w_done in lopp_lista[a_done - 1]["hastar"]:
                    p_d = max(float(lopp_lista[a_done - 1]["hastar"][w_done].get("StakeDistributionPercent", 1.0) or 1.0) / 100.0, 0.002)
                    prob_ovriga *= p_d
                    sum_inv_p_ovr += (1.0 - p_d) / p_d

            pott_topp = oms_est * 0.65
            pott_1fel = oms_est * 0.14
            pott_2fel = oms_est * 0.25
            tot_inlamnade_sys = oms_est / max(radpris, 0.1)

            for nr_e, h_e in sorted(l_ev["hastar"].items()):
                if h_e["Struken"]:
                    ev_rows.append(f"| {nr_e} {h_e['Namn']} | Struken | Struken | Struken |")
                    continue

                if vinnare_ev_nr == nr_e and "_top_utd_kr" in locals() and _top_utd_kr.get(n_avd_tot):
                    v_top = float(_top_utd_kr.get(n_avd_tot, 0))
                    v_1f = float(_top_utd_kr.get(n_avd_tot - 1, 0))
                    v_2f = float(_top_utd_kr.get(n_avd_tot - 2, 0))
                elif nr_e in atg_ev_map:
                    ep = atg_ev_map[nr_e]
                    v_top = (ep.get(str(n_avd_tot), {}).get("amount", 0) if isinstance(ep.get(str(n_avd_tot)), dict) else ep.get(str(n_avd_tot), 0)) / 100.0
                    v_1f = (ep.get(str(n_avd_tot - 1), {}).get("amount", 0) if isinstance(ep.get(str(n_avd_tot - 1)), dict) else ep.get(str(n_avd_tot - 1), 0)) / 100.0
                    v_2f = (ep.get(str(n_avd_tot - 2), {}).get("amount", 0) if isinstance(ep.get(str(n_avd_tot - 2)), dict) else ep.get(str(n_avd_tot - 2), 0)) / 100.0
                else:
                    p_h = max(float(h_e.get("StakeDistributionPercent", 0.5) or 0.5) / 100.0, 0.001)
                    sys_top = max(tot_inlamnade_sys * prob_ovriga * p_h, 0.1)
                    inv_tot = sum_inv_p_ovr + ((1.0 - p_h) / p_h)
                    sys_1fel = max(sys_top * max(inv_tot, 1.0), 1.0)
                    sys_2fel = max(sys_top * max((inv_tot ** 2) * 0.42, 1.0), 1.0)
                    v_top = (oms_est * 0.26) / max(sys_top * 0.0245, 1.0)
                    v_1f = pott_1fel / sys_1fel
                    v_2f = pott_2fel / sys_2fel

                s_top = "*" if v_top > 1000000 else f"{int(round(v_top)):,} kr".replace(",", " ")
                win_badge = " ✅" if vinnare_ev_nr == nr_e else ""
                ev_rows.append(f"| **{nr_e}** {h_e['Namn']}{win_badge} | **{s_top}** | {int(round(v_1f)):,} kr | {int(round(v_2f)):,} kr |".replace(",", " "))
            st.markdown(chr(10).join(ev_rows))

    with flikar[13]:
        st.markdown("### 🏷️ HPT7 Kategorivillkor & 10-års-kalibrerade Intervall")
        _kalib_f2 = os.path.join(bas_mapp, "hpt_intervall_kalib.json")
        _kalib_data2 = json.load(open(_kalib_f2, "r", encoding="utf-8")) if os.path.exists(_kalib_f2) else {}
        _n_avd_k = len(lopp_lista)

        with st.expander("📏 Visa 10-års-kalibrerade HPT7-normalintervall", expanded=False):
            _k_iv = _kalib_data2.get("intervall", {})
            for _iv_k, _iv_v in _k_iv.items():
                st.write(f"• **{_iv_k}**: `{_iv_v[0]}` – `{_iv_v[1]}`")

        _kat_lista = [
            "Favoriter", "Storfavoriter", "Ej storfavoriter", "Megafavoriter", "Ej megafavoriter",
            "Knappa favoriter", "Överraskning", "Skräll", "Storskräll",
            "2- och 3-handare", "Mellanspelade", "Hemmahästar", "Utländska hästar"
        ]
        _kat_state = st.session_state.setdefault(f"hpt_kat_cfg_{gid}", {})
        for _kn in _kat_lista:
            _kat_state.setdefault(_kn, {"aktiv": False, "antal": set(range(0, _n_avd_k + 1)), "lopp": set(range(1, _n_avd_k + 1))})

        ck_top1, ck_top2 = st.columns([1.4, 2.6])
        if ck_top1.button("⚡ Ladda 10-års-kalibrerade kategorivillkor", type="primary", key=f"btn_load_kalib_kat_{gid}", use_container_width=True):
            _k_kv = _kalib_data2.get("kategorier", {})
            for _kn, _ant_l in _k_kv.items():
                if _kn in _kat_state and _ant_l:
                    _kat_state[_kn]["antal"] = {x for x in _ant_l if 0 <= x <= _n_avd_k}
                    _kat_state[_kn]["aktiv"] = True
            st.session_state[f"red_katv_{gid}"] = True
            st.rerun()
        ck_top2.caption("Klicka på **0..7** för tillåtet antal vinnare och **1..7** för vilka lopp villkoret gäller i.")

        for _kn in _kat_lista:
            rk_c = st.columns([1.6] + [0.22]*(_n_avd_k + 1) + [0.35] + [0.22]*_n_avd_k)
            _k_akt = rk_c[0].checkbox(_kn, value=_kat_state[_kn]["aktiv"], key=f"chk_kv_{gid}_{_kn}")
            _kat_state[_kn]["aktiv"] = _k_akt
            if _k_akt:
                st.session_state[f"red_katv_{gid}"] = True
            for _a_i in range(0, _n_avd_k + 1):
                _on_a = _a_i in _kat_state[_kn]["antal"]
                if rk_c[1 + _a_i].button(str(_a_i), key=f"kv_ant_{gid}_{_kn}_{_a_i}", type="primary" if _on_a else "secondary"):
                    if _on_a: _kat_state[_kn]["antal"].discard(_a_i)
                    else: _kat_state[_kn]["antal"].add(_a_i)
                    _kat_state[_kn]["aktiv"] = True
                    st.session_state[f"red_katv_{gid}"] = True
                    st.rerun()
            rk_c[2 + _n_avd_k].markdown("<div style='text-align:right;font-size:0.72rem;padding-top:3px;'>Lopp</div>", unsafe_allow_html=True)
            for _l_i in range(1, _n_avd_k + 1):
                _on_l = _l_i in _kat_state[_kn]["lopp"]
                if rk_c[3 + _n_avd_k + (_l_i - 1)].button(str(_l_i), key=f"kv_lp_{gid}_{_kn}_{_l_i}", type="primary" if _on_l else "secondary"):
                    if _on_l: _kat_state[_kn]["lopp"].discard(_l_i)
                    else: _kat_state[_kn]["lopp"].add(_l_i)
                    st.rerun()


with flik_ratta:
    st.subheader("🔴 Live-rättning – Följ ditt system lopp för lopp")
    if not st.checkbox("Aktivera Live-rättning (hämtar live-resultat från ATG)", value=False, key="aktivera_live_ratta"):
        st.info("Kryssa i **Aktivera Live-rättning** när tävlingarna startat kl. 15:00 för att följa loppen live.")
        st.stop()
    kal_r = hamta_kalender()
    if kal_r:
        _r_keys = list(kal_r.keys())
        _r_pref = senaste_data.get("ratta_spel_namn") or senaste_data.get("valt_spel_namn")
        _r_idx = valj_smart_default_index(_r_keys, _r_pref, date.today().strftime("%Y-%m-%d"))
        r_spel_namn = st.selectbox("V\u00e4lj omg\u00e5ng att r\u00e4tta", _r_keys, index=_r_idx, key="ratta_omg_sel")
        if senaste_data.get("ratta_spel_namn") != r_spel_namn:
            senaste_data["ratta_spel_namn"] = r_spel_namn
            spara_senaste_state(senaste_data)
        _live_up_xml = st.file_uploader("Ladda upp HPT XML-fil att live-r\u00e4tta (valfritt)", type=["xml"], key="live_ratta_xml_up")
        if _live_up_xml is not None:
            try:
                _rx = ET.fromstring(_live_up_xml.getvalue().decode("utf-8", errors="ignore"))
                _xml_kups = []
                _ram_union = {}
                for _cp in _rx.findall(".//coupon"):
                    _fb = int(_cp.attrib.get("multiplier", 1) or 1)
                    _legs = {}
                    for _lg in _cp.findall(".//leg"):
                        _avd_n = int(_lg.attrib.get("race", 0) or 0)
                        _marks = [int(x.strip()) for x in str(_lg.attrib.get("marks", "")).split(",") if x.strip().isdigit()]
                        if _avd_n > 0 and _marks:
                            _legs[_avd_n] = sorted(_marks)
                            _ram_union.setdefault(_avd_n, set()).update(_marks)
                    if _legs:
                        _xml_kups.append((_fb, _legs))
                if _xml_kups:
                    _ny_rs = {
                        "kups": [[_m, {str(k): v for k, v in _lg.items()}] for _m, _lg in _xml_kups],
                        "ram": {str(k): sorted(list(v)) for k, v in _ram_union.items()},
                        "kalla": f"HPT XML ({_live_up_xml.name})"
                    }
                    st.session_state[f"ratta_sys_{r_gid}"] = {
                        "kups": _xml_kups,
                        "ram": {k: sorted(list(v)) for k, v in _ram_union.items()},
                        "kalla": _ny_rs["kalla"]
                    }
                    _rk_map = senaste_data.setdefault("ratta_kups", {})
                    if _rk_map.get(r_gid, {}).get("kalla") != _ny_rs["kalla"] or len(_rk_map.get(r_gid, {}).get("kups", [])) != len(_xml_kups):
                        _rk_map[r_gid] = _ny_rs
                        spara_senaste_state(senaste_data)
                        synka_senaste_spel_till_github()
            except Exception as _ex_u:
                st.error(f"Kunde inte lasa XML-filen: {_ex_u}")
        if f"ratta_sys_{r_gid}" not in st.session_state:
            _sp_rk = (senaste_data.get("ratta_kups") or {}).get(r_gid)
            if not _sp_rk:
                try:
                    _u_raw = "".join(["https://", "raw.", "githubusercontent", ".com", "/danielbaggens/travapp/main/senaste_spel.json"])
                    _rr = requests.get(_u_raw, timeout=8)
                    if _rr.status_code == 200:
                        _sp_rk = ((_rr.json().get("ratta_kups") or {}).get(r_gid))
                except Exception:
                    pass
            if _sp_rk and _sp_rk.get("kups"):
                st.session_state[f"ratta_sys_{r_gid}"] = {
                    "kups": [(int(_m), {int(k): v for k, v in _lg.items()}) for _m, _lg in _sp_rk["kups"]],
                    "ram": {int(k): v for k, v in (_sp_rk.get("ram") or {}).items()},
                    "kalla": _sp_rk.get("kalla", "Synkad fran datorn")
                }
        r_info = kal_r[r_spel_namn]
        r_gid, r_speltyp = r_info["id"], r_info["speltyp"]
        r_json, r_tid = hamta_spel_data(r_gid)
        if r_json:
            r_races = r_json.get("races", [])
            r_lopp = berakna_lopp_data(r_races, r_speltyp)
            st.caption(f"Senast synkad mot ATG: **{r_tid}**")

            rt_kalla = st.radio("Välj hur du vill ladda systemet", ["📂 Från Bygg system / Sparat system", "📸 Skärmdump från HPT / ATG (OCR)", "📋 Klistra in systemtext"], horizontal=True, key=f"rt_src_{r_gid}")
            valda_r = st.session_state.setdefault(f"ratta_val_{r_gid}", {})

            if rt_kalla == "📂 Från Bygg system / Sparat system":
                if st.button("📥 Hämta aktiva val från Bygg system", key=f"rt_sync_bygg_{r_gid}"):
                    for l_rb in r_lopp:
                        valda_r[str(l_rb["avd"])] = sorted(list(st.session_state.get(f"sel_v3_{r_gid}_{l_rb['avd']}", set())))
                    st.success("Hämtade dina val från Bygg system!")
                sp_filer = sorted(glob.glob(os.path.join(bas_mapp, "sparade", "*.json")))
                if sp_filer:
                    v_spf = st.selectbox("Eller välj sparat system", [os.path.basename(x) for x in sp_filer], key=f"rt_sp_sel_{r_gid}")
                    if st.button("Ladda sparat system", key=f"rt_ld_sp_{r_gid}"):
                        d_sp = json.load(open(os.path.join(bas_mapp, "sparade", v_spf), "r", encoding="utf-8"))
                        valda_r.update(d_sp.get("val", {}))
                        st.success(f"Laddade {v_spf}!")
            elif rt_kalla == "📸 Skärmdump från HPT / ATG (OCR)":
                up_b = st.file_uploader("Ladda upp skärmdump", type=["png", "jpg", "jpeg"], key=f"rt_up_img_{r_gid}")
                if up_b:
                    tolk_b, kalla_b = las_valfri_bild_och_text(up_b, r_lopp)
                    if tolk_b:
                        for av_k, nr_s in tolk_b.items(): valda_r[str(av_k)] = sorted(list(nr_s))
                        st.success(f"Låste in system via {kalla_b}!")
            else:
                txt_in = st.text_area("Klistra in systemrader", height=120, key=f"rt_txt_in_{r_gid}")
                if st.button("Tolka text", key=f"rt_parse_txt_{r_gid}") and txt_in.strip():
                    tolk_t = tolka_system_text(txt_in, r_lopp)
                    for av_k, nr_s in tolk_t.items(): valda_r[str(av_k)] = sorted(list(nr_s))
                    st.success("Tolkade systemrader!")


            if valda_r:
                ratt_cnt, avgjorda_cnt = 0, 0
                vinnare_map, detalj_rader = {}, []
                for idx_rr, rc_rr in enumerate(r_races):
                    avd_rr = idx_rr + 1
                    mina_nr = set(int(x) for x in (valda_r.get(str(avd_rr)) or valda_r.get(avd_rr) or []))
                    vinnare_nr = next((s["number"] for s in rc_rr.get("starts", []) if s.get("result", {}).get("place") == "1"), None)
                    vinnare_namn = next((s["horse"]["name"] for s in rc_rr.get("starts", []) if s["number"] == vinnare_nr), "-")
                    if vinnare_nr is not None:
                        avgjorda_cnt += 1
                        vinnare_map[avd_rr] = int(vinnare_nr)
                        if vinnare_nr in mina_nr:
                            ratt_cnt += 1
                            detalj_rader.append(("ok", f"**{r_speltyp}-{avd_rr}:** Vinnare **{vinnare_nr}. {vinnare_namn}** \u2022 SATT! (Dina val: {sorted(list(mina_nr))})"))
                        else:
                            detalj_rader.append(("miss", f"**{r_speltyp}-{avd_rr}:** Vinnare **{vinnare_nr}. {vinnare_namn}** \u2022 Miss (Dina val: {sorted(list(mina_nr))})"))
                    else:
                        detalj_rader.append(("wait", f"**{r_speltyp}-{avd_rr}:** Ej avgjort \u00e4nnu \u2022 Dina val: **{sorted(list(mina_nr))}**"))

                st.metric("St\u00e4llning just nu", f"{ratt_cnt} r\u00e4tt av {avgjorda_cnt} avgjorda lopp (av {len(r_races)})")
                _utd_live_m = _cacha_atg_utdelning(r_gid, r_speltyp)
                if _utd_live_m:
                    _nl = len(r_races)
                    _ur = [(_rkn, int(_utd_live_m.get(_rkn, 0))) for _rkn in (_nl, _nl - 1, _nl - 2)]
                    _utxt = "  \u2022  ".join(f"**{rk} r\u00e4tt:** {kr:,} kr".replace(",", " ") for rk, kr in _ur)
                    st.info(f"\U0001f4b0 **Utdelning ({r_speltyp}):** {_utxt}")
                    if avgjorda_cnt == _nl:
                        _ud = dict(_ur); _tv = 0; _tc = _RadCounter()
                        _sr = st.session_state.get("live_sparade_rader") or []
                        if isinstance(_sr, list) and _sr:
                            for _ri in _sr:
                                _rs = _ri[0] if isinstance(_ri, (list, tuple)) else _ri
                                _fb = int(_ri[2]) if (isinstance(_ri, (list, tuple)) and len(_ri) >= 3) else 1
                                if isinstance(_rs, (list, tuple)) and len(_rs) == _nl:
                                    _ar = sum(1 for _ix, _nv in enumerate(_rs) if int(_nv) == vinnare_map.get(_ix + 1, -1))
                                    if _ar in _ud and _ud[_ar] > 0:
                                        _tc[_ar] += _fb; _tv += _ud[_ar] * _fb
                        else:
                            _fel = sum(1 for _ak in range(1, _nl + 1) if vinnare_map.get(_ak, -1) not in set(valda_r.get(_ak, [])))
                            if _fel == 0 and _nl in _ud:
                                _tc[_nl] = 1; _tv += _ud[_nl]
                                _u1 = sum(max(0, len(valda_r.get(_ak, [])) - 1) for _ak in range(1, _nl + 1))
                                if (_nl - 1) in _ud and _u1 > 0:
                                    _tc[_nl - 1] = _u1; _tv += _ud[_nl - 1] * _u1
                            elif _fel == 1 and (_nl - 1) in _ud:
                                _tc[_nl - 1] = 1; _tv += _ud[_nl - 1]
                        if _tv > 0:
                            _dv = ", ".join(f"{c} st {r} r\u00e4tt" for r, c in sorted(_tc.items(), reverse=True))
                            st.success(f"\U0001f3c6 **Systemets vinst:** **{_tv:,} kr** ({_dv})".replace(",", " "))
                        else:
                            st.caption("Systemets vinst: **0 kr** (ingen rad n\u00e5dde vinstniv\u00e5n).")

                st.divider()
                visa_delad_oversikt(r_races, r_speltyp, valda_r)
                st.divider()
                st.subheader("\U0001f3c1 Resultat avdelning f\u00f6r avdelning")
                for _st_typ, _st_msg in detalj_rader:
                    if _st_typ == "ok": st.success(_st_msg)
                    elif _st_typ == "miss": st.error(_st_msg)
                    else: st.info(_st_msg)

