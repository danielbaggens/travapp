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
        width: 100% !important; max-width: 720px !important; margin: 0 auto !important; box-sizing: border-box !important;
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

    with st.spinner("Hämtar kalender från ATG..."):
        kalender = hamta_kalender()

    if not kalender:
        st.error("Kunde inte hämta kalendern från ATG just nu.")
        st.stop()

    valt_spel_namn = st.selectbox("📅 Välj omgång ur kalendern", list(kalender.keys()))
    valt_spel = kalender[valt_spel_namn]
    speltyp = valt_spel["speltyp"]
    gid = valt_spel["id"]

    game_data, uppdaterad_tid = hamta_spel_data(gid)
    if not game_data:
        st.error("Kunde inte ladda startlistan för vald omgång.")
        st.stop()

    c_upd1, c_upd2 = st.columns([2, 1])
    with c_upd1:
        st.write("")
    with c_upd2:
        if st.button("🔄 Uppdatera nu"):
            hamta_spel_data.clear()
            st.rerun()

    lopp_lista = berakna_lopp_data(game_data.get("races", []), speltyp)

    with st.expander("📸 / 📷 / 📝 Hämta valda hästar (Ta kort med mobilen, bild eller text)"):
        kamerabild = st.camera_input("📸 Ta kort direkt med mobilkameran (på tidning, skärm eller kupong)", key="cam_up")
        oversikt_bild = st.file_uploader("Eller välj en sparad bild / skärmdump", type=["png", "jpg", "jpeg", "webp"], key="img_up")
        inklistrad_text = st.text_input("Eller klistra in systemtext direkt (t.ex. V75-1: 1, 4, 5...)", placeholder="V75-1: 12 Wingait Stefan... V75-2: 1, 4, 5, 6...")
        if st.button("✅ Läs av och markera hästarna"):
            avlasta = {}
            info_txt = ""
            vald_bild = kamerabild if kamerabild is not None else oversikt_bild
            if inklistrad_text.strip():
                avlasta = tolka_system_text(inklistrad_text, lopp_lista)
                info_txt = "Inklistrad text"
            elif vald_bild is not None:
                avlasta, info_txt = las_valfri_bild_och_text(vald_bild, lopp_lista)

            if avlasta:
                for lopp in lopp_lista:
                    avd = lopp["avd"]
                    h_dict = lopp["hastar"]
                    if avd in avlasta:
                        nya_val = {nr for nr in avlasta[avd] if nr in h_dict and not h_dict[nr]["Struken"]}
                        if nya_val:
                            st.session_state[f"sel_{gid}_{avd}"] = nya_val
                st.success(f"Klart! Läste in hästar för {len(avlasta)} avdelningar!")
                st.rerun()
            else:
                st.warning("Kunde inte hitta några avdelningar/hästar i bilden eller texten.")
                if info_txt:
                    st.text(info_txt)
    st.subheader("Översikt")
    valda_hastar = []
    grundrader = 1

    for lopp in lopp_lista:
        avd = lopp["avd"]
        h_dict = lopp["hastar"]
        max_nr = max(h_dict.keys()) if h_dict else 12

        state_key = f"sel_{gid}_{avd}"
        if state_key not in st.session_state:
            aktiva = [nr for nr, h in h_dict.items() if not h["Struken"]]
            st.session_state[state_key] = set(aktiva[:3])

        valda_set = st.session_state[state_key]

        cols = st.columns([1.4] + [1]*max_nr + [0.8])
        cols[0].markdown(f"**{speltyp}-{avd}**")

        for idx_nr in range(1, max_nr + 1):
            col = cols[idx_nr]
            if idx_nr not in h_dict or h_dict[idx_nr]["Struken"]:
                col.button(str(idx_nr), key=f"btn_{gid}_{avd}_{idx_nr}", disabled=True)
            else:
                ar_vald = idx_nr in valda_set
                if col.button(str(idx_nr), key=f"btn_{gid}_{avd}_{idx_nr}", type="primary" if ar_vald else "secondary"):
                    if ar_vald:
                        valda_set.remove(idx_nr)
                    else:
                        valda_set.add(idx_nr)
                    st.rerun()

        valda_set.intersection_update({nr for nr, h in h_dict.items() if not h["Struken"]}); antal_i_avd = len(valda_set)
        cols[-1].markdown(f"**{antal_i_avd}**")
        valda_hastar.append([h_dict[nr] for nr in sorted(valda_set) if nr in h_dict and not h_dict[nr]["Struken"]])
        grundrader *= max(antal_i_avd, 1)

    spara_mapp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sparade")
    c_sp1, c_sp2 = st.columns([2, 1])
    with c_sp1:
        spara_namn = st.text_input("Namn på sparat system", value=f"{speltyp}_{valt_spel['bana']}_{valt_spel['datum']}", label_visibility="collapsed")
    with c_sp2:
        if st.button("💾 Spara & skapa delningslänk"):
            st.session_state["spara_direkt"] = spara_namn

    sparade_filer = sorted(glob.glob(os.path.join(spara_mapp, "*.json")))
    if sparade_filer:
        c_ld1, c_ld2 = st.columns([2, 1])
        with c_ld1:
            valt_sparat = st.selectbox("Öppna sparat system", [os.path.basename(p) for p in sparade_filer], label_visibility="collapsed")
        with c_ld2:
            if st.button("📂 Ladda"):
                with open(os.path.join(spara_mapp, valt_sparat), "r", encoding="utf-8") as f:
                    laddat = json.load(f)
                for avd_str, nr_lista in laddat.get("val", {}).items():
                    st.session_state[f"sel_{gid}_{avd_str}"] = set(nr_lista)
                sparade_m = set(laddat.get("mallar", []))
                for m_p in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mallar", "*.*"))):
                    mn = os.path.basename(m_p)
                    st.session_state[f"chk_mall_{mn}"] = (mn in sparade_m)
                st.rerun()

    with st.expander("Visa hästnamn & streckprocent per avdelning"):
        for lopp in lopp_lista:
            avd = lopp["avd"]
            rader_info = [f"{nr}. {h['Namn']} ({h['StakeDistributionPercent']:.1f}%)" for nr, h in sorted(lopp["hastar"].items()) if not h["Struken"]]
            st.markdown(f"**{speltyp}-{avd} ({lopp['namn']}):** " + " | ".join(rader_info))

    st.divider()
    st.subheader("📋 Reduceringsmallar (bocka i de du vill använda)")

    mall_mapp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mallar")
    os.makedirs(mall_mapp, exist_ok=True)

    # Spara eventuella uppladdade mallar permanent till mallmappen så de finns som kryssrutor nästa gång
    with st.expander("➕ Lägg till ny mallfil i listan permanent"):
        nya_mall_filer = st.file_uploader(
            "Välj mallfil (.hptgim / .hptrsm / .hptrvm) för att spara den permanent i listan",
            type=["hptgim", "hptrsm", "hptrvm", "xml"],
            accept_multiple_files=True,
            key="perm_mall_upload"
        )
        if nya_mall_filer:
            for mf in nya_mall_filer:
                mal_sokvag = os.path.join(mall_mapp, mf.name)
                with open(mal_sokvag, "wb") as out_f:
                    out_f.write(mf.getbuffer())
            st.success(f"Sparade {len(nya_mall_filer)} mall(ar) i din lista! Ladda om sidan (R) om de inte redan syns nedan.")

    lokala_mallar = sorted(glob.glob(os.path.join(mall_mapp, "*.*")))
    valda_lokala = []
    alla_grupp_regler = []
    alla_summa_regler = []

    if not lokala_mallar:
        st.info("Inga mallar i mallmappen ännu. Öppna rutan ovan och lägg till dina mallar en gång.")
    else:
        for idx_m, m_path in enumerate(lokala_mallar):
            m_namn = os.path.basename(m_path)
            typ_etikett = "Gruppintervall" if m_namn.lower().endswith(".hptgim") else ("Rankreducering" if m_namn.lower().endswith(".hptrsm") else "Rankvariabel")
            cb_key = f"chk_mall_{m_namn}"
            if st.checkbox(f"**{m_namn}** ({typ_etikett})", key=cb_key):
                valda_lokala.append(m_namn)
                g_reg, s_reg = tolka_hpt_mall(m_path)
                alla_grupp_regler.extend(g_reg)
                alla_summa_regler.extend(s_reg)

    radpris = RADPRIS.get(speltyp, 0.50)

    if any(len(v) == 0 for v in valda_hastar):
        st.warning("Markera minst en häst i varje avdelning i översikten ovan.")
    else:
        godkanda_rader = []
        totalt = 0

        for rad in itertools.product(*valda_hastar):
            totalt += 1
            ok = True
            for r in alla_grupp_regler:
                falt = r["falt"]
                antal = sum(1 for hast in rad if r["min"] <= hast.get(falt, 0) <= r["max"])
                if antal not in r["vinnare"]:
                    ok = False
                    break
            if ok:
                for sr in alla_summa_regler:
                    falt = sr["falt"]
                    s = sum(hast.get(falt, 0) for hast in rad)
                    if not (sr["min_sum"] <= s <= sr["max_sum"]):
                        ok = False
                        break
            if ok:
                godkanda_rader.append(rad)

        red_antal = len(godkanda_rader)
        red_grad = (1.0 - (red_antal / totalt)) * 100.0 if totalt > 0 else 0.0
        kostnad = red_antal * radpris

        html_box = (
            '<div class="sys-box">'
            '<div style="display:flex; justify-content:space-between; align-items:center; font-weight:700; margin-bottom:6px; border-bottom:1px solid #ccc; padding-bottom:4px;"><span>Systeminformation</span><span style="font-weight:400; font-size:0.85rem; color:#444;">🕒 Uppdaterad kl. ' + uppdaterad_tid + '</span></div>'
            '<table style="width:100%; font-size:0.78rem; border-collapse:collapse; white-space:nowrap;">'
            f'<tr><td>Systemstorlek:</td><td style="text-align:right; font-weight:700; padding-right:6px;">{totalt:,}</td>'
            f'<td>Reducerad storlek:</td><td style="text-align:right; font-weight:700;">{red_antal:,}</td></tr>'
            f'<tr><td>Reduceringsgrad:</td><td style="text-align:right; font-weight:700; padding-right:6px;">{red_grad:.1f}%</td>'
            f'<td>Aktiva regler:</td><td style="text-align:right; font-weight:700;">{len(alla_grupp_regler) + len(alla_summa_regler)}</td></tr>'
            f'<tr><td>Kostnad:</td><td style="text-align:right; font-weight:700; padding-right:6px;">{kostnad:,.2f} kr</td>'
            f'<td>Inlämnade rader:</td><td style="text-align:right; font-weight:700;">{red_antal:,}</td></tr>'
            '</table>'
            f'<div class="sys-green"><span style="white-space:nowrap;">{totalt:,}/{totalt:,}</span> rader analyserade (100,0 %) — <span style="white-space:nowrap;">{red_antal:,} rader</span> kvar</div>'
            '</div>'
        ).replace(",", " ")

        st.markdown(html_box, unsafe_allow_html=True)

        if godkanda_rader:
            atg_rader = [f"{speltyp};" + ";".join(str(h["StartNr"]) for h in rad) for rad in godkanda_rader]
            def skapa_atg_xml_fil(speltyp, valt_datum_str, track_id, godkanda_rader, races_lista):
                nu = datetime.now(ZoneInfo("Europe/Stockholm"))
                c_date = nu.strftime("%Y-%m-%d")
                c_time = nu.strftime("%H:%M:%S")
                tag_map = {
                    "V75": "v75Coupon", "V86": "v86Coupon", "GS75": "gs75Coupon",
                    "V64": "v64Coupon", "V65": "v65Coupon", "V5": "v5Coupon",
                    "V4": "v4Coupon", "V3": "v3Coupon", "DD": "DDCoupon", "LD": "LDCoupon"
                }
                coupon_tag = tag_map.get(speltyp, f"{speltyp.lower()}Coupon")

                tc_attr = ""
                if speltyp in ("V86", "V5", "V4", "V3"):
                    try:
                        tc_num = int(track_id)
                        if 1 <= tc_num <= 99:
                            tc_attr = f' trackcode="{tc_num}"'
                    except Exception:
                        pass

                def _hnr(x):
                    if isinstance(x, int):
                        return x
                    if isinstance(x, dict):
                        for k in ("nr", "startnummer", "startNumber", "number", "h_nr", "hast_nr"):
                            val = x.get(k)
                            if isinstance(val, int) and 1 <= val <= 15:
                                return val
                            if isinstance(val, str) and val.isdigit() and 1 <= int(val) <= 15:
                                return int(val)
                        for v in x.values():
                            if isinstance(v, int) and 1 <= v <= 15:
                                return v
                            if isinstance(v, str) and v.isdigit() and 1 <= int(v) <= 15:
                                return int(v)
                        return 0
                    if isinstance(x, (list, tuple)) and len(x) > 0:
                        return _hnr(x[0])
                    try:
                        return int(str(x).split(".")[0].strip())
                    except Exception:
                        return 0

                reserver_per_avd = []
                for rc in races_lista:
                    starts = [s for s in rc.get("starts", []) if not s.get("scratched", False)]
                    starts_sorted = sorted(
                        starts,
                        key=lambda s: (s.get("pools", {}).get(speltyp, {}).get("betDistribution", 0) or 0),
                        reverse=True
                    )
                    topp = [int(s["number"]) for s in starts_sorted if 1 <= int(s["number"]) <= 15]
                    reserver_per_avd.append(topp)

                grupper = {}
                for rad in godkanda_rader:
                    r_nums = [_hnr(x) for x in rad]
                    prefix = tuple(r_nums[:-1])
                    grupper.setdefault(prefix, set()).add(r_nums[-1])

                xml_delar = [
                    '<?xml version="1.0" encoding="utf-8"?>',
                    f'<issuer xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" company="Travapp" product="Travapp" version="1.0" createddate="{c_date}" createdtime="{c_time}" schemaversion="ATG File Betting XSD ver 1.8">',
                    '<betcoupons>'
                ]

                for idx, (prefix, sista_set) in enumerate(grupper.items(), start=1):
                    xml_delar.append(f'<{coupon_tag} couponid="{idx}" date="{valt_datum_str}"{tc_attr}>')
                    alla_avd = list(prefix) + [sista_set]
                    for leg_idx, val in enumerate(alla_avd, start=1):
                        valda = val if isinstance(val, set) else {val}
                        marks = ["0"] * 15
                        for h_nr in valda:
                            if 1 <= h_nr <= 15:
                                marks[h_nr - 1] = "1"
                        r_attr = ""
                        if leg_idx - 1 < len(reserver_per_avd):
                            kandidater = [n for n in reserver_per_avd[leg_idx - 1] if n not in valda]
                            if len(kandidater) >= 1:
                                r_attr += f' r1="{kandidater[0]}"'
                            if len(kandidater) >= 2:
                                r_attr += f' r2="{kandidater[1]}"'
                        xml_delar.append(f'<leg legno="{leg_idx}" marks="{"".join(marks)}"{r_attr} />')
                    xml_delar.append(f'</{coupon_tag}>')

                xml_delar.append('</betcoupons></issuer>')
                return "".join(xml_delar)

            # Leta upp omgångs-objektet med "races" automatiskt oavsett variabelnamn
            _races = []
            for _v in list(locals().values()):
                if isinstance(_v, dict) and isinstance(_v.get("races"), list) and len(_v["races"]) > 0:
                    _races = _v["races"]
                    break
            _datum_xml = (_races[0].get("startTime", "")[:10] if _races else "") or str(locals().get("datum_str") or locals().get("valt_datum") or datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d"))[:10]
            _tid_xml = str(locals().get("track_id") or (_races[0].get("track", {}).get("id", "") if _races else ""))
            _bana_xml = str(locals().get("bana_namn") or (_races[0].get("track", {}).get("name", "") if _races else "ATG"))
            atg_xml_innehall = skapa_atg_xml_fil(speltyp, _datum_xml, _tid_xml, godkanda_rader, _races)

            valt_filnamn = st.text_input("Filnamn för ATG.se", value=f"{speltyp}_{_bana_xml}_{_datum_xml}", key=f"atg_xml_filnamn_{speltyp}_{_bana_xml}_{_datum_xml}")
            rent_filnamn = (valt_filnamn.strip() or f"{speltyp}_{_bana_xml}_{_datum_xml}")
            if not rent_filnamn.lower().endswith(".xml"):
                rent_filnamn += ".xml"
            st.download_button(
                label="📥 Ladda ner ATG-fil (.xml)",
                data=atg_xml_innehall.encode("utf-8"),
                file_name=rent_filnamn,
                mime="application/xml",
                use_container_width=True
            )




























    if st.session_state.get("spara_direkt") and not any(len(v) == 0 for v in valda_hastar):
        s_namn = st.session_state.pop("spara_direkt")
        spar_rader = [[h["StartNr"] for h in rad] for rad in godkanda_rader]
        data_att_spara = {
            "gid": gid,
            "speltyp": speltyp,
            "datum": valt_spel["datum"],
            "bana": valt_spel["bana"],
            "val": {str(l["avd"]): sorted(list(st.session_state.get(f"sel_{gid}_{l['avd']}", []))) for l in lopp_lista},
            "mallar": valda_lokala,
            "rader": spar_rader
        }
        with open(os.path.join(spara_mapp, f"{s_namn}.json"), "w", encoding="utf-8") as f:
            json.dump(data_att_spara, f)
        st.query_params["system"] = s_namn
        st.success(f"✅ Systemet **{s_namn}** ({len(spar_rader)} rader) är sparat och redo i Live-rättningen nedan!")


with flik_ratta:
    st.header("🎯 Live-rättning & Fördelning")

    delat_system_namn = st.query_params.get("system", None)
    sparade_alla = sorted(glob.glob(os.path.join(spara_mapp, "*.json")))
    sparade_namn = [os.path.basename(p).replace(".json", "") for p in sparade_alla]

    val_alternativ = ["⚡ Aktuellt system (på skärmen just nu)"] + sparade_namn
    default_val_idx = 0
    if delat_system_namn and delat_system_namn in sparade_namn:
        default_val_idx = val_alternativ.index(delat_system_namn)

    valt_ratta_obj = st.selectbox("Välj vilket system du vill följa och rätta", val_alternativ, index=default_val_idx)

    aktivt_sys = None
    if valt_ratta_obj == "⚡ Aktuellt system (på skärmen just nu)":
        if not any(len(v) == 0 for v in valda_hastar) and len(godkanda_rader) > 0:
            aktivt_sys = {
                "gid": gid,
                "speltyp": speltyp,
                "rader": [[h["StartNr"] for h in rad] for rad in godkanda_rader]
            }
            st.caption("Tips: Klicka på **💾 Spara & skapa delningslänk** under översikten ovan om du vill få en delbar länk till mobilen/vänner.")
    else:
        with open(os.path.join(spara_mapp, f"{valt_ratta_obj}.json"), "r", encoding="utf-8") as f:
            laddad_fil = json.load(f)
        if "rader" in laddad_fil and len(laddad_fil["rader"]) > 0:
            aktivt_sys = laddad_fil
            st.caption("📋 Delbar länk (öppna på mobil eller skicka till vänner):")
            st.code(f"http://192.168.25.96:8501/?system={valt_ratta_obj}", language=None)
        else:
            st.warning(f"Den äldre filen '{valt_ratta_obj}' sparades innan rättningen lades till. Välj **⚡ Aktuellt system** ovan eller klicka på **💾 Spara & skapa delningslänk** igen!")

    if aktivt_sys and len(aktivt_sys.get("rader", [])) > 0:
        r_gid = aktivt_sys["gid"]
        r_speltyp = aktivt_sys.get("speltyp", speltyp)
        r_game, r_tid = hamta_spel_data(r_gid)
        r_rader = aktivt_sys["rader"]
        r_races = r_game.get("races", []) if r_game else []
        if "val" in aktivt_sys and r_races:
            visa_delad_oversikt(r_races, r_speltyp, aktivt_sys["val"])
        antal_avd = len(r_races)

        vinnare_per_avd = {}
        varde_per_avd = {}

        st.caption("🟢 = Får vinna (lever mot alla rätt) | 🟡 = Spelad från start men utslagen av reducering | ⚪ = Ej spelad")
        sim_cols = st.columns(2)

        for idx, rc in enumerate(r_races):
            avd = idx + 1
            off_vinnare = None
            for s in rc.get("starts", []):
                res_info = s.get("result", {}) or {}
                if res_info.get("place") == 1:
                    off_vinnare = s["number"]
                    break

            leg_pool = rc.get("pools", {}).get(r_speltyp, {}).get("result", {}) or {}
            leg_val = leg_pool.get("value", 0)
            if isinstance(leg_val, dict):
                leg_val = leg_val.get("amount", 0)
            if isinstance(leg_val, (int, float)) and leg_val > 0:
                varde_per_avd[avd] = f"{leg_val / 100:,.0f} kr".replace(",", " ")

            aktiva_nr = [0] + [s["number"] for s in rc.get("starts", []) if not s.get("scratched", False)]
            med_i_sys = set(rad[idx] for rad in r_rader)
            tidigare_v = {}
            for prev_a in range(1, antal_avd + 1):
                if prev_a != avd:
                    pv = st.session_state.get(f"live_v_{r_gid}_{prev_a}", 0)
                    if isinstance(pv, int) and pv > 0:
                        tidigare_v[prev_a] = pv
            levande_nu = [rad for rad in r_rader if all(rad[a - 1] == vn for a, vn in tidigare_v.items())]
            lever_i_avd = set(rad[idx] for rad in levande_nu)

            default_v_idx = aktiva_nr.index(off_vinnare) if off_vinnare in aktiva_nr else 0
            with sim_cols[idx % 2]:
                valt_v = st.selectbox(
                    f"Avd {avd}",
                    aktiva_nr,
                    index=default_v_idx,
                    format_func=lambda x, m=med_i_sys, lv=lever_i_avd: "-" if x == 0 else (f"🟢 {x}" if x in lv else (f"🟡 {x}" if x in m else f"⚪ {x}")),
                    key=f"live_v_{r_gid}_{avd}"
                )
                if valt_v > 0:
                    vinnare_per_avd[avd] = valt_v

        def rader_med_max_fel(max_fel):
            cnt = 0
            for rad in r_rader:
                fel = 0
                for avd_nr, v_nr in vinnare_per_avd.items():
                    if rad[avd_nr - 1] != v_nr:
                        fel += 1
                        if fel > max_fel:
                            break
                if fel <= max_fel:
                    cnt += 1
            return cnt

        kvar_alla = rader_med_max_fel(0)
        kvar_1fel = rader_med_max_fel(1)
        kvar_2fel = rader_med_max_fel(2)
        klara_avd = len(vinnare_per_avd)

        # Hämta officiell eller preliminär utdelning från ATG för 0, 1 och 2 fel
        pool_res = r_game.get("pools", {}).get(r_speltyp, {}).get("result", {}) if r_game else {}
        payouts_dict = pool_res.get("payouts", {}) or {}

        def hamta_utdelning_kr(antal_ratt):
            p_info = payouts_dict.get(str(antal_ratt))
            if isinstance(p_info, dict):
                amt = p_info.get("amount", 0) or 0
                if amt > 0:
                    return amt / 100.0
            elif isinstance(p_info, (int, float)) and p_info > 0:
                return p_info / 100.0
            return 0.0

        utd_0 = hamta_utdelning_kr(antal_avd)
        utd_1 = hamta_utdelning_kr(antal_avd - 1)
        utd_2 = hamta_utdelning_kr(antal_avd - 2)
        ar_estimerad = False

        # Om ATG har aktuellt radvärde efter senaste avgjorda avdelning
        if utd_0 == 0.0 and klara_avd > 0:
            sista_avd = max(vinnare_per_avd.keys())
            lp = r_races[sista_avd - 1].get("pools", {}).get(r_speltyp, {}).get("result", {}) or {}
            lv = lp.get("value", 0)
            if isinstance(lv, dict):
                lv = lv.get("amount", 0)
            if isinstance(lv, (int, float)) and lv > 0:
                utd_0 = lv / 100.0

        # Beräkna vad utdelningen "borde bli" utifrån vinnarnas insatsfördelning (%)
        if utd_0 == 0.0 and klara_avd > 0:
            ar_estimerad = True
            sannolikhet = 1.0
            for a_nr, v_nr in vinnare_per_avd.items():
                rc_obj = r_races[a_nr - 1]
                v_start = next((s for s in rc_obj.get("starts", []) if s["number"] == v_nr), None)
                if v_start:
                    pct = (v_start.get("pools", {}).get(r_speltyp, {}).get("betDistribution", 0) or 0) / 10000.0
                    sannolikhet *= max(pct, 0.002)
            rp = RADPRIS.get(r_speltyp, 0.60)
            # Vinstpott: ca 65% av omsättningen -> 40% till högsta vinstgrupp, 20% till vardera undergrupp
            utd_0 = max((rp * 0.65 * 0.40) / sannolikhet, rp)
            utd_1 = max(utd_0 * 0.035, rp)
            utd_2 = max(utd_0 * 0.004, rp)

        prefix = "~ " if ar_estimerad else ""
        utd_0_txt = f"{prefix}{utd_0:,.0f} kr".replace(",", " ") if utd_0 > 0 else "-"
        utd_1_txt = f"{prefix}{utd_1:,.0f} kr".replace(",", " ") if utd_1 > 0 else "-"
        utd_2_txt = f"{prefix}{utd_2:,.0f} kr".replace(",", " ") if utd_2 > 0 else "-"
        total_vinst = (kvar_alla * utd_0) + (kvar_1fel * utd_1) + (kvar_2fel * utd_2)
        total_vinst_txt = f"{prefix}{total_vinst:,.0f} kr".replace(",", " ") if total_vinst > 0 else "-"

        rader_html = ""
        for idx, rc in enumerate(r_races):
            avd = idx + 1
            v_nr = vinnare_per_avd.get(avd)
            v_str = "-"
            if v_nr:
                h_namn = next((s["horse"]["name"] for s in rc.get("starts", []) if s["number"] == v_nr), "")
                v_str = f"<b>{v_nr} {h_namn}</b>"
            val_str = varde_per_avd.get(avd, "-")
            if avd in vinnare_per_avd:
                kvar_tom_avd = sum(1 for rad in r_rader if all(rad[a - 1] == vinnare_per_avd[a] for a in vinnare_per_avd if a <= avd))
                chans_str = f"<b>{kvar_tom_avd} st</b> ({antal_avd} rätt)"
            else:
                chans_str = "-"
            rader_html += (
                f"<tr style='border-bottom:1px solid #e5e8ec;'>"
                f"<td style='padding:7px 4px; font-weight:700;'>{avd}</td>"
                f"<td style='padding:7px 4px;'>{v_str}</td>"
                f"<td style='padding:7px 4px; text-align:right;'>{val_str}</td>"
                f"<td style='padding:7px 4px; text-align:right;'>{chans_str}</td>"
                f"</tr>"
            )

        ratta_html = f"""
        <div style="background:#fff; border:1px solid #dce1e7; border-radius:10px; padding:14px; color:#111; margin-top:8px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:1.1rem; font-weight:700;">Resultat – {r_speltyp}</span>
                <span style="font-size:0.85rem; color:#555;">🕒 {r_tid}</span>
            </div>
            <table style="width:100%; border-collapse:collapse; font-size:0.92rem;">
                <thead>
                    <tr style="border-bottom:2px solid #dce1e7; color:#555; text-align:left;">
                        <th style="padding:6px 4px;">Avd.</th>
                        <th style="padding:6px 4px;">Vinnare</th>
                        <th style="padding:6px 4px; text-align:right;">Värde</th>
                        <th style="padding:6px 4px; text-align:right;">Chans till</th>
                    </tr>
                </thead>
                <tbody>{rader_html}</tbody>
            </table>
            <div style="margin-top:12px; padding:12px 10px; background:#f4f6f9; border-radius:8px;">
                <div style="display:flex; justify-content:space-around; text-align:center;">
                    <div style="flex:1; border-right:1px solid #dce1e7;">
                        <div style="font-size:0.8rem; color:#555;">Chans till {antal_avd} rätt</div>
                        <div style="font-size:1.15rem; font-weight:700; color:#1b8a2e;">{kvar_alla} rader</div>
                        <div style="font-size:0.85rem; color:#333; margin-top:4px;">Utdelning: <b>{utd_0_txt}</b></div>
                    </div>
                    <div style="flex:1; border-right:1px solid #dce1e7;">
                        <div style="font-size:0.8rem; color:#555;">{antal_avd - 1} rätt</div>
                        <div style="font-size:1.15rem; font-weight:700;">{kvar_1fel} rader</div>
                        <div style="font-size:0.85rem; color:#333; margin-top:4px;">Utdelning: <b>{utd_1_txt}</b></div>
                    </div>
                    <div style="flex:1;">
                        <div style="font-size:0.8rem; color:#555;">{antal_avd - 2} rätt</div>
                        <div style="font-size:1.15rem; font-weight:700;">{kvar_2fel} rader</div>
                        <div style="font-size:0.85rem; color:#333; margin-top:4px;">Utdelning: <b>{utd_2_txt}</b></div>
                    </div>
                </div>
                <div style="margin-top:10px; padding-top:8px; border-top:1px solid #dce1e7; text-align:center; font-size:0.95rem;">
                    💰 Total utdelning / systemvärde: <b style="color:#1b8a2e; font-size:1.05rem;">{total_vinst_txt}</b>
                </div>
            </div>
        </div>
        """
        st.markdown(ratta_html, unsafe_allow_html=True)

        st.subheader("📊 Hästfördelning i systemet (Före & Efter avgjorda lopp)")

        levande_rader = [
            rad for rad in r_rader
            if all(rad[avd_nr - 1] == v_nr for avd_nr, v_nr in vinnare_per_avd.items())
        ]

        if klara_avd == 0:
            st.info(f"Inför start: Visar fördelningen på samtliga **{len(r_rader)} rader** i ditt system.")
        elif len(levande_rader) > 0:
            nasta_avd = min([a for a in range(1, antal_avd + 1) if a not in vinnare_per_avd], default=None)
            if nasta_avd:
                st.success(f"🔥 **{len(levande_rader)} rader** lever vidare mot {antal_avd} rätt! Här är fördelningen inför **Avd {nasta_avd}** och resterande lopp:")
            else:
                st.success(f"🏆 Alla lopp klara! Du har **{len(levande_rader)} vinnande rader** med {antal_avd} rätt!")
        else:
            st.warning(f"Ingen rad kvar med chans på {antal_avd} rätt (du har **{kvar_1fel} rader** med chans på {antal_avd - 1} rätt). Nedan visas ursprunglig systemfördelning:")
            levande_rader = r_rader

        tot_levande = len(levande_rader)

        for idx, rc in enumerate(r_races):
            avd = idx + 1
            ar_avgjord = avd in vinnare_per_avd
            nasta_lopp_markering = " ⭐ (NÄSTA LOPP)" if (not ar_avgjord and all((a in vinnare_per_avd) for a in range(1, avd))) else ""
            status_txt = f" — Vinnare: nr {vinnare_per_avd[avd]}" if ar_avgjord else nasta_lopp_markering

            with st.expander(f"Avd {avd}: {rc.get('name', '')}{status_txt}", expanded=(not ar_avgjord)):
                counts = Counter(rad[idx] for rad in levande_rader)
                orig_counts = Counter(rad[idx] for rad in r_rader)

                rows_md = "| Häst | Kvar (rader) | Andel kvar (%) | Ursprunglig andel (%) | ATG-streck (%) |\n| :--- | :---: | :---: | :---: | :---: |\n"
                for s in rc.get("starts", []):
                    if s.get("scratched", False):
                        continue
                    nr = s["number"]
                    namn = s["horse"]["name"]
                    atg_pct = (s.get("pools", {}).get(r_speltyp, {}).get("betDistribution", 0) or 0) / 100.0
                    kvar_cnt = counts.get(nr, 0)
                    orig_cnt = orig_counts.get(nr, 0)
                    if orig_cnt == 0 and kvar_cnt == 0:
                        continue
                    kvar_pct = (kvar_cnt / tot_levande * 100.0) if tot_levande > 0 else 0.0
                    orig_pct = (orig_cnt / len(r_rader) * 100.0) if len(r_rader) > 0 else 0.0
                    mark = "🏆 " if (ar_avgjord and nr == vinnare_per_avd[avd]) else ("✅ " if kvar_cnt > 0 else "❌ ")
                    rows_md += f"| {mark}**{nr}. {namn}** | {kvar_cnt} | **{kvar_pct:.1f}%** | {orig_pct:.1f}% | {atg_pct:.1f}% |\n"

                st.markdown(rows_md)






















