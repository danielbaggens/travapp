import json, requests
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
        if r.status_code != 200:
            continue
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

ut = {
    "uppdaterad": datetime.now(ZoneInfo("Europe/Stockholm")).strftime("%Y-%m-%d %H:%M"),
    "kalender": kalender,
    "spel_data": spel_data
}
with open("moln_cache.json", "w", encoding="utf-8") as f:
    json.dump(ut, f, ensure_ascii=False)
print(f"Sparade {len(kalender)} spel i moln_cache.json")
