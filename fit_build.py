"""맞춤 추천(나한테 맞는 동네는?) 자료 → fit.json (충주는 chungju/fit.json)
  python fit_build.py           # 청주
  TURNOKO_CITY=충주 python fit_build.py

계산은 모두 공개 자료로 하고, 사용자가 넣는 예산·가족·직장은 브라우저에서만 쓴다(이 파일과 무관).

units  동네(살기 좋은 동네 지수의 법정동 묶음) — 6개 축 점수, 세부 백분위, 중심점, 최근 12달 새 허가·멈춘 곳
apts   아파트 단지 — 최근 12달 실거래(매매)·전월세를 면적 구간별 중앙값으로, 좌표·가까운 초등학교, 세대수·사용승인,
       K-apt 상세(주차 대수·버스 정류장 걸리는 시간)
"""
import calendar, json, math, os, re, statistics
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)
R = lambda n: os.path.join(HERE, n)
BANDS = [(0, 40), (40, 70), (70, 100), (100, 999)]          # 원룸급 / 59㎡ 안팎 / 84㎡ 안팎 / 더 넓게
KEEP_P = ["life", "new", "park_d", "park_pc", "growth", "kids", "young", "bus", "ktx", "ic", "elem", "acad", "jeonse"]


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def band(a):
    for i, (lo, hi) in enumerate(BANDS):
        if lo < a <= hi:
            return i
    return None


def med(v):
    return statistics.median(v) if v else None


def num(s):
    m = re.search(r"\d+", s or "")
    return int(m.group()) if m else None


