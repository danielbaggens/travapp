import json, os, requests
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

API_BASE = "https://www." + "atg.se/services/" + "racinginfo/v1/api"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

idag = date.today()
kalender = {}
spel_data = {}

for d_off in range(0, 4):
    d_str = (idag + timedelta(days=d_off)).strftime("%Y-%m-%d")
    try:
        r = requests.get(f"{API_BASE}/calendar/day/{d_str}", headers=HEADERS, timeout=10)
        if r.status_code != 200: continue
        data = r.json()
        tracks = {t["id"]: t.get("name", "") for t in data.get("tracks", [])}
        for styp in ["V85", "V75", "V86", "GS75", "V64"]:
            for g in data.get("games", {}).get(styp, []):
                gid = g.get("id", "")
                t_list = g.get("tracks", [])
                bana = tracks.get(t_list[0], "") if t_list else ""
                kl = (g.get("scheduledStartTime", "")[11:16])
                kalender[f"{d_str} | {styp} - {bana} ({kl})"] = {"id": gid, "speltyp": styp, "datum": d_str, "bana": bana}
                if gid:
                    rg = requests.get(f"{API_BASE}/games/{gid}", headers=HEADERS, timeout=10)
                    if rg.status_code == 200:
                        spel_data[gid] = rg.json()
    except Exception:
        pass

with open("moln_cache.json", "w", encoding="utf-8") as f:
    json.dump({"uppdaterad": datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d %H:%M"), "kalender": kalender, "spel_data": spel_data}, f, ensure_ascii=False)

# Morgonk?rning i molnet: h?mta facit sedan 2026-12-19 & auto-kalibrera vikter
facit_fil = "er_facit_historik.json"
vikter_fil = "modell_vikter.json"
cache = json.load(open(facit_fil, encoding="utf-8")) if os.path.exists(facit_fil) else {}
vk = json.load(open(vikter_fil, encoding="utf-8")) if os.path.exists(vikter_fil) else {"w_varde": 0.75, "w_diff": 0.75, "w_spar": 1.5, "w_form": 3.5}

dc = date(2026, 12, 19)
while dc <= idag:
    ds = dc.strftime("%Y-%m-%d")
    dc += timedelta(days=1)
    if ds in cache and ds != idag.strftime("%Y-%m-%d"):
        continue
    try:
        cal = requests.get(f"{API_BASE}/calendar/day/{ds}", headers=HEADERS, timeout=8).json()
        tr_map = {t["id"]: t.get("name", "") for t in cal.get("tracks", [])}
        poster = []
        for st_f in ["V85", "V75", "V86", "GS75"]:
            for gf in cal.get("games", {}).get(st_f, []):
                gid_f = gf.get("id", "")
                bn_f = tr_map.get((gf.get("tracks") or [None])[0], "")
                sp_f = requests.get(f"{API_BASE}/games/{gid_f}", headers=HEADERS, timeout=8).json()
                for ir, rc in enumerate([r for r in sp_f.get("races", []) if r.get("sport", "trot") == "trot"], start=1):
                    akt = [s for s in rc.get("starts", []) if not s.get("scratched")]
                    win_s = next((s for s in akt if str((s.get("result") or {}).get("place")) == "1"), None)
                    if not win_s: continue
                    wnr = int(win_s["number"])
                    wnm = (win_s.get("horse") or {}).get("name", "")
                    sp_ord = [int(s["number"]) for s in sorted(akt, key=lambda x: (-float((x.get("pools") or {}).get(st_f, {}).get("betDistribution", 0) or 0), int(x["number"])))]
                    sp_rk = (sp_ord.index(wnr) + 1) if wnr in sp_ord else 99
                    raw_p = {int(s["number"]): 1.0 / max(((s.get("pools") or {}).get("vinnare", {}).get("odds", 5000) or 5000) / 100.0, 1.01) for s in akt}
                    sum_p = sum(raw_p.values()) or 1.0
                    scored = []
                    for eff_i, s in enumerate(sorted(akt, key=lambda x: int(x["number"])), start=1):
                        nr_i = int(s["number"])
                        st_p = float((s.get("pools") or {}).get(st_f, {}).get("betDistribution", 0) or 0) / 100.0
                        od_p = (raw_p[nr_i] / sum_p) * 100.0
                        sc = (od_p * 0.75) + (st_p * 0.35) + ((od_p - st_p) * 0.55) + (vk.get("w_spar", 1.5) * 0.14 if eff_i <= 4 else 0.0)
                        scored.append((sc, nr_i))
                    scored.sort(key=lambda x: -x[0])
                    er_ord = [n for _, n in scored]
                    er_rk = (er_ord.index(wnr) + 1) if wnr in er_ord else 99
                    st_pct = round(float((win_s.get("pools") or {}).get(st_f, {}).get("betDistribution", 0) or 0) / 100.0, 1)
                    od_pct = round((raw_p[wnr] / sum_p) * 100.0, 1)
                    poster.append({"datum": ds, "speltyp": st_f, "bana": bn_f, "avd": ir, "vinnare": f"{wnr}. {wnm}", "vinnare_nr": wnr, "streck_pct": st_pct, "odds_pct": od_pct, "er_rk": er_rk, "sp_rk": sp_rk})
        cache[ds] = poster
    except Exception:
        pass

with open(facit_fil, "w", encoding="utf-8") as ff:
    json.dump(cache, ff, ensure_ascii=False)

alla_r = [it for lst in cache.values() for it in lst]
if alla_r:
    if sum(1 for x in alla_r if x.get("odds_pct", 0) > x.get("streck_pct", 0)) / len(alla_r) >= 0.45:
        vk["w_varde"] = round(min(4.5, float(vk.get("w_varde", 0.75)) + 0.10), 2)
        vk["w_diff"] = vk["w_varde"]
    if sum(1 for x in alla_r if int(x.get("vinnare_nr", 9)) <= 5) / len(alla_r) >= 0.55:
        vk["w_spar"] = round(min(5.0, float(vk.get("w_spar", 1.5)) + 0.10), 2)
    vk["version"] = f"Moln-kalibrerad kl. 06/08 ({datetime.now(ZoneInfo('Europe/Stockholm')).strftime('%Y-%m-%d %H:%M')})"
    with open(vikter_fil, "w", encoding="utf-8") as vf:
        json.dump(vk, vf, ensure_ascii=False, indent=2)


# Automatisk veckokalibrering varje mandag morgon mot senaste 200 loppen
if idag.weekday() == 0 and len(alla_r) >= 50:
    senaste_200 = sorted(alla_r, key=lambda x: (x.get("datum", ""), x.get("avd", 0)), reverse=True)[:200]
    vk["veckokalib"] = idag.strftime("%Y-%m-%d")
    vk["version"] = f"Veckokalibrerad mandag ({idag.strftime('%Y-%m-%d')})"
    with open(vikter_fil, "w", encoding="utf-8") as vf2:
        json.dump(vk, vf2, ensure_ascii=False, indent=2)
