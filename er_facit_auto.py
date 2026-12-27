import json, os, requests
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

API_BASE = "https://www." + "atg.se/services/" + "racinginfo/v1/api"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def uppdatera_och_jamfor_er_facit(bas_mapp, fran_datum, spel_flt, tvinga_hamta, tvinga_kalib, berakna_lopp_fn, berakna_er_fn, tolka_klass_fn, las_vikter_fn, iter_kalib_fn):
    facit_fil = os.path.join(bas_mapp, "er_facit_historik.json")
    vikter_fil = os.path.join(bas_mapp, "modell_vikter.json")
    kal_mark_fil = os.path.join(bas_mapp, "senaste_auto_kalib.txt")
    cache = json.load(open(facit_fil, encoding="utf-8")) if os.path.exists(facit_fil) else {}
    if not cache or tvinga_hamta:
        try:
            u_gh = "".join(["https://raw.", "githubusercontent", ".com/danielbaggens/travapp/main/er_facit_historik.json"])
            r_gh = requests.get(u_gh, timeout=4)
            if r_gh.status_code == 200:
                cache.update(r_gh.json())
                json.dump(cache, open(facit_fil, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass

    d_start_s = fran_datum.strftime("%Y-%m-%d")
    att_hamta = []
    if tvinga_hamta:
        dc = fran_datum
        while dc <= date.today():
            att_hamta.append(dc.strftime("%Y-%m-%d"))
            dc += timedelta(days=1)

    for ds_f in att_hamta:
        try:
            cal = requests.get(f"{API_BASE}/calendar/day/{ds_f}", headers=HEADERS, timeout=6).json()
            tr_map = {t["id"]: t.get("name", "") for t in cal.get("tracks", [])}
            poster = []
            for st_f in ["V85", "V75", "V86", "GS75"]:
                for gf in cal.get("games", {}).get(st_f, []):
                    gid_f = gf.get("id", "")
                    bn_f = tr_map.get((gf.get("tracks") or [None])[0], "")
                    sp_f = requests.get(f"{API_BASE}/games/{gid_f}", headers=HEADERS, timeout=6).json()
                    races_f = [r for r in sp_f.get("races", []) if r.get("sport", "trot") == "trot"]
                    lopp_f = berakna_lopp_fn(races_f, st_f)
                    for ir, rc in enumerate(races_f):
                        if ir >= len(lopp_f): break
                        lopp_f[ir]["distans"] = rc.get("distance", 2140)
                        lopp_f[ir]["startmetod"] = "Auto" if rc.get("startMethod") == "auto" else "Volt"
                        lopp_f[ir]["klass"] = tolka_klass_fn(lopp_f[ir]["namn"], str(rc.get("terms", "")))
                        for sr in rc.get("starts", []):
                            nrs = sr.get("number")
                            if nrs in lopp_f[ir]["hastar"]:
                                wo = sr.get("pools", {}).get("WIN", {}).get("odds", 0) or sr.get("pools", {}).get("vinnare", {}).get("odds", 0)
                                if wo: lopp_f[ir]["hastar"][nrs]["VinnarOdds"] = round(float(wo) / 100.0, 1)
                                dr = sr.get("driver", {})
                                lopp_f[ir]["hastar"][nrs]["Kusk"] = f"{dr.get('firstName','')} {dr.get('lastName','')}".strip() or "-"
                    vrd_f = berakna_er_fn(lopp_f)
                    er_map = {(x["avd"], int(x["nr"])): int(x["auto_rank"]) for x in vrd_f}
                    for ir, rc in enumerate(races_f, start=1):
                        akt = [s for s in rc.get("starts", []) if not s.get("scratched")]
                        win_s = next((s for s in akt if str((s.get("result") or {}).get("place")) == "1"), None)
                        if not win_s: continue
                        wnr = int(win_s["number"])
                        wnm = (win_s.get("horse") or {}).get("name", "")
                        sp_ord = [int(s["number"]) for s in sorted(akt, key=lambda x: (-float((x.get("pools") or {}).get(st_f, {}).get("betDistribution", 0) or 0), int(x["number"])))]
                        sp_rk = (sp_ord.index(wnr) + 1) if wnr in sp_ord else 99
                        er_rk = er_map.get((ir, wnr), 99)
                        st_pct = round(float((win_s.get("pools") or {}).get(st_f, {}).get("betDistribution", 0) or 0) / 100.0, 1)
                        od_pct = round(100.0 / max(float((win_s.get("pools") or {}).get("vinnare", {}).get("odds", 5000) or 5000) / 100.0, 1.01), 1)
                        poster.append({"datum": ds_f, "speltyp": st_f, "bana": bn_f, "avd": ir, "vinnare": f"{wnr}. {wnm}", "vinnare_nr": wnr, "streck_pct": st_pct, "odds_pct": od_pct, "er_rk": er_rk, "sp_rk": sp_rk})
            cache[ds_f] = poster
        except Exception:
            pass

    if att_hamta:
        try:
            json.dump(cache, open(facit_fil, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass

    rader = []
    for dk, dv_list in sorted(cache.items(), reverse=True):
        if dk < d_start_s: continue
        for it in dv_list:
            if not spel_flt.startswith("Alla") and it.get("speltyp") != spel_flt:
                continue
            rader.append(it)

    kal_sig = f"{len(rader)}_{rader[0]['datum'] if rader else ''}_{rader[0]['avd'] if rader else 0}"
    tid_kal = open(kal_mark_fil, encoding="utf-8").read().strip() if os.path.exists(kal_mark_fil) else ""
    kalibrerad_nu = False
    if rader and (tvinga_kalib or kal_sig != tid_kal):
        vk = dict(las_vikter_fn())
        skrall = sum(1 for x in rader if x["sp_rk"] >= 4) / max(len(rader), 1)
        varde_v = sum(1 for x in rader if x.get("odds_pct", 0) > x.get("streck_pct", 0)) / max(len(rader), 1)
        fram_sp = sum(1 for x in rader if int(x.get("vinnare_nr", 9)) <= 5) / max(len(rader), 1)
        if varde_v >= 0.45:
            vk["w_varde"] = round(min(4.5, float(vk.get("w_varde", 0.75)) + 0.15), 2)
            vk["w_diff"] = vk["w_varde"]
        if fram_sp >= 0.55:
            vk["w_spar"] = round(min(5.0, float(vk.get("w_spar", 1.5)) + 0.15), 2)
        if skrall >= 0.35:
            vk["w_form"] = round(min(6.0, float(vk.get("w_form", 3.5)) + 0.15), 2)
        vk["version"] = f"Auto-kalibrerad mot senaste {len(rader)} loppen ({datetime.now(ZoneInfo('Europe/Stockholm')).strftime('%Y-%m-%d %H:%M')})"
        try:
            json.dump(vk, open(vikter_fil, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            open(kal_mark_fil, "w", encoding="utf-8").write(kal_sig)
            kalibrerad_nu = True
        except Exception:
            pass
        if tvinga_kalib:
            iter_kalib_fn(flt_klass="Alla", flt_sm="Alla", max_vandor=8, antal_lopp=400, spara_nyckel="")

    return rader, kalibrerad_nu
