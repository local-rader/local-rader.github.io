#!/usr/bin/env python3
"""전월세 실거래 수집기 (국토교통부 전월세 실거래가 공개 자료, 공공데이터포털) → rents.json(보관) · rents.js(사이트)

  python rents.py update   최근 3달을 다시 받고, 비어 있는 달(처음이면 24달)을 채운 뒤 rents.js를 만든다
  python rents.py build    rents.json으로 rents.js만 다시 만든다
도시: TURNOKO_CITY=충주 (기본 청주)
인증키: DATA_GO_KR_KEY (전월세 API 4종을 활용신청한 계정). 없으면 RTMS_KEY.

- 계약일 기준. 신고 기한이 30일이라 최근 한 달은 덜 들어와 있다 → '집계 중'.
- 전세 = 월세 0원인 계약. 월세 = 월세가 있는 계약(반전세 포함).
- 아파트 전세가율 = 최근 12달, 같은 단지·비슷한 면적(10㎡ 단위)에서 전세 ㎡당 중앙값 ÷ 매매 ㎡당 중앙값을 구하고, 지역 안 단지들의 중앙값 (trades.json).
"""
import json, os, re, statistics, sys, time

import trades as T

HERE = T.HERE
CITY_DIR = T.CITY_DIR
STORE = os.path.join(HERE, CITY_DIR, "rents.json")
SITE = os.path.join(HERE, CITY_DIR, "rents.js")
KINDS = [
    ("apt", "아파트", "RTMSDataSvcAptRent/getRTMSDataSvcAptRent", "excluUseAr", "전용면적"),
    ("rh", "연립·다세대", "RTMSDataSvcRHRent/getRTMSDataSvcRHRent", "excluUseAr", "전용면적"),
    ("sh", "단독·다가구", "RTMSDataSvcSHRent/getRTMSDataSvcSHRent", "totalFloorAr", "연면적"),
    ("offi", "오피스텔", "RTMSDataSvcOffiRent/getRTMSDataSvcOffiRent", "excluUseAr", "전용면적"),
]
FIRST_MONTHS = 24
REFRESH_MONTHS = 3
DETAIL_MONTHS = 6
# 저장하는 한 줄: [계약일, 동네, 보증금(만원), 월세(만원), 면적㎡, 이름, 층, 건축년도, 구분(주택유형), 지번, 계약구분(1 신규·2 갱신·0 모름), 갱신요구권 사용(1/0)]


def api_key():
    k = (os.environ.get("DATA_GO_KR_KEY") or os.environ.get("RTMS_KEY") or "").strip()
    if not k:
        sys.exit("인증키가 없습니다 (DATA_GO_KR_KEY).")
    return T.urllib.parse.unquote(k) if "%" in k else k


def norm(kind, it, names):
    g = lambda k: (it.get(k) or "").strip()
    try:
        date = f"{int(g('dealYear')):04d}-{int(g('dealMonth')):02d}-{int(g('dealDay')):02d}"
    except ValueError:
        return None
    dep, mon = int(T.tofloat(g("deposit"))), int(T.tofloat(g("monthlyRent")))
    if dep <= 0 and mon <= 0:
        return None
    place = names.get(g("umdCd"), "") if g("umdCd") else ""
    place = place or re.sub(r"\s+", " ", g("umdNm"))
    spec = next(k for k in KINDS if k[0] == kind)
    area = T.tofloat(g(spec[3]))
    name = g("aptNm") or g("offiNm") or g("mhouseNm") or ""
    ct = {"신규": 1, "갱신": 2}.get(g("contractType"), 0)
    return [date, place, dep, mon, round(area, 2), name, g("floor"), g("buildYear"), g("houseType"), g("jibun"),
            ct, 1 if g("useRRRight") == "사용" else 0]


