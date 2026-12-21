import math
import sqlite3
import re
import io
import streamlit as st
import requests
import itertools
from collections import Counter
import json
import os
import glob
import numpy as np
from PIL import Image, ImageOps
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Travapp - HPT Mobil",
    page_icon="🐎",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    .block-container { padding-top: 2.0rem !important; padding-bottom: 1rem !important; width: 100% !important; max-width: 100% !important; padding-left: 0.75rem !important; padding-right: 0.75rem !important; }
    .hpt-box { background: #f3f4f6; border: 1px solid #9ca3af; border-radius: 5px; padding: 6px 8px; margin-bottom: 6px; color: #111; }
    .hpt-hdr { font-weight: 700; font-size: 0.80rem; color: #111; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px; margin-bottom: 5px; }
    .sys-green { background: #16a34a; color: #fff; font-weight: 700; padding: 3px 6px; border-radius: 4px; margin-top: 5px; text-align: center; font-size: 0.76rem; }
    div[data-testid="stNumberInput"] button { display: none !important; }
    div[data-testid="stNumberInput"] input { padding: 2px 4px !important; text-align: center !important; font-size: 0.76rem !important; }
    div.stButton > button { padding: 0.12rem 0.18rem !important; min-height: 1.55rem !important; font-size: 0.72rem !important; line-height: 1.1 !important; border-radius: 3px !important; }
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] { gap: 1px !important; }
    div[data-testid="stHorizontalBlock"]:has(button[key*="mini_b_"]),
    div[data-testid="stHorizontalBlock"]:has(button[key*="abb_"]),
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] { gap: 0px !important; column-gap: 0px !important; }
    div[data-testid="stHorizontalBlock"]:has(button[key*="mini_b_"]) > div,
    div[data-testid="stHorizontalBlock"]:has(button[key*="abb_"]) > div,
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] > div { padding: 0 !important; margin: 0 !important; min-width: 0 !important; }
    div[data-testid="stHorizontalBlock"]:has(button[key*="mini_b_"]) > div[data-testid="stColumn"]:has(button[key*="mini_b_"]),
    div[data-testid="stHorizontalBlock"]:has(button[key*="mini_b_"]) > div[data-testid="column"]:has(button[key*="mini_b_"]) {
        flex: 0 0 21px !important; width: 21px !important; min-width: 21px !important; max-width: 21px !important; padding: 0 !important; margin: 0 !important;
    }
    button[key*="mini_b_"], button[key*="abb_"] { border-radius: 0px !important; padding: 0 !important; min-width: 20px !important; width: 100% !important; height: 22px !important; min-height: 22px !important; font-size: 0.72rem !important; font-weight: 700 !important; margin: 0 !important; }
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] > div { padding: 0 !important; margin: 0 !important; }
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] div.stButton > button { border-radius: 0px !important; padding: 0 !important; min-width: 17px !important; width: 100% !important; font-weight: 700 !important; border-right: none !important; }
    div[data-testid="stHorizontalBlock"] div[data-testid="stHorizontalBlock"] > div:last-child div.stButton > button { border-right: 1px solid #cbd5e1 !important; }
    div[data-testid="stSelectbox"] { margin-bottom: 4px !important; } div[data-baseweb="select"], div[data-baseweb="select"] > div { min-height: 24px !important; height: 24px !important; padding-top: 0 !important; padding-bottom: 0 !important; font-size: 0.72rem !important; line-height: 22px !important; }
    div[data-baseweb="select"], div[data-baseweb="select"] > div, div[data-baseweb="select"] > div > div { min-height: 24px !important; height: 24px !important; max-height: 24px !important; padding: 0 2px !important; font-size: 0.72rem !important; line-height: 22px !important; overflow: hidden !important; } div[data-baseweb="select"] svg { width: 12px !important; height: 12px !important; }
@media (orientation: landscape) {
    div[data-testid="stHorizontalBlock"] { flex-direction: row !important; flex-wrap: nowrap !important; }
    .block-container { padding-left: 0.5rem !important; padding-right: 0.5rem !important; }
}
@media (max-width: 680px) and (orientation: portrait) {
    div[data-testid="stHorizontalBlock"] { flex-direction: column !important; flex-wrap: wrap !important; }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"],
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] { width: 100% !important; min-width: 100% !important; max-width: 100% !important; flex: 1 1 100% !important; }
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
RADPRIS = {"V85": 0.50, "V75": 0.60, "V86": 0.25, "GS75": 1.00, "V64": 1.00, "V65": 1.00, "V4": 2.00, "V5": 1.00}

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
        rest = re.sub(r'\(\s*res(:erv)\.[^)]*\)', '', rest, flags=re.IGNORECASE)
        # Ta bort procentsatser t.ex. (18%) eller 18%
        rest = re.sub(r'\(\s*\d+(:[.,]\d+)\s*%\s*\)', '', rest)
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

@st.cache_data(ttl=180)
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

@st.cache_data(ttl=120)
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

            rec_weighed_total = round(sum(weighed_recs) / len(weighed_recs), 2) if weighed_recs else 300.0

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

            hastar[nr] = {
                "StartNr": nr,
                "Namn": namn,
                "Struken": struken,
                "StakeDistributionPercent": dist,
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
                "EarningsMeanLast5": nr,
                "EarningsMeanLast3": nr,
                "MeanPlaceLast5": nr,
                "MeanPlaceLast3": nr,
                "RecordWeighedLast5": nr,
                "RecordWeighedLast3": nr,
        }
        alla_lopp.append({
            "avd": idx + 1,
            "namn": race.get("name", f"Avdelning {idx + 1}"),
            "hastar": hastar
    })
    return alla_lopp

def tolka_hpt_mall(fil_kalla):
    tree = ET.parse(fil_kalla)
    root = tree.getroot()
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
    # Kontrollera antal lopp i mallen vs aktuellt spel
    mall_races_el = root.find('.//hpt:NumberOfRaces', ns)
    mall_races = int(mall_races_el.text) if (mall_races_el is not None and mall_races_el.text) else 0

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

with flik_bygg:
    bas_mapp = os.path.dirname(os.path.abspath(__file__))
    cache_mapp = os.path.join(bas_mapp, "cache_spel")
    mall_mapp = os.path.join(bas_mapp, "mallar")
    os.makedirs(cache_mapp, exist_ok=True)
    os.makedirs(mall_mapp, exist_ok=True)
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

    def spara_senaste_state(d):
        try:
            json.dump(d, open(senaste_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except Exception:
            pass

    BAN_KOORD = {
        "Solvalla": ("S", 59.366, 17.938), "Åby": ("?", 57.646, 12.012), "Jägersro": ("J", 55.568, 13.063),
        "Bergsåker": ("B", 62.408, 17.243), "Boden": ("Bo", 65.816, 21.663), "Bollnäs": ("Bs", 61.348, 16.376),
        "Dannero": ("D", 63.012, 17.781), "Eskilstuna": ("E", 59.363, 16.467), "Färjestad": ("F", 59.406, 13.504),
        "Gävle": ("G", 60.692, 17.132), "Hagmyren": ("H", 61.751, 16.968), "Halmstad": ("Hd", 56.663, 12.885),
        "Kalmar": ("Kr", 56.678, 16.314), "Lindesberg": ("L", 59.589, 15.224), "Mantorp": ("Mp", 58.352, 15.284),
        "Romme": ("Ro", 60.435, 15.495), "Rättvik": ("Rä", 60.887, 15.134), "Skellefteå": ("Sk", 64.756, 20.985),
        "Solänget": ("Sä", 63.308, 18.672), "Tingsryd": ("Ti", 56.519, 14.983), "Umåker": ("U", 63.837, 20.165),
        "Vaggeryd": ("Vg", 57.495, 14.142), "Visby": ("Vi", 57.641, 18.328), "Axevalla": ("Ax", 58.391, 13.589),
        "Åmål": ("Åm", 59.048, 12.694), "Årjäng": ("År", 59.389, 12.138), "Örebro": ("?", 59.243, 15.174),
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
        for k_ord, k_namn in [("guld", "Gulddivisionen"), ("silver", "Silverdivisionen"), ("brons", "Bronsdivisionen"), ("klass ii", "Klass II"), ("klass 2", "Klass II"), ("klass i", "Klass I"), ("klass 1", "Klass I"), ("diamantsto", "Diamantstoet"), ("stoelit", "Stoeliten"), ("sto", "Stolopp"), ("kallblod", "Kallblod"), ("v4", "V4-lopp"), ("v65", "V65-lopp"), ("v64", "V64-lopp"), ("v5", "V5-lopp")]:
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
            return "Vinter" if m in (12, 1, 2) else ("Vår" if m in (3, 4, 5) else ("Sommar" if m in (6, 7, 8) else "Häst"))
        except Exception: return "-"

    def synka_omgong_till_db(lopp_lista_in, tvinga_alla=False):
        init_hast_db()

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

        prog_s = st.progress(0, text="?ppnar Chromium ? logga in p? Travronden Spel i f?nstret om du inte redan ?r inloggad...")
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
                    prog_s.progress(idx_u / (len(skribent_urls) + 1), text=f"?ppnar {s_u}...")
                    try:
                        page.goto(s_u, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(2000)
                        for cb_txt in ["Godk?nn", "Acceptera", "Jag f?rst?r"]:
                            btn_c = page.locator(f"button:has-text('{cb_txt}')")
                            if btn_c.count() > 0:
                                try: btn_c.first.click(timeout=1500)
                                except Exception: pass

                        # Om inte inloggad ?nnu p? travrondenspel.se: ge 25 sek att klicka Logga in i Chromium-f?nstret


                        for step in range(max_sidor):
                            hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
                            fore_ant = len(kandidat_urls)
                            for hf in hrefs:
                                low_h = hf.lower()
                                if ("travronden.se/" in low_h or "travrondenspel.se/" in low_h) and "/skribent/" not in low_h:
                                    if any(k in low_h for k in ["/kronikor/", "/nyheter/", "/analys/", "/v75/", "/v85/", "/v86/", "/gs75/", "sjoden", "statistik"]):
                                        kandidat_urls.add(hf.split("?")[0])
                            prog_s.progress(min(0.15 + (step / max_sidor) * 0.6, 0.75), text=f"Sida {step+1} ({s_u.split('//')[1]}) ? {len(kandidat_urls)} kr?nikor & artiklar hittade...")

                            # Hitta alla sm? pilknappar (<65x55 px) och gruppera radvis -> klicka ENDAST p? H?GER-pilen (st?rst X-v?rde per rad)
                            pilar = page.locator("button:has(svg), button:has-text('?'), a:has-text('?')")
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

                            # V?lj den h?gra knappen p? varje Y-niv? (d?r det finns minst 2 knappar bredvid varandra, dvs <- och ->)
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
                    prog_s.progress(min(0.75 + (i_a / max(len(att_hamta), 1)) * 0.25, 1.0), text=f"H?mtar artikel {i_a}/{len(att_hamta)} i inloggad webbl?sare...")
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
        prog_h = st.progress(0, text=f"Skannar historiska ATG-omg?ngar ({dagar_bakat} dagar bak?t)...")
        nya_omg = 0
        for d_i in range(1, dagar_bakat + 1):
            dt_str = (nu_dt - timedelta(days=d_i)).strftime("%Y-%m-%d")
            if d_i % 10 == 0 or d_i == 1:
                prog_h.progress(min(d_i / max(dagar_bakat, 1), 1.0), text=f"Skannar {dt_str} ({nya_omg} nya omg?ngar sparade)...")
            try:
                r_cal = requests.get(f"{API_BASE}/calendar/{dt_str}", headers=HEADERS, timeout=6)
                if r_cal.status_code != 200: continue
                games = r_cal.json().get("games", {})
                for styp in ["V85", "V75", "V86", "GS75", "V64", "V65", "V5", "V4"]:
                    for g_item in games.get(styp, []):
                        gid_h = g_item.get("id")
                        if not gid_h or gid_h in redan_gids: continue
                        r_g = requests.get(f"{API_BASE}/games/{gid_h}", headers=HEADERS, timeout=6)
                        if r_g.status_code != 200: continue
                        g_data = r_g.json()
                        races_h = g_data.get("races", [])
                        if not races_h: continue
                        # Kontrollera att loppen ?r avgjorda (har vinnare)
                        har_res = any(str(s.get("result", {}).get("place")) == "1" for rc in races_h for s in rc.get("starts", []))
                        if not har_res: continue
                        lopp_h = berakna_lopp_data(races_h, styp)
                        bana_h = races_h[0].get("track", {}).get("name", "-")
                        for idx_l, l_obj in enumerate(lopp_h):
                            rc_raw = races_h[idx_l] if idx_l < len(races_h) else {}
                            prop_s = " ".join(str(x) for x in [rc_raw.get("name",""), rc_raw.get("terms",""), rc_raw.get("description","")])
                            kl_s = tolka_lopp_klass(l_obj["namn"], prop_s)
                            c_h.execute("INSERT OR REPLACE INTO lopp_historik VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (gid_h, l_obj["avd"], dt_str, bana_h, styp, l_obj["namn"], kl_s, l_obj["distans"], l_obj["startmetod"], prop_s[:500]))
                            for nr_s, h_s in l_obj["hastar"].items():
                                hid_s = h_s.get("HorseId")
                                if hid_s:
                                    c_h.execute("INSERT OR REPLACE INTO hast_starter VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (hid_s, dt_str, bana_h, nr_s, l_obj["distans"], l_obj["startmetod"], kl_s, h_s.get("Placering", "-"), "-", h_s.get("VinnarOdds", 0), h_s.get("Kusk", "-"), 0, l_obj["namn"]))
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

    def hamta_jens_insikter_for_lopp(tavlings_bana, speltyp_in, klass_in, startmetod_in, distans_in):
        insikter = {"basta_spar": set(), "varning_spar": set(), "barfota_bonus": False, "bike_bonus": False, "sammanfattning": []}
        try:
            conn_ji = sqlite3.connect(db_fil)
            c_ji = conn_ji.cursor()
            c_ji.execute("SELECT datum, titel, division, tabeller_md, brodtext FROM statistik_jens_kronikor WHERE brodtext LIKE ? OR division = ? ORDER BY datum DESC LIMIT 12", (f"%{bana_namn}%", klass_in))
            rows_ji = c_ji.fetchall()
            conn_ji.close()
            for dt_j, tit_j, div_j, tab_j, br_j in rows_ji:
                low_all = f"{tit_j} {br_j}".lower()
                for m_sp in re.finditer(r"sp[a?]r\s*(\d{1,2})[^.!?]{0,45}?(?:b[a?]st|h[o?]gst|vinner mest|gynnas|topp)", low_all):
                    insikter["basta_spar"].add(int(m_sp.group(1)))
                for m_vs in re.finditer(r"sp[a?]r\s*(\d{1,2})[^.!?]{0,45}?(?:s[a?]mst|sv[a?]rt|iskallt|l[a?]g)", low_all):
                    insikter["varning_spar"].add(int(m_vs.group(1)))
                if "barfota" in low_all and ("gynnas" in low_all or "vinner" in low_all or "effekt" in low_all):
                    insikter["barfota_bonus"] = True
                if ("amerikansk" in low_all or "bike" in low_all) and ("gynnas" in low_all or "effekt" in low_all):
                    insikter["bike_bonus"] = True
                if tab_j:
                    for rad_t in tab_j.splitlines():
                        if rad_t.startswith("| ") and not rad_t.startswith("| ---") and not rad_t.startswith("| Statistikrad"):
                            if any(w in rad_t.lower() for w in [bana_namn.lower(), klass_in.lower(), "sp?r", "favorit", "barfota"]):
                                clean_r = rad_t.strip("| ").strip()
                                if clean_r not in insikter["sammanfattning"] and len(insikter["sammanfattning"]) < 4:
                                    insikter["sammanfattning"].append(f"[{dt_j}] {clean_r}")
        except Exception:
            pass
        return insikter

    def hamta_jens_insikter_for_lopp(tavlings_bana, speltyp_in, klass_in, startmetod_in, distans_in):
        insikter = {"basta_spar": set(), "varning_spar": set(), "sammanfattning": []}
        try:
            conn_ji = sqlite3.connect(db_fil)
            c_ji = conn_ji.cursor()
            c_ji.execute("SELECT datum, titel, division, tabeller_md, brodtext FROM statistik_jens_kronikor WHERE brodtext LIKE ? OR division = ? ORDER BY datum DESC LIMIT 12", (f"%{bana_namn}%", klass_in))
            rows_ji = c_ji.fetchall()
            conn_ji.close()
            for dt_j, tit_j, div_j, tab_j, br_j in rows_ji:
                low_all = f"{tit_j} {br_j}".lower()
                for m_sp in re.finditer(r"sp[a?]r\s*(\d{1,2})[^.!?]{0,45}?(?:b[a?]st|h[o?]gst|vinner mest|gynnas|topp)", low_all):
                    insikter["basta_spar"].add(int(m_sp.group(1)))
                for m_vs in re.finditer(r"sp[a?]r\s*(\d{1,2})[^.!?]{0,45}?(?:s[a?]mst|sv[a?]rt|iskallt|l[a?]g)", low_all):
                    insikter["varning_spar"].add(int(m_vs.group(1)))
                if tab_j:
                    for rad_t in tab_j.splitlines():
                        if rad_t.startswith("| ") and not rad_t.startswith("| ---") and not rad_t.startswith("| Statistikrad"):
                            if any(w in rad_t.lower() for w in [bana_namn.lower(), klass_in.lower(), "sp?r", "favorit", "barfota"]):
                                clean_r = rad_t.strip("| ").strip()
                                if clean_r not in insikter["sammanfattning"] and len(insikter["sammanfattning"]) < 4:
                                    insikter["sammanfattning"].append(f"[{dt_j}] {clean_r}")
        except Exception:
            pass
        return insikter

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
                c.execute("SELECT datum, bana, placering FROM hast_starter WHERE horse_id = ? ORDER BY datum DESC", (hid,))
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
                ks = kusk_stat.get(h_a.get("Kusk", "-").split()[-1])
                if ks and ks[0] >= 5 and (ks[1] / ks[0]) >= 0.18:
                    taggar.append("Kusk i form")
                j_ins = hamta_jens_insikter_for_lopp(tavlings_bana, "", l_a.get("klass", ""), l_a.get("startmetod", ""), l_a.get("distans", 2140))
                # 1. Spetsbud (startsnabba sp?r + h?g kapacitet/balans)
                sm_lopp = str(l_a.get("startmetod", "")).lower()
                dist_lopp = int(l_a.get("distans", 2140) or 2140)
                if ("auto" in sm_lopp and int(nr_a) in (1, 3, 4, 5) and h_a.get("StakeDistributionPercent", 0) >= 8.0) or ("volt" in sm_lopp and int(nr_a) in (1, 6, 7) and h_a.get("StakeDistributionPercent", 0) >= 8.0):
                    taggar.append("Spetsbud")

                # 2. Banprofil (Kort upplopp, Open Stretch & L?ngt upplopp)
                b_low = tavlings_bana.lower()
                if any(b in b_low for b in ["g?vle", "eskilstuna", "bolln?s", "hagmyren", "romme"]) and "Spetsbud" in taggar:
                    taggar.append("Kort upplopp (+)")
                elif any(b in b_low for b in ["?by", "skellefte?"]) and "auto" in sm_lopp and int(nr_a) in (1, 8, 9):
                    taggar.append("Open Stretch (+)")
                elif any(b in b_low for b in ["axevalla", "halmstad", "solvalla"]) and dist_lopp >= 2140 and int(nr_a) >= 6 and h_a.get("PercentTop3Total", 0) >= 35:
                    taggar.append("L?ngt upplopp (+)")

                # 3. Perfekt inne p? pengarna (82?100 % av loppets propositionstak)
                kl_str = str(l_a.get("klass", ""))
                m_tak = re.search(r"(\d+)\s*tkr", kl_str)
                if m_tak:
                    tak_kr = int(m_tak.group(1)) * 1000
                    intj_h = float(h_a.get("IntjanatKr", 0) or 0)
                    if 0.82 * tak_kr <= intj_h <= tak_kr * 1.02:
                        taggar.append("Perfekt inne p? pengarna")

                # 4. Distansspecialist (?verpresterar p? dagens distans i databasen)
                c.execute("SELECT COUNT(*), SUM(CASE WHEN placering IN ('1','2','3') THEN 1 ELSE 0 END) FROM hast_starter WHERE horse_id = ? AND ABS(distans - ?) <= 100", (hid, dist_lopp))
                d_tot, d_p3 = c.fetchone()
                if (d_tot or 0) >= 3 and ((d_p3 or 0) / d_tot) >= 0.55:
                    taggar.append(f"Distansspecialist ({d_p3}/{d_tot} T3)")

                # 5. Kuskplus (toppkusk i sulkyn)
                topp_kuskar = ["kihlstr?m", "mats e djuse", "magnus a djuse", "goop", "ohlsson", "w?jersten", "untersteiner", "skoglund", "adielsson", "lennartsson", "kontio"]
                if any(tk in str(h_a.get("Kusk", "")).lower() for tk in topp_kuskar):
                    taggar.append("Kuskplus")

                # 6. Galoppvarning (>= 2 galopper/diskningar i senaste 5 starterna eller sn?vt voltsp?r)
                gal_cnt = sum(1 for s in starter[:5] if str(s[2]).lower() in ("d", "g", "0", "dg"))
                if gal_cnt >= 2 or ("volt" in sm_lopp and int(nr_a) in (2, 4, 5) and gal_cnt >= 1):
                    taggar.append(f"Galoppvarning ({gal_cnt}/5)")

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
                    rapport.append({"avd": l_a["avd"], "nr": nr_a, "namn": h_a["Namn"], "kusk": h_a.get("Kusk", "-"), "streck": h_a["StakeDistributionPercent"], "dagar": "-", "taggar": " ? ".join(taggar)})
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
        std = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5, "w_barfota": 3.5, "w_skor_pa": -2.0, "w_vagn": 2.5, "w_tatt7": 2.5, "w_seger": 2.0, "w_lutning": 3.0, "w_tr_tips": 3.0, "version": "HPT + Travronden-DB v2"}
        if os.path.exists(vikter_fil):
            try: std.update(json.load(open(vikter_fil, "r", encoding="utf-8")))
            except Exception: pass
        return std

    def berakna_varde_och_egen_rank(lopp_lista_in, custom_vikter=None):
        vk = custom_vikter or las_modell_vikter()
        berakna_alla_hpt_variabler(lopp_lista_in)
        varde_rader = []
        for l_v in lopp_lista_in:
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            if not aktiva: continue
            n_akt = max(len(aktiva), 1)
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0
            scored = []
            for nr, h in aktiva:
                odds_pct = (raw_probs[nr] / sum_prob) * 100.0
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                diff_pct = round(odds_pct - streck_pct, 1)
                status = f"Överstreckad ({diff_pct:+.1f}%)" if (streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0) else (f"Spelvärd / Lyft ({diff_pct:+.1f}%)" if (odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5) else f"Balanserad ({diff_pct:+.1f}%)")
                t_str = h.get("AnalysTaggar", "")
                bonus = (vk.get("w_bana", 3.0) if "Bantrivsel" in t_str else 0) + (vk.get("w_form", 3.5) if "Toppform" in t_str else 0) + (vk.get("w_arstid", 2.5) if "häst" in t_str else 0) + (vk.get("w_kusk", 2.0) if "Kusk i form" in t_str else 0) + (vk.get("w_vila", -3.0) if "Lång vila" in t_str else 0)
                hpt_pts = ((n_akt - h.get("Rk_Intj3", n_akt)) / n_akt) * vk.get("w_intj3", 2.5) + ((n_akt - h.get("Rk_Plac3", n_akt)) / n_akt) * vk.get("w_plac3", 2.5) + ((n_akt - h.get("Rk_Rek", n_akt)) / n_akt) * vk.get("w_rek", 2.0)
                total_score = (odds_pct * vk.get("w_odds", 1.0)) + (diff_pct * vk.get("w_diff", 0.75)) + bonus + hpt_pts
                h["OddsPct"], h["VardeDiff"], h["VardeStatus"] = round(odds_pct, 1), diff_pct, status
                scored.append((total_score, nr, h))
            scored.sort(key=lambda x: -x[0])
            for rk_idx, (_, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                varde_rader.append({"avd": l_v["avd"], "nr": nr, "namn": h["Namn"], "streck": h["StakeDistributionPercent"], "odds_pct": h["OddsPct"], "diff": h["VardeDiff"], "status": h["VardeStatus"], "auto_rank": rk_idx, "taggar": h.get("AnalysTaggar", "-")})
        return varde_rader

    def torrkor_modell_mot_historik(antal_omgangar=30, kalibrera_forst=True):
        init_hast_db()
        conn_tk = sqlite3.connect(db_fil)
        c_tk = conn_tk.cursor()
        c_tk.execute("SELECT DISTINCT game_id, speltyp, bana, datum FROM lopp_historik ORDER BY datum ASC")
        alla_omgs = c_tk.fetchall()
        conn_tk.close()
        if len(alla_omgs) < max(10, antal_omgangar):
            hamta_historiska_omgongar_till_db(max(90, antal_omgangar * 4))
            conn_tk = sqlite3.connect(db_fil)
            c_tk = conn_tk.cursor()
            c_tk.execute("SELECT DISTINCT game_id, speltyp, bana, datum FROM lopp_historik ORDER BY datum ASC")
            alla_omgs = c_tk.fetchall()
            conn_tk.close()
        if not alla_omgs: return None
        valda_omgs = alla_omgs[-antal_omgangar:]
        grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
        kalib_vk = dict(las_modell_vikter())
        split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
        tranings_omgs, test_omgs = valda_omgs[:split_idx], (valda_omgs[split_idx:] if split_idx > 0 else valda_omgs)
        res_rader = []
        stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0}
        prog_tk = st.progress(0, text="Kör torrkörning mot historiska omgångar...")

        for idx_t, (g_id, sp_t, b_namn, dt_s) in enumerate(tranings_omgs + test_omgs, start=1):
            prog_tk.progress(idx_t / max(len(tranings_omgs) + len(test_omgs), 1), text=f"Bearbetar {sp_t} {b_namn} ({dt_s})...")
            try:
                rg = requests.get(f"{API_BASE}/games/{g_id}", headers=HEADERS, timeout=6)
                if rg.status_code != 200: continue
                gj = rg.json()
                h_races = gj.get("races", [])
                h_lopp = berakna_lopp_data(h_races, sp_t)
                v_map = {}
                for ir, rc in enumerate(h_races):
                    for st_i in rc.get("starts", []):
                        nr_i = st_i.get("number")
                        if str(st_i.get("result", {}).get("place")) == "1": v_map[ir + 1] = nr_i
                        if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                            h_o = h_lopp[ir]["hastar"][nr_i]
                            h_o["HorseId"] = st_i.get("horse", {}).get("id", "")
                            bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                            if bd: h_o["StakeDistributionPercent"] = float(bd) / 100.0
                            wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                            if wo: h_o["VinnarOdds"] = float(wo) / 100.0
                if not v_map: continue
                analysera_omgong_trender(h_lopp, b_namn, dt_s)
                if idx_t <= len(tranings_omgs):
                    berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
                    for l_c in h_lopp:
                        vn = v_map.get(l_c["avd"])
                        if vn and vn in l_c["hastar"] and l_c["hastar"][vn].get("AutoEgenRank", 99) > 3:
                            if l_c["hastar"][vn].get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                            if l_c["hastar"][vn].get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                else:
                    berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
                    g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}
                    berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
                    g1 = g3 = k1 = k3 = 0
                    for l_c in h_lopp:
                        vn = v_map.get(l_c["avd"])
                        if vn and vn in l_c["hastar"]:
                            stats["tot_lopp"] += 1
                            if g_ranks[l_c["avd"]].get(vn, 99) == 1: stats["g_top1"] += 1; g1 += 1
                            if g_ranks[l_c["avd"]].get(vn, 99) <= 3: stats["g_top3"] += 1; g3 += 1
                            krk = l_c["hastar"][vn].get("AutoEgenRank", 99)
                            if krk == 1: stats["k_top1"] += 1; k1 += 1
                            if krk <= 3: stats["k_top3"] += 1; k3 += 1
                            if krk <= 5: stats["k_top5"] += 1
                    res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {len(v_map)} avgjorda lopp |")
            except Exception: pass
        prog_tk.empty()
        if kalibrera_forst:
            kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
            json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return stats, res_rader, kalib_vk

    def las_alla_mallregler_komplett(mall_sokvag):
        gr_out, sr_out = [], []
        try:
            tree = ET.parse(mall_sokvag)
            root = tree.getroot()
            for elem in root.iter():
                tag = elem.tag.split("}")[-1]
                if "NumberOfWinnersReductionRule" in tag or "GroupIntervalRule" in tag:
                    prop_el = next((c for c in elem if c.tag.endswith("PropertyName")), None)
                    lo_el = next((c for c in elem if c.tag.endswith("LowerBoundary")), None)
                    hi_el = next((c for c in elem if c.tag.endswith("UpperBoundary")), None)
                    if prop_el is not None and prop_el.text:
                        gr_out.append({"aktiv": True, "falt": prop_el.text.strip(), "min": float(lo_el.text or 0), "max": float(hi_el.text or 999999), "vinnare": {0,1,2,3,4,5,6,7}, "lopp": set(range(1, 15)), "namn": prop_el.text.strip()})
        except Exception: pass
        if not gr_out and not sr_out:
            gr_out, sr_out = tolka_hpt_mall(mall_sokvag)
            for g in gr_out:
                g.setdefault("aktiv", True)
                g.setdefault("lopp", set(range(1, 15)))
        return gr_out, sr_out

    senaste_data = las_senaste_state()
    kalender = hamta_kalender()
    if not kalender:
        st.warning("Kunde inte hämta dagens spelkalender från ATG just nu.")
        st.stop()

    c_top0, c_top1, c_top2 = st.columns([0.9, 2.6, 0.7], gap="small")
    system_rubrik = c_top0.text_input("System", value="Klon", key="sys_lbl_top", label_visibility="collapsed")
    spel_namn_lista = list(kalender.keys())
    def_idx = next((i for i, k in enumerate(spel_namn_lista) if k == senaste_data.get("valt_spel_namn")), 0)
    valt_spel_namn = c_top1.selectbox("Välj omgång", spel_namn_lista, index=def_idx, key="sel_omg_top", label_visibility="collapsed")
    if c_top2.button("🔄 Uppdatera", key="btn_upd_top", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    valt_spel = kalender[valt_spel_namn]
    gid, speltyp = valt_spel["id"], valt_spel["speltyp"]
    spel_json, uppdaterad_tid = hamta_spel_data(gid)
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
            hd[nr_s]["Skor"] = ("C" if sh_o.get("front", {}).get("hasShoe") else "?") + ("C" if sh_o.get("back", {}).get("hasShoe") else "?")
            sulky_o = s_r.get("horse", {}).get("sulky", {}) or s_r.get("sulky", {}) or {}
            s_code = str(sulky_o.get("type", {}).get("code", "") or sulky_o.get("type", {}).get("text", "") or "").lower()
            hd[nr_s]["Vagn"] = "Amerikansk" if ("am" in s_code or "bike" in s_code or "j?nk" in s_code) else ("Vanlig" if s_code else "-")
            wo_r = s_r.get("pools", {}).get("WIN", {}).get("odds", 0) or s_r.get("pools", {}).get("vinnare", {}).get("odds", 0)
            if wo_r: hd[nr_s]["VinnarOdds"] = round(float(wo_r) / 100.0, 1)
            hd[nr_s]["Streckbarhet"] = round((100.0 / max(hd[nr_s]["VinnarOdds"], 1.01)) / max(hd[nr_s]["StakeDistributionPercent"], 0.1), 2)

    tvinga_db_nu = st.session_state.pop("tvinga_db_sync", False)
    db_antal_h, db_antal_st = (synka_omgong_till_db(lopp_lista, tvinga_alla=tvinga_db_nu) or (0, 0))
    dt_omg_nu = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
    analysera_omgong_trender(lopp_lista, valt_spel["bana"], dt_omg_nu)
    berakna_varde_och_egen_rank(lopp_lista)

    sparade_for_gid = senaste_data.get("spel_val", {}).get(gid, {})
    for l_init in lopp_lista:
        st.session_state.setdefault(f"sel_v3_{gid}_{l_init['avd']}", set(sparade_for_gid.get(str(l_init["avd"]), [])))

    alla_grupp_regler, alla_summa_regler = [], []
    for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))):
        if st.session_state.get(f"chk_m_{os.path.basename(mp)}", False):
            gr_l, sr_l = las_alla_mallregler_komplett(mp)
            alla_grupp_regler.extend([g for g in gr_l if g.get("aktiv", True)])
            alla_summa_regler.extend([s for s in sr_l if s.get("aktiv", True)])
    alla_grupp_regler.extend([g for g in st.session_state.get(f"gi_list_{gid}", []) if g.get("aktiv", True)])
    if st.session_state.get(f"use_rr_{gid}", True):
        alla_grupp_regler.extend([g for g in st.session_state.get(f"rr_list_{gid}", []) if g.get("aktiv", True)])
        alla_summa_regler.extend([s for s in st.session_state.get(f"rr_sum_{gid}", []) if s.get("aktiv", True)])
    anv_snittrank, min_sr, max_sr = False, 7, 105

    flikar = st.tabs(["Avdelningar", "Enkelrader", "Rankreducering", "Intervallreducering", "Gruppintervall", "Multireducering", "Utgångar", "V6", "Kuponger/Rättning", "Mallverkstad", "Villkorsstatistik", "Databas"])
    tab_avd, tab_enkel, tab_rankred, tab_intervall, tab_grupp, tab_multi, tab_utg, tab_v6, tab_kuponger, tab_mallverk, tab_villkor, tab_databas = flikar

    with tab_avd:
        avd_knappar = st.columns(len(lopp_lista), gap="small")
        vald_avd_nr = st.session_state.setdefault(f"aktiv_avd_{gid}", 1)
        for idx_b, l_b in enumerate(lopp_lista):
            avd_b = l_b["avd"]
            cnt_b = len(st.session_state[f"sel_v3_{gid}_{avd_b}"])
            if avd_knappar[idx_b].button(f"{speltyp}-{avd_b} ({cnt_b})", key=f"avd_tab_{gid}_{avd_b}", type="primary" if vald_avd_nr == avd_b else "secondary", use_container_width=True):
                st.session_state[f"aktiv_avd_{gid}"] = avd_b
                st.rerun()

        lopp_a = lopp_lista[vald_avd_nr - 1]
        st.markdown(f"<div style='background:#ea580c; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:0.80rem; margin:4px 0;'>{valt_spel['bana']} {speltyp}-{vald_avd_nr} | {lopp_a.get('klass','')} | {lopp_a.get('distans','')}m {lopp_a.get('startmetod','')} | {lopp_a['namn']}</div>", unsafe_allow_html=True)

        pop_info = st.session_state.get(f"popup_typ_{gid}")
        if pop_info:
            ptyp, pval1, pval2 = pop_info
            with st.container(border=True):
                cp1, cp2 = st.columns([4, 1])
                if cp2.button("? Stäng", key=f"cls_pop_{gid}"):
                    st.session_state[f"popup_typ_{gid}"] = None
                    st.rerun()
                if ptyp == "hast" and pval2 in lopp_lista[pval1 - 1]["hastar"]:
                    ph = lopp_lista[pval1 - 1]["hastar"][pval2]
                    cp1.markdown(f"### ?? {ph['StartNr']}. {ph['Namn']} ? {ph.get('AnalysTaggar','-')}")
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
                            r_res = requests.get(f"{API_BASE}/horses/{str(hid).split('/')[-1]}/results?limit=25", headers=HEADERS, timeout=6)
                            if r_res.status_code == 200:
                                r_j = r_res.json()
                                fem_lista = r_j if isinstance(r_j, list) else r_j.get("records", [])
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
                    cp1.markdown(f"### ?? Statistik för {ptyp}: **{pval1}**")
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

        kol_vikter = [0.32, 0.78, 1.45, 0.52, 0.45, 0.50, 0.46, 0.46, 0.36, 0.40, 1.05, 1.05, 0.85, 1.25]
        hdr_cols = st.columns(kol_vikter, gap="small")
        for hc, htxt in zip(hdr_cols, ["Nr", "Prio", "Häst", "Streck%", "Odds", "Vårde", "Poäng", "Egen rank", "Reserver", "Skor", "Kusk", "Tränare", "Bana/km", "Mönster"]):
            hc.markdown(f"<div style='font-weight:700; font-size:0.70rem;'>{htxt}</div>", unsafe_allow_html=True)

        for nr, h in sorted(lopp_a["hastar"].items()):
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

            if rc[2].button(h["Namn"], key=f"hn_btn_{gid}_{vald_avd_nr}_{nr}", disabled=h["Struken"], use_container_width=True):
                st.session_state[f"popup_typ_{gid}"] = ("hast", vald_avd_nr, nr)
                st.rerun()

            c_base = "font-size:0.73rem; line-height:24px; height:24px; overflow:hidden; white-space:nowrap;"
            rc[3].markdown(f"<div style='{c_base}'>{h['StakeDistributionPercent']:.1f}%</div>", unsafe_allow_html=True)
            rc[4].markdown(f"<div style='{c_base}'>{h['VinnarOdds']:.1f}</div>", unsafe_allow_html=True)
            rc[5].markdown(f"<div style='{c_base}'>{h.get('VardeDiff',0):+.1f}%</div>", unsafe_allow_html=True)

            poang_map = st.session_state.setdefault(f"poang_rk_{gid}_{vald_avd_nr}", {})
            cur_p_v = int(poang_map.get(str(nr), min(int(h["StakeShareRank"]), antal_i_lopp)))
            poang_map[str(nr)] = rc[6].selectbox("Pg", list(range(1, antal_i_lopp + 1)), index=max(0, cur_p_v - 1), key=f"pg_dd_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"])

            cur_v = int(egen_rk_map.get(str(nr), min(int(h.get("AutoEgenRank", h["StakeShareRank"])), antal_i_lopp)))
            ny_v = rc[7].selectbox("Er", list(range(1, antal_i_lopp + 1)), index=max(0, cur_v - 1), key=f"rk_dd_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"])
            egen_rk_map[str(nr)] = ny_v; h["RankOwn"] = ny_v

            r_btns = rc[8].columns([1, 1], gap="small")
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
            rc[13].markdown(f"<div style='{c_base}'>{h.get('AnalysTaggar','-')}</div>", unsafe_allow_html=True)

    with tab_rankred:
        c_rr_top1, c_rr_top2, c_rr_top3 = st.columns([1.2, 1.8, 1.0], gap="small")
        anv_rr_mall = c_rr_top1.checkbox("Använd rankvariabelreducering", value=True, key=f"use_rr_{gid}")
        rr_lista = st.session_state.setdefault(f"rr_list_{gid}", [])
        rr_summor = st.session_state.setdefault(f"rr_sum_{gid}", [])

        alla_mall_filer = sorted(glob.glob(os.path.join(mall_mapp, "*.*")))
        if alla_mall_filer:
            vald_rr_mall = c_rr_top2.selectbox("Välj mall", [os.path.basename(p) for p in alla_mall_filer], key=f"rr_mall_sel_{gid}", label_visibility="collapsed")
            if c_rr_top3.button("?? Ladda in mallregler", key=f"rr_ld_btn_{gid}", use_container_width=True):
                gr_m, sr_m = las_alla_mallregler_komplett(os.path.join(mall_mapp, vald_rr_mall))
                rr_lista.extend(gr_m); rr_summor.extend(sr_m); st.rerun()

        c_rr_b1, c_rr_b2 = st.columns([1.2, 3.0], gap="small")
        if c_rr_b1.button("? Ny gruppregel", key=f"rr_new_btn_{gid}", use_container_width=True):
            rr_lista.append({"aktiv": True, "falt": "StakeShareRank", "min": 1.0, "max": 3.0, "vinnare": {1, 2}, "lopp": set(range(1, len(lopp_lista)+1)), "namn": "Ny rankregel"})
            st.rerun()
        with c_rr_b2.expander("? Ladda upp ny mallfil (.hptrsm / .hptrvm / .hptgim)"):
            nya_mf = st.file_uploader("Välj mallar", type=["hptgim", "hptrsm", "hptrvm", "xml"], accept_multiple_files=True, key="up_m_all")
            if nya_mf:
                for mf in nya_mf: open(os.path.join(mall_mapp, mf.name), "wb").write(mf.getbuffer())
                st.success("Mallar sparade!")

        RR_FALT = ["StakeShareRank", "VinnarOddsRank", "RankATG", "RankOwn", "StartNr", "StartPoang", "Streckbarhet", "RecordTime", "RecordWeighedTotal", "TotalEarningsMean", "PercentFirstPlaceTotal", "PercentTop3Total"]
        for irr, rreg in enumerate(list(rr_lista)):
            rc_r = st.columns([0.35, 1.4, 2.2, 0.7, 0.7, 1.8, 0.75, 0.55], gap="small")
            rreg["aktiv"] = rc_r[0].checkbox("A", value=rreg.get("aktiv", True), key=f"rrr_akt_{gid}_{irr}", label_visibility="collapsed")
            cur_rf = rreg["falt"] if rreg["falt"] in RR_FALT else RR_FALT[0]
            rreg["falt"] = rc_r[1].selectbox("Fält", RR_FALT, index=RR_FALT.index(cur_rf), key=f"rrr_fl_{gid}_{irr}", label_visibility="collapsed")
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
            rreg["namn"] = f"{rreg['falt']} [{rreg['min']}?{rreg['max']}] -> {sorted(list(rreg['vinnare']))}"

        if st.session_state.get(f"rr_show_h_{gid}") is not None and st.session_state[f"rr_show_h_{gid}"] < len(rr_lista):
            rv_h = rr_lista[st.session_state[f"rr_show_h_{gid}"]]
            st.info(f"**Hästar som träffar rankregeln {rv_h['namn']}:**")
            for lv in lopp_lista:
                if lv["avd"] in rv_h.get("lopp", set(range(1, len(lopp_lista)+1))):
                    tr = [f"{nr} {h['Namn']}" for nr, h in sorted(lv["hastar"].items()) if not h["Struken"] and rv_h["min"] <= h.get(rv_h["falt"], 0) <= rv_h["max"]]
                    st.write(f"? **{speltyp}-{lv['avd']}**: {', '.join(tr) if tr else 'Inga'}")

    with tab_intervall:
        int_krav = {}
        for lbl, fld, d_mn, d_mx in [("Insatsfördelningssumma (%)", "StakeDistributionPercent", 0.0, 700.0), ("Spårsumma", "StartNr", 0.0, 105.0), ("ATG-ranksumma", "RankATG", 0.0, 105.0), ("Summa Egen rank", "RankOwn", 0.0, 105.0), ("Summa Poäng", "StartPoang", 0.0, 30000.0), ("Oddssumma", "VinnarOdds", 0.0, 7000.0)]:
            c1, c2, c3 = st.columns([2, 1, 1])
            if c1.checkbox(lbl, key=f"int_on_{gid}_{fld}"):
                int_krav[fld] = (c2.number_input("Min", value=d_mn, key=f"int_mn_{gid}_{fld}"), c3.number_input("Max", value=d_mx, key=f"int_mx_{gid}_{fld}"))

    with tab_grupp:
        egna_gi = st.session_state.setdefault(f"gi_list_{gid}", [])
        cg_top1, cg_top2, cg_top3 = st.columns([1.2, 1.8, 1.0], gap="small")
        if cg_top1.button("? Ny regel", key=f"gi_new_{gid}", use_container_width=True):
            egna_gi.append({"aktiv": True, "falt": "RankATG", "min": 1.0, "max": 3.0, "vinnare": {1, 2}, "lopp": set(range(1, len(lopp_lista)+1)), "namn": "Ny gruppregel"})
            st.rerun()
        gim_filer = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(mall_mapp, "*.hptgim")))]
        if gim_filer:
            val_gim = cg_top2.selectbox("Ladda in alla regler från mall", gim_filer, key=f"gim_ld_sel_{gid}", label_visibility="collapsed")
            if cg_top3.button("?? Ladda mallregler", key=f"gim_ld_btn_{gid}", use_container_width=True):
                gr_in, _ = las_alla_mallregler_komplett(os.path.join(mall_mapp, val_gim))
                egna_gi.extend(gr_in); st.rerun()

        FALT_VAL = ["StartNr", "RankATG", "StakeDistributionPercent", "VinnarOdds", "StartPoang", "RankOwn", "Streckbarhet", "PercentFirstPlaceTotal", "PercentTop3Total", "RecordTime", "IntjanatKr"]
        for ig, rg in enumerate(list(egna_gi)):
            rc_g = st.columns([0.35, 1.4, 2.2, 0.7, 0.7, 1.8, 0.75, 0.55], gap="small")
            rg["aktiv"] = rc_g[0].checkbox("A", value=rg.get("aktiv", True), key=f"gi_akt_{gid}_{ig}", label_visibility="collapsed")
            cur_f = rg["falt"] if rg["falt"] in FALT_VAL else FALT_VAL[0]
            rg["falt"] = rc_g[1].selectbox("Fält", FALT_VAL, index=FALT_VAL.index(cur_f), key=f"gi_fl_{gid}_{ig}", label_visibility="collapsed")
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
            rg["namn"] = f"{rg['falt']} [{rg['min']}?{rg['max']}] -> {sorted(list(rg['vinnare']))}"

        if st.session_state.get(f"gi_show_h_{gid}") is not None and st.session_state[f"gi_show_h_{gid}"] < len(egna_gi):
            r_vis = egna_gi[st.session_state[f"gi_show_h_{gid}"]]
            st.info(f"**Hästar som träffar regeln {r_vis['namn']}:**")
            for l_v in lopp_lista:
                if l_v["avd"] in r_vis.get("lopp", set(range(1, len(lopp_lista)+1))):
                    traff = [f"{nr} {h['Namn']}" for nr, h in sorted(l_v["hastar"].items()) if not h["Struken"] and r_vis["min"] <= h.get(r_vis["falt"], 0) <= r_vis["max"]]
                    st.write(f"? **{speltyp}-{l_v['avd']}**: {', '.join(traff) if traff else 'Inga'}")

    with tab_multi:
        anv_multi = st.checkbox("Aktivera Multi-ABCD", value=False, key=f"use_mabcd_{gid}")

    with tab_utg:
        anvand_utg = st.checkbox("Aktivera utgångskrav", value=False, key=f"use_utg_{gid}")
        utg_val = {}
        for lopp in lopp_lista:
            vu = st.multiselect(f"Utgång {speltyp}-{lopp['avd']}", [nr for nr, h in sorted(lopp["hastar"].items()) if not h["Struken"]], key=f"utg_ms_{gid}_{lopp['avd']}")
            if vu: utg_val[lopp["avd"]] = set(vu)
        cu1, cu2 = st.columns(2)
        min_utg, max_utg = cu1.number_input("Min utgång", 0, len(lopp_lista), 1, key=f"min_u_{gid}"), cu2.number_input("Max utgång", 0, len(lopp_lista), len(lopp_lista), key=f"max_u_{gid}")

    with tab_mallverk:
        st.info("Använd Prio (A/B/C/D), Reserver (1/2) och Poäng direkt i startlistan under **Avdelningar**.")

    with tab_v6:
        flerbong_mult = st.number_input("Flerbong (antal gånger systemet spelas)", 1, 50, 1, key=f"fb_mult_{gid}")

    st.divider()
    col_m_ov, col_m_inst, col_m_mall = st.columns([1.15, 1.35, 1.2], gap="small")
    with col_m_ov:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Översikt</div>', unsafe_allow_html=True)
        valda_hastar = []
        glob_max_nr = max((max(l["hastar"].keys()) for l in lopp_lista if l["hastar"]), default=15)
        for lopp in lopp_lista:
            avd, h_dict = lopp["avd"], lopp["hastar"]
            max_nr = max(h_dict.keys()) if h_dict else 12
            v_set = st.session_state[f"sel_v3_{gid}_{avd}"]
            ar_l = st.session_state.setdefault(f"las_{gid}_{avd}", False)
            row_c = st.columns([0.8] + [0.16]*glob_max_nr + [0.3, 0.5] + [1.8], gap="small")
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
        st.markdown('</div>', unsafe_allow_html=True)
        senaste_data["schema_v"] = "tom_default_v3"; senaste_data["valt_spel_namn"], senaste_data["gid"] = valt_spel_namn, gid
        senaste_data.setdefault("spel_val", {})[gid] = {str(l["avd"]): sorted(list(st.session_state[f"sel_v3_{gid}_{l['avd']}"])) for l in lopp_lista}
        spara_senaste_state(senaste_data)

    with col_m_inst:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Inställningar</div>', unsafe_allow_html=True)
        ci1, ci2 = st.columns([1.4, 1.0], gap="small")
        ci1.markdown(f"<span style='font-size:0.75rem;'>Uppdatering ({uppdaterad_tid})</span>", unsafe_allow_html=True)
        if ci2.button("Uppdatera", key=f"inst_upd_{gid}", use_container_width=True):
            st.cache_data.clear(); st.rerun()
        res_mode = st.selectbox("Reserver", ["Egna reserver + ATG turordning", "Ingen (ATGs turordning)"], key=f"res_md_{gid}")
        auto_berakna = st.checkbox("Automatisk beräkning", value=True, key=f"auto_b_{gid}")
        cdb1, cdb2 = st.columns([1.6, 1.0], gap="small")
        cdb1.caption(f"??? DB: {db_antal_h} hästar ({db_antal_st} starter)")
        if cdb2.button("Synka DB", key=f"btn_db_sync_{gid}", use_container_width=True):
            st.session_state["tvinga_db_sync"] = True; st.rerun()
        if st.button("?? Hämta historiska omgångar (365 dgr)", key=f"btn_hist_db_{gid}", use_container_width=True):
            ant_omg = hamta_historiska_omgongar_till_db(365)
            st.success(f"Hämtade och sparade {ant_omg} historiska omgångar!")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    with col_m_mall:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Mallar</div>', unsafe_allow_html=True)
        for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))):
            mn = os.path.basename(mp)
            st.checkbox(f"**{mn}**", key=f"chk_m_{mn}")
        st.markdown('</div>', unsafe_allow_html=True)

    col_sys, col_abcd, col_red, col_fil = st.columns([1.35, 0.95, 1.2, 0.95], gap="small")
    with col_abcd:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">ABCD-reducering</div>', unsafe_allow_html=True)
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
        st.markdown('</div>', unsafe_allow_html=True)

    with col_red:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Reducering</div>', unsafe_allow_html=True)
        anvand_abcd = st.checkbox("ABCD", value=any(len(v) > 0 for v in abcd_krav.values()), key=f"r_abcd_{gid}")
        r_gi = st.checkbox("Gruppintervall", value=True, key=f"r_gi_{gid}")
        st.markdown('</div>', unsafe_allow_html=True)

    radpris = RADPRIS.get(speltyp, 0.50) * flerbong_mult
    godkanda_rader, totalt = [], 0
    oms_est = float(pool_info.get("turnover", 2500000000) or 2500000000) / 100.0
    aterbet = 0.26 if speltyp in ("V85", "V75", "V86", "GS75") else 0.30
    if auto_berakna and not any(len(v) == 0 for v in valda_hastar):
        for rad in itertools.product(*valda_hastar):
            totalt += 1
            ok = True
            if r_gi and alla_grupp_regler:
                ok = all(sum(1 for li, h in enumerate(rad) if (lopp_lista[li]["avd"] in r.get("lopp", set(range(1, 15)))) and r["min"] <= h.get(r["falt"], 0) <= r["max"]) in r["vinnare"] for r in alla_grupp_regler)
            if ok and anvand_abcd:
                cnts = {"A": 0, "B": 0, "C": 0, "D": 0}
                for li, h in enumerate(rad):
                    b = st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), "")
                    if b in cnts: cnts[b] += 1
                ok = all((len(abcd_krav[k]) == 0 or cnts[k] in abcd_krav[k]) for k in cnts)
            if ok and anvand_utg and utg_val:
                ok = (min_utg <= sum(1 for li, h in enumerate(rad) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
            if ok:
                p_prod = math.prod(max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001) for h in rad)
                r_utd = int((oms_est * aterbet) * min(1.0, 1.0 / max(p_prod * (oms_est / max(radpris, 0.1)), 1.0)))
                godkanda_rader.append((rad, r_utd, p_prod))

    rena_rader = [x[0] for x in godkanda_rader]
    grupper = {}
    for rad in rena_rader:
        rn = [int(h["StartNr"]) for h in rad]
        grupper.setdefault(tuple(rn[:-1]), set()).add(rn[-1])

    with col_sys:
        red_antal = len(rena_rader)
        red_grad = (1.0 - (red_antal / max(totalt, 1))) * 100.0 if totalt > 0 else 0.0
        kostnad, diff_kr = red_antal * radpris, (totalt * radpris) - (red_antal * radpris)
        utd_s = f"{min(x[1] for x in godkanda_rader):,} ? {max(x[1] for x in godkanda_rader):,} kr" if godkanda_rader else "-"
        st.markdown(f"<div class='hpt-box'><div class='hpt-hdr'>Systeminformation</div><div style='font-size:0.75rem; line-height:1.4;'>Systemstorlek: <b>{totalt:,}</b> | Reducerad storlek: <b>{red_antal:,}</b><br>Reduceringsgrad: <b>{red_grad:.1f}%</b> | Antal kuponger: <b>{len(grupper):,}</b><br>Kostnad: <b>{kostnad:,.2f} kr</b> | Differens: <b>-{diff_kr:,.0f} kr (-{red_grad:.0f}%)</b><br>Inlämnade rader: <b>{red_antal:,}</b> | Utdelning: <b>{utd_s}</b></div><div class='sys-green'>{totalt:,}/{totalt:,} rader analyserade ? {red_antal:,} rader kvar</div></div>".replace(",", " "), unsafe_allow_html=True)

    with col_fil:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Fil</div>', unsafe_allow_html=True)
        _d_xml = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
        _b_xml = str(valt_spel.get("bana") or "ATG")
        v_fn = st.text_input("Filnamn", value=(system_rubrik.strip() if system_rubrik.strip() and system_rubrik.strip() != "Klon" else f"{speltyp}_{_b_xml}_{_d_xml}"), key=f"fn_xml_{gid}", label_visibility="collapsed")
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
        if cf4.button("Kopiera ?", key=f"btn_kop_{gid}", use_container_width=True):
            st.session_state[f"visa_kopiera_{gid}"] = not st.session_state.get(f"visa_kopiera_{gid}", False)
        if st.session_state.get(f"visa_spara_som_{gid}", False):
            nytt_sp = st.text_input("Nytt filnamn", value=f"{v_fn.strip()}_kopia", key=f"nytt_sp_{gid}")
            if st.button("?? Spara kopia", key=f"ok_sps_{gid}"):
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
            for idx, (pref, sset) in enumerate(grupper.items(), start=1):
                xml_d.append(f'<{ctag} couponid="{idx}" date="{_d_xml}" betmultiplier="{flerbong_mult}">')
                for li, val in enumerate(list(pref) + [sset], start=1):
                    vset = val if isinstance(val, set) else {val}
                    xml_d.append(f'<leg legno="{li}" marks="{"".join("1" if (i + 1) in vset else "0" for i in range(15))}" />')
                xml_d.append(f'</{ctag}>')
            xml_d.append('</betcoupons></issuer>')
            st.download_button("?? Ladda ner ATG-fil (.xml)", data="".join(xml_d).encode("utf-8"), file_name=(v_fn.strip() if v_fn.strip().lower().endswith(".xml") else f"{v_fn.strip()}.xml"), mime="application/xml", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with tab_enkel:
        for idx_r, (rad, r_utd, _) in enumerate(godkanda_rader[:50], start=1):
            st.caption(f"**{idx_r}.** Radvärde: **{r_utd:,} kr** ? " + " | ".join(f"{h['StartNr']} {h['Namn']}" for h in rad))

    with tab_villkor:
        cv_top1, cv_top2 = st.columns([1.2, 3.5])
        if cv_top1.button("?? Beräkna villkorsstatistik", key=f"btn_calc_vk_{gid}", type="primary", use_container_width=True):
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
                    res_str = "? Satt" if r0 >= 1 else "? Sprack"
                else: res_str = "Ej avgjort"
                v_rows.append(f"| {typ_lbl} | {namn_lbl} | {kvar:,} ({pct_k:.1f}%) | {sann:.1f}% | {kv:.1f}% | {res_str} | **{r0}** | {r1} | {r2} |".replace(",", " "))

            for gr in alla_grupp_regler:
                _utvardera_villkor("GRUPPINTERVALL", f"{gr.get('namn', gr['falt'])}", lambda r, reg=gr: sum(1 for li, h in enumerate(r) if (lopp_lista[li]["avd"] in reg.get("lopp", set(range(1, 15)))) and reg["min"] <= h.get(reg["falt"], 0) <= reg["max"]) in reg["vinnare"])
            if anvand_abcd:
                _utvardera_villkor("ABCD-REDUCERING", "Valda ABCD-krav", lambda r: all((len(abcd_krav[k]) == 0 or sum(1 for li, h in enumerate(r) if st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"])) == k) in abcd_krav[k]) for k in abcd_krav))
            if anvand_utg and utg_val:
                _utvardera_villkor("UTGÅNGAR", f"{min_utg}?{max_utg} vinnare", lambda r: min_utg <= sum(1 for li, h in enumerate(r) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
            st.markdown("\n".join(v_rows))

    with tab_databas:
        conn_st = sqlite3.connect(db_fil)
        c_st = conn_st.cursor()
        c_st.execute("SELECT COUNT(DISTINCT game_id), COUNT(*) FROM lopp_historik")
        cnt_omg_db, cnt_lopp_db = c_st.fetchone()
        c_st.execute("SELECT COUNT(*) FROM hast_starter")
        cnt_start_db = c_st.fetchone()[0]
        c_st.execute("SELECT COUNT(*) FROM statistik_jens_kronikor")
        cnt_jens_db = c_st.fetchone()[0]
        conn_st.close()
        st.info(f"?? **Databasstatus:** **{cnt_omg_db}** historiska omgångar | **{cnt_lopp_db}** lopp | **{cnt_start_db}** häststarter | **{cnt_jens_db}** Statistik-Jens-krönikor sparade i `trav_statistik.db`.")
        conn_st = sqlite3.connect(db_fil)
        c_st = conn_st.cursor()
        c_st.execute("SELECT COUNT(DISTINCT game_id), COUNT(*) FROM lopp_historik")
        cnt_omg_db, cnt_lopp_db = c_st.fetchone()
        c_st.execute("SELECT COUNT(*) FROM hast_starter")
        cnt_start_db = c_st.fetchone()[0]
        conn_st.close()
        

        with st.expander("📚 Statistik-Jens (Jens Sjödén) – Hämta & sök i historiska krönikor och divisionstabeller", expanded=True):
            cj1, cj2 = st.columns([2.2, 1.2])
            extra_lankar = cj1.text_area("Klistra in valfria länkar från Travronden / Travronden Spel (en per rad) – eller lämna tomt för automatisk sökning", height=68, key=f"jens_urls_{gid}")
            if cj2.button("🔑 Logga in på Travronden Spel (spara session)", key=f"btn_login_jens_{gid}", use_container_width=True):
                import subprocess, sys
                pw_prof_login = os.path.join(bas_mapp, "playwright_profil")
                os.makedirs(pw_prof_login, exist_ok=True)
                subprocess.Popen([sys.executable, os.path.join(bas_mapp, "pw_login.py"), pw_prof_login], creationflags=0x00000010)
                st.info("🌐 Webbläsaren har öppnats i ett eget fönster! Logga in på Travronden Spel & Travronden, stäng sedan webbläsarfönstret med (X) och tryck på hämtningsknappen nedan.")
            if cj2.button("📥 Hämta alla Statistik-Jens-krönikor & tabeller till DB", key=f"btn_fetch_jens_{gid}", type="primary", use_container_width=True):
                import subprocess, sys
                pw_prof_w = os.path.join(bas_mapp, "playwright_profil")
                os.makedirs(pw_prof_w, exist_ok=True)
                subprocess.Popen([sys.executable, os.path.join(bas_mapp, "pw_jens_worker.py"), pw_prof_w, db_fil], creationflags=0x00000010)
                st.success("🚀 Insamlingen körs nu i ett eget webbläsarfönster! Tryck F5 om en stund för att se hur antalet krönikor växer i Databasstatus.")

        st.subheader("🔥 Omgångens Form- & Specialanalys (från databasen)")
        rapport_lista, kusk_form_dict = analysera_omgong_trender(lopp_lista, valt_spel["bana"], dt_omg_nu)
        heta_kuskar = sorted([(k, v) for k, v in kusk_form_dict.items() if v[0] >= 5], key=lambda x: -(x[1][1]/x[1][0]))[:8]
        if heta_kuskar:
            st.markdown("**🏆 Kuskar i hetast form (senaste 60 dagarna i databasen):** " + " | ".join(f"**{k}**: {v[1]}v / {v[0]} st ({int((v[1]/v[0])*100)}%)" for k, v in heta_kuskar))
        if rapport_lista:
            a_tbl = ["| Avd | Nr | Häst | Kusk | Streck% | Upptäckta mönster i databasen |", "| :---: | :---: | :--- | :--- | :---: | :--- |"]
            for rp in rapport_lista:
                a_tbl.append(f"| {speltyp}-{rp['avd']} | **{rp['nr']}** | **{rp['namn']}** | {rp['kusk']} | {rp['streck']:.1f}% | {rp['taggar']} |")
            st.markdown("\n".join(a_tbl))

        st.divider()
        st.subheader("?? Vårdeanalys (Överstreckad vs. Spelvärd) & Automatisk Egen Rank")
        varde_lista = berakna_varde_och_egen_rank(lopp_lista)
        cv1, cv2 = st.columns([1.6, 2.4])
        if cv1.button("🎯 Applicera automatisk Egen rank i alla avdelningar", type="primary", key=f"btn_apply_er_{gid}", use_container_width=True):
            for vr in varde_lista:
                st.session_state.setdefault(f"egen_rk_{gid}_{vr['avd']}", {})[str(vr["nr"])] = vr["auto_rank"]
            st.success("Klart! Automatisk Egen rank har lagts in under Avdelningar.")
            st.rerun()
        v_filter = cv2.selectbox("Visa", ["Alla hästar", "Endast Spelvärda / Lyft", "Endast Överstreckade"], key=f"v_flt_{gid}", label_visibility="collapsed")
        if varde_lista:
            v_tbl = ["| Avd | Nr | Häst | Streck% | Odds-chans% | Diff | Bedömning | Auto Egen Rank | Databas-mönster |", "| :---: | :---: | :--- | :---: | :---: | :---: | :--- | :---: | :--- |"]
            for vr in varde_lista:
                if v_filter == "Endast Spelvärda / Lyft" and not vr["status"].startswith("Spelvärd"): continue
                if v_filter == "Endast Överstreckade" and not vr["status"].startswith("Överstreckad"): continue
                v_tbl.append(f"| {speltyp}-{vr['avd']} | **{vr['nr']}** | **{vr['namn']}** | {vr['streck']:.1f}% | {vr['odds_pct']:.1f}% | **{vr['diff']:+.1f}%** | {vr['status']} | **{vr['auto_rank']}** | {vr['taggar']} |")
            st.markdown("\n".join(v_tbl))

        st.divider()
        st.subheader("?? Resultatanalys-matris (HPT-variabler för vinnare / rankettor)")
        berakna_alla_hpt_variabler(lopp_lista)
        v_facit_m = {}
        for ir_m, rc_m in enumerate(raw_races, start=1):
            for s_m in rc_m.get("starts", []):
                if str(s_m.get("result", {}).get("place")) == "1": v_facit_m[ir_m] = s_m.get("number")
        m_hdr = ["| Kategori / Variabel | Snittrank | " + " | ".join(f"{speltyp}-{l['avd']}" for l in lopp_lista) + " |", "| :--- | :---: | " + " | ".join(":---:" for _ in lopp_lista) + " |"]
        for v_lbl, rk_f, val_f, unit_s in [("Insatsfördelning", "StakeShareRank", "StakeDistributionPercent", "%"), ("Vinnarodds", "VinnarOddsRank", "VinnarOdds", ""), ("Streckbarhet", "Rk_Streckb", "Streckbarhet", ""), ("Intjänat (Snitt sen 3)", "Rk_Intj3", "Intj_Sen3", " kr"), ("Intjänat (Snitt sen 5)", "Rk_Intj5", "Intj_Sen5", " kr"), ("Intjänat (Totalt)", "Rk_IntjTot", "Intj_Tot", " kr"), ("Placering (Snitt sen 3)", "Rk_Plac3", "Plac_Sen3", ""), ("Placering (Snitt sen 5)", "Rk_Plac5", "Plac_Sen5", ""), ("Vinst % totalt", "Rk_Vinst", "Vinst_Andel", "%"), ("Plats % totalt", "Rk_Plats", "Plats_Andel", "%"), ("Rekord totalt", "Rk_Rek", "Rek_Tot", ""), ("ATG-rank", "RankATG", "StartPoang", " p"), ("Spårrank", "Spar_Rank", "StartNr", "")]:
            row_cells, rks_sum = [], []
            for l_m in lopp_lista:
                vn_m = v_facit_m.get(l_m["avd"])
                h_m = l_m["hastar"].get(vn_m) if vn_m else next((x for x in sorted(l_m["hastar"].values(), key=lambda z: z.get("AutoEgenRank", 99)) if not x["Struken"]), None)
                if h_m:
                    rk_v = int(h_m.get(rk_f, 0) or 0); rks_sum.append(rk_v)
                    row_cells.append(f"{'??' if rk_v <= 2 else ('??' if rk_v >= 9 else '?')} **{rk_v}** ({h_m.get(val_f, '-')}{unit_s})")
                else: row_cells.append("-")
            m_hdr.append(f"| **{v_lbl}** | **{round(sum(rks_sum)/max(len(rks_sum),1),1)}** | " + " | ".join(row_cells) + " |")
        st.markdown("\n".join(m_hdr))

        st.divider()
        st.subheader("🧪 Torrkörning & Backtest mot historiska omgångar (5-10 år bakåt -> Kalibrering)")
        ctk1, ctk2, ctk3 = st.columns([1.2, 1.1, 2.0])
        dagar_hist = ctk1.selectbox("Hämta historik bakåt", [365, 730, 1825, 2555, 3650], index=2, format_func=lambda d: f"{int(round(d/365))} år bakåt ({d} dgr ? V85/V75/V86/GS75/V64/V65/V5/V4)", key=f"sel_dagar_5y_{gid}")
        antal_tk = ctk2.selectbox("Omgångar i torrkörning", [25, 50, 100, 250, 500, 1000, "Alla i databasen"], index=1, key=f"sel_tk_ant_{gid}")
        if ctk3.button("▶️ Hämta historik & kör torrkörning + modellkalibrering", key=f"btn_run_tk_{gid}", type="primary", use_container_width=True):
            hamta_historiska_omgongar_till_db(int(dagar_hist))
            ant_num = 999999 if antal_tk == "Alla i databasen" else int(antal_tk)
            tk_res = torrkor_modell_mot_historik(antal_omgangar=ant_num, kalibrera_forst=True)
            if tk_res:
                st_tk, rader_tk, ny_vk_tk = tk_res
                tl = max(st_tk["tot_lopp"], 1)
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Grundmodell Topp 3", f"{st_tk['g_top3']}/{tl} ({int(round(st_tk['g_top3']/tl*100))}%)")
                c2.metric("Kalibrerad Topp 3", f"{st_tk['k_top3']}/{tl} ({int(round(st_tk['k_top3']/tl*100))}%)", delta=f"{st_tk['k_top3'] - st_tk['g_top3']} lopp")
                c3.metric("Kalibrerad Rank 1", f"{st_tk['k_top1']}/{tl} ({int(round(st_tk['k_top1']/tl*100))}%)", delta=f"{st_tk['k_top1'] - st_tk['g_top1']} vinnare")
                c4.metric("Kalibrerad Topp 5", f"{st_tk['k_top5']}/{tl} ({int(round(st_tk['k_top5']/tl*100))}%)")
                st.markdown("\n".join(["| Datum | Omgång | Grundmodell (1:a / T3) | Ny Kalibrerad (1:a / T3) | Info |", "| :---: | :--- | :---: | :---: | :--- |"] + rader_tk))
                st.success(f"? Ny kalibrerad modell sparad & aktiverad ({ny_vk_tk.get('version')})!")

        st.divider()
        st.subheader("🗄️ Sök & filtrera i historiska starter (inkl. utländska banor & klasser)")
        conn_v = sqlite3.connect(db_fil)
        c_v = conn_v.cursor()
        c_v.execute("SELECT DISTINCT bana FROM hast_starter WHERE bana IS NOT NULL AND bana != '' ORDER BY bana")
        alla_banor = ["Alla banor"] + [r[0] for r in c_v.fetchall()]
        c_v.execute("SELECT DISTINCT klass FROM hast_starter WHERE klass IS NOT NULL AND klass != '' ORDER BY klass")
        alla_klasser = ["Alla klasser"] + [r[0] for r in c_v.fetchall()]
        c_v.execute("SELECT DISTINCT distans FROM hast_starter WHERE distans IS NOT NULL AND distans != '' ORDER BY distans")
        alla_dist = ["Alla distanser"] + [r[0] for r in c_v.fetchall()]
        fdb1, fdb2, fdb3, fdb4, fdb5 = st.columns(5)
        sok_hast = fdb1.text_input("Sök hästnamn", "", key=f"db_sok_h_{gid}")
        vald_bana = fdb2.selectbox("Bana (inkl. utland)", alla_banor, key=f"db_bn_{gid}")
        vald_klass = fdb3.selectbox("Klass", alla_klasser, key=f"db_kl_{gid}")
        vald_dist = fdb4.selectbox("Distans", alla_dist, key=f"db_ds_{gid}")
        vald_sm = fdb5.selectbox("Startmetod", ["Alla", "Auto", "Volt"], key=f"db_sm_{gid}")
        sql_q = "SELECT COALESCE(hs.namn, st.horse_id), st.datum, st.bana, st.spar, st.distans, st.startmetod, st.klass, st.placering, st.tid, st.odds, st.kusk, st.intjanat FROM hast_starter st LEFT JOIN hast_statistik hs ON st.horse_id = hs.horse_id WHERE 1=1"
        params = []
        if sok_hast.strip(): sql_q += " AND COALESCE(hs.namn, '') LIKE ?"; params.append(f"%{sok_hast.strip()}%")
        if vald_bana != "Alla banor": sql_q += " AND st.bana = ?"; params.append(vald_bana)
        if vald_klass != "Alla klasser": sql_q += " AND st.klass = ?"; params.append(vald_klass)
        if vald_dist != "Alla distanser": sql_q += " AND st.distans = ?"; params.append(vald_dist)
        if vald_sm != "Alla": sql_q += " AND st.startmetod = ?"; params.append(vald_sm)
        sql_q += " ORDER BY st.datum DESC LIMIT 300"
        c_v.execute(sql_q, params)
        db_rows = c_v.fetchall()
        conn_v.close()
        if db_rows:
            db_tbl = ["| Häst | Datum | Bana | Spår | Distans | Start | Klass | Plac | Tid | Odds | Kusk | Intjänat |", "| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- | :---: |"]
            for r_d in db_rows:
                db_tbl.append(f"| **{r_d[0]}** | {r_d[1]} | {r_d[2]} | {r_d[3]} | {r_d[4]} | {r_d[5]} | {r_d[6]} | **{r_d[7]}** | {r_d[8]} | {r_d[9]} | {r_d[10]} | {int(r_d[11] or 0):,} kr |".replace(",", " "))
            st.markdown("\n".join(db_tbl))


    with tab_kuponger:
        ck1, ck2, ck3 = st.columns(3)
        anv_res_ratta = ck1.checkbox("?? Ersätt strukna med reserver i rättningen", value=True, key=f"kup_res_{gid}")
        sim_utfall = ck2.checkbox("Simulera utfall (välj tänkta vinnare)", value=False, key=f"kup_sim_{gid}")
        bara_vinst = ck3.checkbox("Bara kuponger med vinstchans", value=False, key=f"kup_bv_{gid}")

        vinnare_map = {}
        for idx_rc, rc_v in enumerate(raw_races, start=1):
            for s_v in rc_v.get("starts", []):
                if str(s_v.get("result", {}).get("place")) == "1": vinnare_map[idx_rc] = s_v.get("number")

        if sim_utfall:
            sim_cols = st.columns(len(lopp_lista))
            for idx_s, l_s in enumerate(lopp_lista):
                avd_s = l_s["avd"]
                akt_s = [0] + [nr for nr, h in sorted(l_s["hastar"].items()) if not h["Struken"]]
                val_sim = sim_cols[idx_s].selectbox(f"Vinnare {speltyp}-{avd_s}", akt_s, format_func=lambda n, hd=l_s["hastar"]: "Ej avgjort" if n == 0 else f"{n}. {hd[n]['Namn']}", key=f"sim_v_{gid}_{avd_s}")
                if val_sim > 0: vinnare_map[avd_s] = val_sim

        res_ordning = {}
        for l_r in lopp_lista:
            avd_r = l_r["avd"]
            rm_l = st.session_state.get(f"res_avd_{gid}_{avd_r}", {})
            r1 = next((int(k) for k, v in rm_l.items() if v == "1"), None)
            r2 = next((int(k) for k, v in rm_l.items() if v == "2"), None)
            atg_ord = [nr for nr, h in sorted(l_r["hastar"].items(), key=lambda x: -x[1]["StakeDistributionPercent"]) if not h["Struken"]]
            res_ordning[avd_r] = [x for x in ([r1, r2] + atg_ord) if x is not None and not l_r["hastar"][x]["Struken"]]

        kupong_resultat = []
        for k_idx, (pref, sset) in enumerate(grupper.items(), start=1):
            avd_val_lista = list(pref) + [sset]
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

        c_kr1, c_kr2 = st.columns([2.5, 1.5])
        with c_kr1:
            st.markdown(f"**Kuponger ({len(kupong_resultat)} st)** ? Avgjorda lopp: **{len(vinnare_map)} / {len(lopp_lista)}**")
            k_tbl = [f"| Kupong | Rader | Rätt | Max | " + " | ".join(f"{speltyp}-{l['avd']}" for l in lopp_lista) + " |", "| :---: | :---: | :---: | :---: | " + " | ".join(":---:" for _ in lopp_lista) + " |"]
            for kr in kupong_resultat[:100]:
                avd_cells = [f"? **{','.join(str(x) for x in sorted(aset))}**" if vinnare_map.get(ai) in aset else (f"? {','.join(str(x) for x in sorted(aset))}" if vinnare_map.get(ai) else ",".join(str(x) for x in sorted(aset))) for ai, aset in enumerate(kr["avd_sets"], start=1)]
                k_tbl.append(f"| {kr['nr']} | {kr['rader']} | **{kr['ratt']}** | {kr['max_ratt']} | " + " | ".join(avd_cells) + " |")
            st.markdown("\n".join(k_tbl))
        with c_kr2:
            st.markdown("**Fördelning: Med från början & Kvar till nästa lopp**")
            for l_f in lopp_lista:
                avd_f = l_f["avd"]
                orig_valda = sorted(list(st.session_state[f"sel_v3_{gid}_{avd_f}"]))
                if not orig_valda: continue
                st.markdown(f"**{speltyp}-{avd_f}**")
                for h_nr in orig_valda:
                    h_obj = l_f["hastar"][h_nr]
                    r_alla = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) and h_nr in kr["avd_sets"][avd_f - 1])
                    r_1fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) - 1 and h_nr in kr["avd_sets"][avd_f - 1])
                    r_2fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) - 2 and h_nr in kr["avd_sets"][avd_f - 1])
                    st.caption(f"**{h_nr} {h_obj['Namn']}** ({h_obj['StakeDistributionPercent']:.1f}%) ? **({r_alla}/{r_1fel}/{r_2fel})**")
            max_vinst_est = int(oms_est * aterbet) if any(kr["max_ratt"] == len(lopp_lista) for kr in kupong_resultat) else 0
            st.markdown(f"**Maxvinst: {max_vinst_est:,} kr**".replace(",", " "))

with flik_ratta:
    st.subheader("?? Live-rättning ? Följ ditt system lopp för lopp")
    kal_r = hamta_kalender()
    if kal_r:
        r_spel_namn = st.selectbox("Välj omgång att rätta", list(kal_r.keys()), key="ratta_omg_sel")
        r_info = kal_r[r_spel_namn]
        r_gid, r_speltyp = r_info["id"], r_info["speltyp"]
        r_json, r_tid = hamta_spel_data(r_gid)
        if r_json:
            r_races = r_json.get("races", [])
            r_lopp = berakna_lopp_data(r_races, r_speltyp)
            st.caption(f"Senast synkad mot ATG: **{r_tid}**")

            rt_kalla = st.radio("Välj hur du vill ladda systemet", ["?? Från Bygg system / Sparat system", "??? Skörmdump från HPT / ATG (OCR)", "?? Klistra in systemtext"], horizontal=True, key=f"rt_src_{r_gid}")
            valda_r = st.session_state.setdefault(f"ratta_val_{r_gid}", {})

            if rt_kalla == "?? Från Bygg system / Sparat system":
                if st.button("?? Hämta aktiva val från Bygg system", key=f"rt_sync_bygg_{r_gid}"):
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
            elif rt_kalla == "??? Skörmdump från HPT / ATG (OCR)":
                up_b = st.file_uploader("Ladda upp skörmdump", type=["png", "jpg", "jpeg"], key=f"rt_up_img_{r_gid}")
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
                visa_delad_oversikt(r_races, r_speltyp, valda_r)
                st.divider()
                st.subheader("?? Resultat avdelning för avdelning")
                ratt_cnt, avgjorda_cnt = 0, 0
                for idx_rr, rc_rr in enumerate(r_races):
                    avd_rr = idx_rr + 1
                    mina_nr = set(valda_r.get(str(avd_rr), []))
                    vinnare_nr = next((s["number"] for s in rc_rr.get("starts", []) if str(s.get("result", {}).get("place")) == "1"), None)
                    vinnare_namn = next((s["horse"]["name"] for s in rc_rr.get("starts", []) if s["number"] == vinnare_nr), "-")
                    if vinnare_nr is not None:
                        avgjorda_cnt += 1
                        if vinnare_nr in mina_nr:
                            ratt_cnt += 1
                            st.success(f"**{r_speltyp}-{avd_rr}:** ? Vinnare **{vinnare_nr}. {vinnare_namn}** ? SATT! (Dina val: {sorted(list(mina_nr))})")
                        else:
                            st.error(f"**{r_speltyp}-{avd_rr}:** ? Vinnare **{vinnare_nr}. {vinnare_namn}** ? Miss (Dina val: {sorted(list(mina_nr))})")
                    else:
                        st.info(f"**{r_speltyp}-{avd_rr}:** ? Ej avgjort ännu ? Dina val: **{sorted(list(mina_nr))}**")
                st.metric("Ställning just nu", f"{ratt_cnt} rätt av {avgjorda_cnt} avgjorda lopp (av {len(r_races)})")

