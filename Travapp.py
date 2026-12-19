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
    .block-container {
        padding-top: 2.8rem !important;
        padding-bottom: 3rem !important;
        padding-left: 0.55rem !important;
        padding-right: 0.55rem !important;
        width: 100% !important; max-width: 100% !important; padding-left: 1.5rem !important; padding-right: 1.5rem !important; margin: 0 auto !important; box-sizing: border-box !important;
    }
    div[data-testid="stHorizontalBlock"] {
        gap: 0.25rem !important;
        align-items: center !important;
    }
    div[data-testid="stColumn"], div[data-testid="column"] {
        min-width: 0 !important;
    }
    button[kind="primary"] {
        background-color: #e03c28 !important;
        border-color: #b02818 !important;
        color: white !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        min-height: 2.35rem !important;
        padding: 0.1rem 0 !important;
        border-radius: 7px !important;
    }
    button[kind="secondary"] {
        background-color: #dce6f2 !important;
        border-color: #9cb3cf !important;
        color: #1a2a3a !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        min-height: 2.35rem !important;
        padding: 0.1rem 0 !important;
        border-radius: 7px !important;
    }
    button:disabled {
        background-color: #e5e5e5 !important;
        color: #b0b0b0 !important;
        border-color: #d5d5d5 !important;
        font-size: 0.95rem !important;
        min-height: 2.35rem !important;
        padding: 0.1rem 0 !important;
        border-radius: 7px !important;
    }
    .sys-box {
        background-color: #f4f6f9;
        border: 1px solid #c5d0de;
        border-radius: 10px;
        padding: 10px 8px;
        color: #111;
        font-family: sans-serif;
        margin-top: 10px;
    }
    .sys-green {
        background-color: #1b8a2e;
        color: white;
        padding: 8px 10px;
        border-radius: 6px;
        font-weight: 600;
        font-size: 0.92rem;
        margin-top: 8px;
    }