def update(key):
    t0 = time.time()
    store = T.load(STORE, {"meta": {}, "data": {}, "got": {}})
    names = T.town_names()
    window = T.months_back(FIRST_MONTHS)
    recent = set(T.months_back(REFRESH_MONTHS))
    jobs = []
    for kind, label, path, _, _ in KINDS:
        for sg, gu in T.AREAS:
            for ym in window:
                k = f"{kind}|{sg}|{ym}"
                if ym in recent or k not in store["got"]:
                    jobs.append((0 if ym in recent else 1, kind, label, path, sg, ym, k))
    jobs.sort()
    status, blocked, done, n_rows = {}, set(), 0, 0
    for _, kind, label, path, sg, ym, k in jobs:
        if kind in blocked:
            continue
        if time.time() - t0 > T.BUDGET:
            print("시간 한도에 닿아 여기까지 저장하고 다음 실행 때 이어 받습니다.")
            break
        try:
            items = T.fetch_month(key, path, sg, ym)
        except T.NotRegistered:
            blocked.add(kind)
            status[kind] = "not_registered"
            print(f"{label}: 인증키가 아직 등록되지 않았습니다. 건너뜁니다.")
            continue
        except Exception as e:  # noqa: BLE001
            status.setdefault(kind, f"error: {e}")
            print(f"{label} {sg} {ym}: 실패 {e}")
            continue
        rows = sorted(r for r in (norm(kind, it, names.get(sg, {})) for it in items) if r)
        store["data"][k] = rows
        store["got"][k] = T.now_kst().strftime("%Y-%m-%d")
        status.setdefault(kind, "ok")
        done += 1
        n_rows += len(rows)
        if done % 40 == 0:
            T.save(STORE, store, compact=True)
            print(f"  {done}건 요청 완료, 계약 {n_rows}건", flush=True)
        time.sleep(T.PAUSE)
    keep = set(window)
    for k in list(store["data"]):
        if k.split("|")[2] not in keep:
            store["data"].pop(k, None)
            store["got"].pop(k, None)
    store["meta"] = {"fetched": T.now_kst().strftime("%Y-%m-%d %H:%M"), "status": status,
                     "source": "국토교통부 전월세 실거래가 공개 자료 (공공데이터포털)"}
    T.save(STORE, store, compact=True)
    print(f"rents.json 저장: 요청 {done}건, 이번에 받은 계약 {n_rows}건, 상태 {status}")
    build(store)


def _med(xs):
    return statistics.median(xs) if xs else None


