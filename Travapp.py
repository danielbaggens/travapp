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
RADPRIS = {"V75": 0.60, "V86": 0.25, "GS75": 1.00, "V64": 1.00, "V65": 1.00, "V4": 2.00, "V5": 1.00}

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
            for speltyp in ["V75", "V86", "GS75", "V64", "V65", "V4", "V5"]:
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
    visa_bygglage = True
    bas_mapp = os.path.dirname(os.path.abspath(__file__))
    cache_mapp = os.path.join(bas_mapp, "cache_spel")
    os.makedirs(cache_mapp, exist_ok=True)
    senaste_fil = os.path.join(bas_mapp, "senaste_spel.json")
    db_fil = os.path.join(bas_mapp, "trav_statistik.db")

    def tolka_lopp_klass(lopp_namn, prop_txt=""):
        s = f"{lopp_namn} {prop_txt}".lower()
        if "gulddivision" in s or "guld" in s: return "Gulddivisionen"
        if "silverdivision" in s or "silver" in s: return "Silverdivisionen"
        if "bronsdivision" in s or "brons" in s: return "Bronsdivisionen"
        if "klass i " in s or "klass i," in s or "klass 1" in s or s.endswith("klass i"): return "Klass I"
        if "klass ii" in s or "klass 2" in s: return "Klass II"
        if "klass iii" in s or "klass 3" in s: return "Klass III"
        if "diamantsto" in s: return "Diamantstoet"
        if "stoelit" in s: return "Stoeliten"
        if "stolopp" in s or "ston" in s or "stoserie" in s: return "Stolopp"
        if "kallblod" in s: return "Kallblod"
        if "treårings" in s or "3-åriga" in s: return "3-åringslopp"
        if "fyraårings" in s or "4-åriga" in s: return "4-åringslopp"
        if "lärling" in s: return "Lärlingslopp"
        if "monté" in s: return "Monté"
        if "breddlopp" in s: return "Breddlopp"
        if "v4" in s: return "V4-lopp"
        if "v65" in s: return "V65-lopp"
        if "v64" in s: return "V64-lopp"
        if "v5" in s: return "V5-lopp"
        if "lunch" in s: return "Lunchtrav"
        return "Övrig klass"

    def init_hast_db():
        conn = sqlite3.connect(db_fil)
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS hast_statistik (
                horse_id TEXT PRIMARY KEY,
                namn TEXT,
                uppdaterad TEXT,
                raw_json TEXT
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS hast_starter (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                horse_id TEXT,
                datum TEXT,
                bana TEXT,
                spar TEXT,
                distans TEXT,
                startmetod TEXT,
                klass TEXT,
                lopp_namn TEXT,
                skor TEXT,
                placering TEXT,
                tid TEXT,
                odds TEXT,
                kusk TEXT,
                intjanat INTEGER,
                forstapris INTEGER,
                UNIQUE(horse_id, datum, bana)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS lopp_historik (
                game_id TEXT,
                avd INTEGER,
                datum TEXT,
                bana TEXT,
                speltyp TEXT,
                lopp_namn TEXT,
                klass TEXT,
                distans INTEGER,
                startmetod TEXT,
                prop_text TEXT,
                PRIMARY KEY (game_id, avd)
            )
        """)
        for col_sql in [
            "ALTER TABLE hast_starter ADD COLUMN startmetod TEXT",
            "ALTER TABLE hast_starter ADD COLUMN klass TEXT",
            "ALTER TABLE hast_starter ADD COLUMN lopp_namn TEXT"
        ]:
            try: c.execute(col_sql)
            except Exception: pass
        conn.commit()
        conn.close()

    def hamta_hast_fran_db(horse_id):
        if not horse_id:
            return {}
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
        except Exception:
            pass
        return {}

    def synka_omgong_till_db(lopp_lista_in, tvinga_alla=False):
        try:
            m = int(str(datum_str)[5:7])
            if m in (12, 1, 2): return "Vinter"
            if m in (3, 4, 5): return "Vår"
            if m in (6, 7, 8): return "Sommar"
            return "Höst"
        except Exception:
            return "-"

        init_hast_db()
        conn = sqlite3.connect(db_fil)
        c = conn.cursor()
        nu_arstid = hamta_arstid(tavlings_datum)
        try:
            dt_tavling = datetime.strptime(str(tavlings_datum)[:10], "%Y-%m-%d")
        except Exception:
            dt_tavling = datetime.now(ZoneInfo("Europe/Stockholm")).replace(tzinfo=None)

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
            avd_a = l_a["avd"]
            for nr_a, h_a in sorted(l_a["hastar"].items()):
                if h_a["Struken"]:
                    continue
                hid = str(h_a.get("HorseId") or "").split("/")[-1]
                c.execute("SELECT datum, bana, placering, distans, startmetod, klass FROM hast_starter WHERE horse_id = ? ORDER BY datum DESC", (hid,))
                starter = c.fetchall()
                taggar = []

                dagar_vila = None
                sen_dt = starter[0][0] if starter else h_a.get("SenasteDatum", "-")
                if sen_dt and len(str(sen_dt)) >= 10 and sen_dt != "-":
                    try:
                        dagar_vila = (dt_tavling - datetime.strptime(str(sen_dt)[:10], "%Y-%m-%d")).days
                        if dagar_vila >= 35:
                            taggar.append(f"Lång vila ({dagar_vila} dgr)")
                        elif 0 <= dagar_vila <= 10:
                            taggar.append(f"Tät start ({dagar_vila} dgr)")
                    except Exception:
                        pass

                ban_st = [s for s in starter if tavlings_bana and tavlings_bana.lower() in str(s[1]).lower()]
                if len(ban_st) >= 2:
                    ban_p3 = sum(1 for s in ban_st if str(s[2]) in ("1", "2", "3"))
                    ban_v = sum(1 for s in ban_st if str(s[2]) == "1")
                    if (ban_p3 / len(ban_st)) >= 0.50 or ban_v >= 2:
                        taggar.append(f"Bantrivsel ({ban_v}v/{ban_p3}p på {len(ban_st)} st)")

                ars_st = [s for s in starter if hamta_arstid(s[0]) == nu_arstid]
                ovr_st = [s for s in starter if hamta_arstid(s[0]) != nu_arstid]
                if len(ars_st) >= 3:
                    ars_v_pct = sum(1 for s in ars_st if str(s[2]) == "1") / len(ars_st)
                    ovr_v_pct = (sum(1 for s in ovr_st if str(s[2]) == "1") / len(ovr_st)) if ovr_st else 0.0
                    if ars_v_pct >= 0.25 and ars_v_pct >= ovr_v_pct + 0.12:
                        taggar.append(f"{nu_arstid}häst ({int(ars_v_pct*100)}% vinst)")

                sen3 = starter[:3]
                if len(sen3) >= 2:
                    p3_sen3 = sum(1 for s in sen3 if str(s[2]) in ("1", "2", "3"))
                    v_sen3 = sum(1 for s in sen3 if str(s[2]) == "1")
                    if p3_sen3 >= 2 or v_sen3 >= 1:
                        taggar.append(f"Form ({v_sen3}v/{p3_sen3}p sen 3)")

                k_efternamn = h_a.get("Kusk", "-").split()[-1] if h_a.get("Kusk") else "-"
                ks = kusk_stat.get(k_efternamn)
                if ks and ks[0] >= 5 and (ks[1] / ks[0]) >= 0.18:
                    taggar.append(f"Kusk i form ({ks[1]}v/{ks[0]} st, {int((ks[1]/ks[0])*100)}%)")

                h_a["AnalysTaggar"] = " | ".join(taggar) if taggar else "-"
                if taggar:
                    rapport.append({"avd": avd_a, "nr": nr_a, "namn": h_a["Namn"], "kusk": h_a.get("Kusk", "-"), "streck": h_a["StakeDistributionPercent"], "dagar": dagar_vila if dagar_vila is not None else "-", "taggar": " • ".join(taggar)})
        conn.close()
        return rapport, kusk_stat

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
        if not alla_omgs:
            return None

        valda_omgs = alla_omgs[-antal_omgangar:]
        grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
        kalib_vk = dict(las_modell_vikter())

        split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
        tranings_omgs = valda_omgs[:split_idx]
        test_omgs = valda_omgs[split_idx:] if split_idx > 0 else valda_omgs

        prog_tk = st.progress(0, text="Återskapar historiska tävlingsvärden & kör backtest...")
        tot_steg = len(tranings_omgs) + len(test_omgs)
        steg_nu = 0

        def _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s):
            rg = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if rg.status_code != 200:
                return None, {}
            gj = rg.json()
            h_races = gj.get("races", [])
            h_lopp = berakna_lopp_data(h_races, sp_t)
            vinnare_map = {}
            for ir, rc in enumerate(h_races):
                for st_i in rc.get("starts", []):
                    nr_i = st_i.get("number")
                    if str(st_i.get("result", {}).get("place")) == "1":
                        vinnare_map[ir + 1] = nr_i
                    if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                        h_obj = h_lopp[ir]["hastar"][nr_i]
                        h_obj["HorseId"] = st_i.get("horse", {}).get("id", "")
                        h_obj["Kusk"] = f"{st_i.get('driver',{}).get('firstName','')} {st_i.get('driver',{}).get('lastName','')}".strip()
                        bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                        if bd:
                            h_obj["StakeDistributionPercent"] = float(bd) / 100.0
                        wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                        if wo:
                            h_obj["VinnarOdds"] = float(wo) / 100.0
            if not vinnare_map:
                return None, {}
            analysera_omgong_trender(h_lopp, b_namn, dt_s)
            return h_lopp, vinnare_map

        for g_id, sp_t, b_namn, dt_s in tranings_omgs:
            steg_nu += 1
            prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Tränar på {sp_t} {b_namn} ({dt_s})...")
            try:
                h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
                if not h_lopp:
                    continue
                berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
                for l_c in h_lopp:
                    vn = v_map.get(l_c["avd"])
                    if vn and vn in l_c["hastar"]:
                        vh = l_c["hastar"][vn]
                        if vh.get("AutoEgenRank", 99) > 3:
                            t_str = vh.get("AnalysTaggar", "")
                            if vh.get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                            if vh.get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                            if vh.get("Rk_Plac3", 9) <= 3: kalib_vk["w_plac3"] = round(min(8.0, kalib_vk["w_plac3"] + 0.3), 2)
                            if "Bantrivsel" in t_str: kalib_vk["w_bana"] = round(min(9.0, kalib_vk["w_bana"] + 0.35), 2)
                            if "Form" in t_str: kalib_vk["w_form"] = round(min(9.0, kalib_vk["w_form"] + 0.35), 2)
                            if "häst" in t_str: kalib_vk["w_arstid"] = round(min(8.0, kalib_vk["w_arstid"] + 0.3), 2)
                            if "Kusk i form" in t_str: kalib_vk["w_kusk"] = round(min(8.0, kalib_vk["w_kusk"] + 0.3), 2)
            except Exception:
                pass

        res_rader = []
        stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0, "k_odds_sum": 0.0}
        for g_id, sp_t, b_namn, dt_s in test_omgs:
            steg_nu += 1
            prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Torrkör mot facit: {sp_t} {b_namn} ({dt_s})...")
            try:
                h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
                if not h_lopp:
                    continue
                berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
                g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}
                berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
                g1 = g3 = k1 = k3 = 0
                vinnar_info = []
                for l_c in h_lopp:
                    avd_i = l_c["avd"]
                    vn = v_map.get(avd_i)
                    if vn and vn in l_c["hastar"]:
                        vh = l_c["hastar"][vn]
                        stats["tot_lopp"] += 1
                        grk = g_ranks[avd_i].get(vn, 99)
                        krk = vh.get("AutoEgenRank", 99)
                        if grk == 1: stats["g_top1"] += 1; g1 += 1
                        if grk <= 3: stats["g_top3"] += 1; g3 += 1
                        if krk == 1:
                            stats["k_top1"] += 1; k1 += 1
                            stats["k_odds_sum"] += float(vh.get("VinnarOdds", 0) or 0)
                        if krk <= 3: stats["k_top3"] += 1; k3 += 1
                        if krk <= 5: stats["k_top5"] += 1
                        vinnar_info.append(f"Avd {avd_i}: {vn}.{vh['Namn']} (Rank {krk}, {vh['StakeDistributionPercent']:.0f}%)")
                res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {', '.join(vinnar_info[:4])}... |")
            except Exception:
                pass
        prog_tk.empty()

        if kalibrera_forst:
            kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
            json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        return stats, res_rader, kalib_vk

    def analysera_omgong_trender(lopp_lista_in, tavlings_bana, tavlings_datum):
        varde_rader = []
        for l_v in lopp_lista_in:
            avd_v = l_v["avd"]
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            if not aktiva:
                continue

            # Normalisera vinnarodds till sannolikhet (0-100%) så det blir rättvist mot streckprocenten
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0

            scored = []
            for nr, h in aktiva:
                odds_pct = (raw_probs[nr] / sum_prob) * 100.0
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                diff_pct = round(odds_pct - streck_pct, 1)  # Positivt = spelvärd (understreckad), Negativt = överstreckad

                # Status-etikett
                if streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0:
                    status = f"Överstreckad ({diff_pct:+.1f}%)"
                elif odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5:
                    status = f"Spelvärd / Lyft ({diff_pct:+.1f}%)"
                else:
                    status = f"Balanserad ({diff_pct:+.1f}%)"

                # Samlat poängvärde för Egen Rank (odds-chans + spelvärde + databas-form)
                taggar_str = h.get("AnalysTaggar", "")
                bonus = 0.0
                if "Bantrivsel" in taggar_str: bonus += vk.get("w_bana", 3.0)
                if "Form" in taggar_str: bonus += vk.get("w_form", 3.5)
                if "häst" in taggar_str: bonus += vk.get("w_arstid", 2.5)
                if "Kusk i form" in taggar_str: bonus += vk.get("w_kusk", 2.0)
                if "Lång vila" in taggar_str: bonus += vk.get("w_vila", -3.0)

                total_score = (odds_pct * vk.get("w_odds", 1.0)) + (diff_pct * vk.get("w_diff", 0.65)) + bonus
                h["OddsPct"] = round(odds_pct, 1)
                h["VardeDiff"] = diff_pct
                h["VardeStatus"] = status
                scored.append((total_score, nr, h))

            scored.sort(key=lambda x: -x[0])
            for rk_idx, (sc_val, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                varde_rader.append({
                    "avd": avd_v,
                    "nr": nr,
                    "namn": h["Namn"],
                    "streck": h["StakeDistributionPercent"],
                    "odds_pct": h["OddsPct"],
                    "diff": h["VardeDiff"],
                    "status": h["VardeStatus"],
                    "auto_rank": rk_idx,
                    "taggar": h.get("AnalysTaggar", "-")
                })
        return varde_rader

    def torrkor_modell_mot_historik(antal_omgangar=30, kalibrera_forst=True):
        init_hast_db()


      grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
      kalib_vk = dict(las_modell_vikter())

      # Dela upp i träningsdel (första 60%) och torrkörningsdel (sista 40%) om kalibrering valts
      split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
      tranings_omgs = valda_omgs[:split_idx]
      test_omgs = valda_omgs[split_idx:] if split_idx > 0 else valda_omgs

      prog_tk = st.progress(0, text="Återskapar historiska tävlingsvärden & kör backtest...")
      tot_steg = len(tranings_omgs) + len(test_omgs)
      steg_nu = 0

      def _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s):
            rg = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if rg.status_code != 200:
              return None, {}
            gj = rg.json()
            h_races = gj.get("races", [])
            h_lopp = berakna_lopp_data(h_races, sp_t)
            vinnare_map = {}
            for ir, rc in enumerate(h_races):
              for st_i in rc.get("starts", []):
                  nr_i = st_i.get("number")
                  if str(st_i.get("result", {}).get("place")) == "1":
                      vinnare_map[ir + 1] = nr_i
                  if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                      h_obj = h_lopp[ir]["hastar"][nr_i]
                      h_obj["HorseId"] = st_i.get("horse", {}).get("id", "")
                      h_obj["Kusk"] = f"{st_i.get('driver',{}).get('firstName','')} {st_i.get('driver',{}).get('lastName','')}".strip()
                      # Hämta exakt historisk streckprocent & vinnarodds från tävlingsdagen
                      bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                      if bd:
                          h_obj["StakeDistributionPercent"] = float(bd) / 100.0
                      wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                      if wo:
                          h_obj["VinnarOdds"] = float(wo) / 100.0
            if not vinnare_map:
              return None, {}
            analysera_omgong_trender(h_lopp, b_namn, dt_s)
            return h_lopp, vinnare_map

      # 1. Träningsfas (kalibrera vikterna på historiska omgångar före torrkörningen)
      for g_id, sp_t, b_namn, dt_s in tranings_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Tränar på {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue
              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              for l_c in h_lopp:
                  vn = v_map.get(l_c["avd"])
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      if vh.get("AutoEgenRank", 99) > 3:
                          t_str = vh.get("AnalysTaggar", "")
                          if vh.get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                          if vh.get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                          if vh.get("Rk_Plac3", 9) <= 3: kalib_vk["w_plac3"] = round(min(8.0, kalib_vk["w_plac3"] + 0.3), 2)
                          if "Bantrivsel" in t_str: kalib_vk["w_bana"] = round(min(9.0, kalib_vk["w_bana"] + 0.35), 2)
                          if "Form" in t_str: kalib_vk["w_form"] = round(min(9.0, kalib_vk["w_form"] + 0.35), 2)
                          if "häst" in t_str: kalib_vk["w_arstid"] = round(min(8.0, kalib_vk["w_arstid"] + 0.3), 2)
                          if "Kusk i form" in t_str: kalib_vk["w_kusk"] = round(min(8.0, kalib_vk["w_kusk"] + 0.3), 2)
          except Exception:
              pass

      # 2. Torrkörningsfas: Jämför Grundmodell vs. Kalibrerad modell på testomgångarna
      res_rader = []
      stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0, "k_odds_sum": 0.0}
      for g_id, sp_t, b_namn, dt_s in test_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Torrkör mot facit: {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
              g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              g1 = g3 = k1 = k3 = 0
              vinnar_info = []
              for l_c in h_lopp:
                  avd_i = l_c["avd"]
                  vn = v_map.get(avd_i)
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      stats["tot_lopp"] += 1
                      grk = g_ranks[avd_i].get(vn, 99)
                      krk = vh.get("AutoEgenRank", 99)
                      if grk == 1: stats["g_top1"] += 1; g1 += 1
                      if grk <= 3: stats["g_top3"] += 1; g3 += 1
                      if krk == 1:
                          stats["k_top1"] += 1; k1 += 1
                          stats["k_odds_sum"] += float(vh.get("VinnarOdds", 0) or 0)
                      if krk <= 3: stats["k_top3"] += 1; k3 += 1
                      if krk <= 5: stats["k_top5"] += 1
                      vinnar_info.append(f"Avd {avd_i}: {vn}.{vh['Namn']} (Rank {krk}, {vh['StakeDistributionPercent']:.0f}%)")
              res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {', '.join(vinnar_info[:4])}... |")
          except Exception:
              pass
      prog_tk.empty()

      if kalibrera_forst:
          kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
          json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

      return stats, res_rader, kalib_vk

    def las_modell_vikter():
        std = {"w_odds": 1.0, "w_diff": 0.65, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "version": "Grundmodell v1"}
        if os.path.exists(vikter_fil):
            try:
                std.update(json.load(open(vikter_fil, "r", encoding="utf-8")))
            except Exception:
                pass
        return std

    def berakna_varde_och_egen_rank(lopp_lista_in, custom_vikter=None):
        vk = custom_vikter or las_modell_vikter()
        varde_rader = []
        for l_v in lopp_lista_in:
            avd_v = l_v["avd"]
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            if not aktiva:
                continue

            # Normalisera vinnarodds till sannolikhet (0-100%) så det blir rättvist mot streckprocenten
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0

            scored = []
            for nr, h in aktiva:
                odds_pct = (raw_probs[nr] / sum_prob) * 100.0
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                diff_pct = round(odds_pct - streck_pct, 1)  # Positivt = spelvärd (understreckad), Negativt = överstreckad

                # Status-etikett
                if streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0:
                    status = f"Överstreckad ({diff_pct:+.1f}%)"
                elif odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5:
                    status = f"Spelvärd / Lyft ({diff_pct:+.1f}%)"
                else:
                    status = f"Balanserad ({diff_pct:+.1f}%)"

                # Samlat poängvärde för Egen Rank (odds-chans + spelvärde + databas-form)
                taggar_str = h.get("AnalysTaggar", "")
                bonus = 0.0
                if "Bantrivsel" in taggar_str: bonus += vk.get("w_bana", 3.0)
                if "Form" in taggar_str: bonus += vk.get("w_form", 3.5)
                if "häst" in taggar_str: bonus += vk.get("w_arstid", 2.5)
                if "Kusk i form" in taggar_str: bonus += vk.get("w_kusk", 2.0)
                if "Lång vila" in taggar_str: bonus += vk.get("w_vila", -3.0)

                total_score = (odds_pct * vk.get("w_odds", 1.0)) + (diff_pct * vk.get("w_diff", 0.65)) + bonus
                h["OddsPct"] = round(odds_pct, 1)
                h["VardeDiff"] = diff_pct
                h["VardeStatus"] = status
                scored.append((total_score, nr, h))

            scored.sort(key=lambda x: -x[0])
            for rk_idx, (sc_val, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                varde_rader.append({
                    "avd": avd_v,
                    "nr": nr,
                    "namn": h["Namn"],
                    "streck": h["StakeDistributionPercent"],
                    "odds_pct": h["OddsPct"],
                    "diff": h["VardeDiff"],
                    "status": h["VardeStatus"],
                    "auto_rank": rk_idx,
                    "taggar": h.get("AnalysTaggar", "-")
                })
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
      if not alla_omgs:
          return None

      valda_omgs = alla_omgs[-antal_omgangar:]
      grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
      kalib_vk = dict(las_modell_vikter())

      # Dela upp i träningsdel (första 60%) och torrkörningsdel (sista 40%) om kalibrering valts
      split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
      tranings_omgs = valda_omgs[:split_idx]
      test_omgs = valda_omgs[split_idx:] if split_idx > 0 else valda_omgs

      prog_tk = st.progress(0, text="Återskapar historiska tävlingsvärden & kör backtest...")
      tot_steg = len(tranings_omgs) + len(test_omgs)
      steg_nu = 0

      def _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s):
            rg = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if rg.status_code != 200:
              return None, {}
            gj = rg.json()
            h_races = gj.get("races", [])
            h_lopp = berakna_lopp_data(h_races, sp_t)
            vinnare_map = {}
            for ir, rc in enumerate(h_races):
              for st_i in rc.get("starts", []):
                  nr_i = st_i.get("number")
                  if str(st_i.get("result", {}).get("place")) == "1":
                      vinnare_map[ir + 1] = nr_i
                  if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                      h_obj = h_lopp[ir]["hastar"][nr_i]
                      h_obj["HorseId"] = st_i.get("horse", {}).get("id", "")
                      h_obj["Kusk"] = f"{st_i.get('driver',{}).get('firstName','')} {st_i.get('driver',{}).get('lastName','')}".strip()
                      # Hämta exakt historisk streckprocent & vinnarodds från tävlingsdagen
                      bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                      if bd:
                          h_obj["StakeDistributionPercent"] = float(bd) / 100.0
                      wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                      if wo:
                          h_obj["VinnarOdds"] = float(wo) / 100.0
            if not vinnare_map:
              return None, {}
            analysera_omgong_trender(h_lopp, b_namn, dt_s)
            return h_lopp, vinnare_map

      # 1. Träningsfas (kalibrera vikterna på historiska omgångar före torrkörningen)
      for g_id, sp_t, b_namn, dt_s in tranings_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Tränar på {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue
              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              for l_c in h_lopp:
                  vn = v_map.get(l_c["avd"])
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      if vh.get("AutoEgenRank", 99) > 3:
                          t_str = vh.get("AnalysTaggar", "")
                          if vh.get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                          if vh.get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                          if vh.get("Rk_Plac3", 9) <= 3: kalib_vk["w_plac3"] = round(min(8.0, kalib_vk["w_plac3"] + 0.3), 2)
                          if "Bantrivsel" in t_str: kalib_vk["w_bana"] = round(min(9.0, kalib_vk["w_bana"] + 0.35), 2)
                          if "Form" in t_str: kalib_vk["w_form"] = round(min(9.0, kalib_vk["w_form"] + 0.35), 2)
                          if "häst" in t_str: kalib_vk["w_arstid"] = round(min(8.0, kalib_vk["w_arstid"] + 0.3), 2)
                          if "Kusk i form" in t_str: kalib_vk["w_kusk"] = round(min(8.0, kalib_vk["w_kusk"] + 0.3), 2)
          except Exception:
              pass

      # 2. Torrkörningsfas: Jämför Grundmodell vs. Kalibrerad modell på testomgångarna
      res_rader = []
      stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0, "k_odds_sum": 0.0}
      for g_id, sp_t, b_namn, dt_s in test_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Torrkör mot facit: {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
              g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              g1 = g3 = k1 = k3 = 0
              vinnar_info = []
              for l_c in h_lopp:
                  avd_i = l_c["avd"]
                  vn = v_map.get(avd_i)
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      stats["tot_lopp"] += 1
                      grk = g_ranks[avd_i].get(vn, 99)
                      krk = vh.get("AutoEgenRank", 99)
                      if grk == 1: stats["g_top1"] += 1; g1 += 1
                      if grk <= 3: stats["g_top3"] += 1; g3 += 1
                      if krk == 1:
                          stats["k_top1"] += 1; k1 += 1
                          stats["k_odds_sum"] += float(vh.get("VinnarOdds", 0) or 0)
                      if krk <= 3: stats["k_top3"] += 1; k3 += 1
                      if krk <= 5: stats["k_top5"] += 1
                      vinnar_info.append(f"Avd {avd_i}: {vn}.{vh['Namn']} (Rank {krk}, {vh['StakeDistributionPercent']:.0f}%)")
              res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {', '.join(vinnar_info[:4])}... |")
          except Exception:
              pass
      prog_tk.empty()

      if kalibrera_forst:
          kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
          json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

      return stats, res_rader, kalib_vk

    init_hast_db()
      conn = sqlite3.connect(db_fil)
      c = conn.cursor()
      c.execute("SELECT DISTINCT datum, game_id FROM lopp_historik")
      redan_sparade_gids = {r[1] for r in c.fetchall()}
      nu_dt = datetime.now(ZoneInfo("Europe/Stockholm"))
      prog_h = st.progress(0, text=f"Söker historiska omgångar ({antal_dagar} dagar bakåt) hos ATG...")
      hittade_games = []
      for d_i in range(1, antal_dagar + 1):
          dag_str = (nu_dt - timedelta(days=d_i)).strftime("%Y-%m-%d")
          try:
              r_cal = requests.get(f"https://atg.se{dag_str}", headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
              if r_cal.status_code == 200:
                  cal_j = r_cal.json()
                  for sp_typ in list(cal_j.get("games", {}).keys()):
                      for g_item in cal_j.get("games", {}).get(sp_typ, []):
                          gid_found = g_item.get("id")
                          if gid_found and gid_found not in redan_sparade_gids:
                              hittade_games.append((sp_typ, gid_found, dag_str))
          except Exception:
              pass
          if d_i % 5 == 0 or d_i == antal_dagar:
              prog_h.progress(d_i / antal_dagar, text=f"Skannar kalender {dag_str} ({d_i}/{antal_dagar} dgr — {len(hittade_games)} nya omgångar hittade)...")
      for idx_g, (sp_typ, g_id, dag_str) in enumerate(hittade_games, start=1):
          prog_h.progress(idx_g / max(len(hittade_games), 1), text=f"Sparar historisk omgång {sp_typ} {dag_str} ({idx_g}/{len(hittade_games)})...")
          try:
              r_gm = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
              if r_gm.status_code == 200:
                  gm_j = r_gm.json()
                  for avd_i, rc in enumerate(gm_j.get("races", []), start=1):
                      bana_n = rc.get("track", {}).get("name", "-")
                      rc_n = rc.get("name", "")
                      pr_t = rc.get("terms", [""])[0] if isinstance(rc.get("terms"), list) and rc.get("terms") else ""
                      kl_n = tolka_lopp_klass(rc_n, pr_t)
                      dist_n = int(rc.get("distance", 0) or 0)
                      sm_n = "Auto" if rc.get("startMethod") == "auto" else ("Volt" if rc.get("startMethod") == "volt" else "-")
                      c.execute("INSERT OR REPLACE INTO lopp_historik (game_id, avd, datum, bana, speltyp, lopp_namn, klass, distans, startmetod, prop_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (g_id, avd_i, dag_str, bana_n, sp_typ, rc_n, kl_n, dist_n, sm_n, pr_t))
                      for s_item in rc.get("starts", []):
                          hr_i = s_item.get("horse", {})
                          hid_i = str(hr_i.get("id") or "").split("/")[-1]
                          if not hid_i: continue
                          pl_i = str(s_item.get("result", {}).get("place", "-"))
                          od_i = f"{(s_item.get('pools', {}).get('WIN', {}).get('odds', 0) or 0)/100:.1f}"
                          ku_i = s_item.get("driver", {}).get("lastName", "-")
                          sh_i = hr_i.get("shoes", {})
                          sk_i = ("C" if sh_i.get("front", {}).get("hasShoe") else "¢") + ("C" if sh_i.get("back", {}).get("hasShoe") else "¢")
                          c.execute("INSERT OR REPLACE INTO hast_starter (horse_id, datum, bana, spar, distans, startmetod, klass, lopp_namn, skor, placering, tid, odds, kusk, intjanat, forstapris) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (hid_i, dag_str, bana_n, str(s_item.get("number", "-")), str(s_item.get("distance", dist_n)), sm_n, kl_n, rc_n, sk_i, pl_i, "-", od_i, ku_i, int((s_item.get("result", {}).get("prizeMoney", 0) or 0)/100), int((rc.get("prize", {}).get("first", 0) or 0)/100)))
          except Exception:
              pass
      conn.commit()
      conn.close()
      prog_h.empty()
      return len(hittade_games)

    def hamta_arstid(datum_str):
        try:
            m = int(str(datum_str)[5:7])
            if m in (12, 1, 2): return "Vinter"
            if m in (3, 4, 5): return "Vår"
            if m in (6, 7, 8): return "Sommar"
            return "Höst"
        except Exception:
            return "-"

    def analysera_omgong_trender(lopp_lista_in, tavlings_bana, tavlings_datum):
        varde_rader = []
        for l_v in lopp_lista_in:
            avd_v = l_v["avd"]
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            if not aktiva:
                continue

            # Normalisera vinnarodds till sannolikhet (0-100%) så det blir rättvist mot streckprocenten
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0

            scored = []
            for nr, h in aktiva:
                odds_pct = (raw_probs[nr] / sum_prob) * 100.0
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                diff_pct = round(odds_pct - streck_pct, 1)  # Positivt = spelvärd (understreckad), Negativt = överstreckad

                # Status-etikett
                if streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0:
                    status = f"Överstreckad ({diff_pct:+.1f}%)"
                elif odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5:
                    status = f"Spelvärd / Lyft ({diff_pct:+.1f}%)"
                else:
                    status = f"Balanserad ({diff_pct:+.1f}%)"

                # Samlat poängvärde för Egen Rank (odds-chans + spelvärde + databas-form)
                taggar_str = h.get("AnalysTaggar", "")
                bonus = 0.0
                if "Bantrivsel" in taggar_str: bonus += vk.get("w_bana", 3.0)
                if "Form" in taggar_str: bonus += vk.get("w_form", 3.5)
                if "häst" in taggar_str: bonus += vk.get("w_arstid", 2.5)
                if "Kusk i form" in taggar_str: bonus += vk.get("w_kusk", 2.0)
                if "Lång vila" in taggar_str: bonus += vk.get("w_vila", -3.0)

                total_score = (odds_pct * vk.get("w_odds", 1.0)) + (diff_pct * vk.get("w_diff", 0.65)) + bonus
                h["OddsPct"] = round(odds_pct, 1)
                h["VardeDiff"] = diff_pct
                h["VardeStatus"] = status
                scored.append((total_score, nr, h))

            scored.sort(key=lambda x: -x[0])
            for rk_idx, (sc_val, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                varde_rader.append({
                    "avd": avd_v,
                    "nr": nr,
                    "namn": h["Namn"],
                    "streck": h["StakeDistributionPercent"],
                    "odds_pct": h["OddsPct"],
                    "diff": h["VardeDiff"],
                    "status": h["VardeStatus"],
                    "auto_rank": rk_idx,
                    "taggar": h.get("AnalysTaggar", "-")
                })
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
      if not alla_omgs:
          return None

      valda_omgs = alla_omgs[-antal_omgangar:]
      grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
      kalib_vk = dict(las_modell_vikter())

      # Dela upp i träningsdel (första 60%) och torrkörningsdel (sista 40%) om kalibrering valts
      split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
      tranings_omgs = valda_omgs[:split_idx]
      test_omgs = valda_omgs[split_idx:] if split_idx > 0 else valda_omgs

      prog_tk = st.progress(0, text="Återskapar historiska tävlingsvärden & kör backtest...")
      tot_steg = len(tranings_omgs) + len(test_omgs)
      steg_nu = 0

      def _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s):
            rg = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if rg.status_code != 200:
              return None, {}
            gj = rg.json()
            h_races = gj.get("races", [])
            h_lopp = berakna_lopp_data(h_races, sp_t)
            vinnare_map = {}
            for ir, rc in enumerate(h_races):
              for st_i in rc.get("starts", []):
                  nr_i = st_i.get("number")
                  if str(st_i.get("result", {}).get("place")) == "1":
                      vinnare_map[ir + 1] = nr_i
                  if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                      h_obj = h_lopp[ir]["hastar"][nr_i]
                      h_obj["HorseId"] = st_i.get("horse", {}).get("id", "")
                      h_obj["Kusk"] = f"{st_i.get('driver',{}).get('firstName','')} {st_i.get('driver',{}).get('lastName','')}".strip()
                      # Hämta exakt historisk streckprocent & vinnarodds från tävlingsdagen
                      bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                      if bd:
                          h_obj["StakeDistributionPercent"] = float(bd) / 100.0
                      wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                      if wo:
                          h_obj["VinnarOdds"] = float(wo) / 100.0
            if not vinnare_map:
              return None, {}
            analysera_omgong_trender(h_lopp, b_namn, dt_s)
            return h_lopp, vinnare_map

      # 1. Träningsfas (kalibrera vikterna på historiska omgångar före torrkörningen)
      for g_id, sp_t, b_namn, dt_s in tranings_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Tränar på {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue
              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              for l_c in h_lopp:
                  vn = v_map.get(l_c["avd"])
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      if vh.get("AutoEgenRank", 99) > 3:
                          t_str = vh.get("AnalysTaggar", "")
                          if vh.get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                          if vh.get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                          if vh.get("Rk_Plac3", 9) <= 3: kalib_vk["w_plac3"] = round(min(8.0, kalib_vk["w_plac3"] + 0.3), 2)
                          if "Bantrivsel" in t_str: kalib_vk["w_bana"] = round(min(9.0, kalib_vk["w_bana"] + 0.35), 2)
                          if "Form" in t_str: kalib_vk["w_form"] = round(min(9.0, kalib_vk["w_form"] + 0.35), 2)
                          if "häst" in t_str: kalib_vk["w_arstid"] = round(min(8.0, kalib_vk["w_arstid"] + 0.3), 2)
                          if "Kusk i form" in t_str: kalib_vk["w_kusk"] = round(min(8.0, kalib_vk["w_kusk"] + 0.3), 2)
          except Exception:
              pass

      # 2. Torrkörningsfas: Jämför Grundmodell vs. Kalibrerad modell på testomgångarna
      res_rader = []
      stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0, "k_odds_sum": 0.0}
      for g_id, sp_t, b_namn, dt_s in test_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Torrkör mot facit: {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
              g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              g1 = g3 = k1 = k3 = 0
              vinnar_info = []
              for l_c in h_lopp:
                  avd_i = l_c["avd"]
                  vn = v_map.get(avd_i)
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      stats["tot_lopp"] += 1
                      grk = g_ranks[avd_i].get(vn, 99)
                      krk = vh.get("AutoEgenRank", 99)
                      if grk == 1: stats["g_top1"] += 1; g1 += 1
                      if grk <= 3: stats["g_top3"] += 1; g3 += 1
                      if krk == 1:
                          stats["k_top1"] += 1; k1 += 1
                          stats["k_odds_sum"] += float(vh.get("VinnarOdds", 0) or 0)
                      if krk <= 3: stats["k_top3"] += 1; k3 += 1
                      if krk <= 5: stats["k_top5"] += 1
                      vinnar_info.append(f"Avd {avd_i}: {vn}.{vh['Namn']} (Rank {krk}, {vh['StakeDistributionPercent']:.0f}%)")
              res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {', '.join(vinnar_info[:4])}... |")
          except Exception:
              pass
      prog_tk.empty()

      if kalibrera_forst:
          kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
          json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

      return stats, res_rader, kalib_vk

    init_hast_db()
      conn = sqlite3.connect(db_fil)
      c = conn.cursor()
      nu_arstid = hamta_arstid(tavlings_datum)
      try:
          dt_tavling = datetime.strptime(str(tavlings_datum)[:10], "%Y-%m-%d")
      except Exception:
          dt_tavling = datetime.now(ZoneInfo("Europe/Stockholm")).replace(tzinfo=None)

      # Kuskform: segrar & starter senaste 60 dagarna i databasen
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
          avd_a = l_a["avd"]
          for nr_a, h_a in sorted(l_a["hastar"].items()):
              if h_a["Struken"]:
                  continue
              hid = str(h_a.get("HorseId") or "").split("/")[-1]
              c.execute("SELECT datum, bana, placering, distans, startmetod, klass FROM hast_starter WHERE horse_id = ? ORDER BY datum DESC", (hid,))
              starter = c.fetchall()
              taggar = []

              # 1. Dagar sedan förra start
              dagar_vila = None
              sen_dt = starter[0][0] if starter else h_a.get("SenasteDatum", "-")
              if sen_dt and len(str(sen_dt)) >= 10 and sen_dt != "-":
                  try:
                      dagar_vila = (dt_tavling - datetime.strptime(str(sen_dt)[:10], "%Y-%m-%d")).days
                      if dagar_vila >= 35:
                          taggar.append(f"⏳ Lång vila ({dagar_vila} dgr)")
                      elif 0 <= dagar_vila <= 10:
                          taggar.append(f"⚡ Tät start ({dagar_vila} dgr)")
                  except Exception:
                      pass

              # 2. Bantrivsel
              ban_st = [s for s in starter if tavlings_bana and tavlings_bana.lower() in str(s[1]).lower()]
              if len(ban_st) >= 2:
                  ban_p3 = sum(1 for s in ban_st if str(s[2]) in ("1", "2", "3"))
                  ban_v = sum(1 for s in ban_st if str(s[2]) == "1")
                  if (ban_p3 / len(ban_st)) >= 0.50 or ban_v >= 2:
                      taggar.append(f"🏟️ Bantrivsel ({ban_v}v/{ban_p3}p på {len(ban_st)} st)")

              # 3. Årstidare (t.ex. Vinterhäst)
              ars_st = [s for s in starter if hamta_arstid(s[0]) == nu_arstid]
              ovr_st = [s for s in starter if hamta_arstid(s[0]) != nu_arstid]
              if len(ars_st) >= 3:
                  ars_v_pct = sum(1 for s in ars_st if str(s[2]) == "1") / len(ars_st)
                  ovr_v_pct = (sum(1 for s in ovr_st if str(s[2]) == "1") / len(ovr_st)) if ovr_st else 0.0
                  if ars_v_pct >= 0.25 and ars_v_pct >= ovr_v_pct + 0.12:
                      taggar.append(f"❄️ {nu_arstid}häst ({int(ars_v_pct*100)}% vinst)")

              # 4. Aktuell hästform (senaste 3 starter)
              sen3 = starter[:3]
              if len(sen3) >= 2:
                  p3_sen3 = sum(1 for s in sen3 if str(s[2]) in ("1", "2", "3"))
                  v_sen3 = sum(1 for s in sen3 if str(s[2]) == "1")
                  if p3_sen3 >= 2 or v_sen3 >= 1:
                      taggar.append(f"🔥 Form ({v_sen3}v/{p3_sen3}p sen 3)")

              # 5. Kuskform
              k_efternamn = h_a.get("Kusk", "-").split()[-1] if h_a.get("Kusk") else "-"
              ks = kusk_stat.get(k_efternamn)
              if ks and ks[0] >= 5 and (ks[1] / ks[0]) >= 0.18:
                  taggar.append(f"🏆 Kusk i form ({ks[1]}v/{ks[0]} st, {int((ks[1]/ks[0])*100)}%)")

              h_a["AnalysTaggar"] = " | ".join(taggar) if taggar else "-"
              if taggar:
                  rapport.append({
                      "avd": avd_a,
                      "nr": nr_a,
                      "namn": h_a["Namn"],
                      "kusk": h_a.get("Kusk", "-"),
                      "streck": h_a["StakeDistributionPercent"],
                      "dagar": dagar_vila if dagar_vila is not None else "-",
                      "taggar": " • ".join(taggar)
                  })
      conn.close()
      return rapport, kusk_stat

    vikter_fil = os.path.join(bas_mapp, "modell_vikter.json")

    def las_modell_vikter():
        std = {"w_odds": 1.0, "w_diff": 0.65, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "version": "Grundmodell v1"}
        if os.path.exists(vikter_fil):
            try:
                std.update(json.load(open(vikter_fil, "r", encoding="utf-8")))
            except Exception:
                pass
        return std

    def berakna_varde_och_egen_rank(lopp_lista_in, custom_vikter=None):
        vk = custom_vikter or las_modell_vikter()
        varde_rader = []
        for l_v in lopp_lista_in:
            avd_v = l_v["avd"]
            aktiva = [(nr, h) for nr, h in l_v["hastar"].items() if not h["Struken"]]
            if not aktiva:
                continue

            # Normalisera vinnarodds till sannolikhet (0-100%) så det blir rättvist mot streckprocenten
            raw_probs = {nr: (1.0 / max(float(h.get("VinnarOdds", 50.0) or 50.0), 1.01)) for nr, h in aktiva}
            sum_prob = sum(raw_probs.values()) or 1.0

            scored = []
            for nr, h in aktiva:
                odds_pct = (raw_probs[nr] / sum_prob) * 100.0
                streck_pct = float(h.get("StakeDistributionPercent", 0.0) or 0.0)
                diff_pct = round(odds_pct - streck_pct, 1)  # Positivt = spelvärd (understreckad), Negativt = överstreckad

                # Status-etikett
                if streck_pct >= odds_pct * 1.25 and (streck_pct - odds_pct) >= 4.0:
                    status = f"Överstreckad ({diff_pct:+.1f}%)"
                elif odds_pct >= streck_pct * 1.25 and (odds_pct - streck_pct) >= 2.5:
                    status = f"Spelvärd / Lyft ({diff_pct:+.1f}%)"
                else:
                    status = f"Balanserad ({diff_pct:+.1f}%)"

                # Samlat poängvärde för Egen Rank (odds-chans + spelvärde + databas-form)
                taggar_str = h.get("AnalysTaggar", "")
                bonus = 0.0
                if "Bantrivsel" in taggar_str: bonus += vk.get("w_bana", 3.0)
                if "Form" in taggar_str: bonus += vk.get("w_form", 3.5)
                if "häst" in taggar_str: bonus += vk.get("w_arstid", 2.5)
                if "Kusk i form" in taggar_str: bonus += vk.get("w_kusk", 2.0)
                if "Lång vila" in taggar_str: bonus += vk.get("w_vila", -3.0)

                total_score = (odds_pct * vk.get("w_odds", 1.0)) + (diff_pct * vk.get("w_diff", 0.65)) + bonus
                h["OddsPct"] = round(odds_pct, 1)
                h["VardeDiff"] = diff_pct
                h["VardeStatus"] = status
                scored.append((total_score, nr, h))

            scored.sort(key=lambda x: -x[0])
            for rk_idx, (sc_val, nr, h) in enumerate(scored, start=1):
                h["AutoEgenRank"] = rk_idx
                varde_rader.append({
                    "avd": avd_v,
                    "nr": nr,
                    "namn": h["Namn"],
                    "streck": h["StakeDistributionPercent"],
                    "odds_pct": h["OddsPct"],
                    "diff": h["VardeDiff"],
                    "status": h["VardeStatus"],
                    "auto_rank": rk_idx,
                    "taggar": h.get("AnalysTaggar", "-")
                })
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
      if not alla_omgs:
          return None

      valda_omgs = alla_omgs[-antal_omgangar:]
      grund_vk = {"w_odds": 1.0, "w_diff": 0.75, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0, "w_intj3": 2.5, "w_plac3": 2.5, "w_vinst": 2.0, "w_plats": 1.5, "w_rek": 2.0, "w_streckb": 2.0, "w_spar": 1.5}
      kalib_vk = dict(las_modell_vikter())

      # Dela upp i träningsdel (första 60%) och torrkörningsdel (sista 40%) om kalibrering valts
      split_idx = max(1, int(len(valda_omgs) * 0.6)) if (kalibrera_forst and len(valda_omgs) >= 5) else 0
      tranings_omgs = valda_omgs[:split_idx]
      test_omgs = valda_omgs[split_idx:] if split_idx > 0 else valda_omgs

      prog_tk = st.progress(0, text="Återskapar historiska tävlingsvärden & kör backtest...")
      tot_steg = len(tranings_omgs) + len(test_omgs)
      steg_nu = 0

      def _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s):
            rg = requests.get(f"https://atg.se{g_id}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if rg.status_code != 200:
              return None, {}
            gj = rg.json()
            h_races = gj.get("races", [])
            h_lopp = berakna_lopp_data(h_races, sp_t)
            vinnare_map = {}
            for ir, rc in enumerate(h_races):
              for st_i in rc.get("starts", []):
                  nr_i = st_i.get("number")
                  if str(st_i.get("result", {}).get("place")) == "1":
                      vinnare_map[ir + 1] = nr_i
                  if ir < len(h_lopp) and nr_i in h_lopp[ir]["hastar"]:
                      h_obj = h_lopp[ir]["hastar"][nr_i]
                      h_obj["HorseId"] = st_i.get("horse", {}).get("id", "")
                      h_obj["Kusk"] = f"{st_i.get('driver',{}).get('firstName','')} {st_i.get('driver',{}).get('lastName','')}".strip()
                      # Hämta exakt historisk streckprocent & vinnarodds från tävlingsdagen
                      bd = st_i.get("pools", {}).get(sp_t, {}).get("betDistribution", 0)
                      if bd:
                          h_obj["StakeDistributionPercent"] = float(bd) / 100.0
                      wo = st_i.get("pools", {}).get("WIN", {}).get("odds", 0)
                      if wo:
                          h_obj["VinnarOdds"] = float(wo) / 100.0
            if not vinnare_map:
              return None, {}
            analysera_omgong_trender(h_lopp, b_namn, dt_s)
            return h_lopp, vinnare_map

      # 1. Träningsfas (kalibrera vikterna på historiska omgångar före torrkörningen)
      for g_id, sp_t, b_namn, dt_s in tranings_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Tränar på {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue
              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              for l_c in h_lopp:
                  vn = v_map.get(l_c["avd"])
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      if vh.get("AutoEgenRank", 99) > 3:
                          t_str = vh.get("AnalysTaggar", "")
                          if vh.get("VardeDiff", 0) > 0: kalib_vk["w_diff"] = round(min(2.5, kalib_vk["w_diff"] + 0.08), 2)
                          if vh.get("Rk_Intj3", 9) <= 3: kalib_vk["w_intj3"] = round(min(8.0, kalib_vk["w_intj3"] + 0.3), 2)
                          if vh.get("Rk_Plac3", 9) <= 3: kalib_vk["w_plac3"] = round(min(8.0, kalib_vk["w_plac3"] + 0.3), 2)
                          if "Bantrivsel" in t_str: kalib_vk["w_bana"] = round(min(9.0, kalib_vk["w_bana"] + 0.35), 2)
                          if "Form" in t_str: kalib_vk["w_form"] = round(min(9.0, kalib_vk["w_form"] + 0.35), 2)
                          if "häst" in t_str: kalib_vk["w_arstid"] = round(min(8.0, kalib_vk["w_arstid"] + 0.3), 2)
                          if "Kusk i form" in t_str: kalib_vk["w_kusk"] = round(min(8.0, kalib_vk["w_kusk"] + 0.3), 2)
          except Exception:
              pass

      # 2. Torrkörningsfas: Jämför Grundmodell vs. Kalibrerad modell på testomgångarna
      res_rader = []
      stats = {"tot_lopp": 0, "g_top1": 0, "g_top3": 0, "k_top1": 0, "k_top3": 0, "k_top5": 0, "k_odds_sum": 0.0}
      for g_id, sp_t, b_namn, dt_s in test_omgs:
          steg_nu += 1
          prog_tk.progress(steg_nu / max(tot_steg, 1), text=f"Torrkör mot facit: {sp_t} {b_namn} ({dt_s})...")
          try:
              h_lopp, v_map = _ladda_historisk_omgang(g_id, sp_t, b_namn, dt_s)
              if not h_lopp: continue

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=grund_vk)
              g_ranks = {l["avd"]: {nr: h.get("AutoEgenRank", 99) for nr, h in l["hastar"].items()} for l in h_lopp}

              berakna_varde_och_egen_rank(h_lopp, custom_vikter=kalib_vk)
              g1 = g3 = k1 = k3 = 0
              vinnar_info = []
              for l_c in h_lopp:
                  avd_i = l_c["avd"]
                  vn = v_map.get(avd_i)
                  if vn and vn in l_c["hastar"]:
                      vh = l_c["hastar"][vn]
                      stats["tot_lopp"] += 1
                      grk = g_ranks[avd_i].get(vn, 99)
                      krk = vh.get("AutoEgenRank", 99)
                      if grk == 1: stats["g_top1"] += 1; g1 += 1
                      if grk <= 3: stats["g_top3"] += 1; g3 += 1
                      if krk == 1:
                          stats["k_top1"] += 1; k1 += 1
                          stats["k_odds_sum"] += float(vh.get("VinnarOdds", 0) or 0)
                      if krk <= 3: stats["k_top3"] += 1; k3 += 1
                      if krk <= 5: stats["k_top5"] += 1
                      vinnar_info.append(f"Avd {avd_i}: {vn}.{vh['Namn']} (Rank {krk}, {vh['StakeDistributionPercent']:.0f}%)")
              res_rader.append(f"| {dt_s} | {sp_t} {b_namn} | {g1}/{len(v_map)} ({g3} T3) | **{k1}/{len(v_map)} ({k3} T3)** | {', '.join(vinnar_info[:4])}... |")
          except Exception:
              pass
      prog_tk.empty()

      if kalibrera_forst:
          kalib_vk["version"] = f"Torrkörd & Kalibrerad ({len(tranings_omgs)} tr / {len(test_omgs)} test)"
          json.dump(kalib_vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

      return stats, res_rader, kalib_vk

    init_hast_db()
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

    senaste_data = las_senaste_state()
    kalender = hamta_kalender()
    if not kalender: st.error("Kunde inte hämta kalendern från ATG."); st.stop()

    kalender_nycklar = list(kalender.keys())
    default_idx = next((i for i, k in enumerate(kalender_nycklar) if any(s in k for s in ("| V85 ", "| V75 ", "| V86 ", "| GS75 "))), 0)
    if senaste_data.get("valt_spel_namn") in kalender_nycklar:
        default_idx = kalender_nycklar.index(senaste_data["valt_spel_namn"])

    c_top0, c_top1, c_top2 = st.columns([0.85, 1.25, 3.0], gap="small")
    system_rubrik = c_top0.text_input("Systemnamn", value=senaste_data.get("system_rubrik", "Klon"), key="sys_lbl_top", label_visibility="collapsed")
    senaste_data["system_rubrik"] = system_rubrik
    valt_spel_namn = c_top1.selectbox("📅 Välj omgång ur kalendern", kalender_nycklar, index=default_idx, label_visibility="collapsed")
    valt_spel = kalender[valt_spel_namn]
    speltyp, gid = valt_spel["speltyp"], valt_spel["id"]
    cache_fil = os.path.join(cache_mapp, f"{gid.replace('/', '_')}.json")
    c_obj = {}
    if st.session_state.pop("tvinga_sys_upd", False) or not os.path.exists(cache_fil):
        hamta_spel_data.clear()
        farsk_data, uppdaterad_tid = hamta_spel_data(gid)
        historik = json.load(open(cache_fil, "r", encoding="utf-8")).get("historik", []) if os.path.exists(cache_fil) else []
        game_data = farsk_data
        if game_data:
            streck_nu = {f"{rc.get('number')}_{s.get('number')}": (s.get("pools", {}).get(speltyp, {}).get("betDistribution", 0) or 0) / 100.0 for rc in game_data.get("races", []) for s in rc.get("starts", [])}
            historik.append({"tid": uppdaterad_tid, "streck": streck_nu})
            c_obj = {"game_data": game_data, "uppdaterad_tid": uppdaterad_tid, "historik": historik[-12:]}
            json.dump(c_obj, open(cache_fil, "w", encoding="utf-8"), ensure_ascii=False)
    else:
        c_obj = json.load(open(cache_fil, "r", encoding="utf-8"))
        game_data, uppdaterad_tid = c_obj.get("game_data"), c_obj.get("uppdaterad_tid", "Cachad")

    # Topplist med Omsättning och Att dela ut (exakt som HPT)
    pool_info = game_data.get("pools", {}).get(speltyp, {})
    oms_kr = int((pool_info.get("turnover", 0) or 0) / 100)
    sys_cnt = int(pool_info.get("systemCount", 0) or 0)
    snitt_kr = (oms_kr / max(sys_cnt, 1)) if sys_cnt > 0 else 0.0
    p7, p6, p5 = int(oms_kr * 0.26), int(oms_kr * 0.13), int(oms_kr * 0.26)
    c_top2.markdown(
        f"<div style='background:#f8fafc; border:1px solid #cbd5e1; border-radius:4px; padding:4px 8px; font-size:0.78rem; color:#111;'>"
        f"<b>Omsättning:</b> {oms_kr:,} kr ({sys_cnt:,} system, {snitt_kr:.2f} kr/kupong) &nbsp;|&nbsp; "
        f"<b>Att dela ut:</b> Högsta vinst: {p7:,} kr &nbsp;•&nbsp; 1 fel: {p6:,} kr &nbsp;•&nbsp; 2 fel: {p5:,} kr</div>".replace(",", " "),
        unsafe_allow_html=True
    )

    lopp_lista = berakna_lopp_data(game_data.get("races", []), speltyp)
    raw_races = game_data.get("races", [])
    kon_map = {"mare": "S", "m": "S", "stallion": "H", "s": "H", "gelding": "V", "g": "V"}

    for idx_r, rc_r in enumerate(raw_races):
        if idx_r < len(lopp_lista):
            lopp_lista[idx_r]["distans"] = rc_r.get("distance", "")
            lopp_lista[idx_r]["startmetod"] = "Auto" if rc_r.get("startMethod") == "auto" else ("Volt" if rc_r.get("startMethod") == "volt" else "")
            lopp_lista[idx_r]["starttid"] = rc_r.get("startTime", "")[11:16]
            lopp_lista[idx_r]["prop_text"] = rc_r.get("terms", [""])[0] if isinstance(rc_r.get("terms"), list) and rc_r.get("terms") else (rc_r.get("sport", "") + " " + str(rc_r.get("scheduledStartTime", "")))
            lopp_lista[idx_r]["klass"] = tolka_lopp_klass(lopp_lista[idx_r]["namn"], lopp_lista[idx_r]["prop_text"])
            hd = lopp_lista[idx_r]["hastar"]
            for s_r in rc_r.get("starts", []):
                nr_s = s_r.get("number")
                if nr_s in hd:
                    hr, dr = s_r.get("horse", {}), s_r.get("driver", {})
                    tr, sh = hr.get("trainer", {}), hr.get("shoes", {})
                    sulky_obj = hr.get("sulky", {})
                    f_obj, b_obj = sh.get("front", {}), sh.get("back", {})
                    raw_sex = (hr.get("sex", "") or "").lower()
                    hd[nr_s]["Kon"] = kon_map.get(raw_sex, raw_sex[:1].upper() or "-")
                    hd[nr_s]["Alder"] = hr.get("age", "")
                    hd[nr_s]["Kusk"] = f"{dr.get('firstName','')} {dr.get('lastName','')}".strip() or "-"
                    hd[nr_s]["KuskAndrad"] = bool(s_r.get("driverChanged", False) or dr.get("changed", False))
                    hd[nr_s]["Tranare"] = f"{tr.get('firstName','')} {tr.get('lastName','')}".strip() or "-"
                    hd[nr_s]["HemmaBana"] = berakna_bana_avstand(hr.get("homeTrack", {}).get("name", ""), valt_spel["bana"])
                    hd[nr_s]["Distans"] = s_r.get("distance", rc_r.get("distance", ""))
                    hd[nr_s]["Vagn"] = sulky_obj.get("type", {}).get("text", "Vanlig") or "Vanlig"
                    hd[nr_s]["VagnAndrad"] = bool(sulky_obj.get("type", {}).get("changed", False))
                    f_har, b_har = bool(f_obj.get("hasShoe")), bool(b_obj.get("hasShoe"))
                    f_and, b_and = bool(f_obj.get("changed", False)), bool(b_obj.get("changed", False))
                    f_sym = "C" if f_har else "¢"
                    b_sym = "C" if b_har else "¢"
                    f_col = "#dc2626" if f_and else "#111"
                    b_col = "#dc2626" if b_and else "#111"
                    hd[nr_s]["Skor"] = f_sym + b_sym
                    hd[nr_s]["SkorHtml"] = f"<span style='color:{f_col}; font-weight:800;'>{f_sym}</span><span style='color:{b_col}; font-weight:800;'>{b_sym}</span>"
                    hd[nr_s]["SkorAndrad"] = (f_and or b_and)
                    hd[nr_s]["IntjanatKr"] = int(hr.get("money", 0) or hr.get("statistics", {}).get("life", {}).get("earnings", 0) or 0)
                    hd[nr_s]["StartPoang"] = int(hr.get("points", 0) or s_r.get("points", 0) or 0); hd[nr_s]["HorseId"] = hr.get("id", "")
                    hd[nr_s]["SenasteDatum"] = (hr.get("lastStartDate") or (hr.get("results", {}).get("records", [{}])[0].get("date") if hr.get("results", {}).get("records") else "-"))[:10]
                    hd[nr_s]["FemSenaste"] = hr.get("results", {}).get("records", []) or s_r.get("lastFiveStarts", [])
                    hd[nr_s]["ArsStat"] = hr.get("statistics", {})
                    imp_p = (100.0 / max(hd[nr_s]["VinnarOdds"], 1.01))
                    hd[nr_s]["Streckbarhet"] = round(hd[nr_s]["StakeDistributionPercent"] / max(imp_p, 0.1), 2)
    tvinga_db_nu = st.session_state.pop("tvinga_db_sync", False)
    db_antal_h, db_antal_st = synka_omgong_till_db(lopp_lista, tvinga_alla=tvinga_db_nu)
    sparade_for_gid = senaste_data.get("spel_val", {}).get(gid, {})
    for lopp in lopp_lista:
        avd, h_dict = lopp["avd"], lopp["hastar"]
        sk = f"sel_v3_{gid}_{avd}"
        if sk not in st.session_state:
            st.session_state[sk] = {nr for nr in sparade_for_gid.get(str(avd), []) if nr in h_dict and not h_dict[nr]["Struken"]}

    flikar = st.tabs(["Avdelningar", "Översikt", "Poäng", "Ranköversikt", "Kuskar", "Tränare", "Trender", "Rankreducering", "Enkelrader", "Utgångar", "Intervall", "Gruppintervall", "Multi-ABCD", "V6/Flerbong", "Kuponger/Rättning", "Mallverkstad", "Villkorsstatistik", "Databas"])
    tab_avd, tab_oversikt, tab_poang, tab_rankov, tab_kuskar, tab_tranare, tab_trender, tab_rankred, tab_enkel, tab_utg, tab_intervall, tab_grupp, tab_multi, tab_v6, tab_kuponger, tab_mallverk, tab_villkor, tab_databas = flikar

    # Beräkna preliminära godkända rader för att kunna visa exakt Täckning % (antal) och varna för 0%-hästar!
    alla_grupp_regler, alla_summa_regler = [], []
    mall_mapp = os.path.join(bas_mapp, "mallar")
    os.makedirs(mall_mapp, exist_ok=True)
    for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))):
        mn = os.path.basename(mp)
        if st.session_state.get(f"chk_m_{mn}", False):
            gr, sr = tolka_hpt_mall(mp)
            alla_grupp_regler.extend(gr); alla_summa_regler.extend(sr)
    alla_grupp_regler.extend([g for g in st.session_state.get(f"gi_list_{gid}", []) if g.get("aktiv", True)])
    if st.session_state.get(f"use_rr_{gid}", True):
        alla_grupp_regler.extend([g for g in st.session_state.get(f"rr_list_{gid}", []) if g.get("aktiv", True)])
        alla_summa_regler.extend([s for s in st.session_state.get(f"rr_sum_{gid}", []) if s.get("aktiv", True)])

    valda_hastar_pre = [[l["hastar"][nr] for nr in sorted(st.session_state[f"sel_v3_{gid}_{l['avd']}"]) if nr in l["hastar"] and not l["hastar"][nr]["Struken"]] for l in lopp_lista]
    tackning_counts = {l["avd"]: {} for l in lopp_lista}
    pre_red_total = 0
    if not any(len(v) == 0 for v in valda_hastar_pre):
        for rad in itertools.product(*valda_hastar_pre):
            if all(sum(1 for h in rad if r["min"] <= h.get(r["falt"], 0) <= r["max"]) in r["vinnare"] for r in alla_grupp_regler):
                pre_red_total += 1
                for li, h in enumerate(rad):
                    avd_k = lopp_lista[li]["avd"]
                    tackning_counts[avd_k][h["StartNr"]] = tackning_counts[avd_k].get(h["StartNr"], 0) + 1

    with tab_avd:
        col_avd_nav, col_avd_tbl = st.columns([0.42, 4.6])
        with col_avd_nav:
            vald_avd_nr = st.radio("Lopp", [l["avd"] for l in lopp_lista], format_func=lambda a: f"{speltyp}-{a}", key=f"rad_avd_{gid}", label_visibility="collapsed")

        lopp_a = lopp_lista[vald_avd_nr - 1]
        antal_i_lopp = len(lopp_a["hastar"])
        egen_rk_map = st.session_state.setdefault(f"egen_rk_{gid}_{vald_avd_nr}", {})
        if not egen_rk_map and f"{gid}_{vald_avd_nr}" in senaste_data.get("egen_rk", {}):
            egen_rk_map.update(senaste_data["egen_rk"][f"{gid}_{vald_avd_nr}"])
        prio_map = st.session_state.setdefault(f"prio_{gid}_{vald_avd_nr}", {})
        if not prio_map and f"{gid}_{vald_avd_nr}" in senaste_data.get("prio", {}):
            prio_map.update(senaste_data["prio"][f"{gid}_{vald_avd_nr}"])
        res_map = st.session_state.setdefault(f"res_avd_{gid}_{vald_avd_nr}", {})
        info_map = st.session_state.setdefault(f"einfo_{gid}_{vald_avd_nr}", {})
        with col_avd_tbl:
            prop_esc = str(lopp_a.get("prop_text", lopp_a["namn"])).replace('"', '&quot;')
            st.markdown(
                f"<div title=\"{prop_esc}\" style='background:#f59e0b; color:#111; font-weight:700; padding:3px 8px; border-radius:4px; font-size:0.79rem; margin-bottom:4px; cursor:help;'>"
                f"{valt_spel['bana']} {speltyp}-{vald_avd_nr} | {lopp_a.get('klass','')} | {lopp_a.get('distans','')}m {lopp_a.get('startmetod','')} | {lopp_a['namn']} | Starttid: {lopp_a.get('starttid','')} ℹ️</div>",
                unsafe_allow_html=True
            )

            ALL_COLS = ["Nr", "Prio", "Namn", "Ålder", "Kön", "Distans", "Bana", "Kusk", "Tränare", "Insats%", "Täckning", "Vagn", "Skor", "Poäng", "Egen rank", "Reserver", "Intjänat", "Senaste", "Streckb.", "ATG-Rank", "Odds", "Snittrank", "Lås", "Info"]
            col_order = st.session_state.setdefault("hpt_col_order", senaste_data.get("col_order", ALL_COLS))
            if set(col_order) != set(ALL_COLS): col_order = ALL_COLS



            sort_col_key = f"avd_sort_col_{gid}_{vald_avd_nr}"
            sort_asc_key = f"avd_sort_asc_{gid}_{vald_avd_nr}"
            if sort_col_key not in st.session_state:
                st.session_state[sort_col_key] = "Insats%"
                st.session_state[sort_asc_key] = False

            def _sort_key_avd(item):
                nr_k, h_obj = item
                sc = st.session_state[sort_col_key]
                prio_ord = {"A": 1, "B": 2, "C": 3, "D": 4}
                if sc == "Nr": return nr_k
                if sc == "Prio": return prio_ord.get(prio_map.get(str(nr_k), ""), 9)
                if sc == "Namn": return h_obj.get("Namn", "")
                if sc == "Ålder": return int(h_obj.get("Alder", 0) or 0)
                if sc == "Kön": return h_obj.get("Kon", "")
                if sc == "Distans": return int(h_obj.get("Distans", 0) or 0)
                if sc == "Bana": return h_obj.get("HemmaBana", "")
                if sc == "Kusk": return h_obj.get("Kusk", "")
                if sc == "Tränare": return h_obj.get("Tranare", "")
                if sc == "Insats%": return float(h_obj.get("StakeDistributionPercent", 0.0))
                if sc == "Täckning": return tackning_counts.get(vald_avd_nr, {}).get(nr_k, 0)
                if sc == "Vagn": return h_obj.get("Vagn", "")
                if sc == "Skor": return h_obj.get("Skor", "")
                if sc == "Poäng": return int(egen_rk_map.get(str(nr_k), int(h_obj.get("StakeShareRank", 99))))
                if sc == "Egen rank": return int(egen_rk_map.get(str(nr_k), int(h_obj.get("StakeShareRank", 99))))
                if sc == "Intjänat": return int(h_obj.get("IntjanatKr", 0))
                if sc == "Senaste": return h_obj.get("SenasteDatum", "")
                if sc == "Streckb.": return float(h_obj.get("Streckbarhet", 0.0))
                if sc == "ATG-Rank": return int(h_obj.get("RankATG", 99))
                if sc == "Odds": return float(h_obj.get("VinnarOdds", 999.0))
                return nr_k

            sorterade_hastar = sorted(lopp_a["hastar"].items(), key=_sort_key_avd, reverse=(not st.session_state[sort_asc_key]))
            COL_W_MAP = {"Nr": 0.45, "Prio": 0.78, "Namn": 1.45, "Ålder": 0.4, "Kön": 0.4, "Distans": 0.5, "Bana": 0.9, "Kusk": 1.15, "Tränare": 1.15, "Insats%": 0.72, "Täckning": 0.9, "Vagn": 0.72, "Skor": 0.48, "Poäng": 0.68, "Egen rank": 0.65, "Reserver": 0.36, "Intjänat": 0.85, "Senaste": 0.85, "Streckb.": 0.55, "ATG-Rank": 0.82, "Odds": 0.55, "Snittrank": 0.6, "Lås": 0.5, "Info": 0.65}

            # Popup-ruta vid klick på Häst, Kusk eller Tränare
            pop = st.session_state.get(f"popup_typ_{gid}")
            if pop:
                st.markdown('<div class="hpt-box" style="border:2px solid #2563eb; background:#eff6ff;">', unsafe_allow_html=True)
                cp1, cp2 = st.columns([5, 1])
                if pop[0] == "hast":
                    _, p_avd, p_nr = pop
                    ph = lopp_lista[p_avd - 1]["hastar"][p_nr]
                    cp1.markdown(f"**🐎 {p_nr}. {ph['Namn']}** — Kusk: {ph.get('Kusk','-')} | Tränare: {ph.get('Tranare','-')} | Intjänat: {ph.get('IntjanatKr',0):,} kr | Startpoäng: {ph.get('StartPoang',0)}".replace(",", " "))
                    if cp2.button("✖ Stäng", key=f"cls_pop_{gid}"): del st.session_state[f"popup_typ_{gid}"]; st.rerun()

                    hid = ph.get("HorseId")
                    h_detalj = hamta_hast_fran_db(hid)
                    if not h_detalj and hid:
                        try:
                            hid_clean = str(hid).split("/")[-1]
                            resp_h = requests.get(f"https://atg.se{hid_clean}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
                            if resp_h.status_code == 200:
                                h_detalj = resp_h.json()
                        except Exception:
                            pass
                    if h_detalj.get("_db_uppdaterad"):
                        st.caption(f"🗄️ Hämtad från lokal databas (uppdaterad {h_detalj['_db_uppdaterad']})")

                    # 1. Fem senaste starter (med knapp för att hämta fler resultat precis som HPT)
                    cf_top1, cf_top2 = st.columns([3, 1])
                    cf_top1.markdown("**Fem senaste**")
                    visa_fler_res = st.session_state.setdefault(f"fler_res_{gid}_{p_avd}_{p_nr}", False)
                    if cf_top2.button("Hämta fler resultat" if not visa_fler_res else "Visa 5 senaste", key=f"btn_fler_{gid}_{p_avd}_{p_nr}"):
                        st.session_state[f"fler_res_{gid}_{p_avd}_{p_nr}"] = not visa_fler_res
                        st.rerun()

                    fem_lista = (
                        h_detalj.get("results", {}).get("records", [])
                        or h_detalj.get("lastFiveStarts", [])
                        or ph.get("FemSenaste", [])
                    )
                    if not fem_lista and hid:
                        try:
                            r_res = requests.get(f"https://atg.se{str(hid).split('/')[-1]}/results?limit=15", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
                            if r_res.status_code == 200:
                                r_j = r_res.json()
                                fem_lista = r_j if isinstance(r_j, list) else r_j.get("records", [])
                        except Exception:
                            pass
                    if fem_lista:
                        max_rader_f = 15 if visa_fler_res else 5
                        auto_st = [r for r in fem_lista if (r.get("start", {}).get("startMethod") == "auto" or r.get("startMethod") == "auto")]
                        volt_st = [r for r in fem_lista if (r.get("start", {}).get("startMethod") == "volt" or r.get("startMethod") == "volt")]
                        auto_v = sum(1 for r in auto_st if str(r.get("place")) == "1")
                        volt_v = sum(1 for r in volt_st if str(r.get("place")) == "1")
                        st.caption(f"📊 **Startmetod i historik:** Auto: **{auto_v} segrar / {len(auto_st)} starter** | Volt: **{volt_v} segrar / {len(volt_st)} starter**")

                        f_tbl = ["| Bana | Datum | Spår | Distans | Start | Klass | Skoinfo | Plac | Tid | Odds | Kusk | Intjänat | Förstapris |", "| :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: |"]
                        for st_rec in fem_lista[:max_rader_f]:
                            tr_b = st_rec.get("track", {}).get("name", "-")[:3]
                            dt_s = (st_rec.get("date") or "-")[:10]
                            sp_s = st_rec.get("start", {}).get("postPosition", "-")
                            ds_s = st_rec.get("start", {}).get("distance", "-")
                            sm_r = st_rec.get("start", {}).get("startMethod", "") or st_rec.get("startMethod", "")
                            sm_txt = "Auto" if sm_r == "auto" else ("Volt" if sm_r == "volt" else "-")
                            kl_txt = tolka_lopp_klass(st_rec.get("race", {}).get("name", "") or "")
                            sh_r = st_rec.get("start", {}).get("horse", {}).get("shoes", {})
                            sk_s = ("C" if sh_r.get("front", {}).get("hasShoe") else "¢") + ("C" if sh_r.get("back", {}).get("hasShoe") else "¢")
                            pl_s = st_rec.get("place", "-")
                            km_t = st_rec.get("kmTime", {})
                            tid_s = f"{km_t.get('minutes','')}.{km_t.get('seconds','')},{km_t.get('tenths','')}" if isinstance(km_t, dict) and km_t.get("seconds") else "-"
                            od_s = f"{(st_rec.get('odds', 0) or 0)/100:.1f}" if st_rec.get("odds") else "-"
                            ku_s = st_rec.get("start", {}).get("driver", {}).get("lastName", "-")
                            in_s = f"{int((st_rec.get('earnings', 0) or 0)/100):,}".replace(",", " ")
                            pr_s = f"{int((st_rec.get('firstPrize', 0) or 0)/100):,}".replace(",", " ")
                            f_tbl.append(f"| {tr_b} | {dt_s} | {sp_s} | {ds_s} | {sm_txt} | {kl_txt} | {sk_s} | {pl_s} | {tid_s} | {od_s} | {ku_s} | {in_s} | {pr_s} |")
                        st.markdown("\n".join(f_tbl))
                    else:
                        st.caption(f"Senaste start: {ph.get('SenasteDatum','-')}")

                    # 2. Årsstatistik & 3. Rekord
                    c_st1, c_st2 = st.columns(2)
                    with c_st1:
                        st.markdown("**Årsstatistik**")
                        stats_obj = h_detalj.get("statistics", {}) or ph.get("ArsStat", {})
                        yrs = stats_obj.get("years", {})
                        a_tbl = ["| År | Vinstsumma | Starter | 1:a | 2:a | 3:a | Vinst% | Plats% |", "| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"]
                        for yr_k in sorted(yrs.keys(), reverse=True)[:3]:
                            yd = yrs[yr_k]
                            st_c = yd.get("starts", 0) or 0
                            pl_c = yd.get("placement", {})
                            p1, p2, p3 = pl_c.get("1", 0), pl_c.get("2", 0), pl_c.get("3", 0)
                            vp = int(round((p1 / max(st_c, 1)) * 100))
                            pp = int(round(((p1 + p2 + p3) / max(st_c, 1)) * 100))
                            a_tbl.append(f"| {yr_k} | {int((yd.get('earnings',0) or 0)/100):,} | {st_c} | {p1} | {p2} | {p3} | {vp}% | {pp}% |".replace(",", " "))
                        life_d = stats_obj.get("life", {})
                        if life_d:
                            st_l = life_d.get("starts", 0) or 0
                            pl_l = life_d.get("placement", {})
                            p1, p2, p3 = pl_l.get("1", 0), pl_l.get("2", 0), pl_l.get("3", 0)
                            a_tbl.append(f"| **Totalt** | **{int((life_d.get('earnings',0) or 0)/100):,}** | **{st_l}** | **{p1}** | **{p2}** | **{p3}** | **{int(round((p1/max(st_l,1))*100))}%** | **{int(round(((p1+p2+p3)/max(st_l,1))*100))}%** |".replace(",", " "))
                        st.markdown("\n".join(a_tbl))
                    with c_st2:
                        st.markdown("**Rekord**")
                        recs_list = h_detalj.get("records", [])
                        if recs_list:
                            r_tbl = ["| Distans | Datum | Plac | Tid | Typ | Bana |", "| :---: | :---: | :---: | :---: | :---: | :---: |"]
                            for rc_i in recs_list[:6]:
                                tm_r = rc_i.get("time", {})
                                t_str = f"{tm_r.get('minutes','')}.{tm_r.get('seconds','')},{tm_r.get('tenths','')}" if isinstance(tm_r, dict) else "-"
                                r_tbl.append(f"| {rc_i.get('distance','-')} | {(rc_i.get('date') or '-')[:10]} | {rc_i.get('place','-')} | {t_str} | {rc_i.get('startMethod','-')} | {rc_i.get('track',{}).get('name','-')[:3]} |")
                            st.markdown("\n".join(r_tbl))
                elif pop[0] in ("kusk", "tranare"):
                    typ_kt, namn_kt, _ = pop
                    cp1.markdown(f"**{'👤 Kusk' if typ_kt=='kusk' else '🏠 Tränare'}: {namn_kt}** — Alla starter i {speltyp} {valt_spel['bana']}")
                    if cp2.button("✖ Stäng", key=f"cls_pop_{gid}"): del st.session_state[f"popup_typ_{gid}"]; st.rerun()
                    for l_kt in lopp_lista:
                        for nr_kt, h_kt in sorted(l_kt["hastar"].items()):
                            if not h_kt["Struken"] and ((typ_kt == "kusk" and h_kt.get("Kusk") == namn_kt) or (typ_kt == "tranare" and h_kt.get("Tranare") == namn_kt)):
                                st.write(f"• **{speltyp}-{l_kt['avd']}**: **{nr_kt}. {h_kt['Namn']}** — Insats: **{h_kt['StakeDistributionPercent']:.2f}%** | Odds: **{h_kt['VinnarOdds']:.2f}**")
                st.markdown('</div>', unsafe_allow_html=True)

            w_list = [COL_W_MAP[c] for c in col_order]
            hdr_cols = st.columns(w_list, gap="small")
            for hc, cname in zip(hdr_cols, col_order):
                pil = ("▲" if st.session_state[sort_asc_key] else "▼") if st.session_state[sort_col_key] == cname else ""
                if hc.button(f"{cname}{pil}", key=f"srt_h_{gid}_{vald_avd_nr}_{cname}", use_container_width=True):
                    if st.session_state[sort_col_key] == cname: st.session_state[sort_asc_key] = not st.session_state[sort_asc_key]
                    else: st.session_state[sort_col_key] = cname; st.session_state[sort_asc_key] = False if cname in ("Insats%", "Intjänat", "Täckning") else True
                    st.rerun()

            for nr, h in sorterade_hastar:
                ar_v = nr in st.session_state[f"sel_v3_{gid}_{vald_avd_nr}"]
                h_last = st.session_state.get(f"hlas_{gid}_{vald_avd_nr}_{nr}", False)
                bg = "#e5e7eb" if h["Struken"] else ("#86efac" if ar_v else ("#fca5a5" if h["StakeDistributionPercent"] < 3.0 else "#fef08a"))
                c_base = f"background:{bg}; color:#111; font-size:0.71rem; height:24px; line-height:22px; padding:0 3px; border-bottom:1px solid #cbd5e1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;"
                rc = st.columns(w_list, gap="small")

                for idx_c, cname in enumerate(col_order):
                    cell = rc[idx_c]
                    if cname == "Nr":
                        if h["Struken"]: cell.button(str(nr), key=f"avd_nr_{gid}_{vald_avd_nr}_{nr}", disabled=True)
                        elif cell.button(str(nr), key=f"avd_nr_{gid}_{vald_avd_nr}_{nr}", type="primary" if ar_v else "secondary", disabled=h_last):
                            if ar_v: st.session_state[f"sel_v3_{gid}_{vald_avd_nr}"].remove(nr)
                            else: st.session_state[f"sel_v3_{gid}_{vald_avd_nr}"].add(nr)
                            st.rerun()
                    elif cname == "Prio":
                        p_btns = cell.columns(4, gap="small")
                        for ib, bl in enumerate(["A", "B", "C", "D"]):
                            ar_b = (prio_map.get(str(nr)) == bl)
                            if p_btns[ib].button(bl, key=f"pb_{gid}_{vald_avd_nr}_{nr}_{bl}", type="primary" if ar_b else "secondary", disabled=h["Struken"]):
                                if ar_b: prio_map.pop(str(nr), None)
                                else: prio_map[str(nr)] = bl
                                st.rerun()
                    elif cname == "Namn":
                        if cell.button(h["Namn"], key=f"h_pop_{gid}_{vald_avd_nr}_{nr}", use_container_width=True):
                            st.session_state[f"popup_typ_{gid}"] = ("hast", vald_avd_nr, nr); st.rerun()
                    elif cname == "Ålder": cell.markdown(f"<div style='{c_base} text-align:center;'>{h.get('Alder','')}</div>", unsafe_allow_html=True)
                    elif cname == "Kön": cell.markdown(f"<div style='{c_base} text-align:center; font-weight:700;'>{h.get('Kon','')}</div>", unsafe_allow_html=True)
                    elif cname == "Distans": cell.markdown(f"<div style='{c_base} text-align:center;'>{h.get('Distans','')}</div>", unsafe_allow_html=True)
                    elif cname == "Bana": cell.markdown(f"<div style='{c_base}'>{h.get('HemmaBana','-')}</div>", unsafe_allow_html=True)
                    elif cname == "Kusk":
                        k_lbl = f"*{h.get('Kusk','-')}*" if h.get("KuskAndrad") else h.get("Kusk", "-")
                        if cell.button(k_lbl, key=f"k_pop_{gid}_{vald_avd_nr}_{nr}", use_container_width=True):
                            st.session_state[f"popup_typ_{gid}"] = ("kusk", h.get("Kusk", "-"), None); st.rerun()
                    elif cname == "Tränare":
                        if cell.button(h.get("Tranare", "-"), key=f"t_pop_{gid}_{vald_avd_nr}_{nr}", use_container_width=True):
                            st.session_state[f"popup_typ_{gid}"] = ("tranare", h.get("Tranare", "-"), None); st.rerun()
                    elif cname == "Insats%": cell.markdown(f"<div style='{c_base} text-align:right; font-weight:700;'>{h['StakeDistributionPercent']:.2f}%</div>", unsafe_allow_html=True)
                    elif cname == "Täckning":
                        t_cnt = tackning_counts.get(vald_avd_nr, {}).get(nr, 0)
                        t_pct = (t_cnt / pre_red_total * 100.0) if pre_red_total > 0 else 0.0
                        t_warn = "background:#dc2626; color:#fff; font-weight:700;" if (ar_v and pre_red_total > 0 and t_cnt == 0) else c_base
                        cell.markdown(f"<div style='{t_warn} text-align:right;'>{t_pct:.2f}% ({t_cnt})</div>", unsafe_allow_html=True)
                    elif cname == "Vagn":
                        vc = "background:#dc2626; color:#fff; font-weight:700;" if h.get("VagnAndrad") else c_base
                        cell.markdown(f"<div style='{vc} text-align:center;'>{h.get('Vagn','Vanlig')}</div>", unsafe_allow_html=True)
                    elif cname == "Skor":
                        s_html = h.get("SkorHtml") or f"<b>{h.get('Skor','CC')}</b>"
                        cell.markdown(f"<div style='background:#fff; border:1px solid #94a3b8; border-radius:2px; font-size:0.78rem; height:24px; line-height:22px; text-align:center; letter-spacing:1px;'>{s_html}</div>", unsafe_allow_html=True)
                    elif cname == "Poäng":
                        poang_map = st.session_state.setdefault(f"poang_rk_{gid}_{vald_avd_nr}", {})
                        cur_p_v = int(poang_map.get(str(nr), min(int(h["StakeShareRank"]), antal_i_lopp)))
                        ny_p_v = cell.selectbox("Pg", list(range(1, antal_i_lopp + 1)), index=max(0, cur_p_v - 1), key=f"pg_dd_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"])
                        poang_map[str(nr)] = ny_p_v
                    elif cname == "Egen rank":
                        cur_v = int(egen_rk_map.get(str(nr), min(int(h["StakeShareRank"]), antal_i_lopp)))
                        ny_v = cell.selectbox("Er", list(range(1, antal_i_lopp + 1)), index=max(0, cur_v - 1), key=f"rk_dd_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed", disabled=h["Struken"])
                        egen_rk_map[str(nr)] = ny_v; h["RankOwn"] = ny_v
                    elif cname == "Reserver":
                        r_btns = cell.columns([1, 1], gap="small")
                        for ir, r_lbl in enumerate(["1", "2"]):
                            ar_r = (res_map.get(str(nr)) == r_lbl)
                            if r_btns[ir].button(r_lbl, key=f"rsb_{gid}_{vald_avd_nr}_{nr}_{r_lbl}", type="primary" if ar_r else "secondary", disabled=h["Struken"]):
                                if ar_r: res_map.pop(str(nr), None)
                                else:
                                    for ko in [k for k, v in res_map.items() if v == r_lbl]: del res_map[ko]
                                    res_map[str(nr)] = r_lbl
                                st.rerun()
                    elif cname == "Intjänat": cell.markdown(f"<div style='{c_base} text-align:right;'>{h.get('IntjanatKr',0):,}</div>".replace(",", " "), unsafe_allow_html=True)
                    elif cname == "Senaste": cell.markdown(f"<div style='{c_base} text-align:center;'>{h.get('SenasteDatum','-')}</div>", unsafe_allow_html=True)
                    elif cname == "Streckb.": cell.markdown(f"<div style='{c_base} text-align:right;'>{h.get('Streckbarhet',0):.2f}</div>", unsafe_allow_html=True)
                    elif cname == "ATG-Rank": cell.markdown(f"<div style='{c_base} text-align:center;'>{int(h['RankATG'])} ({h.get('StartPoang',0)})</div>", unsafe_allow_html=True)
                    elif cname == "Odds": cell.markdown(f"<div style='{c_base} text-align:right; font-weight:700;'>{h['VinnarOdds']:.2f}</div>", unsafe_allow_html=True)
                    elif cname == "Snittrank": cell.markdown(f"<div style='{c_base} text-align:center;'>{h.get('SnittRank', h['RankATG'])}</div>", unsafe_allow_html=True)
                    elif cname == "Lås":
                        nl = cell.checkbox("L", value=h_last, key=f"hl_chk_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed")
                        if nl != h_last: st.session_state[f"hlas_{gid}_{vald_avd_nr}_{nr}"] = nl; st.rerun()
                    elif cname == "Info":
                        info_map[str(nr)] = cell.text_input("I", value=info_map.get(str(nr), ""), key=f"ei_{gid}_{vald_avd_nr}_{nr}", label_visibility="collapsed")
            import streamlit.components.v1 as components
            components.html("""
            <script>
            (function() {
                const doc = window.parent.document;
                const attachDnd = () => {
                    const hdrRow = doc.querySelector('div[data-testid="stHorizontalBlock"]:has(button[key*="srt_h_"])') ||
                                   Array.from(doc.querySelectorAll('div[data-testid="stHorizontalBlock"]')).find(r => r.innerText.includes('Prio') && r.innerText.includes('Insats%'));
                    if (!hdrRow || hdrRow.dataset.dndReady) return;
                    hdrRow.dataset.dndReady = "1";
                    const cols = Array.from(hdrRow.children);
                    cols.forEach((col, idx) => {
                        col.setAttribute('draggable', 'true');
                        col.style.cursor = 'grab';
                        col.addEventListener('dragstart', e => { e.dataTransfer.setData('text/plain', idx); col.style.opacity = '0.5'; });
                        col.addEventListener('dragend', () => { col.style.opacity = '1'; });
                        col.addEventListener('dragover', e => { e.preventDefault(); col.style.borderLeft = '2px solid #2563eb'; });
                        col.addEventListener('dragleave', () => { col.style.borderLeft = ''; });
                        col.addEventListener('drop', e => {
                            e.preventDefault();
                            col.style.borderLeft = '';
                            const fromIdx = parseInt(e.dataTransfer.getData('text/plain'));
                            if (!isNaN(fromIdx) && fromIdx !== idx) {
                                const blocks = Array.from(doc.querySelectorAll('div[data-testid="stHorizontalBlock"]')).filter(b => b.children.length === cols.length);
                                blocks.forEach(b => {
                                    const ch = Array.from(b.children);
                                    if (fromIdx < idx) b.insertBefore(ch[fromIdx], ch[idx].nextSibling);
                                    else b.insertBefore(ch[fromIdx], ch[idx]);
                                });
                            }
                        });
                    });
                };
                setTimeout(attachDnd, 400);
                setTimeout(attachDnd, 1200);
            })();
            </script>
            """, height=0)
            senaste_data.setdefault("egen_rk", {})[f"{gid}_{vald_avd_nr}"] = egen_rk_map
            senaste_data.setdefault("prio", {})[f"{gid}_{vald_avd_nr}"] = prio_map
            spara_senaste_state(senaste_data)

    with tab_oversikt:
        c_ov1, c_ov2, c_ov3, c_ov4 = st.columns([1.4, 0.9, 0.9, 0.9])
        sort_val = c_ov1.selectbox("Sortering", ["Streckprocent", "Startnummer", "ATG-rank"], index=0, key=f"ov_sort_v2_{gid}")
        dolj_strukna = c_ov2.checkbox("Dölj strukna", value=False, key=f"ov_ds_{gid}")
        visa_bara_valda = c_ov3.checkbox("Visa bara valda", value=False, key=f"ov_vv_{gid}")
        if c_ov4.button("🗑️ Rensa val", key=f"ov_clr_{gid}", use_container_width=True):
            for l_clr in lopp_lista: st.session_state[f"sel_v3_{gid}_{l_clr['avd']}"] = set()
            st.rerun()

        for lopp in lopp_lista:
            avd, h_dict = lopp["avd"], lopp["hastar"]
            valda_set = st.session_state[f"sel_v3_{gid}_{avd}"]
            ar_last = st.session_state.setdefault(f"las_{gid}_{avd}", False)
            h_items = [h for _, h in sorted(h_dict.items()) if not (dolj_strukna and h["Struken"])]
            if sort_val == "ATG-rank": h_items.sort(key=lambda x: x["RankATG"])
            elif sort_val == "Streckprocent": h_items.sort(key=lambda x: -x["StakeDistributionPercent"])

            dist_label = (f"{lopp['distans']}m<br>{lopp.get('startmetod','')}" if lopp.get("distans") else lopp.get("startmetod", ""))
            cards_row = [f'<div style="display:flex; flex-wrap:wrap; gap:3px; margin-bottom:2px;"><div style="width:68px; background:#e2e8f0; border:1px solid #94a3b8; border-radius:4px; padding:3px 4px; font-weight:700; font-size:0.75rem; color:#111; line-height:1.15;">{speltyp}-{avd}<br><span style="font-weight:400; font-size:0.67rem;">{dist_label}</span></div>']
            for h in h_items:
                nr, ar_v = h["StartNr"], h["StartNr"] in valda_set
                if visa_bara_valda and not ar_v: continue
                c_bg = "#e5e7eb" if h["Struken"] else ("#86efac" if ar_v else ("#fca5a5" if h["StakeDistributionPercent"] < 3.0 else "#fef08a"))
                n_bg = "#ef4444" if ar_v else ("#9ca3af" if h["Struken"] else "#93c5fd")
                rk_s = int(h["RankATG"]) if sort_val != "Streckprocent" else int(h["StakeShareRank"])
                kusk_style = "font-style:italic; font-weight:600;" if h.get("KuskAndrad") else ""
                cards_row.append(f'<div style="width:94px; background:{c_bg}; border:1px solid #94a3b8; border-radius:4px; padding:2px 4px; font-size:0.70rem; color:#111; line-height:1.15;"><b style="background:{n_bg}; color:{"#fff" if ar_v else "#111"}; padding:0 4px; border-radius:3px;">{nr}</b><div style="font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{h["Namn"]}</div><div style="font-size:0.62rem; color:#222; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; {kusk_style}">{h.get("Kusk","-")}</div><div style="display:flex; justify-content:space-between; background:#f8fafc; padding:1px 3px; border-radius:2px; margin-top:2px; font-weight:700;"><span>{h["VinnarOdds"]:.1f}</span><span>{rk_s}</span><span>{h["StakeDistributionPercent"]:.1f}%</span></div></div>')
            cards_row.append('</div>')
            st.markdown("".join(cards_row), unsafe_allow_html=True)

    with tab_poang:
        for lopp in lopp_lista:
            with st.expander(f"{speltyp}-{lopp['avd']}: {lopp['namn']}", expanded=(lopp["avd"] == 1)):
                for nr, h in sorted(lopp["hastar"].items()):
                    if not h["Struken"]: st.write(f"**{nr}. {h['Namn']}** — Startpoäng: {h.get('StartPoang',0)} | Seger: {h.get('PercentFirstPlaceTotal',0):.0f}% | Plats: {h.get('PercentTop3Total',0):.0f}% | Rek: {h.get('RecordTime',30.0):.1f}")

    with tab_rankov:
        anv_snittrank = st.checkbox("Använd rankreducering (Snittrank)", value=False, key=f"use_sr_{gid}")
        c_sr1, c_sr2 = st.columns(2)
        min_sr, max_sr = c_sr1.number_input("Minimum snittrank", 0.0, 150.0, 0.0, step=1.0, key=f"min_sr_{gid}"), c_sr2.number_input("Maximum snittrank", 0.0, 150.0, 112.0, step=1.0, key=f"max_sr_{gid}")
        ALLA_RV = ["Trend", "VinnarOddsRank", "StakeShareRank", "Platsodds", "Tipsrank", "ABC-Rank", "RankATG", "RankOwn", "Poäng", "Spårrank", "Streckbarhet", "RecordTime", "RecordWeighedTotal", "TotalEarningsMean", "TotalEarnings", "PercentFirstPlaceTotal", "PercentTop3Total"]
        ALLA_RV = ["Trend", "VinnarOddsRank", "StakeShareRank", "Platsodds", "Tipsrank", "ABC-Rank", "RankATG", "RankOwn", "Poäng", "Spårrank", "Streckbarhet", "RecordTime", "RecordWeighedTotal", "TotalEarningsMean", "TotalEarnings", "PercentFirstPlaceTotal", "PercentTop3Total"]
        rv_sel = st.multiselect("Rankvariabelreduceringar (ingår i Snittrank)", ALLA_RV, default=["StakeShareRank", "VinnarOddsRank", "RankATG", "RankOwn"], key=f"rv_sel_{gid}")
        for lopp in lopp_lista:
            for nr, h in lopp["hastar"].items():
                vals = [float(h.get(v, h.get("RankATG", 8)) or 8) for v in rv_sel] if rv_sel else [float(h.get("RankATG", 8))]
                h["SnittRank"] = round(sum(vals) / len(vals), 1)

    with tab_kuskar:
        k_map = {}
        for lopp in lopp_lista:
            for nr, h in lopp["hastar"].items():
                if not h["Struken"]: k_map.setdefault(h.get("Kusk", "-"), []).append(f"{speltyp}-{lopp['avd']}: {nr} {h['Namn']} ({h['StakeDistributionPercent']:.1f}%)")
        for km, rl in sorted(k_map.items(), key=lambda x: -len(x[1])): st.write(f"**{km}** ({len(rl)}): " + " | ".join(rl))

    with tab_tranare:
        t_map = {}
        for lopp in lopp_lista:
            for nr, h in lopp["hastar"].items():
                if not h["Struken"]: t_map.setdefault(h.get("Tranare", "-"), []).append(f"{speltyp}-{lopp['avd']}: {nr} {h['Namn']} ({h['StakeDistributionPercent']:.1f}%)")
        for tm, rl in sorted(t_map.items(), key=lambda x: -len(x[1])): st.write(f"**{tm}** ({len(rl)}): " + " | ".join(rl))

    with tab_trender:
        hist_list = c_obj.get("historik", [])
        if len(hist_list) < 2: st.info("Tryck på **Uppdatera** senare under dagen för att se procentuell insatsutveckling.")
        else:
            for lopp in lopp_lista:
                with st.expander(f"{speltyp}-{lopp['avd']} ({lopp['namn']})", expanded=(lopp["avd"] <= 2)):
                    for nr, h in sorted(lopp["hastar"].items()):
                        if not h["Struken"]:
                            fp = hist_list[0].get("streck", {}).get(f"{lopp['avd']}_{nr}", h["StakeDistributionPercent"])
                            dp = ((h["StakeDistributionPercent"] - fp) / max(fp, 0.1)) * 100.0
                            st.write(f"{'🟢' if dp > 5 else ('🔴' if dp < -5 else '⚪')} **{nr}. {h['Namn']}**: Nu **{h['StakeDistributionPercent']:.2f}%** (Start: {fp:.2f}% | {dp:+.1f}%)")
    def las_alla_mallregler_komplett(mall_sokvag):
        gr_out, sr_out = [], []
        try:
            tree = ET.parse(mall_sokvag)
            root = tree.getroot()
            for elem in root.iter():
                tag = elem.tag.split("}")[-1]
                if "NumberOfWinnersReductionRule" in tag or "GroupIntervalRule" in tag:
                    use_el = next((c for c in elem if c.tag.endswith("Use")), None)
                    prop_el = next((c for c in elem if c.tag.endswith("PropertyName")), None)
                    lo_el = next((c for c in elem if c.tag.endswith("LowerBoundary")), None)
                    hi_el = next((c for c in elem if c.tag.endswith("UpperBoundary")), None)
                    vinnare_set = set()
                    for nw in elem.iter():
                        if nw.tag.endswith("HPTNumberOfWinners"):
                            num_e = next((x for x in nw if x.tag.endswith("NumberOfWinners")), None)
                            sel_e = next((x for x in nw if x.tag.endswith("Selected")), None)
                            if num_e is not None and sel_e is not None and str(sel_e.text).lower() == "true":
                                vinnare_set.add(int(float(num_e.text)))
                    if prop_el is not None and prop_el.text:
                        gr_out.append({
                            "aktiv": (use_el is None or str(use_el.text).lower() == "true"),
                            "falt": prop_el.text.strip(),
                            "min": float(lo_el.text) if (lo_el is not None and lo_el.text) else 0.0,
                            "max": float(hi_el.text) if (hi_el is not None and hi_el.text) else 999999.0,
                            "vinnare": vinnare_set if vinnare_set else {0, 1, 2, 3, 4, 5, 6, 7},
                            "lopp": set(range(1, len(lopp_lista) + 1)),
                            "namn": f"{prop_el.text.strip()} [{lo_el.text if lo_el is not None else 0}–{hi_el.text if hi_el is not None else ''}]"
                        })
                elif "RankSumReductionRule" in tag or "IntervalRule" in tag:
                    prop_el = next((c for c in elem if c.tag.endswith("PropertyName")), None)
                    lo_el = next((c for c in elem if c.tag.endswith("LowerBoundary")), None)
                    hi_el = next((c for c in elem if c.tag.endswith("UpperBoundary")), None)
                    if prop_el is not None and prop_el.text and lo_el is not None and hi_el is not None:
                        sr_out.append({
                            "aktiv": True,
                            "falt": prop_el.text.strip(),
                            "min_sum": float(lo_el.text or 0),
                            "max_sum": float(hi_el.text or 999999),
                            "namn": prop_el.text.strip()
                        })
        except Exception:
            pass
        if not gr_out and not sr_out:
            gr_out, sr_out = tolka_hpt_mall(mall_sokvag)
            for g in gr_out:
                g.setdefault("aktiv", True)
                g.setdefault("lopp", set(range(1, len(lopp_lista) + 1)))
        return gr_out, sr_out
    with tab_rankred:
        c_rr_top1, c_rr_top2, c_rr_top3 = st.columns([1.2, 1.8, 1.0], gap="small")
        anv_rr_mall = c_rr_top1.checkbox("Använd rankvariabelreducering", value=True, key=f"use_rr_{gid}")
        rr_lista = st.session_state.setdefault(f"rr_list_{gid}", [])
        rr_summor = st.session_state.setdefault(f"rr_sum_{gid}", [])

        alla_mall_filer = sorted(glob.glob(os.path.join(mall_mapp, "*.*")))
        if alla_mall_filer:
            vald_rr_mall = c_rr_top2.selectbox("Välj mall", [os.path.basename(p) for p in alla_mall_filer], key=f"rr_mall_sel_{gid}", label_visibility="collapsed")
            if c_rr_top3.button("📥 Ladda in mallregler", key=f"rr_ld_btn_{gid}", use_container_width=True):
                gr_m, sr_m = las_alla_mallregler_komplett(os.path.join(mall_mapp, vald_rr_mall))
                rr_lista.extend(gr_m)
                rr_summor.extend(sr_m)
                st.rerun()

        c_rr_b1, c_rr_b2 = st.columns([1.2, 3.0], gap="small")
        if c_rr_b1.button("➕ Ny gruppregel", key=f"rr_new_btn_{gid}", use_container_width=True):
            rr_lista.append({"aktiv": True, "falt": "StakeShareRank", "min": 1.0, "max": 3.0, "vinnare": {1, 2}, "lopp": set(range(1, len(lopp_lista)+1)), "namn": "Ny rankregel"})
            st.rerun()
        with c_rr_b2.expander("➕ Ladda upp ny mallfil (.hptrsm / .hptrvm / .hptgim)"):
            nya_mf = st.file_uploader("Välj mallar", type=["hptgim", "hptrsm", "hptrvm", "xml"], accept_multiple_files=True, key="up_m_all")
            if nya_mf:
                for mf in nya_mf: open(os.path.join(mall_mapp, mf.name), "wb").write(mf.getbuffer())
                st.success("Mallar sparade! Ladda om sidan.")

        # Redigerbara summaintervall i mallen (t.ex. Min summa / Max summa)
        for isum, sreg in enumerate(list(rr_summor)):
            cs_r = st.columns([0.35, 1.8, 0.85, 0.85, 0.55], gap="small")
            sreg["aktiv"] = cs_r[0].checkbox("A", value=sreg.get("aktiv", True), key=f"rrs_akt_{gid}_{isum}", label_visibility="collapsed")
            cs_r[1].markdown(f"<div style='font-size:0.78rem; padding-top:4px;'><b>Summa: {sreg.get('namn', sreg['falt'])}</b></div>", unsafe_allow_html=True)
            sreg["min_sum"] = cs_r[2].number_input("Min", value=float(sreg["min_sum"]), key=f"rrs_mn_{gid}_{isum}", label_visibility="collapsed")
            sreg["max_sum"] = cs_r[3].number_input("Max", value=float(sreg["max_sum"]), key=f"rrs_mx_{gid}_{isum}", label_visibility="collapsed")
            if cs_r[4].button("✖", key=f"rrs_del_{gid}_{isum}"):
                rr_summor.pop(isum); st.rerun()

        # Redigerbara underregler (Antal vinnare 0-7, Min rank, Max rank, Lopp 1-7, Visa hästar, Ta bort)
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

            if rc_r[6].button("Hästar", key=f"rrr_vh_{gid}_{irr}", use_container_width=True):
                st.session_state[f"rr_show_h_{gid}"] = irr
            if rc_r[7].button("✖", key=f"rrr_del_{gid}_{irr}", use_container_width=True):
                rr_lista.pop(irr); st.rerun()
            rreg["namn"] = f"{rreg['falt']} [{rreg['min']}–{rreg['max']}] -> {sorted(list(rreg['vinnare']))}"

        if st.session_state.get(f"rr_show_h_{gid}") is not None and st.session_state[f"rr_show_h_{gid}"] < len(rr_lista):
            rv_h = rr_lista[st.session_state[f"rr_show_h_{gid}"]]
            st.info(f"**Hästar som träffar rankregeln {rv_h['namn']}:**")
            for lv in lopp_lista:
                if lv["avd"] in rv_h.get("lopp", set(range(1, len(lopp_lista)+1))):
                    tr = [f"{nr} {h['Namn']}" for nr, h in sorted(lv["hastar"].items()) if not h["Struken"] and rv_h["min"] <= h.get(rv_h["falt"], 0) <= rv_h["max"]]
                    st.write(f"• **{speltyp}-{lv['avd']}**: {', '.join(tr) if tr else 'Inga'}")

        if rr_lista or rr_summor:
            csr1, csr2 = st.columns([2, 1])
            ny_rsm_n = csr1.text_input("Spara som mall (.hptrsm)", value="Min_RankMall", key=f"save_rsm_n_{gid}")
            if csr2.button("💾 Spara rankmall", use_container_width=True):
                xml_r = ['<xml version="1.0" encoding="utf-8"><HPTRankSumModel xmlns="http://datacontract.org"><NumberOfWinnersRules>']
                for rg in rr_lista:
                    nw_x = "".join(f"<HPTNumberOfWinners><NumberOfWinners>{v}</NumberOfWinners><Selected>true</Selected></HPTNumberOfWinners>" for v in sorted(rg["vinnare"]))
                    xml_r.append(f'<HPTNumberOfWinnersReductionRule><Use>{"true" if rg.get("aktiv",True) else "false"}</Use><PropertyName>{rg["falt"]}</PropertyName><LowerBoundary>{rg["min"]}</LowerBoundary><UpperBoundary>{rg["max"]}</UpperBoundary><NumberOfWinnersList>{nw_x}</NumberOfWinnersList></HPTNumberOfWinnersReductionRule>')
                xml_r.append('</NumberOfWinnersRules></HPTRankSumModel>')
                open(os.path.join(mall_mapp, f"{ny_rsm_n.strip()}.hptrsm"), "w", encoding="utf-8").write("".join(xml_r))
                st.success(f"Sparade {ny_rsm_n.strip()}.hptrsm!")
    with tab_intervall:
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
            if cg_top3.button("📥 Ladda mallregler", key=f"gim_ld_btn_{gid}", use_container_width=True):
                gr_in, _ = las_alla_mallregler_komplett(os.path.join(mall_mapp, val_gim))
                egna_gi.extend(gr_in)
                st.rerun()

        FALT_VAL = ["StartNr", "RankATG", "StakeDistributionPercent", "VinnarOdds", "StartPoang", "RankOwn", "Streckbarhet", "PercentFirstPlaceTotal", "PercentTop3Total", "RecordTime", "IntjanatKr"]
        for ig, rg in enumerate(list(egna_gi)):
            rc_g = st.columns([0.35, 1.4, 2.2, 0.7, 0.7, 1.8, 0.75, 0.55], gap="small")
            rg["aktiv"] = rc_g[0].checkbox("A", value=rg.get("aktiv", True), key=f"gi_akt_{gid}_{ig}", label_visibility="collapsed")
            cur_f = rg["falt"] if rg["falt"] in FALT_VAL else FALT_VAL[0]
            rg["falt"] = rc_g[1].selectbox("Fält", FALT_VAL, index=FALT_VAL.index(cur_f), key=f"gi_fl_{gid}_{ig}", label_visibility="collapsed")

            # Klickbara rutor 0..7 för Antal vinnare (precis som HPT)
            vw_cols = rc_g[2].columns(len(lopp_lista) + 1, gap="small")
            for w_i in range(len(lopp_lista) + 1):
                ar_w = w_i in rg["vinnare"]
                if vw_cols[w_i].button(str(w_i), key=f"gi_w_{gid}_{ig}_{w_i}", type="primary" if ar_w else "secondary"):
                    if ar_w: rg["vinnare"].remove(w_i)
                    else: rg["vinnare"].add(w_i)
                    st.rerun()

            rg["min"] = rc_g[3].number_input("Min", value=float(rg["min"]), key=f"gi_mn_{gid}_{ig}", label_visibility="collapsed")
            rg["max"] = rc_g[4].number_input("Max", value=float(rg["max"]), key=f"gi_mx_{gid}_{ig}", label_visibility="collapsed")

            # Klickbara rutor 1..7 för Lopp
            lp_set = rg.setdefault("lopp", set(range(1, len(lopp_lista) + 1)))
            lp_cols = rc_g[5].columns(len(lopp_lista), gap="small")
            for l_i in range(1, len(lopp_lista) + 1):
                ar_lp = l_i in lp_set
                if lp_cols[l_i - 1].button(str(l_i), key=f"gi_lp_{gid}_{ig}_{l_i}", type="primary" if ar_lp else "secondary"):
                    if ar_lp: lp_set.remove(l_i)
                    else: lp_set.add(l_i)
                    st.rerun()

            if rc_g[6].button("Hästar", key=f"gi_vh_{gid}_{ig}", use_container_width=True):
                st.session_state[f"gi_show_h_{gid}"] = ig
            if rc_g[7].button("✖", key=f"gi_del_{gid}_{ig}", use_container_width=True):
                egna_gi.pop(ig); st.rerun()
            rg["namn"] = f"{rg['falt']} [{rg['min']}–{rg['max']}] -> {sorted(list(rg['vinnare']))}"

        if st.session_state.get(f"gi_show_h_{gid}") is not None and st.session_state[f"gi_show_h_{gid}"] < len(egna_gi):
            r_vis = egna_gi[st.session_state[f"gi_show_h_{gid}"]]
            st.info(f"**Hästar som träffar regeln {r_vis['namn']}:**")
            for l_v in lopp_lista:
                if l_v["avd"] in r_vis.get("lopp", set(range(1, len(lopp_lista)+1))):
                    traff = [f"{nr} {h['Namn']}" for nr, h in sorted(l_v["hastar"].items()) if not h["Struken"] and r_vis["min"] <= h.get(r_vis["falt"], 0) <= r_vis["max"]]
                    st.write(f"• **{speltyp}-{l_v['avd']}**: {', '.join(traff) if traff else 'Inga'}")

        if egna_gi:
            cs_g1, cs_g2 = st.columns([2, 1])
            ny_gim_namn = cs_g1.text_input("Spara som mall (.hptgim)", value="Min_GruppMall", key=f"save_gim_n_{gid}")
            if cs_g2.button("💾 Spara gruppintervallmall", use_container_width=True):
                xml_g = ['<xml version="1.0" encoding="utf-8"><HPTGroupIntervalModel xmlns="http://datacontract.org"><NumberOfWinnersRules>']
                for rg in egna_gi:
                    nw_xml = "".join(f"<HPTNumberOfWinners><NumberOfWinners>{v}</NumberOfWinners><Selected>true</Selected></HPTNumberOfWinners>" for v in sorted(rg["vinnare"]))
                    xml_g.append(f'<HPTNumberOfWinnersReductionRule><Use>{"true" if rg.get("aktiv",True) else "false"}</Use><PropertyName>{rg["falt"]}</PropertyName><LowerBoundary>{rg["min"]}</LowerBoundary><UpperBoundary>{rg["max"]}</UpperBoundary><NumberOfWinnersList>{nw_xml}</NumberOfWinnersList></HPTNumberOfWinnersReductionRule>')
                xml_g.append('</NumberOfWinnersRules></HPTGroupIntervalModel>')
                open(os.path.join(mall_mapp, f"{ny_gim_namn.strip()}.hptgim"), "w", encoding="utf-8").write("".join(xml_g))
                st.success(f"Sparade {ny_gim_namn.strip()}.hptgim!")
    with tab_multi:
        anv_multi = st.checkbox("Aktivera Multi-ABCD", value=False, key=f"use_mabcd_{gid}")
        multi_rader = st.text_area("Kombinationer (en per rad)", value="A:2-4, B:1-3, C:0-2, D:0-1", key=f"mabcd_txt_{gid}")

    with tab_utg:
        anvand_utg = st.checkbox("Aktivera utgångskrav", value=False, key=f"use_utg_{gid}")
        utg_val = {}
        for lopp in lopp_lista:
            avd = lopp["avd"]
            vu = st.multiselect(f"Utgång {speltyp}-{avd}", [nr for nr, h in sorted(lopp["hastar"].items()) if not h["Struken"]], key=f"utg_ms_{gid}_{avd}")
            if vu: utg_val[avd] = set(vu)
        cu1, cu2 = st.columns(2)
        min_utg, max_utg = cu1.number_input("Min utgångsvinnare", 0, len(lopp_lista), 1, key=f"min_u_{gid}"), cu2.number_input("Max utgångsvinnare", 0, len(lopp_lista), len(lopp_lista), key=f"max_u_{gid}")

    with tab_mallverk:
        st.info("Använd Prio-rutorna (A/B/C/D), Reserver (1/2) och Poäng-rullgardinen direkt på varje hästs rad under **Avdelningar**.")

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
            st.session_state["tvinga_sys_upd"] = True
            st.rerun()
        res_mode = st.selectbox("Reserver", ["Egna reserver + ATG turordning", "Ingen (ATGs turordning)"], key=f"res_md_{gid}")
        auto_berakna = st.checkbox("Automatisk beräkning", value=True, key=f"auto_b_{gid}")
        cdb1, cdb2 = st.columns([1.6, 1.0], gap="small")
        cdb1.caption(f"🗄️ DB: {db_antal_h} hästar ({db_antal_st} starter)")
        if cdb2.button("Synka DB", key=f"btn_db_sync_{gid}", use_container_width=True):
            st.session_state["tvinga_db_sync"] = True
            st.rerun()
        if st.button("📚 Hämta historiska omgångar (1 år / 365 dgr)", key=f"btn_hist_db_{gid}", use_container_width=True):
            ant_omg = hamta_historiska_omgongar_till_db(365)
            st.success(f"Hämtade och sparade {ant_omg} historiska omgångar till databasen!")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    with col_m_mall:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Mallar</div>', unsafe_allow_html=True)
        mall_filer = sorted(glob.glob(os.path.join(mall_mapp, "*.*")))
        for mp in mall_filer:
            mn = os.path.basename(mp)
            st.checkbox(f"**{mn}**", key=f"chk_m_{mn}")
        if not mall_filer:
            st.caption("Inga sparade mallar ännu (ladda upp under Rankreducering).")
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
        cr1, cr2, cr3 = st.columns(3, gap="small")
        anvand_abcd = cr1.checkbox("ABCD", value=any(len(v) > 0 for v in abcd_krav.values()), key=f"r_abcd_{gid}")
        r_mabcd = cr1.checkbox("Multi-ABCD", value=False, key=f"r_mabcd_{gid}")
        r_rankp = cr1.checkbox("Rankpoäng", value=False, key=f"r_rankp_{gid}")
        anvand_utg = cr2.checkbox("Utgång", value=False, key=f"r_utg_{gid}")
        r_gi = cr2.checkbox("Gruppintervall", value=True, key=f"r_gi_{gid}")
        r_utd = cr2.checkbox("Radvärde", value=False, key=f"r_utd_{gid}")
        r_spar = cr3.checkbox("Spårsumma", value=False, key=f"r_spar_{gid}")
        r_atg = cr3.checkbox("ATG-rank", value=False, key=f"r_atg_{gid}")
        r_rv = cr3.checkbox("Rankvariabler", value=anv_snittrank, key=f"r_rv_{gid}")
        min_utd_kr = st.number_input("Min utdelning (kr)", 0, 100000000, 0, step=1000, key=f"min_u_kr_{gid}") if r_utd else 0
        st.markdown('</div>', unsafe_allow_html=True)

    radpris = RADPRIS.get(speltyp, 0.50) * flerbong_mult
    godkanda_rader, totalt = [], 0
    oms_est = float(pool_info.get("turnover", 2500000000) or 2500000000) / 100.0
    aterbet = 0.26 if speltyp in ("V85", "V75", "V86", "GS75") else 0.30
    slut_tackning = {l["avd"]: {} for l in lopp_lista}

    if auto_berakna and not any(len(v) == 0 for v in valda_hastar):
        for rad in itertools.product(*valda_hastar):
            totalt += 1
            ok = True
            if r_gi and alla_grupp_regler:
                ok = all(sum(1 for li, h in enumerate(rad) if (lopp_lista[li]["avd"] in r.get("lopp", set(range(1, 15)))) and r["min"] <= h.get(r["falt"], 0) <= r["max"]) in r["vinnare"] for r in alla_grupp_regler)
            if ok and alla_summa_regler:
                ok = all(sr["min_sum"] <= sum(h.get(sr["falt"], 0) for h in rad) <= sr["max_sum"] for sr in alla_summa_regler)
            if ok and int_krav:
                ok = all(mn_i <= sum(h.get(fld, 0) for h in rad) <= mx_i for fld, (mn_i, mx_i) in int_krav.items())
            if ok and r_rv:
                ok = (min_sr <= sum(h.get("SnittRank", 8) for h in rad) <= max_sr)
            if ok and anvand_abcd:
                cnts = {"A": 0, "B": 0, "C": 0, "D": 0}
                for li, h in enumerate(rad):
                    b = st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), "")
                    if b in cnts: cnts[b] += 1
                ok = all((len(abcd_krav[k]) == 0 or cnts[k] in abcd_krav[k]) for k in cnts)
            if ok and anvand_utg and utg_val:
                ok = (min_utg <= sum(1 for li, h in enumerate(rad) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
            p_prod = 1.0
            for h in rad: p_prod *= max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001)
            r_utd = int((oms_est * aterbet) * min(1.0, 1.0 / max(p_prod * (oms_est / max(radpris, 0.1)), 1.0)))
            if ok and r_utd:
                ok = (r_utd >= min_utd_kr)
            if ok:
                godkanda_rader.append((rad, r_utd, p_prod))
                for li, h in enumerate(rad):
                    avd_k = lopp_lista[li]["avd"]
                    slut_tackning[avd_k][h["StartNr"]] = slut_tackning[avd_k].get(h["StartNr"], 0) + 1
    with tab_enkel:
        for idx_r, (rad, r_utd, _) in enumerate(godkanda_rader[:50], start=1):
            st.caption(f"**{idx_r}.** Radvärde: **{r_utd:,} kr** — " + " | ".join(f"{h['StartNr']} {h['Namn']}" for h in rad))

    with tab_villkor:
        cv_top1, cv_top2 = st.columns([1.2, 3.5])
        if cv_top1.button("🧮 Beräkna villkorsstatistik", key=f"btn_calc_vk_{gid}", type="primary", use_container_width=True):
            st.session_state[f"show_vk_{gid}"] = True

        if godkanda_rader:
            utd_l = sorted(x[1] for x in godkanda_rader)
            n_u = len(utd_l)
            ram_prob = sum(
                math.prod(max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001) for h in r_ram)
                for r_ram in itertools.product(*valda_hastar)
            ) * 100.0 if not any(len(v) == 0 for v in valda_hastar) else 0.0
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
                intervall_bins = [(0, 1000, "- 1 000"), (1000, 5000, "1 000 - 5 000"), (5000, 10000, "5 000 - 10 000"), (10000, 50000, "10 000 - 50 000"), (50000, 100000, "50 000 - 100 000"), (100000, 500000, "100 000 - 500 000"), (500000, 1000000, "500 000 - 1 000 000"), (1000000, 10**12, "1 000 000 -")]
                for b_lo, b_hi, b_lbl in intervall_bins:
                    cnt_b = sum(1 for u in utd_l if b_lo <= u < b_hi)
                    st.caption(f"{b_lbl} kr: **{cnt_b:,}** ({(cnt_b/max(n_u,1))*100:.2f}%)".replace(",", " "))

        if st.session_state.get(f"show_vk_{gid}", False) and not any(len(v) == 0 for v in valda_hastar):
            st.divider()
            st.markdown("**Information om reduceringsvillkor**")
            # Hämta eventuella vinnare från ATG om loppen avgjorts
            vinnare_per_avd = {}
            for idx_rc, rc_v in enumerate(raw_races):
                for s_v in rc_v.get("starts", []):
                    if s_v.get("result", {}).get("place") == 1:
                        vinnare_per_avd[idx_rc + 1] = s_v.get("number")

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
                else:
                    res_str = "Ej avgjort"
                v_rows.append(f"| {typ_lbl} | {namn_lbl} | {kvar:,} ({pct_k:.1f}%) | {sann:.1f}% | {kv:.1f}% | {res_str} | **{r0}** | {r1} | {r2} |".replace(",", " "))

            for gr in alla_grupp_regler:
                _utvardera_villkor("GRUPPINTERVALL", f"{gr.get('namn', gr['falt'])}", lambda r, reg=gr: sum(1 for h in r if reg["min"] <= h.get(reg["falt"], 0) <= reg["max"]) in reg["vinnare"])
            for sr in alla_summa_regler:
                _utvardera_villkor("RANKPOÄNGSVILLKOR", f"{sr.get('namn', sr['falt'])} ({sr['min_sum']}-{sr['max_sum']})", lambda r, reg=sr: reg["min_sum"] <= sum(h.get(reg["falt"], 0) for h in r) <= reg["max_sum"])
            if anvand_abcd:
                _utvardera_villkor("ABCD-REDUCERING", "Valda ABCD-krav", lambda r: all((len(abcd_krav[k]) == 0 or sum(1 for li, h in enumerate(r) if st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"])) == k) in abcd_krav[k]) for k in abcd_krav))
            if anvand_utg and utg_val:
                _utvardera_villkor("UTGÅNGAR", f"{min_utg}–{max_utg} vinnare", lambda r: min_utg <= sum(1 for li, h in enumerate(r) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)

            if len(v_rows) > 2:
                st.markdown("\n".join(v_rows))
            else:
                st.info("Aktivera minst ett reduceringsvillkor (t.ex. Gruppintervall, ABCD eller Utgångar) och klicka på **Beräkna villkorsstatistik**.")
    rena_rader = [x[0] for x in godkanda_rader]
    with col_sys:
        red_antal = len(rena_rader)
        red_grad = (1.0 - (red_antal / max(totalt, 1))) * 100.0 if totalt > 0 else 0.0
        kostnad, diff_kr = red_antal * radpris, (totalt * radpris) - (red_antal * radpris)
        utd_s = f"{min(x[1] for x in godkanda_rader):,} – {max(x[1] for x in godkanda_rader):,} kr" if godkanda_rader else "-"
        grupper = {}
        for rad in rena_rader:
            rn = [int(h["StartNr"]) for h in rad]
            grupper.setdefault(tuple(rn[:-1]), set()).add(rn[-1])

        st.markdown(f"<div class='hpt-box'><div class='hpt-hdr'>Systeminformation</div><div style='font-size:0.75rem; line-height:1.4;'>Systemstorlek: <b>{totalt:,}</b> | Reducerad storlek: <b>{red_antal:,}</b><br>Reduceringsgrad: <b>{red_grad:.1f}%</b> | Antal kuponger: <b>{len(grupper):,}</b><br>Kostnad: <b>{kostnad:,.2f} kr</b> | Differens: <b>-{diff_kr:,.0f} kr (-{red_grad:.0f}%)</b><br>Inlämnade rader: <b>{red_antal:,}</b> | Utdelning: <b>{utd_s}</b></div><div class='sys-green'>{totalt:,}/{totalt:,} rader analyserade — {red_antal:,} rader kvar</div></div>".replace(",", " "), unsafe_allow_html=True)

        if red_antal > 0:
            noll_hastar = []
            for l_chk in lopp_lista:
                avd_c = l_chk["avd"]
                for nr_c in sorted(st.session_state[f"sel_v3_{gid}_{avd_c}"]):
                    if slut_tackning.get(avd_c, {}).get(nr_c, 0) == 0:
                        noll_hastar.append(f"{speltyp}-{avd_c}: **{nr_c}. {l_chk['hastar'][nr_c]['Namn']}**")
            if noll_hastar:
                st.error("⚠️ **Varning – markerade hästar med 0 % täckning (bortreducerade):** " + ", ".join(noll_hastar))

    with col_fil:
        st.markdown('<div class="hpt-box"><div class="hpt-hdr">Fil</div>', unsafe_allow_html=True)
        _d_xml = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
        _b_xml = str(valt_spel.get("bana") or "ATG")
        v_fn = st.text_input("Filnamn", value=(system_rubrik.strip() if system_rubrik.strip() and system_rubrik.strip() != "Klon" else f"{speltyp}_{_b_xml}_{_d_xml}"), key=f"fn_xml_{speltyp}_{_b_xml}_{_d_xml}", label_visibility="collapsed")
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
        if cf4.button("Kopiera ▾", key=f"btn_kop_{gid}", use_container_width=True):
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
            xml_d = ['<xml version="1.0" encoding="utf-8">', f'<issuer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" company="Travapp" product="Travapp" version="1.0" createddate="{nu.strftime("%Y-%m-%d")}" createdtime="{nu.strftime("%H:%M:%S")}" schemaversion="ATG File Betting XSD ver 1.8"><betcoupons>']
            for idx, (pref, sset) in enumerate(grupper.items(), start=1):
                xml_d.append(f'<{ctag} couponid="{idx}" date="{_d_xml}" betmultiplier="{flerbong_mult}">')
                for li, val in enumerate(list(pref) + [sset], start=1):
                    vset = val if isinstance(val, set) else {val}
                    xml_d.append(f'<leg legno="{li}" marks="{"".join("1" if (i + 1) in vset else "0" for i in range(15))}" />')
                xml_d.append(f'</{ctag}>')
            xml_d.append('</betcoupons></issuer>')
            st.download_button("📥 Ladda ner ATG-fil (.xml)", data="".join(xml_d).encode("utf-8"), file_name=(v_fn.strip() if v_fn.strip().lower().endswith(".xml") else f"{v_fn.strip()}.xml"), mime="application/xml", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with tab_databas:
        st.divider()
        st.subheader("⚖️ Värdeanalys (Överstreckad vs. Spelvärd) & Automatisk Egen Rank")
        varde_lista = berakna_varde_och_egen_rank(lopp_lista)

        cv1, cv2 = st.columns([1.6, 2.4])
        if cv1.button("🎯 Applicera automatisk Egen rank i alla avdelningar", type="primary", key=f"btn_apply_er_{gid}", use_container_width=True):
            for vr in varde_lista:
                avd_str = str(vr["avd"])
                nr_str = str(vr["nr"])
                st.session_state.setdefault(f"egen_rk_{gid}_{avd_str}", {})[nr_str] = vr["auto_rank"]
                senaste_data.setdefault("egen_rk", {}).setdefault(f"{gid}_{avd_str}", {})[nr_str] = vr["auto_rank"]
            spara_senaste_state(senaste_data)
            st.success("Klart! Automatisk Egen rank har lagts in på samtliga hästar under Avdelningar.")
            st.rerun()

        v_filter = cv2.selectbox("Visa", ["Alla hästar", "Endast Spelvärda / Lyft", "Endast Överstreckade"], key=f"v_flt_{gid}", label_visibility="collapsed")

        if varde_lista:
            v_tbl = ["| Avd | Nr | Häst | Streck% | Odds-chans% | Diff | Bedömning | Auto Egen Rank | Databas-mönster |",
                     "| :---: | :---: | :--- | :---: | :---: | :---: | :--- | :---: | :--- |"]
            for vr in varde_lista:
                if v_filter == "Endast Spelvärda / Lyft" and not vr["status"].startswith("Spelvärd"):
                    continue
                if v_filter == "Endast Överstreckade" and not vr["status"].startswith("Överstreckad"):
                    continue
                v_tbl.append(f"| {speltyp}-{vr['avd']} | **{vr['nr']}** | **{vr['namn']}** | {vr['streck']:.1f}% | {vr['odds_pct']:.1f}% | **{vr['diff']:+.1f}%** | {vr['status']} | **{vr['auto_rank']}** | {vr['taggar']} |")
            st.markdown("\n".join(v_tbl))

        st.divider()
        st.subheader("📊 Facit & Modelljämförelse (Jämför modellens Auto Egen Rank & Värde mot verkligt utfall)")
        if st.button("🔎 Kör facit-jämförelse på vald/avgjord omgång", key=f"btn_facit_{gid}", type="primary"):
            st.session_state[f"run_facit_{gid}"] = True

        if st.session_state.get(f"run_facit_{gid}", False):
            # Hämta faktiska vinnare för alla avdelningar i vald omgång
            vinnare_facit = {}
            for idx_f, rc_f in enumerate(raw_races, start=1):
                for s_f in rc_f.get("starts", []):
                    if str(s_f.get("result", {}).get("place")) == "1":
                        vinnare_facit[idx_f] = s_f.get("number")

            if not vinnare_facit:
                st.warning("Vald omgång i kalendern är ännu inte avgjord. Välj gårdagens omgång i kalendern överst för att köra facit!")
            else:
                f_tbl = ["| Avd | Modellens 1:a (Auto Egen Rank) | Spelvärda drag (Lyft) | Överstreckade | Verklig vinnare | Vinnarens Auto-rank | Streck% | Odds | Mönster i DB |",
                         "| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |"]
                top1_traff = 0
                top3_traff = 0
                for l_fc in lopp_lista:
                    avd_fc = l_fc["avd"]
                    akt_fc = [h for h in l_fc["hastar"].values() if not h["Struken"]]
                    akt_fc.sort(key=lambda x: x.get("AutoEgenRank", 99))
                    etta_h = akt_fc[0] if akt_fc else None
                    etta_txt = f"{etta_h['StartNr']}. {etta_h['Namn']}" if etta_h else "-"
                    lyft_txt = ", ".join(f"{h['StartNr']} {h['Namn']}" for h in akt_fc if str(h.get("VardeStatus", "")).startswith("Spelvärd")) or "-"
                    over_txt = ", ".join(f"{h['StartNr']} {h['Namn']}" for h in akt_fc if str(h.get("VardeStatus", "")).startswith("Överstreckad")) or "-"

                    v_nr = vinnare_facit.get(avd_fc)
                    if v_nr and v_nr in l_fc["hastar"]:
                        vh = l_fc["hastar"][v_nr]
                        v_rk = vh.get("AutoEgenRank", "-")
                        if v_rk == 1: top1_traff += 1
                        if isinstance(v_rk, int) and v_rk <= 3: top3_traff += 1
                        f_tbl.append(f"| {speltyp}-{avd_fc} | {etta_txt} | {lyft_txt} | {over_txt} | **🏆 {v_nr}. {vh['Namn']}** | **{v_rk}** | {vh['StakeDistributionPercent']:.1f}% | {vh['VinnarOdds']:.1f} | {vh.get('AnalysTaggar','-')} |")
                st.markdown("\n".join(f_tbl))
                st.success(f"**Sammanfattning av modellen:** Modellens 1:a vann **{top1_traff} av {len(vinnare_facit)}** lopp, och vinnaren låg bland **Topp 3 i Auto Egen Rank i {top3_traff} av {len(vinnare_facit)}** lopp!")

        st.divider()
        st.subheader("🧠 Självlärande Modellkalibrering (Testa alla gamla omgångar mot facit -> Ny modell)")
        akt_vk = las_modell_vikter()
        st.caption(f"Aktiv modell: **{akt_vk.get('version', 'Grundmodell v1')}** — Vikter: Odds `{akt_vk['w_odds']}`, Spelvärde `{akt_vk['w_diff']}`, Bantrivsel `{akt_vk['w_bana']}`, Form `{akt_vk['w_form']}`, Årstid `{akt_vk['w_arstid']}`, Kusk `{akt_vk['w_kusk']}`, Lång vila `{akt_vk['w_vila']}`")

        ct_c1, ct_c2 = st.columns([1.3, 2.5])
        dagar_hist = ct_c1.selectbox("Välj tidsperiod bakåt", [365, 730, 1825, 2555, 3650], index=2, format_func=lambda d: f"{int(round(d/365))} år bakåt ({d} dgr — alla spelformer: V85, V75, V86, GS75, V64, V65, V5, V4, DD)", key=f"sel_dagar_5y_{gid}")
        if ct_c2.button("🚀 Hämta minst 5 år historik (V85/V75/V86/GS75/V64/V65/V5/V4) & kalibrera modell", key=f"btn_train_model_{gid}", type="primary", use_container_width=True):
            with st.spinner(f"Hämtar alla historiska omgångar {int(round(dagar_hist/365))} år ({dagar_hist} dagar) bakåt från ATG..."):
                hamta_historiska_omgongar_till_db(int(dagar_hist))
            conn_t = sqlite3.connect(db_fil)
            c_t = conn_t.cursor()
            c_t.execute("SELECT DISTINCT game_id, speltyp, bana, datum FROM lopp_historik ORDER BY datum DESC")
            hist_omgs = c_t.fetchall()
            conn_t.close()

            if len(hist_omgs) < 3:
                with st.spinner("Hämtar senaste 14 dagarnas avgjorda omgångar från ATG för att träna modellen..."):
                    hamta_historiska_omgongar_till_db(14)
                conn_t = sqlite3.connect(db_fil)
                c_t = conn_t.cursor()
                c_t.execute("SELECT DISTINCT game_id, speltyp, bana, datum FROM lopp_historik ORDER BY datum DESC")
                hist_omgs = c_t.fetchall()
                conn_t.close()

            # Utvärdera varje historisk omgång mot verkliga vinnare
            omg_detaljer = []
            kandidat_modeller = [
                ("Grundmodell v1", {"w_odds": 1.0, "w_diff": 0.65, "w_bana": 3.0, "w_form": 3.5, "w_arstid": 2.5, "w_kusk": 2.0, "w_vila": -3.0}),
                ("Värde- & Formfokus v2", {"w_odds": 0.85, "w_diff": 1.15, "w_bana": 4.5, "w_form": 5.0, "w_arstid": 3.5, "w_kusk": 3.0, "w_vila": -4.0}),
                ("Bana- & Kusk-specialisten v3", {"w_odds": 0.90, "w_diff": 0.95, "w_bana": 6.0, "w_form": 4.0, "w_arstid": 4.0, "w_kusk": 4.5, "w_vila": -5.0}),
                ("Odds- & Skrällbalans v4", {"w_odds": 1.10, "w_diff": 1.30, "w_bana": 3.5, "w_form": 4.5, "w_arstid": 3.0, "w_kusk": 2.5, "w_vila": -3.5})
            ]
            modell_poang = {m[0]: [0, 0, 0] for m in kandidat_modeller}  # [top1, top3, antal_lopp]

            prog_t = st.progress(0, text="Utvärderar historiska omgångar mot facit...")
            for idx_o, (h_gid, h_sp, h_bana, h_dt) in enumerate(hist_omgs[:12], start=1):
                prog_t.progress(idx_o / min(len(hist_omgs), 12), text=f"Backtestar {h_sp} {h_bana} ({h_dt})...")
                try:
                    rg = requests.get(f"https://atg.se{h_gid}", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
                    if rg.status_code != 200: continue
                    gj = rg.json()
                    h_races = gj.get("races", [])
                    h_lopp = berakna_lopp_data(h_races, h_sp)
                    vinnare_h = {}
                    for ir_h, rc_h in enumerate(h_races):
                        for st_h in rc_h.get("starts", []):
                            nr_h = st_h.get("number")
                            if str(st_h.get("result", {}).get("place")) == "1":
                                vinnare_h[ir_h + 1] = nr_h
                            if ir_h < len(h_lopp) and nr_h in h_lopp[ir_h]["hastar"]:
                                h_lopp[ir_h]["hastar"][nr_h]["HorseId"] = st_h.get("horse", {}).get("id", "")
                                h_lopp[ir_h]["hastar"][nr_h]["Kusk"] = f"{st_h.get('driver',{}).get('firstName','')} {st_h.get('driver',{}).get('lastName','')}".strip()

                    if not vinnare_h: continue
                    analysera_omgong_trender(h_lopp, h_bana, h_dt)

                    for m_namn, m_vk in kandidat_modeller:
                        berakna_varde_och_egen_rank(h_lopp, custom_vikter=m_vk)
                        for l_chk in h_lopp:
                            vn = vinnare_h.get(l_chk["avd"])
                            if vn and vn in l_chk["hastar"]:
                                rk = l_chk["hastar"][vn].get("AutoEgenRank", 99)
                                modell_poang[m_namn][2] += 1
                                if rk == 1: modell_poang[m_namn][0] += 1
                                if rk <= 3: modell_poang[m_namn][1] += 1

                    # Spara sammanfattning av omgången
                    berakna_varde_och_egen_rank(h_lopp, custom_vikter=akt_vk)
                    t1_o = sum(1 for l_c in h_lopp if vinnare_h.get(l_c["avd"]) in l_c["hastar"] and l_c["hastar"][vinnare_h[l_c["avd"]]].get("AutoEgenRank") == 1)
                    t3_o = sum(1 for l_c in h_lopp if vinnare_h.get(l_c["avd"]) in l_c["hastar"] and l_c["hastar"][vinnare_h[l_c["avd"]]].get("AutoEgenRank", 99) <= 3)
                    omg_detaljer.append(f"| {h_dt} | {h_sp} {h_bana} | {len(vinnare_h)} lopp | **{t1_o}** vinnare som 1:a | **{t3_o}** vinnare Topp 3 |")
                except Exception:
                    pass
            prog_t.empty()

            if omg_detaljer:
                st.markdown("**1. Resultat per historisk omgång (före ny kalibrering):**")
                st.markdown("\n".join(["| Datum | Omgång | Avgjorda | Träff som 1:a | Träff Topp 3 |", "| :---: | :--- | :---: | :---: | :---: |"] + omg_detaljer))

                # Välj den kandidatmodell som fick flest Topp 3- och Topp 1-träffar i backtestet
                basta_namn, basta_vk = max(kandidat_modeller, key=lambda m: (modell_poang[m[0]][1] * 2 + modell_poang[m[0]][0]))
                basta_vk_save = dict(basta_vk)
                basta_vk_save["version"] = f"{basta_namn} (Kalibrerad {datetime.now(ZoneInfo('Europe/Stockholm')).strftime('%Y-%m-%d %H:%M')})"
                json.dump(basta_vk_save, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

                st.markdown("**2. Jämförelse av modeller på alla analyserade lopp:**")
                m_tbl = ["| Modell | Analyserade lopp | Vinnare som 1:a | Vinnare Topp 3 | Status |", "| :--- | :---: | :---: | :---: | :--- |"]
                for m_n, _ in kandidat_modeller:
                    p1, p3, tot_l = modell_poang[m_n]
                    st_lbl = "✅ **VALD NY MODELL**" if m_n == basta_namn else "Testad"
                    m_tbl.append(f"| {m_n} | {tot_l} | **{p1}** ({int(round(p1/max(tot_l,1)*100))}%) | **{p3}** ({int(round(p3/max(tot_l,1)*100))}%) | {st_lbl} |")
                st.markdown("\n".join(m_tbl))
                st.success(f"🎉 Ny modell **{basta_vk_save['version']}** har sparats och aktiverats automatiskt för alla framtida analyser!")

        st.divider()
        st.subheader("🧪 Torrkörning & Backtest mot historiska omgångar (Före vs. Efter kalibrering)")
        st.caption("Återskapar exakt de streckprocenter, vinnarodds, formkurvor och kuskvärden som gällde innan start, kalibrerar modellen på äldre omgångar och torrkör den blint mot facit.")
        ctk1, ctk2, ctk3 = st.columns([1.1, 1.1, 2.0])
        antal_tk = ctk1.selectbox("Antal historiska omgångar att torrköras på", [10, 25, 50, 100], index=1, key=f"sel_tk_ant_{gid}")
        gor_kalib = ctk2.checkbox("Kalibrera på första 60 % & torrkör på sista 40 %", value=True, key=f"chk_tk_kal_{gid}")
        if ctk3.button("▶️ Starta torrkörning tillbaka mot historiska omgångar", key=f"btn_run_tk_{gid}", type="primary", use_container_width=True):
            tk_res = torrkor_modell_mot_historik(antal_omgangar=int(antal_tk), kalibrera_forst=gor_kalib)
            if not tk_res:
                st.warning("Databasen saknar historiska omgångar ännu. Klicka först på 'Hämta historik' ovan.")
            else:
                st_tk, rader_tk, ny_vk_tk = tk_res
                tl = max(st_tk["tot_lopp"], 1)
                c_m1, c_m2, c_m3, c_m4 = st.columns(4)
                c_m1.metric("Grundmodell Topp 3", f"{st_tk['g_top3']}/{tl} ({int(round(st_tk['g_top3']/tl*100))}%)")
                c_m2.metric("Kalibrerad Topp 3", f"{st_tk['k_top3']}/{tl} ({int(round(st_tk['k_top3']/tl*100))}%)", delta=f"{st_tk['k_top3'] - st_tk['g_top3']} lopp")
                c_m3.metric("Kalibrerad Rank 1", f"{st_tk['k_top1']}/{tl} ({int(round(st_tk['k_top1']/tl*100))}%)", delta=f"{st_tk['k_top1'] - st_tk['g_top1']} vinnare")
                c_m4.metric("Kalibrerad Topp 5", f"{st_tk['k_top5']}/{tl} ({int(round(st_tk['k_top5']/tl*100))}%)")

                st.markdown("\n".join(["| Datum | Omgång | Grundmodell (1:a / T3) | Ny Kalibrerad (1:a / T3) | Verkliga vinnare & modellens rank |", "| :---: | :--- | :---: | :---: | :--- |"] + rader_tk))
                st.success(f"✅ **Ny kalibrerad modell sparad & aktiverad ({ny_vk_tk.get('version')})!** Valda vikter: Odds=`{ny_vk_tk['w_odds']}`, Spelvärde=`{ny_vk_tk['w_diff']}`, Bantrivsel=`{ny_vk_tk['w_bana']}`, Form=`{ny_vk_tk['w_form']}`, Årstid=`{ny_vk_tk['w_arstid']}`, Kusk=`{ny_vk_tk['w_kusk']}`, Intjänat3=`{ny_vk_tk['w_intj3']}`, Placering3=`{ny_vk_tk['w_plac3']}`, Rekord=`{ny_vk_tk['w_rek']}`")

        st.subheader("🗄️ Sök & filtrera i historiska starter och klasser")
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

        sql_q = """
            SELECT COALESCE(hs.namn, st.horse_id) AS Hast, st.datum, st.bana, st.spar, st.distans, st.startmetod, st.klass, st.skor, st.placering, st.tid, st.odds, st.kusk, st.intjanat
            FROM hast_starter st
            LEFT JOIN hast_statistik hs ON st.horse_id = hs.horse_id
            WHERE 1=1
        """
        params = []
        if sok_hast.strip():
            sql_q += " AND COALESCE(hs.namn, '') LIKE ?"
            params.append(f"%{sok_hast.strip()}%")
        if vald_bana != "Alla banor":
            sql_q += " AND st.bana = ?"
            params.append(vald_bana)
        if vald_klass != "Alla klasser":
            sql_q += " AND st.klass = ?"
            params.append(vald_klass)
        if vald_dist != "Alla distanser":
            sql_q += " AND st.distans = ?"
            params.append(vald_dist)
        if vald_sm != "Alla":
            sql_q += " AND st.startmetod = ?"
            params.append(vald_sm)
        sql_q += " ORDER BY st.datum DESC LIMIT 300"

        c_v.execute(sql_q, params)
        db_rows = c_v.fetchall()
        conn_v.close()

        st.caption(f"Visar **{len(db_rows)}** historiska starter ur databasen:")
        if db_rows:
            db_tbl = ["| Häst | Datum | Bana | Spår | Distans | Start | Klass | Skor | Plac | Tid | Odds | Kusk | Intjänat |",
                      "| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- | :---: |"]
            for r_d in db_rows:
                db_tbl.append(f"| **{r_d[0]}** | {r_d[1]} | {r_d[2]} | {r_d[3]} | {r_d[4]} | {r_d[5]} | {r_d[6]} | {r_d[7]} | **{r_d[8]}** | {r_d[9]} | {r_d[10]} | {r_d[11]} | {int(r_d[12] or 0):,} kr |".replace(",", " "))
            st.markdown("\n".join(db_tbl))

    with tab_kuponger:
        ck1, ck2, ck3, ck4 = st.columns(4)
        anv_res_ratta = ck1.checkbox("☑️ Ersätt strukna med reserver i rättningen", value=True, key=f"kup_res_{gid}")
        sim_utfall = ck2.checkbox("Simulera utfall (välj tänkta vinnare)", value=False, key=f"kup_sim_{gid}")
        bara_vinst = ck3.checkbox("Bara kuponger med vinstchans", value=False, key=f"kup_bv_{gid}")
        visa_res_kol = ck4.checkbox("Visa reserver på kupongerna", value=True, key=f"kup_vr_{gid}")

        vinnare_map = {}
        for idx_rc, rc_v in enumerate(raw_races):
            avd_n = idx_rc + 1
            for s_v in rc_v.get("starts", []):
                if s_v.get("result", {}).get("place") == 1:
                    vinnare_map[avd_n] = s_v.get("number")

        if sim_utfall:
            sim_cols = st.columns(len(lopp_lista))
            for idx_s, l_s in enumerate(lopp_lista):
                avd_s = l_s["avd"]
                akt_s = [0] + [nr for nr, h in sorted(l_s["hastar"].items()) if not h["Struken"]]
                val_sim = sim_cols[idx_s].selectbox(f"Vinnare {speltyp}-{avd_s}", akt_s, format_func=lambda n, hd=l_s["hastar"]: "Ej avgjort" if n == 0 else f"{n}. {hd[n]['Namn']}", key=f"sim_v_{gid}_{avd_s}")
                if val_sim > 0:
                    vinnare_map[avd_s] = val_sim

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
                    if h_nr in h_dict_avd and not h_dict_avd[h_nr]["Struken"]:
                        eff_set.add(h_nr)
                    elif anv_res_ratta:
                        kand_res = [r_nr for r_nr in res_ordning.get(avd_i, []) if r_nr not in orig_set and r_nr not in eff_set]
                        if kand_res:
                            eff_set.add(kand_res[0])
                effektiva_avd.append(eff_set)

            avgjorda_cnt = len(vinnare_map)
            traffar = sum(1 for avd_i, v_nr in vinnare_map.items() if v_nr in effektiva_avd[avd_i - 1])
            fel_hittills = avgjorda_cnt - traffar
            max_mojliga_ratt = len(lopp_lista) - fel_hittills
            kup_rader = math.prod(max(len(s), 1) for s in effektiva_avd)

            if bara_vinst and max_mojliga_ratt < len(lopp_lista) - 2:
                continue
            kupong_resultat.append({"nr": k_idx, "rader": kup_rader, "ratt": traffar, "max_ratt": max_mojliga_ratt, "avd_sets": effektiva_avd})

        tot_kup = len(kupong_resultat)
        nasta_avd = next((l["avd"] for l in lopp_lista if l["avd"] not in vinnare_map), None)

        c_kr1, c_kr2 = st.columns([2.6, 1.4])
        with c_kr1:
            st.markdown(f"**Kuponger ({tot_kup} st)** — Avgjorda lopp: **{len(vinnare_map)} / {len(lopp_lista)}**")
            k_tbl = [f"| Kupong | Rader | Rätt | Max möjliga | " + " | ".join(f"{speltyp}-{l['avd']}" for l in lopp_lista) + " |",
                     "| :---: | :---: | :---: | :---: | " + " | ".join(":---:" for _ in lopp_lista) + " |"]
            for kr in kupong_resultat[:100]:
                avd_cells = []
                for ai, aset in enumerate(kr["avd_sets"], start=1):
                    v_h = vinnare_map.get(ai)
                    s_txt = ",".join(str(x) for x in sorted(aset))
                    if v_h is not None:
                        s_txt = f"✅ **{s_txt}**" if v_h in aset else f"❌ {s_txt}"
                    avd_cells.append(s_txt)
                k_tbl.append(f"| {kr['nr']} | {kr['rader']} | **{kr['ratt']}** | {kr['max_ratt']} | " + " | ".join(avd_cells) + " |")
            st.markdown("\n".join(k_tbl))

        with c_kr2:
            st.markdown("**Fördelning: Med från början & Kvar till nästa lopp**")
            for l_f in lopp_lista:
                avd_f = l_f["avd"]
                orig_valda = sorted(list(st.session_state[f"sel_v3_{gid}_{avd_f}"]))
                if not orig_valda: continue
                status_icon = "🏁" if avd_f in vinnare_map else ("➡️ **NÄSTA LOPP**" if avd_f == nasta_avd else "⏳")
                st.markdown(f"**{speltyp}-{avd_f}** ({status_icon})")
                for h_nr in orig_valda:
                    h_obj = l_f["hastar"][h_nr]
                    r_alla = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) and h_nr in kr["avd_sets"][avd_f - 1])
                    r_1fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) - 1 and h_nr in kr["avd_sets"][avd_f - 1])
                    r_2fel = sum(kr["rader"] for kr in kupong_resultat if kr["max_ratt"] == len(lopp_lista) - 2 and h_nr in kr["avd_sets"][avd_f - 1])
                    ar_vinnare = (vinnare_map.get(avd_f) == h_nr)
                    st.caption(f"{'🏆 ' if ar_vinnare else ''}**{h_nr} {h_obj['Namn']}** ({h_obj['StakeDistributionPercent']:.1f}%) — **({r_alla}/{r_1fel}/{r_2fel})**")
            max_vinst_est = int(oms_est * aterbet) if any(kr["max_ratt"] == len(lopp_lista) for kr in kupong_resultat) else 0
            st.markdown(f"**Maxvinst: {max_vinst_est:,} kr**".replace(",", " "))

