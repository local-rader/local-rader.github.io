"""새 공공데이터 → 화면·AI용 요약 newdata-summary.json
  python newdata_summary.py
- 인구이동: 행정동 단위 그대로(법정동으로 나누지 않음). 최근 12달 들어옴·나감·순이동, 월별 순이동, 연령별 순이동, 어디서 왔나/어디로 갔나.
- 일반음식점: 법정동 분석권역(84곳) 단위. 영업 중인 곳, 최근 12달 새로 연 곳·닫은 곳, 도시 전체 월별 개업·폐업.
- 도시개발사업·녹지: 청주·충주 자료가 있을 때만 목록. 없으면 '자료 없음'.
- 도로명별 인구: 실험 결과 요약만(화면에 안 씀).
자료가 없거나 부족한 항목은 비워 둔다. 지어내지 않는다.
"""
import json
import math
import os
import re
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))


def load(p, d=None):
    try:
        return json.load(open(os.path.join(HERE, p), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def norm(s):
    return re.sub(r"[·\s]", "", s or "")


def ym_add(ym, k):
    y, m = int(ym[:4]), int(ym[4:]) + k
    while m <= 0:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return f"{y:04d}{m:02d}"


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


def migration_summary():
    M = load("migration.json")
    if not M or not M.get("units"):
        return {"status": "자료 없음"}
    LV = load("livable-score.json", {"units": []})
    import life
    hj = {}
    for u in LV["units"]:
        hj[(u["city"], norm(u["name"]))] = u["name"]
    ms = sorted({m for u in M["units"].values() for m in u["m"]})
    last = ms[-1]
    win = [ym_add(last, -k) for k in range(12)]
    # 검증: 12달 × 5개 구·시 × 들어옴/나감이 모두 받아졌을 때만 화면에 낸다
    regs = ["4311100000", "4311200000", "4311300000", "4311400000", "4313000000"]
    need = [f"{r}|{m}|{d}" for r in regs for m in win for d in ("in", "out")]
    have = sum(1 for k in need if k in (M.get("done") or {}))
    if have < len(need):
        return {"status": f"수집 중 ({have}/{len(need)})", "window": [win[-1], win[0]]}
    out, unmatched = {}, []
    for code, u in M["units"].items():
        nm = life.MERGE_CJ.get(u["name"], u["name"]) if u["city"] == "충주" else u["name"]
        key = hj.get((u["city"], norm(nm)))
        if not key:
            unmatched.append(u["city"] + " " + u["name"])
            continue
        r = out.setdefault(key, {"city": u["city"], "in": 0, "out": 0, "months": {}, "age_net": [0] * 8, "scope_in": [0] * 4, "scope_out": [0] * 4, "from": {}, "to": {}, "codes": []})
        r["codes"].append(code)
        for m, mm in u["m"].items():
            i, o = mm.get("i"), mm.get("o")
            mv = r["months"].setdefault(m, [0, 0])
            if i:
                mv[0] += i[0]
            if o:
                mv[1] += o[0]
            if m in win:
                if i:
                    r["in"] += i[0]
                    r["age_net"] = [a + b for a, b in zip(r["age_net"], i[1])]
                    r["scope_in"] = [a + b for a, b in zip(r["scope_in"], i[2])]
                    for k, v in i[3].items():
                        r["from"][k] = r["from"].get(k, 0) + v
                if o:
                    r["out"] += o[0]
                    r["age_net"] = [a - b for a, b in zip(r["age_net"], o[1])]
                    r["scope_out"] = [a + b for a, b in zip(r["scope_out"], o[2])]
                    for k, v in o[3].items():
                        r["to"][k] = r["to"].get(k, 0) + v
    full = len([m for m in win if m in ms])
    for r in out.values():
        r["net"] = r["in"] - r["out"]
        r["from"] = sorted(r["from"].items(), key=lambda x: -x[1])[:5]
        r["to"] = sorted(r["to"].items(), key=lambda x: -x[1])[:5]
        r["months"] = {m: v for m, v in sorted(r["months"].items())}
    return {"status": "ok", "window": [win[-1], win[0]], "months_have": [ms[0], ms[-1]], "unit": "행정동",
            "ages": ["0~9세", "10대", "20대", "30대", "40대", "50대", "60대", "70세 이상"],
            "scope": ["같은 구 안", "같은 시 다른 구", "충북 다른 시군", "다른 시도"], "units": out, "unmatched": unmatched,
            "note": "주민등록 전입신고 기준. 같은 구 안 동끼리 옮긴 것도 포함. 청주 4개 구 사이 이동은 '같은 시 다른 구'."}


def bj_index():
    L = load("life-all-bj.json", {"units": []})
    idx = {}
    for u in L["units"]:
        city = "충주" if u.get("gu") == "충주시" else "청주"
        for mname in (u.get("members") or [u["name"]]):
            idx[(city, mname)] = u["name"]
            idx[(city, re.sub(r"\(.*?\)", "", mname))] = u["name"]
    return idx


def restaurant_summary():
    R = load("restaurants.json")
    if not R or not R.get("rows"):
        return {"status": "자료 없음"}
    idx = bj_index()
    today = date.today()
    t12 = f"{today.year - 1:04d}{today.month:02d}01"
    units, miss, city_m = {}, {}, {}
    for city, gu, place, status, kind, op, cl, lat, lng, area in R["rows"]:
        p = (place or "").split()[0] if place else ""
        u = idx.get((city, p))
        if not u:
            miss[city + " " + (p or "?")] = miss.get(city + " " + (p or "?"), 0) + 1
            continue
        r = units.setdefault(u, {"city": city, "open_now": 0, "opened12": 0, "closed12": 0, "kinds": {}})
        is_open = status in ("영업/정상", "영업") or (status and "영업" in status and "폐업" not in status)
        if is_open:
            r["open_now"] += 1
            r["kinds"][kind or "기타"] = r["kinds"].get(kind or "기타", 0) + 1
        if op and op >= t12:
            r["opened12"] += 1
        if cl and cl >= t12:
            r["closed12"] += 1
        for d_, k in ((op, 0), (cl, 1)):
            if d_ and d_[:6] >= f"{today.year - 3:04d}01":
                cm = city_m.setdefault(city, {}).setdefault(d_[:6], [0, 0])
                cm[k] += 1
    for r in units.values():
        r["kinds"] = sorted(r["kinds"].items(), key=lambda x: -x[1])[:5]
    tot = len(R["rows"])
    if R["meta"].get("partial"):
        return {"status": "수집 중"}
    return {"status": "ok", "updated": R["meta"].get("updated"), "units": units, "city_monthly": {c: dict(sorted(v.items())) for c, v in city_m.items()},
            "matched_share": round(1 - sum(miss.values()) / tot, 3) if tot else None, "unmatched_top": sorted(miss.items(), key=lambda x: -x[1])[:10],
            "window_from": t12, "note": "일반음식점 인허가 자료만. 휴게음식점(카페 일부)·다른 업종은 없음. 전체 상권 변화가 아님.",
            "coord_check": R["meta"].get("coord_check")}


def permits_near(lat, lng):
    """최근 12달 건축 인허가(사이트 개발지도 자료) 중 사업 대표 지점 1㎞ 안 건수 — 같은 사업의 건물이 인허가 자료에도 잡히는지 보는 참고값"""
    global _PERM
    if "_PERM" not in globals():
        _PERM = []
        from datetime import timedelta
        y0 = (date.today() - timedelta(days=365)).strftime("%Y%m%d")
        for f in ("data.js", "chungju/data.js"):
            try:
                t = open(os.path.join(HERE, f), encoding="utf-8").read()
                J = json.loads(t[t.index("{"):t.rstrip().rstrip(";").rindex("}") + 1])
            except (OSError, ValueError):
                continue
            Fd = J["fields"]
            for row in J["rows"]:
                r = dict(zip(Fd, row))
                if r.get("lat") and r.get("lng") and str(r.get("pms") or "").replace("-", "") >= y0:
                    try:
                        _PERM.append((float(r["lat"]), float(r["lng"])))
                    except (TypeError, ValueError):
                        pass
    return sum(1 for a, b in _PERM if km(lat, lng, a, b) <= 1.0) if _PERM else None


def dev_summary():
    U = load("urban-dev.json")
    if not U:
        return {"status": "자료 없음"}
    rows = U.get("rows") or []
    if not rows:
        return {"status": "청주·충주 자료 없음", "sido_counts": U["meta"].get("sido_counts"), "received": U["meta"].get("received")}
    F = [load("fit.json", {"apts": []}), load("chungju/fit.json", {"apts": []})]
    apts = [a for f in F for a in f["apts"]]
    out = []
    for it in rows:
        try:
            lat, lng = float(it.get("lat") or 0), float(it.get("lot") or 0)
        except ValueError:
            lat = lng = 0
        near = [a for a in apts if lat and a[4] and km(lat, lng, a[4], a[5]) <= 1.0] if lat else []
        num = lambda v: (float(v) if str(v or "").replace(".", "", 1).isdigit() else None)
        out.append({"name": it.get("bizNm") or "", "city": it.get("_city"), "addr": it.get("lctnLotnoAddr") or it.get("lctnRoadNmAddr") or "",
                    "lat": lat or None, "lng": lng or None, "start": (it.get("bizBgngYm") or "").replace("-", ""), "end": (it.get("bizEndYm") or "").replace("-", ""),
                    "area": num(it.get("bzar")), "hh": num(it.get("actcHhCnt")), "way": it.get("bizMthSeNm") or "", "operator": it.get("bizDvlrNm") or "",
                    "asof": it.get("dataCrtrYmd") or "", "apts1km": len(near), "permits1km12": permits_near(lat, lng) if lat else None})
    near = {}   # 동네(법정동 분석권역) 중심에서 3㎞ 안 사업 — AI·화면이 '주변'이라고 말할 때 이 목록만 씀
    for f in F:
        for u in f.get("units", []):
            c = u.get("c")
            if not c:
                continue
            L = sorted((round(km(c[0], c[1], r["lat"], r["lng"]), 1), r["name"]) for r in out if r["lat"])
            L = [[n, d] for d, n in L if d <= 3.0]
            if L:
                near[u["n"]] = L
    return {"status": "ok", "rows": out, "near3km": near, "updated": U["meta"].get("updated"),
            "note": "사업 시작·종료 연월은 자료 그대로. 착공·준공 등 실제 단계는 이 자료로 판단하지 않음."}


def green_summary():
    G = load("green.json")
    if not G:
        return {"status": "자료 없음"}
    rows = G.get("rows") or []
    kinds = {}
    for r in rows:
        k = (r.get("_city"), r.get("grnzKndNm") or "")
        a = kinds.setdefault(k, [0, 0.0])
        a[0] += 1
        try:
            a[1] += float(r.get("area") or 0)
        except ValueError:
            pass
    return {"status": "ok" if rows else "청주·충주 자료 없음", "n": len(rows), "received": G["meta"].get("received"),
            "by_city_kind": [[c, k, n, round(a)] for (c, k), (n, a) in sorted(kinds.items())],
            "note": "완충녹지·경관녹지·연결녹지는 도로·시설 사이 띠 모양 녹지가 대부분이라 주민이 쓰는 공원과 다름. 충주는 등록 자료 없음. 환경 점수에는 넣지 않음."}


def road_summary():
    R = load("roadpop.json")
    if not R:
        return {"status": "자료 없음"}
    return {"status": "실험", "ym": R["meta"].get("ym"), "stats": R["meta"].get("stats"), "note": "생활권·지수에 쓰지 않음"}


def main():
    out = {"meta": {"updated": date.today().isoformat(), "note": "새 공공데이터 요약(화면·AI용). 원자료: migration.json, restaurants.json, urban-dev.json, green.json, roadpop.json"},
           "migration": migration_summary(), "restaurants": restaurant_summary(), "urban_dev": dev_summary(), "green": green_summary(), "roadpop": road_summary()}
    json.dump(out, open(os.path.join(HERE, "newdata-summary.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for k in ("migration", "restaurants", "urban_dev", "green", "roadpop"):
        v = out[k]
        print(k, v.get("status"), {kk: (len(vv) if isinstance(vv, (dict, list)) else vv) for kk, vv in v.items() if kk in ("units", "rows", "matched_share", "unmatched", "n", "window")})


if __name__ == "__main__":
    main()