def main():
    LV = [u for u in load(R("livable-score-bj.json"), {"units": []})["units"] if u["city"] == CITY]
    LA = {u["name"]: u for u in load(R("life-all-bj.json"), {"units": []})["units"]}
    # 법정동(·리 앞의 읍면) → 동네 묶음
    m2u = {}
    for u in LV:
        for m in (LA.get(u["name"], {}).get("members") or [u["name"]]):
            m2u[(u["gu"], m)] = u["name"]
        m2u[(u["gu"], u["name"])] = u["name"]

    def unit_of(gu, place):
        place = (place or "").split(" ")[0]
        return m2u.get((gu, place)) or m2u.get((gu, re.sub(r"\(.*\)", "", place)))

    codes = load(P("codes.json"), {"gus": {}, "areas": {}})
    gus = {"청주": {"43111": "상당구", "43112": "서원구", "43113": "흥덕구", "43114": "청원구"}, "충주": {"43130": "충주시"}}[CITY]

    # ---- 최근 12달 (다 들어온 달까지: 신고 기한 30일 → 지난달 제외)
    t = date.today()
    y, m = t.year, t.month - 1
    if m == 0:
        y, m = y - 1, 12
    months = []
    for _ in range(12):
        y2, m2 = (y, m - 1) if m > 1 else (y - 1, 12)
        y, m = y2, m2
        months.append(f"{y:04d}-{m:02d}")
    months = set(months)

    cx = {}

    def C(gu, place, name):
        k = (gu, place, name)
        if k not in cx:
            cx[k] = {"sale": {}, "jeon": {}, "wol": {}, "year": None, "last": ""}
        return cx[k]
    for k, rows in load(P("trades.json"), {"data": {}})["data"].items():
        kind, sg, ym = k.split("|")
        if kind != "apt" or sg not in gus or ym not in months:
            continue
        for r in rows:   # [계약일, 동네, 금액(만원), 면적, 이름, 층, 건축년도, ?, 지번, ?, 해제]
            if len(r) > 10 and r[10]:
                continue
            b = band(r[3] or 0)
            if b is None or not r[2]:
                continue
            c = C(gus[sg], r[1], r[4])
            c["sale"].setdefault(b, []).append(r[2])
            c["year"] = c["year"] or (int(r[6]) if str(r[6]).isdigit() else None)
            c["last"] = max(c["last"], r[0])
    for k, rows in load(P("rents.json"), {"data": {}})["data"].items():
        kind, sg, ym = k.split("|")
        if kind != "apt" or sg not in gus or ym not in months:
            continue
        for r in rows:   # [계약일, 동네, 보증금, 월세, 면적, 이름, 층, 건축년도, 구분, 지번, 계약구분, 갱신요구]
            b = band(r[4] or 0)
            if b is None:
                continue
            c = C(gus[sg], r[1], r[5])
            (c["jeon"] if not r[3] else c["wol"]).setdefault(b, []).append((r[2], r[3]))
            c["year"] = c["year"] or (int(r[7]) if str(r[7]).isdigit() else None)

    # ---- 아파트가 아닌 전월세 (원룸·투룸 찾는 1~2인용): 오피스텔·연립다세대·단독다가구, 60㎡ 이하
    NR = {}
    for k, rows in load(P("rents.json"), {"data": {}})["data"].items():
        kind, sg, ym = k.split("|")
        if kind not in ("offi", "rh", "sh") or sg not in gus or ym not in months:
            continue
        for r in rows:
            if not (0 < (r[4] or 0) <= 60):
                continue
            u = unit_of(gus[sg], r[1])
            if not u:
                continue
            d = NR.setdefault(u, {}).setdefault(kind, {"j": [], "w": []})
            (d["j"] if not r[3] else d["w"]).append((r[2], r[3]))

    # ---- 좌표·초등학교 (apts.json), 세대수·사용승인·주차·버스 (kapt + 상세)
    A = load(P("apts.json"), {"apts": {}, "kapt": []})
    parcels = load(P("parcels.json"), {"parcels": {}})["parcels"]
    K = load(P("kapt.json"), {"apts": {}})["apts"]
    D = load(P("kapt-detail.json"), {"apts": {}})["apts"]
    by_xy = {}
    for code, (nm, bjd, addr, hh, ud) in K.items():
        mm = re.search(r"\s(산\s?)?(\d+)(?:-(\d+))?(?:\s|$)", addr or "")
        if not (re.fullmatch(r"\d{10}", bjd or "") and mm):
            continue
        pnu = f"{bjd}{'2' if mm.group(1) else '1'}{int(mm.group(2)):04d}{int(mm.group(3) or 0):04d}"
        v = parcels.get(pnu)
        if v:
            d = D.get(code) or []
            park = (d[0] or 0) + (d[1] or 0) if d else None
            by_xy[(round(v[0], 6), round(v[1], 6))] = {"hh": hh, "ud": (ud or "")[:4], "park": park, "bus": num(d[2]) if d else None}

    X = load(P("fit-extra.json"), {})
    care = [(c[1], c[2]) for c in load(P("extra.json"), {}).get("care", [])]
    bigs = [(c[1], c[2]) for c in load(P("extra.json"), {}).get("bigstore", [])]

    def km(a, b, c2, d2):
        x = math.radians(d2 - b) * math.cos(math.radians((a + c2) / 2))
        return 6371 * math.hypot(x, math.radians(c2 - a))
    # 공공임대처럼 시세와 동떨어진 전세(같은 면적 구간 도시 중앙값의 40% 미만)는 뺀다
    cityj = {}
    for c in cx.values():
        for b, v in c["jeon"].items():
            cityj.setdefault(b, []).extend(x[0] for x in v)
    cityj = {b: med(v) for b, v in cityj.items() if v}
    apts = []
    for (gu, place, name), c in cx.items():
        c["jeon"] = {b: v for b, v in c["jeon"].items() if not (cityj.get(b) and med([x[0] for x in v]) < 0.4 * cityj[b])}
        u = unit_of(gu, place)
        loc = A["apts"].get(f"{gu}|{place}|{name}")
        if not (u and loc):
            continue
        lat, lng, sch, sm = loc
        k2 = by_xy.get((round(lat, 6), round(lng, 6))) or {}
        hh = k2.get("hh") or None
        year = c["year"] or (int(k2["ud"]) if (k2.get("ud") or "").isdigit() else None)
        sale = [[b, round(med(v)), len(v)] for b, v in sorted(c["sale"].items())]
        jeon = [[b, round(med([x[0] for x in v])), len(v)] for b, v in sorted(c["jeon"].items())]
        wol = [[b, round(med([x[0] for x in v])), round(med([x[1] for x in v])), len(v)] for b, v in sorted(c["wol"].items())]
        if not (sale or jeon or wol):
            continue
        ppp = round(k2["park"] / hh, 2) if hh and k2.get("park") else None
        key = f"{gu}|{place}|{name}"
        pk = (X.get("park") or {}).get(key) or [None, None, None]
        lots = (X.get("parking") or {}).get(key) or [None, None]
        cm = int(min(km(lat, lng, a, b) for a, b in care) * 1000) if care else None
        apts.append([u, name, place, year, lat, lng, sch, sm, hh, ppp, k2.get("bus"), sale, jeon, wol,
                     (X.get("zone") or {}).get(key) or [], pk[0], pk[1], pk[2], lots[0], cm,
                     int(min(km(lat, lng, a, b) for a, b in bigs) * 1000) if bigs else None])

    # ---- 동네: 중심점(단지 좌표 평균 → 없으면 경계 중심), 최근 12달 새 허가·멈춘 곳
    poly_c = {}
    for u in LA.values():
        pts = []
        for poly in (json.loads(u["polys"]) if isinstance(u.get("polys"), str) else (u.get("polys") or [])):
            ring = poly[0] if poly and isinstance(poly[0][0], list) else poly
            pts += ring
        if pts:
            poly_c[u["name"]] = [round(sum(p[1] for p in pts) / len(pts), 5), round(sum(p[0] for p in pts) / len(pts), 5)]
    s = open(P("data.js"), encoding="utf-8").read()
    J = json.loads(s[s.index("{"):s.rstrip().rstrip(";").rindex("}") + 1])
    Fd = J["fields"]
    asof = J["meta"]["asof"]
    y0 = f"{int(asof[:4]) - 1}{asof[4:]}"
    newp, stall = {}, {}
    for row in J["rows"]:
        r = dict(zip(Fd, row))
        u = unit_of(gus.get(str(r["sg"]), ""), r["place"])
        if not u or r["gb"] not in ("신축", "증축", "개축", "재축", "이전"):
            continue
        if (r["pms"] or "") >= y0:
            newp[u] = newp.get(u, 0) + 1
        if r["pms"] and not r["stcns"]:
            Y = 3 if "공장" in (r["purp"] or "") else 2
            due = r["delay"] if r.get("delay") and r["delay"] > r["pms"] else f"{int(r['pms'][:4]) + Y}{r['pms'][4:]}"
            if asof > due:
                stall[u] = stall.get(u, 0) + 1
    # ---- 동네 중심에서 가까운 시설 (이름·거리) — 결과에서 "내 조건에서 보면"에 쓴다
    ND = load(P("newdata.json"), {}).get("items", {})
    PO = load(P("pois.json"), {})
    FA = load(P("facilities.json"), {})
    EX = load(P("extra.json"), {})
    BS = load(P("busstops.json"), {}).get("stops", [])
    def pts(rows, i_lat, i_lng, i_name=0, keep=None):
        out = []
        for r in rows or []:
            try:
                if keep and not keep(r):
                    continue
                out.append((r[i_name], float(r[i_lat]), float(r[i_lng])))
            except (TypeError, ValueError, IndexError):
                pass
        return out
    KINDS = {
        "big": pts(EX.get("bigstore"), 1, 2),
        "hospital": pts(FA.get("hospital"), 1, 2),
        "bighos": pts(ND.get("hospital"), 3, 4, keep=lambda r: r[1] in ("병원", "종합병원", "상급종합병원")),
        "pharmacy": pts(FA.get("pharmacy"), 1, 2),
        "lib": pts(PO.get("lib"), 1, 2),
        "culture": pts(ND.get("culture"), 3, 4),
        "sports": pts(ND.get("sports"), 3, 4),
        "market": pts(PO.get("market"), 1, 2),
        "child": pts(ND.get("child"), 3, 4),
        "care": pts(EX.get("care"), 1, 2),
        "park": pts(PO.get("park"), 1, 2, keep=lambda r: r[3] in ("근린공원", "체육공원", "수변공원", "문화공원", "역사공원", "도시자연공원구역")),
        "elem": pts(FA.get("school"), 1, 2, keep=lambda r: "초등학교" in r[0]),
        "academy": pts(EX.get("academy"), 1, 2),
        "parking": pts(ND.get("parking"), 3, 4),
        "mart": pts(FA.get("mart"), 1, 2),
    }
    bus = [(str(b[0]), float(b[1]), float(b[2])) for b in BS if b[1] and b[2]]

    def near_info(c):
        if not c:
            return {}, {}
        nb, cn = {}, {}
        for k, L in KINDS.items():
            if not L:
                continue
            ds = sorted((km(c[0], c[1], la, lo), nm) for nm, la, lo in L)
            nb[k] = [[nm, int(d * 1000)] for d, nm in ds[:2]]
            cn[k] = sum(1 for d, _ in ds if d <= 1.0)
        cn["bus"] = sum(1 for _, la, lo in bus if km(c[0], c[1], la, lo) <= 0.5)
        return nb, cn

    units = []
    for u in LV:
        mine = [a for a in apts if a[0] == u["name"]]
        cen = [round(sum(a[4] for a in mine) / len(mine), 5), round(sum(a[5] for a in mine) / len(mine), 5)] if mine else poly_c.get(u["name"])
        nr = {}
        for kind, d in (NR.get(u["name"]) or {}).items():
            e = {}
            if len(d["j"]) >= 3:
                e["j"] = [round(med([x[0] for x in d["j"]])), len(d["j"])]
            if len(d["w"]) >= 3:
                e["w"] = [round(med([x[0] for x in d["w"]])), round(med([x[1] for x in d["w"]])), len(d["w"])]
            if e:
                nr[kind] = e
        bd = round(min(math.hypot((cen[1] - b) * 88.8, (cen[0] - a) * 111) for a, b in bigs), 2) if (bigs and cen) else None
        la = LA.get(u["name"], {})
        lf = {k: (la.get("pa") or {}).get(k) for k in ("lib", "culture", "sports", "market", "hospital", "pharmacy", "child")}
        nb, cn = near_info(cen)
        vv = u.get("v") or {}
        units.append({"n": u["name"], "g": u["gu"], "pop": u["pop"], "sc": u["score"], "ax": u["axes"], "lf": lf, "nb": nb, "cn": cn,
                      "v": {k: vv.get(k) for k in ("new", "young", "kids", "growth", "ktx", "ic", "park_d")},
                      "p": {k: u["p"].get(k) for k in KEEP_P}, "c": cen, "np": newp.get(u["name"], 0), "st": stall.get(u["name"], 0),
                      "nr": nr, "bd": bd})
    out = {"meta": {"city": CITY, "months": [min(months), max(months)], "bands": ["원룸급(전용 40㎡·12평 이하)", "전용 59㎡ 안팎(24평형)", "전용 84㎡ 안팎(34평형)", "더 넓게(전용 100㎡·40평형 넘게)"],
                    "permitAsof": asof, "aptFields": ["unit", "name", "place", "year", "lat", "lng", "school", "schoolM", "households",
                                                       "parkPerHH", "busMin", "sale[band,median만원,n]", "jeonse[band,median,n]", "wolse[band,deposit,rent,n]",
                                                       "zoneSchools", "parkName", "parkM", "bigParkM", "lots500m", "careM", "bigStoreM"],
                    "unitNear": "nb = 동네 중심(단지 좌표 평균)에서 가장 가까운 시설 2곳 [이름, m], cn = 1km 안 개수(bus는 500m 안 정류장)",
                    "unitNr": "nr = 아파트가 아닌 60㎡ 이하 전월세 {offi 오피스텔, rh 연립·다세대, sh 단독·다가구: {j:[전세 중앙값,건수], w:[보증금,월세,건수]}} (3건 이상만)",
                    "sources": ["국토교통부 아파트 매매·전월세 실거래가", "K-apt 공동주택 기본·상세 정보", "전국초중등학교위치표준데이터",
                                "살기 좋은 동네 지수(우리동네 터놓고)", "국토교통부 건축HUB 건축인허가정보"]},
           "units": units, "apts": sorted(apts, key=lambda a: (a[0], a[1]))}
    json.dump(out, open(P("fit.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{CITY}: 동네 {len(units)}, 단지 {len(apts)} (주차 있음 {sum(1 for a in apts if a[9])}), 파일 {os.path.getsize(P('fit.json')) // 1024}KB")


if __name__ == "__main__":
    main()