@media (max-width: 600px) {
    table { width: 100% !important; max-width: 100% !important; table-layout: auto !important; font-size: 0.78rem !important; }
    th, td { padding: 4px 4px !important; white-space: normal !important; word-break: break-word !important; }
}
</style>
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
        m_avd = re.match(r'^(?:[A-Za-zÅÄÖåäö]+\d*\s*[-–:]\s*|Avd(?:elning)?\.?\s*|Lopp\s*)?(\d{1,2})(?:\s*[:\.\-–]\s*(.*)|\s+(.*))?$', line_clean, re.IGNORECASE)
        rest = ""
        if m_avd:
            cand_avd = int(m_avd.group(1))
            if 1 <= cand_avd <= len(lopp_lista):
                # Kontrollera att det faktiskt är en avdelningsmarkering (t.ex. "AVD 1", "V75-1", "1:") och inte bara ett hästnummer
                if re.match(r'^(?:[A-Za-zÅÄÖåäö]+\d*\s*[-–:]|Avd|Lopp|\d{1,2}\s*[:\.\-–])', line_clean, re.IGNORECASE):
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
        rest = re.sub(r'\(?\s*\d+(?:[.,]\d+)?\s*%\s*\)?', '', rest)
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

    def las_senaste_state():
        if os.path.exists(senaste_fil):
            try:
                with open(senaste_fil, "r", encoding="utf-8") as f: return json.load(f)
            except Exception: pass
        return {}

    def spara_senaste_state(data_dict):
        try:
            with open(senaste_fil, "w", encoding="utf-8") as f: json.dump(data_dict, f, ensure_ascii=False, indent=2)
        except Exception: pass

    senaste_data = las_senaste_state()
    kalender = hamta_kalender()
    if not kalender:
        st.error("Kunde inte hämta kalendern från ATG just nu."); st.stop()

    kalender_nycklar = list(kalender.keys())
    default_idx = next((i for i, k in enumerate(kalender_nycklar) if any(s in k for s in ("| V75 ", "| V86 ", "| GS75 "))), 0)
    if senaste_data.get("valt_spel_namn") in kalender_nycklar:
        default_idx = kalender_nycklar.index(senaste_data["valt_spel_namn"])

    c_top1, c_top2, _ = st.columns([1.3, 0.5, 2.5])
    valt_spel_namn = c_top1.selectbox("📅 Välj omgång ur kalendern", kalender_nycklar, index=default_idx)
    valt_spel = kalender[valt_spel_namn]
    speltyp, gid = valt_spel["speltyp"], valt_spel["id"]
    cache_fil = os.path.join(cache_mapp, f"{gid.replace('/', '_')}.json")
    c_top2.write(""); c_top2.write("")
    tvinga_uppdatering = c_top2.button("🔄 Uppdatera", use_container_width=True)
    c_obj = {}
    if tvinga_uppdatering or st.session_state.pop("tvinga_sys_upd", False) or not os.path.exists(cache_fil):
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

    lopp_lista = berakna_lopp_data(game_data.get("races", []), speltyp)
    raw_races = game_data.get("races", [])
    for idx_r, rc_r in enumerate(raw_races):
        if idx_r < len(lopp_lista):
            hd = lopp_lista[idx_r]["hastar"]
            for s_r in rc_r.get("starts", []):
                nr_s = s_r.get("number")
                if nr_s in hd:
                    hr, dr = s_r.get("horse", {}), s_r.get("driver", {})
                    tr, sh = hr.get("trainer", {}), hr.get("shoes", {})
                    hd[nr_s]["Kusk"] = f"{dr.get('firstName','')} {dr.get('lastName','')}".strip() or "-"
                    hd[nr_s]["Tranare"] = f"{tr.get('firstName','')} {tr.get('lastName','')}".strip() or "-"
                    hd[nr_s]["Distans"] = s_r.get("distance", rc_r.get("distance", ""))
                    sulky_obj = hr.get("sulky", {})
                    hd[nr_s]["Vagn"] = sulky_obj.get("type", {}).get("text", "Vanlig") or "Vanlig"
                    hd[nr_s]["VagnAndrad"] = bool(sulky_obj.get("type", {}).get("changed", False))
                    f_obj, b_obj = sh.get("front", {}), sh.get("back", {})
                    hd[nr_s]["Skor"] = ("C" if f_obj.get("hasShoe") else "¢") + ("C" if b_obj.get("hasShoe") else "¢")
                    hd[nr_s]["SkorAndrad"] = bool(f_obj.get("changed", False) or b_obj.get("changed", False))
                    hd[nr_s]["IntjanatKr"] = int(hr.get("money", 0) or hr.get("statistics", {}).get("life", {}).get("earnings", 0) or 0)

    sparade_for_gid = senaste_data.get("spel_val", {}).get(gid, {})
    for lopp in lopp_lista:
        avd, h_dict = lopp["avd"], lopp["hastar"]
        sk = f"sel_{gid}_{avd}"
        if sk not in st.session_state:
            st.session_state[sk] = {nr for nr in sparade_for_gid.get(str(avd), []) if nr in h_dict and not h_dict[nr]["Struken"]} or set([nr for nr, h in h_dict.items() if not h["Struken"]][:3])

    flikar = st.tabs(["Avdelningar", "Översikt", "Poäng", "Ranköversikt", "Kuskar", "Tränare", "Trender", "Rankreducering", "Enkelrader", "Utgångar", "Intervall", "Gruppintervall", "Multi-ABCD", "V6/Flerbong", "Kuponger/Rättning", "Mallverkstad", "Villkorsstatistik"])
    tab_avd, tab_oversikt, tab_poang, tab_rankov, tab_kuskar, tab_tranare, tab_trender, tab_rankred, tab_enkel, tab_utg, tab_intervall, tab_grupp, tab_multi, tab_v6, tab_kuponger, tab_mallverk, tab_villkor = flikar
    with tab_oversikt:
        c_ov1, c_ov2, c_ov3 = st.columns([1.5, 1, 1])
        sort_val = c_ov1.selectbox("Sortering", ["Startnummer", "ATG-rank", "Streckprocent"], key=f"ov_sort_{gid}")
        dolj_strukna = c_ov2.checkbox("Dölj strukna", value=False, key=f"ov_ds_{gid}")
        visa_bara_valda = c_ov3.checkbox("Visa bara valda", value=False, key=f"ov_vv_{gid}")
        valda_hastar = []
        for lopp in lopp_lista:
            avd, h_dict = lopp["avd"], lopp["hastar"]
            valda_set = st.session_state[f"sel_{gid}_{avd}"]
            ar_last = st.session_state.setdefault(f"las_{gid}_{avd}", False)
            h_items = [h for _, h in sorted(h_dict.items()) if not (dolj_strukna and h["Struken"])]
            if sort_val == "ATG-rank": h_items.sort(key=lambda x: x["RankATG"])
            elif sort_val == "Streckprocent": h_items.sort(key=lambda x: -x["StakeDistributionPercent"])

            cards_row = [f'<div style="display:flex; flex-wrap:wrap; gap:4px; margin-bottom:4px;"><div style="width:66px; background:#e2e8f0; border:1px solid #94a3b8; border-radius:4px; padding:4px; font-weight:700; font-size:0.78rem; color:#111;">{speltyp}-{avd}<br><span style="font-weight:400; font-size:0.7rem;">{lopp.get("distans","")}m</span></div>']
            for h in h_items:
                nr, ar_v = h["StartNr"], h["StartNr"] in valda_set
                if visa_bara_valda and not ar_v: continue
                c_bg = "#e5e7eb" if h["Struken"] else ("#86efac" if ar_v else ("#fca5a5" if h["StakeDistributionPercent"] < 3.0 else "#fef08a"))
                n_bg = "#ef4444" if ar_v else ("#9ca3af" if h["Struken"] else "#93c5fd")
                rk_s = int(h["RankATG"]) if sort_val != "Streckprocent" else int(h["StakeShareRank"])
                cards_row.append(f'<div style="width:92px; background:{c_bg}; border:1px solid #94a3b8; border-radius:4px; padding:2px 4px; font-size:0.72rem; color:#111;"><b style="background:{n_bg}; color:{"#fff" if ar_v else "#111"}; padding:0 4px; border-radius:3px;">{nr}</b><div style="font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{h["Namn"]}</div><div style="display:flex; justify-content:space-between; background:#f8fafc; padding:1px 3px; border-radius:2px; margin-top:2px; font-weight:700;"><span>{h["VinnarOdds"]:.1f}</span><span>{rk_s}</span><span>{h["StakeDistributionPercent"]:.1f}%</span></div></div>')
            cards_row.append('</div>')
            st.markdown("".join(cards_row), unsafe_allow_html=True)

            b_cols = st.columns([1.2] + [1]*len(h_items) + [1.2])
            b_cols[0].caption(f"Valda: {len(valda_set)}")
            for idx_h, h in enumerate(h_items):
                nr = h["StartNr"]
                if h["Struken"]: b_cols[idx_h + 1].button(str(nr), key=f"ov_b_{gid}_{avd}_{nr}", disabled=True)
                elif b_cols[idx_h + 1].button(str(nr), key=f"ov_b_{gid}_{avd}_{nr}", type="primary" if nr in valda_set else "secondary", disabled=ar_last):
                    if nr in valda_set: valda_set.remove(nr)
                    else: valda_set.add(nr)
                    st.rerun()
            ny_las = b_cols[-1].checkbox("Lås", value=ar_last, key=f"ov_l_{gid}_{avd}")
            if ny_las != ar_last: st.session_state[f"las_{gid}_{avd}"] = ny_las; st.rerun()
            valda_set.intersection_update({nr for nr, h in h_dict.items() if not h["Struken"]})
            valda_hastar.append([h_dict[nr] for nr in sorted(valda_set) if nr in h_dict])

        senaste_data["valt_spel_namn"], senaste_data["gid"] = valt_spel_namn, gid
        senaste_data.setdefault("spel_val", {})[gid] = {str(l["avd"]): sorted(list(st.session_state[f"sel_{gid}_{l['avd']}"])) for l in lopp_lista}
        spara_senaste_state(senaste_data)

    with tab_avd:
        vald_avd_nr = st.radio("Avdelning", [l["avd"] for l in lopp_lista], format_func=lambda a: f"{speltyp}-{a}", horizontal=True, key=f"rad_avd_{gid}")
        lopp_a = lopp_lista[vald_avd_nr - 1]
        antal_i_lopp = len(lopp_a["hastar"])
        egen_rk_map = st.session_state.setdefault(f"egen_rk_{gid}_{vald_avd_nr}", {})
        if not egen_rk_map and f"{gid}_{vald_avd_nr}" in senaste_data.get("egen_rk", {}):
            egen_rk_map.update(senaste_data["egen_rk"][f"{gid}_{vald_avd_nr}"])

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
            if sc == "Prio": return prio_ord.get(st.session_state.get(f"prio_{gid}_{vald_avd_nr}", {}).get(str(nr_k), ""), 9)
            if sc == "Namn": return h_obj.get("Namn", "")
            if sc == "Dist": return int(h_obj.get("Distans", 0) or 0)
            if sc == "Kusk": return h_obj.get("Kusk", "")
            if sc == "Tränare": return h_obj.get("Tranare", "")
            if sc == "Insats%": return float(h_obj.get("StakeDistributionPercent", 0.0))
            if sc == "Vagn": return h_obj.get("Vagn", "")
            if sc == "Skor": return h_obj.get("Skor", "")
            if sc == "Poäng": return int(egen_rk_map.get(str(nr_k), int(h_obj.get("StakeShareRank", 99))))
            if sc == "Intjänat": return int(h_obj.get("IntjanatKr", 0))
            if sc == "Rank": return int(h_obj.get("RankATG", 99))
            if sc == "Odds": return float(h_obj.get("VinnarOdds", 999.0))
            return nr_k

        cs_m1, cs_m2 = st.columns([2, 1])
        headers = ["Insats%", "Nr", "Prio", "Namn", "Dist", "Kusk", "Tränare", "Vagn", "Skor", "Poäng", "Intjänat", "Rank", "Odds"]
        vald_srt = cs_m1.selectbox("Sortera efter", headers, index=headers.index(st.session_state[sort_col_key]) if st.session_state[sort_col_key] in headers else 0, key=f"mob_srt_{gid}_{vald_avd_nr}")
        if vald_srt != st.session_state[sort_col_key]:
            st.session_state[sort_col_key] = vald_srt
            st.session_state[sort_asc_key] = False if vald_srt in ("Insats%", "Intjänat") else True
            st.rerun()
        if cs_m2.button("▲ / ▼ Vänd", key=f"mob_flip_{gid}_{vald_avd_nr}", use_container_width=True):
            st.session_state[sort_asc_key] = not st.session_state[sort_asc_key]
            st.rerun()

        sorterade_hastar = sorted(lopp_a["hastar"].items(), key=_sort_key_avd, reverse=(not st.session_state[sort_asc_key]))

        for nr, h in sorterade_hastar:
            ar_v = nr in st.session_state[f"sel_{gid}_{vald_avd_nr}"]
            bg = "#e5e7eb" if h["Struken"] else ("#86efac" if ar_v else ("#fca5a5" if h["StakeDistributionPercent"] < 3.0 else "#fef08a"))
            pr = st.session_state.get(f"prio_{gid}_{vald_avd_nr}", {}).get(str(nr), "-")
            vagn_badge = f"<span style='background:#dc2626; color:#fff; padding:1px 5px; border-radius:3px; font-weight:700;'>{h.get('Vagn','Vanlig')}</span>" if h.get("VagnAndrad") else f"<span>{h.get('Vagn','Vanlig')}</span>"
            skor_badge = f"<span style='background:#dc2626; color:#fff; padding:1px 5px; border-radius:3px; font-weight:700;'>{h.get('Skor','CC')}</span>" if h.get("SkorAndrad") else f"<b>{h.get('Skor','CC')}</b>"
            intj_kr = f"{h.get('IntjanatKr', 0):,} kr".replace(",", " ")
            kusk_html = f"<i>{h.get('Kusk','-')}</i>" if h.get("KuskAndrad") else h.get("Kusk", "-")

            st.markdown(
                f"<div style='background:{bg}; color:#111; border:1px solid #94a3b8; border-radius:6px; padding:6px 8px; margin-bottom:3px; font-size:0.82rem;'>"
                f"<div style='display:flex; justify-content:space-between; align-items:center;'>"
                f"<span><b>{nr}. {h['Namn']}</b> <span style='background:#fff; padding:0 5px; border-radius:3px; font-size:0.75rem;'>Prio: {pr}</span></span>"
                f"<span style='font-weight:700;'>{h['StakeDistributionPercent']:.2f}% | Odds {h['VinnarOdds']:.2f}</span>"
                f"</div>"
                f"<div style='font-size:0.75rem; color:#222; margin-top:2px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;'>"
                f"<span>Kusk: {kusk_html} | Trän: {h.get('Tranare','-')} ({h.get('Distans','')}m)</span>"
                f"<span>Vagn: {vagn_badge} | Skor: {skor_badge} | Intjänat: {intj_kr} | ATG-Rank: {int(h['RankATG'])}</span>"
                f"</div></div>",
                unsafe_allow_html=True
            )

            c_act1, c_act2 = st.columns([1.2, 1])
            if h["Struken"]:
                c_act1.button(f"{nr}. Struken", key=f"avd_nr_{gid}_{vald_avd_nr}_{nr}", disabled=True, use_container_width=True)
            else:
                if c_act1.button(f"{'✅ Vald' if ar_v else '➕ Välj'}: {nr}. {h['Namn']}", key=f"avd_nr_{gid}_{vald_avd_nr}_{nr}", type="primary" if ar_v else "secondary", use_container_width=True):
                    if ar_v: st.session_state[f"sel_{gid}_{vald_avd_nr}"].remove(nr)
                    else: st.session_state[f"sel_{gid}_{vald_avd_nr}"].add(nr)
                    st.rerun()
            cur_v = int(egen_rk_map.get(str(nr), min(int(h["StakeShareRank"]), antal_i_lopp)))
            ny_v = c_act2.selectbox(f"Poäng (1–{antal_i_lopp})", list(range(1, antal_i_lopp + 1)), index=max(0, cur_v - 1), key=f"rk_dd_{gid}_{vald_avd_nr}_{nr}", disabled=h["Struken"])
            egen_rk_map[str(nr)] = ny_v
            h["RankOwn"] = ny_v

        senaste_data.setdefault("egen_rk", {})[f"{gid}_{vald_avd_nr}"] = egen_rk_map
        spara_senaste_state(senaste_data)
    with tab_poang:
        for lopp in lopp_lista:
            with st.expander(f"{speltyp}-{lopp['avd']}: {lopp['namn']}", expanded=(lopp["avd"] == 1)):
                for nr, h in sorted(lopp["hastar"].items()):
                    if not h["Struken"]: st.write(f"**{nr}. {h['Namn']}** — Poäng: {int(h.get('Points',0))} | Seger: {h.get('PercentFirstPlaceTotal',0):.0f}% | Plats: {h.get('PercentTop3Total',0):.0f}% | Rek: {h.get('RecordTime',30.0):.1f}")

    with tab_rankov:
        anv_snittrank = st.checkbox("Använd rankreducering (Snittrank)", value=False, key=f"use_sr_{gid}")
        c_sr1, c_sr2 = st.columns(2)
        min_sr = c_sr1.number_input("Minimum snittrank", 0.0, 150.0, 0.0, step=1.0, key=f"min_sr_{gid}")
        max_sr = c_sr2.number_input("Maximum snittrank", 0.0, 150.0, 112.0, step=1.0, key=f"max_sr_{gid}")
        rv_sel = st.multiselect("Variabler i Snittrank", ["StakeShareRank", "VinnarOddsRank", "RankATG", "TotalEarningsMean", "RecordWeighedTotal"], default=["StakeShareRank", "VinnarOddsRank", "RankATG"], key=f"rv_sel_{gid}")
        for lopp in lopp_lista:
            for nr, h in lopp["hastar"].items():
                vals = [h.get(v, 8) for v in rv_sel] if rv_sel else [h.get("RankATG", 8)]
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
        if len(hist_list) < 2: st.info("Tryck på **Uppdatera nu** senare under dagen för att se procentuell insatsutveckling.")
        else:
            for lopp in lopp_lista:
                with st.expander(f"{speltyp}-{lopp['avd']} ({lopp['namn']})", expanded=(lopp["avd"] <= 2)):
                    for nr, h in sorted(lopp["hastar"].items()):
                        if not h["Struken"]:
                            fp = hist_list[0].get("streck", {}).get(f"{lopp['avd']}_{nr}", h["StakeDistributionPercent"])
                            dp = ((h["StakeDistributionPercent"] - fp) / max(fp, 0.1)) * 100.0
                            st.write(f"{'🟢' if dp > 5 else ('🔴' if dp < -5 else '⚪')} **{nr}. {h['Namn']}**: Nu **{h['StakeDistributionPercent']:.2f}%** (Start: {fp:.2f}% | {dp:+.1f}%)")

    mall_mapp = os.path.join(bas_mapp, "mallar")
    os.makedirs(mall_mapp, exist_ok=True)
    alla_grupp_regler, alla_summa_regler, valda_lokala = [], [], []
    with tab_rankred:
        nya_mf = st.file_uploader("Lägg till mallar (.hptgim / .hptrsm / .hptrvm)", type=["hptgim", "hptrsm", "hptrvm", "xml"], accept_multiple_files=True, key="up_m_all")
        if nya_mf:
            for mf in nya_mf: open(os.path.join(mall_mapp, mf.name), "wb").write(mf.getbuffer())
            st.success("Mallar sparade! Ladda om sidan.")
        for mp in sorted(glob.glob(os.path.join(mall_mapp, "*.*"))):
            mn = os.path.basename(mp)
            if st.checkbox(f"**{mn}**", key=f"chk_m_{mn}"):
                valda_lokala.append(mn); gr, sr = tolka_hpt_mall(mp); alla_grupp_regler.extend(gr); alla_summa_regler.extend(sr)

    with tab_intervall:
        int_krav = {}
        for lbl, fld, d_mn, d_mx in [("Insatsfördelningssumma (%)", "StakeDistributionPercent", 0.0, 700.0), ("Spårsumma", "StartNr", 0.0, 105.0), ("ATG-ranksumma", "RankATG", 0.0, 105.0), ("Summa Poäng", "Points", 0.0, 15000.0), ("Oddssumma", "VinnarOdds", 0.0, 7000.0)]:
            c1, c2, c3 = st.columns([2, 1, 1])
            if c1.checkbox(lbl, key=f"int_on_{gid}_{fld}"):
                int_krav[fld] = (c2.number_input("Min", value=d_mn, key=f"int_mn_{gid}_{fld}"), c3.number_input("Max", value=d_mx, key=f"int_mx_{gid}_{fld}"))

    with tab_grupp:
        egna_gi = st.session_state.setdefault(f"gi_list_{gid}", [])
        cg1, cg2, cg3, cg4 = st.columns([2, 1, 1, 1])
        gf = cg1.selectbox("Fält", ["StartNr", "RankATG", "StakeDistributionPercent", "VinnarOdds", "Points"], key=f"gi_f_{gid}")
        gmn, gmx = cg2.number_input("Min", value=1.0, key=f"gi_mn_{gid}"), cg3.number_input("Max", value=3.0, key=f"gi_mx_{gid}")
        gv = cg4.multiselect("Vinnare", list(range(0, len(lopp_lista)+1)), default=[1, 2], key=f"gi_v_{gid}")
        if st.button("➕ Lägg till regel", key=f"gi_add_{gid}") and gv:
            egna_gi.append({"falt": gf, "min": gmn, "max": gmx, "vinnare": set(gv), "namn": f"{gf} [{gmn}-{gmx}] -> {sorted(gv)}"})
        for ig, rg in enumerate(list(egna_gi)):
            ca, cb = st.columns([4, 1]); ca.write(f"✅ {rg['namn']}")
            if cb.button("Ta bort", key=f"gi_del_{gid}_{ig}"): egna_gi.pop(ig); st.rerun()
        alla_grupp_regler.extend(egna_gi)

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
        mv_avd = st.selectbox("Välj lopp att ranka", [l["avd"] for l in lopp_lista], format_func=lambda a: f"{speltyp}-{a}: {lopp_lista[a-1]['namn']}", key=f"mv_avd_{gid}")
        pmap = st.session_state.setdefault(f"prio_{gid}_{mv_avd}", {})
        akt_mv = [nr for nr, h in sorted(lopp_lista[mv_avd - 1]["hastar"].items()) if not h["Struken"]]
        p_cols = st.columns(4)
        for ib, bl in enumerate(["A", "B", "C", "D"]):
            sb = p_cols[ib].multiselect(f"{bl}-hästar", akt_mv, default=[int(k) for k, v in pmap.items() if v == bl and int(k) in akt_mv], key=f"mv_p_{gid}_{mv_avd}_{bl}")
            for ks in [k for k, v in pmap.items() if v == bl and int(k) not in sb]: del pmap[ks]
            for nb in sb: pmap[str(nb)] = bl
        senaste_data.setdefault("prio", {})[f"{gid}_{mv_avd}"] = pmap; spara_senaste_state(senaste_data)

    with tab_v6:
        flerbong_mult = st.number_input("Flerbong (antal gånger systemet spelas)", 1, 50, 1, key=f"fb_mult_{gid}")
    with st.expander("⚡ Skapa ett expresssystem!"):
        ex_c1, ex_c2 = st.columns(2)
        ex_budget = ex_c1.number_input("1. Hur mycket vill du spela för? (kr)", min_value=10, max_value=100000, value=300, step=50, key=f"ex_bud_{gid}")
        ex_spikar = ex_c2.number_input("2. Hur många spikar vill du ha?", min_value=0, max_value=max(0, len(lopp_lista)-1), value=1, step=1, key=f"ex_spk_{gid}")
        ex_pred = st.multiselect(
            "3. Vad förutsäger bäst en hästs vinstchanser (välj minst 1)?",
            ["Insatsfördelning", "Vinnarodds", "Platsodds", "Intjänat senaste 3", "Placering senaste 5", "Vinster i år", "Rekord", "Spårrank"],
            default=["Insatsfördelning", "Vinnarodds"],
            key=f"ex_pred_{gid}"
        )
        ex_c3, ex_c4 = st.columns(2)
        ex_vinst = ex_c3.selectbox("4. Hur mycket vill du vinna?", [
            "Lagom (avvägning mellan favoriter och överraskningar)",
            "Lite (du tror på favoritbetonad omgång)",
            "Mycket (få favoritsegrar och flera överraskningar)"
        ], key=f"ex_vinst_{gid}")
        ex_red_niv = ex_c4.selectbox("5. Hur stor reducering vill du ha?", [
            "Lagom (avvägning mellan antal hästar och tuffa villkor)",
            "Liten (färre hästar, men lättare att få in villkoren)",
            "Stor (många hästar, men tuffare att få in villkoren)"
        ], key=f"ex_red_{gid}")

        ex_b1, ex_b2 = st.columns(2)
        if ex_b1.button("Rensa val", key=f"ex_clr_{gid}", use_container_width=True):
            for l in lopp_lista:
                st.session_state[f"sel_{gid}_{l['avd']}"] = set()
            st.rerun()

        if ex_b2.button("⚡ Skapa system!", type="primary", key=f"ex_run_{gid}", use_container_width=True) and ex_pred:
            avd_scores = []
            for l in lopp_lista:
                avd = l["avd"]
                scored = []
                for nr, h in l["hastar"].items():
                    if h["Struken"]: continue
                    pts = 0.0
                    if "Insatsfördelning" in ex_pred: pts += h.get("StakeDistributionPercent", 0) * 1.5
                    if "Vinnarodds" in ex_pred: pts += (100.0 / max(h.get("VinnarOdds", 50.0), 1.0))
                    if "Platsodds" in ex_pred: pts += (100.0 / max(h.get("VinnarOdds", 50.0) * 0.4, 1.0))
                    if "Intjänat senaste 3" in ex_pred: pts += (h.get("IntjanatKr", 0) / 50000.0)
                    if "Placering senaste 5" in ex_pred: pts += h.get("PercentTop3Total", 0) * 0.5
                    if "Vinster i år" in ex_pred: pts += h.get("PercentFirstPlaceTotal", 0) * 0.8
                    if "Rekord" in ex_pred: pts += max(0.0, 40.0 - h.get("RecordTime", 30.0)) * 2.0
                    if "Spårrank" in ex_pred: pts += max(0, 15 - nr) * 1.2
                    if ex_vinst.startswith("Mycket"): pts = (pts ** 0.75) + (15.0 if 3.0 <= h.get("StakeDistributionPercent", 0) <= 18.0 else 0.0)
                    elif ex_vinst.startswith("Lite"): pts = (pts ** 1.25)
                    scored.append((pts, nr))
                scored.sort(reverse=True)
                avd_scores.append((avd, scored))

            # Välj spikar i de avdelningar där toppfavoriten har störst övertag
            avd_gap = sorted(avd_scores, key=lambda x: (x[1][0][0] - (x[1][1][0] if len(x[1]) > 1 else 0)), reverse=True)
            spik_avds = {x[0] for x in avd_gap[:int(ex_spikar)]}
            mal_rader = max(1, int(ex_budget / max(RADPRIS.get(speltyp, 0.50), 0.1)))
            if ex_red_niv.startswith("Stor"): mal_rader = int(mal_rader * 1.8)
            elif ex_red_niv.startswith("Liten"): mal_rader = int(mal_rader * 1.15)

            val_per_avd = {avd: [sc[0][1]] for avd, sc in avd_scores}
            while True:
                prod_cnt = 1
                for v in val_per_avd.values(): prod_cnt *= len(v)
                if prod_cnt >= mal_rader: break
                kand_avd = [avd for avd, sc in avd_scores if avd not in spik_avds and len(val_per_avd[avd]) < len(sc)]
                if not kand_avd: break
                # Lägg till nästa bästa häst i det lopp som har högsta poäng på nästa obesatta häst
                basta_avd = max(kand_avd, key=lambda a: dict(avd_scores)[a][len(val_per_avd[a])][0])
                val_per_avd[basta_avd].append(dict(avd_scores)[basta_avd][len(val_per_avd[basta_avd])][1])

            for avd, nr_list in val_per_avd.items():
                st.session_state[f"sel_{gid}_{avd}"] = set(nr_list)
            st.rerun()
    st.divider()
    col_sys, col_abcd, col_red = st.columns([1.2, 0.9, 1.2])
    with col_abcd:
        st.markdown('<div class="hpt-panel"><div class="hpt-panel-title">ABCD-reducering</div>', unsafe_allow_html=True)
        anvand_abcd = st.checkbox("Aktivera ABCD-krav", value=False, key=f"use_abcd_{gid}")
        abcd_krav = {}
        for bl in ["A", "B", "C", "D"]:
            ca1, ca2 = st.columns(2)
            abcd_krav[bl] = (ca1.number_input(f"Min {bl}", 0, len(lopp_lista), 0, key=f"mn_{bl}_{gid}"), ca2.number_input(f"Max {bl}", 0, len(lopp_lista), len(lopp_lista), key=f"mx_{bl}_{gid}"))
        st.markdown('</div>', unsafe_allow_html=True)

    with col_red:
        st.markdown('<div class="hpt-panel"><div class="hpt-panel-title">Reducering & Reserver</div>', unsafe_allow_html=True)
        anvand_utd = st.checkbox("Filtrera på utdelning", value=False, key=f"use_utd_{gid}")
        min_utd_kr = st.number_input("Min utdelning (kr)", 0, 100000000, 0, step=1000, key=f"min_u_kr_{gid}")
        max_utd_kr = st.number_input("Max utdelning (kr)", 0, 100000000, 100000000, step=10000, key=f"max_u_kr_{gid}")
        egna_reserver = {}
        with st.expander("Egna reserver (r1, r2) per lopp"):
            for lopp in lopp_lista:
                ri = st.text_input(f"Res {speltyp}-{lopp['avd']}", "", placeholder="t.ex. 3, 12", key=f"res_{gid}_{lopp['avd']}")
                if ri.strip(): egna_reserver[lopp["avd"]] = [int(x.strip()) for x in ri.split(",") if x.strip().isdigit() and 1 <= int(x.strip()) <= 15]
        st.markdown('</div>', unsafe_allow_html=True)

    radpris = RADPRIS.get(speltyp, 0.50) * flerbong_mult
    godkanda_rader, totalt = [], 0
    oms_est = float(game_data.get("pools", {}).get(speltyp, {}).get("turnover", 2500000000) or 2500000000) / 100.0
    aterbet = 0.26 if speltyp in ("V75", "V86", "GS75") else 0.30

    if not any(len(v) == 0 for v in valda_hastar):
        for rad in itertools.product(*valda_hastar):
            totalt += 1
            ok = all(sum(1 for h in rad if r["min"] <= h.get(r["falt"], 0) <= r["max"]) in r["vinnare"] for r in alla_grupp_regler)
            if ok: ok = all(sr["min_sum"] <= sum(h.get(sr["falt"], 0) for h in rad) <= sr["max_sum"] for sr in alla_summa_regler)
            if ok and int_krav: ok = all(mn_i <= sum(h.get(fld, 0) for h in rad) <= mx_i for fld, (mn_i, mx_i) in int_krav.items())
            if ok and anv_snittrank: ok = (min_sr <= sum(h.get("SnittRank", 8) for h in rad) <= max_sr)
            if ok and anvand_abcd:
                cnts = {"A": 0, "B": 0, "C": 0, "D": 0}
                for li, h in enumerate(rad):
                    b = st.session_state.get(f"prio_{gid}_{lopp_lista[li]['avd']}", {}).get(str(h["StartNr"]), "")
                    if b in cnts: cnts[b] += 1
                ok = all(abcd_krav[k][0] <= cnts[k] <= abcd_krav[k][1] for k in cnts)
            if ok and anvand_utg and utg_val:
                ok = (min_utg <= sum(1 for li, h in enumerate(rad) if h["StartNr"] in utg_val.get(lopp_lista[li]["avd"], set())) <= max_utg)
            p_prod = 1.0
            for h in rad: p_prod *= max(h.get("StakeDistributionPercent", 0.5) / 100.0, 0.001)
            r_utd = int((oms_est * aterbet) * min(1.0, 1.0 / max(p_prod * (oms_est / max(radpris, 0.1)), 1.0)))
            if ok and anvand_utd: ok = (min_utd_kr <= r_utd <= max_utd_kr)
            if ok: godkanda_rader.append((rad, r_utd, p_prod))
    with tab_enkel:
        min_cv = st.number_input("Ta bort rader med chansvärdeskvot under (%)", 0.0, 500.0, 0.0, step=10.0, key=f"cv_{gid}")
        if min_cv > 0 and godkanda_rader:
            sp_avg = sum(x[2] for x in godkanda_rader) / len(godkanda_rader)
            godkanda_rader = [x for x in godkanda_rader if (x[2] / max(sp_avg, 1e-9)) * 100.0 >= min_cv]
        for idx_r, (rad, r_utd, _) in enumerate(godkanda_rader[:50], start=1):
            st.caption(f"**{idx_r}.** Radvärde: **{r_utd:,} kr** — " + " | ".join(f"{h['StartNr']} {h['Namn']}" for h in rad))

    with tab_villkor:
        if godkanda_rader:
            utd_l = sorted(x[1] for x in godkanda_rader)
            c1, c2, c3 = st.columns(3)
            c1.metric("Sannolikhet", f"{sum(x[2] for x in godkanda_rader)*100:.2f}%")
            c2.metric("Medianutdelning", f"{utd_l[len(utd_l)//2]:,} kr".replace(",", " "))
            c3.metric("Maxutdelning", f"{utd_l[-1]:,} kr".replace(",", " "))

    rena_rader = [x[0] for x in godkanda_rader]
    with col_sys:
        red_antal = len(rena_rader)
        red_grad = (1.0 - (red_antal / max(totalt, 1))) * 100.0 if totalt > 0 else 0.0
        kostnad, diff_kr = red_antal * radpris, (totalt * radpris) - (red_antal * radpris)
        utd_s = f"{min(x[1] for x in godkanda_rader):,} – {max(x[1] for x in godkanda_rader):,} kr" if godkanda_rader else "-"
        cs_info, cs_btn = st.columns([2.2, 1])
        with cs_info:
            st.markdown(f'<div style="font-weight:700; font-size:0.9rem; color:#111;">Systeminformation <span style="font-weight:400; font-size:0.78rem; color:#444;">(🕒 {uppdaterad_tid})</span></div>', unsafe_allow_html=True)
        with cs_btn:
            if st.button("🔄 Uppdatera", key=f"btn_sys_upd_{gid}", use_container_width=True):
                st.session_state["tvinga_sys_upd"] = True
                st.rerun()
        st.markdown(f'<div class="sys-box" style="margin-top:2px;">Systemstorlek: <b>{totalt:,}</b> | Reducerad: <b>{red_antal:,}</b> ({red_grad:.1f}%)<br>Kostnad: <b>{kostnad:,.2f} kr</b> | Differens: <b>-{diff_kr:,.0f} kr</b><br>Utdelning: <b>{utd_s}</b><div class="sys-green">{totalt:,}/{totalt:,} rader — {red_antal:,} rader kvar</div></div>'.replace(",", " "), unsafe_allow_html=True)

        if rena_rader:
            nu = datetime.now(ZoneInfo("Europe/Stockholm"))
            ctag = {"V75": "v75Coupon", "V86": "v86Coupon", "GS75": "gs75Coupon", "V64": "v64Coupon", "V65": "v65Coupon", "V5": "v5Coupon", "V4": "v4Coupon"}.get(speltyp, f"{speltyp.lower()}Coupon")
            _d_xml = (raw_races[0].get("startTime", "")[:10] if raw_races else str(valt_spel.get("datum", ""))[:10])
            _b_xml = str(valt_spel.get("bana") or "ATG")
            grupper = {}
            for rad in rena_rader:
                rn = [int(h["StartNr"]) for h in rad]
                grupper.setdefault(tuple(rn[:-1]), set()).add(rn[-1])
            xml_d = ['<?xml version="1.0" encoding="utf-8"?>', f'<issuer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" company="Travapp" product="Travapp" version="1.0" createddate="{nu.strftime("%Y-%m-%d")}" createdtime="{nu.strftime("%H:%M:%S")}" schemaversion="ATG File Betting XSD ver 1.8"><betcoupons>']
            for idx, (pref, sset) in enumerate(grupper.items(), start=1):
                xml_d.append(f'<{ctag} couponid="{idx}" date="{_d_xml}" betmultiplier="{flerbong_mult}">')
                for li, val in enumerate(list(pref) + [sset], start=1):
                    vset = val if isinstance(val, set) else {val}
                    xml_d.append(f'<leg legno="{li}" marks="{"".join("1" if (i + 1) in vset else "0" for i in range(15))}" />')
                xml_d.append(f'</{ctag}>')
            xml_d.append('</betcoupons></issuer>')
            spara_mapp = os.path.join(bas_mapp, "sparade")
            os.makedirs(spara_mapp, exist_ok=True)
            c_fn, c_sp, c_sps, c_kop = st.columns([2.2, 0.85, 1.05, 1.05])
            v_fn = c_fn.text_input("Filnamn", value=f"{speltyp}_{_b_xml}_{_d_xml}", key=f"fn_xml_{speltyp}_{_b_xml}_{_d_xml}", label_visibility="collapsed")
            c_sp.write("")
            if c_sp.button("Spara", key=f"btn_sp_{gid}", use_container_width=True):
                sp_fil = os.path.join(spara_mapp, f"{v_fn.strip()}.json")
                json.dump({"gid": gid, "speltyp": speltyp, "val": {str(l["avd"]): sorted(list(st.session_state[f"sel_{gid}_{l['avd']}"])) for l in lopp_lista}, "prio": {str(l["avd"]): st.session_state.get(f"prio_{gid}_{l['avd']}", {}) for l in lopp_lista}, "egen_rk": {str(l["avd"]): st.session_state.get(f"egen_rk_{gid}_{l['avd']}", {}) for l in lopp_lista}}, open(sp_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                st.toast(f"Sparade {v_fn.strip()}.json!")
            if c_sps.button("Spara som", key=f"btn_sps_{gid}", use_container_width=True):
                st.session_state[f"visa_spara_som_{gid}"] = not st.session_state.get(f"visa_spara_som_{gid}", False)
            if c_kop.button("Kopiera ▾", key=f"btn_kop_{gid}", use_container_width=True):
                st.session_state[f"visa_kopiera_{gid}"] = not st.session_state.get(f"visa_kopiera_{gid}", False)

            if st.session_state.get(f"visa_spara_som_{gid}", False):
                nytt_sp_namn = st.text_input("Nytt namn att spara som", value=f"{v_fn.strip()}_kopia", key=f"nytt_sp_{gid}")
                if st.button("💾 Bekräfta Spara som", key=f"ok_sps_{gid}"):
                    sp_fil = os.path.join(spara_mapp, f"{nytt_sp_namn.strip()}.json")
                    json.dump({"gid": gid, "speltyp": speltyp, "val": {str(l["avd"]): sorted(list(st.session_state[f"sel_{gid}_{l['avd']}"])) for l in lopp_lista}}, open(sp_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                    st.session_state[f"visa_spara_som_{gid}"] = False
                    st.success(f"Sparat som {nytt_sp_namn.strip()}.json!")

            sparade_list = sorted(glob.glob(os.path.join(spara_mapp, "*.json")))
            if sparade_list:
                cl1, cl2 = st.columns([3, 1])
                valt_sp_fil = cl1.selectbox("Ladda sparat system", [os.path.basename(p) for p in sparade_list], key=f"ld_sel_{gid}", label_visibility="collapsed")
                if cl2.button("📂 Öppna", key=f"ld_btn_{gid}", use_container_width=True):
                    ld_obj = json.load(open(os.path.join(spara_mapp, valt_sp_fil), "r", encoding="utf-8"))
                    for k_avd, v_nrs in ld_obj.get("val", {}).items():
                        st.session_state[f"sel_{gid}_{k_avd}"] = set(v_nrs)
                    st.rerun()

            if st.session_state.get(f"visa_kopiera_{gid}", False):
                kop_val = st.selectbox("Välj vad du vill kopiera", [
                    "Systeminformation",
                    "Enkelrader",
                    "Kuponger",
                    "Snittrankordning",
                    "Egen rankordning",
                    "Kompakt ABC-info"
                ], key=f"kop_typ_{gid}")
                kop_txt = ""
                if kop_val == "Systeminformation":
                    kop_txt = f"{speltyp} {_b_xml} {_d_xml}\nSystemstorlek: {totalt} | Reducerad: {red_antal} ({red_grad:.1f}%)\nKostnad: {kostnad:.2f} kr | Utdelning: {utd_s}"
                elif kop_val == "Enkelrader":
                    kop_txt = "\n".join(f"{speltyp};" + ";".join(str(h["StartNr"]) for h in rad) for rad in rena_rader[:500])
                elif kop_val == "Kuponger":
                    kop_txt = f"Antal kuponger: {len(grupper)} | Antal rader: {red_antal}"
                elif kop_val == "Snittrankordning":
                    kop_txt = "\n".join(f"{speltyp}-{l['avd']}: " + ", ".join(f"{h['StartNr']}({h.get('SnittRank', h['RankATG'])})" for _, h in sorted(l["hastar"].items(), key=lambda x: x[1].get("SnittRank", x[1]["RankATG"])) if not h["Struken"]) for l in lopp_lista)
                elif kop_val == "Egen rankordning":
                    kop_txt = "\n".join(f"{speltyp}-{l['avd']}: " + ", ".join(f"{h['StartNr']}({h.get('RankOwn', h['RankATG'])})" for _, h in sorted(l["hastar"].items(), key=lambda x: x[1].get("RankOwn", x[1]["RankATG"])) if not h["Struken"]) for l in lopp_lista)
                elif kop_val == "Kompakt ABC-info":
                    rader_abc = []
                    for l in lopp_lista:
                        pm = st.session_state.get(f"prio_{gid}_{l['avd']}", {})
                        a_h = [nr for nr in sorted(st.session_state[f"sel_{gid}_{l['avd']}"]) if pm.get(str(nr)) == "A"]
                        b_h = [nr for nr in sorted(st.session_state[f"sel_{gid}_{l['avd']}"]) if pm.get(str(nr)) == "B"]
                        c_h = [nr for nr in sorted(st.session_state[f"sel_{gid}_{l['avd']}"]) if pm.get(str(nr)) not in ("A", "B")]
                        rader_abc.append(f"{speltyp}-{l['avd']}: A={a_h} B={b_h} C={c_h}")
                    kop_txt = "\n".join(rader_abc)
                st.code(kop_txt, language="text")

            st.download_button("📥 Ladda ner ATG-fil (.xml)", data="".join(xml_d).encode("utf-8"), file_name=(v_fn.strip() if v_fn.strip().lower().endswith(".xml") else f"{v_fn.strip()}.xml"), mime="application/xml", use_container_width=True)

    with tab_kuponger:
        st.info(f"Totalt **{len(grupper) if rena_rader else 0} kuponger** ({len(rena_rader)} rader) klara för inlämning och rättning.")