def build(store=None):
    store = store or T.load(STORE, {"meta": {}, "data": {}, "got": {}})
    gu_of = dict(T.AREAS)
    today = T.now_kst()
    full = T.complete_month(today)
    detail_from = T.month_add(today.strftime("%Y-%m"), -(DETAIL_MONTHS - 1))
    last12 = {T.month_add(full, -i) for i in range(12)}
    kinds = [k[0] for k in KINDS]
    have = sorted({k.split("|")[0] for k in store["data"]}, key=kinds.index)
    flat = [(k.split("|")[0], k.split("|")[1], r) for k, rows in store["data"].items() for r in rows]
    asof = max((r[0] for _, _, r in flat), default="")

    # 월별 합계: 종류 → 지역 → 'YYMM' → [전세 건수, 전세 보증금 ㎡당 중앙값, 전세 보증금 중앙값, 월세 건수, 월세 중앙값, 월세 보증금 중앙값]
    B = {}
    for kind, sg, r in flat:
        ym = r[0][:7]
        for p in ("all", gu_of.get(sg, sg), T._area1(r[1])):
            if not p:
                continue
            b = B.setdefault(kind, {}).setdefault(p, {}).setdefault(ym, [[], [], [], []])
            if r[3] == 0:
                b[0].append(r[2])
                if r[4] > 0:
                    b[1].append(r[2] / r[4])
            else:
                b[2].append(r[3])
                b[3].append(r[2])
    agg = {}
    for kind, places in B.items():
        for p, months in places.items():
            for ym, (jd, jper, wm, wd) in months.items():
                m1 = _med(jper)
                agg.setdefault(kind, {}).setdefault(p, {})[ym[2:4] + ym[5:7]] = [
                    len(jd), round(m1, 1) if m1 else None, round(_med(jd)) if jd else None,
                    len(wm), round(_med(wm)) if wm else None, round(_med(wd)) if wd else None]

    # 아파트 전세가율 (최근 12달, 다 들어온 달까지): 같은 단지·비슷한 면적끼리 비교한다.
    # 단지마다 (전세 ㎡당 중앙값 ÷ 매매 ㎡당 중앙값)을 구하고, 지역 안 단지들의 중앙값을 쓴다.
    # (지역 전체 중앙값끼리 나누면 전세가 많은 단지와 매매가 많은 단지가 달라 치우친다)
    def ab(a):
        return int(a // 10)   # 면적 10㎡ 단위로 묶음
    JC, SC = {}, {}
    for kind, sg, r in flat:
        if kind == "apt" and r[3] == 0 and r[4] > 0 and r[0][:7] in last12:
            JC.setdefault((sg, r[1], r[5], ab(r[4])), []).append(r[2] / r[4])
    tstore = T.load(os.path.join(HERE, CITY_DIR, "trades.json"), {"data": {}})
    for k, rows in tstore.get("data", {}).items():
        kind, sg, ym = k.split("|")
        if kind != "apt" or ym not in last12:
            continue
        for r in rows:
            if r[3] > 0 and not r[10]:
                SC.setdefault((sg, r[1], r[4], ab(r[3])), []).append(r[2] / r[3])
    per_place = {}
    for ck, js in JC.items():
        ss = SC.get(ck)
        if not ss:
            continue
        rr = _med(js) / _med(ss)
        if 0.2 <= rr <= 1.5:
            for p in ("all", gu_of.get(ck[0], ck[0]), T._area1(ck[1])):
                if p:
                    per_place.setdefault(p, []).append(rr)
    ratio = {p: [round(100 * _med(v), 1), len(v)] for p, v in per_place.items() if len(v) >= 5}

    pdict, ndict, edict = {}, {}, {}

    def idx(d, v):
        if v not in d:
            d[v] = len(d)
        return d[v]
    rows_out = []
    for kind, sg, r in sorted(flat, key=lambda x: x[2][0], reverse=True):
        if r[0][:7] < detail_from:
            continue
        rows_out.append([kinds.index(kind), idx(pdict, gu_of.get(sg, sg) + "|" + r[1]), r[0][2:].replace("-", ""), r[2], r[3], r[4],
                         idx(ndict, r[5]), r[6], r[7], idx(edict, r[8]), r[10], r[11]])
    site = {
        "meta": {"fetched": store["meta"].get("fetched", ""), "asof": asof, "complete": full, "source": store["meta"].get("source", ""),
                 "status": store["meta"].get("status", {}), "kinds": [[k[0], k[1], k[4]] for k in KINDS if k[0] in have],
                 "window": [T.months_back(FIRST_MONTHS, today)[-1], today.strftime("%Y-%m")], "detailFrom": detail_from,
                 "ratioMonths": [min(last12), max(last12)]},
        "agg": agg, "ratio": ratio,
        "places": list(pdict), "names": list(ndict), "extras": list(edict),
        "rowFields": ["kind", "gu|place", "yymmdd", "deposit", "monthly", "area", "name", "floor", "buildYear", "extra", "contract", "renewRight"],
        "rows": rows_out,
    }
    with open(SITE, "w", encoding="utf-8") as f:
        f.write("// 자동 생성 파일입니다. 직접 고치지 마세요 (rents.py build).\n")
        f.write("window.RENTS = ")
        json.dump(site, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print(f"rents.js 저장: 최근 {DETAIL_MONTHS}달 계약 {len(rows_out)}건, 기준 {asof}, 다 들어온 달 {full}, 전세가율 {ratio.get('all')}")


if __name__ == "__main__":
    cmd = (sys.argv[1:] or ["update"])[0]
    if cmd == "update":
        update(api_key())
    elif cmd == "build":
        build()
    else:
        sys.exit(__doc__)
