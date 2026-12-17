"""맞춤 추천(나한테 맞는 동네는?) 자료 → fit.json (충주는 chungju/fit.json)
  python fit_build.py           # 청주
  TURNOKO_CITY=충주 python fit_build.py

계산은 모두 공개 자료로 하고, 사용자가 넣는 예산·가족·직장은 브라우저에서만 쓴다(이 파일과 무관).

units  동네(살기 좋은 동네 지수의 법정동 묶음) — 6개 축 점수, 세부 백분위, 중심점, 최근 12달 새 허가·멈춘 곳
apts   아파트 단지 — 최근 12달 실거래(매매)·전월세를 면적 구간별 중앙값으로, 좌표·가까운 초등학교, 세대수·사용승인,
       K-apt 상세(주차 대수·버스 정류장 걸리는 시간)
"""
import calendar, json, math, os, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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


PARK_DROP = []   # 믿기 어려워 뺀 대장 주차 [단지, 출처, 세대당]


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
            cx[k] = {"sale": {}, "jeon": {}, "wol": {}, "year": None, "last": "", "excl": 0}
        return cx[k]
    for k, rows in load(P("trades.json"), {"data": {}})["data"].items():
        kind, sg, ym = k.split("|")
        if kind != "apt" or sg not in gus or ym not in months:
            continue
        for r in rows:   # [계약일, 동네, 금액(만원), 면적, 이름, 층, 건축년도, 구분, 지번, 직거래(1/0), 지분거래(1/0)] — 해제 거래는 trades.py가 이미 뺌
            c = C(gus[sg], r[1], r[4])   # 단지는 거래 종류와 상관없이 목록에 남긴다
            c["year"] = c["year"] or (int(r[6]) if str(r[6]).isdigit() else None)
            if (len(r) > 9 and r[9]) or (len(r) > 10 and r[10]):
                c["excl"] = c.get("excl", 0) + 1   # 직거래·지분거래는 가격 통계에서만 뺀다
                continue
            b = band(r[3] or 0)
            if b is None or not r[2]:
                continue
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
    KB = load(P("kapt-basis.json"), {"apts": {}})["apts"]
    AG = load(P("aging.json"), {"complexes": []})["complexes"]
    import apt_match
    kxy, axy = {}, {}
    for code, (nm, bjd, addr, hh, ud) in K.items():
        v = parcels.get(apt_match.kapt_pnu(bjd, addr) or "")
        if v:
            d = D.get(code) or []
            park = (d[0] or 0) + (d[1] or 0) if d and (d[0] is not None or d[1] is not None) else None
            kxy.setdefault(apt_match.xy(v), []).append({"name": nm, "code": code, "hh": hh, "ud": (ud or "")[:8], "park": park,
                                                         "bus": num(d[2]) if d else None, "elev": d[8] if len(d) > 8 else None})
    for c in AG:
        v = parcels.get(c.get("pnu") or "")
        if v:
            axy.setdefault(apt_match.xy(v), []).append({"name": c["name"], "hh": c.get("hh"), "y": c.get("y"), "park": c.get("park"),
                                                         "elev": c.get("elev"), "varea": c.get("varea"), "pnu": c.get("pnu")})
    # 총괄표제부 주차(필지 전체 합계): 그 필지에 대장 단지가 하나뿐일 때만 쓴다
    RC = load(P("recap-park.json"), {"pnu": {}})["pnu"]
    PARK_DROP.clear()
    ag_per_pnu = {}
    for c in AG:
        if c.get("pnu"):
            ag_per_pnu[c["pnu"]] = ag_per_pnu.get(c["pnu"], 0) + 1
    k_per_pnu = {}
    for code, (nm, bjd, addr, hh, ud) in K.items():
        pp = apt_match.kapt_pnu(bjd, addr)
        if pp:
            k_per_pnu[pp] = k_per_pnu.get(pp, 0) + 1
    KPNU = {code: apt_match.kapt_pnu(bjd, addr) for code, (nm, bjd, addr, hh, ud) in K.items()}
    groups = {}
    for (gu, place, name) in cx:
        loc = A["apts"].get(f"{gu}|{place}|{name}")
        if loc:
            groups.setdefault(apt_match.xy(loc), []).append(name)
    LINK = apt_match.link(groups, kxy, axy)
    # 필지가 달라 못 맞춘 단지: 같은 법정동 안에서 핵심 이름이 같고 세대수까지 같은 K-apt 단지가 딱 하나면 연결 (어림 아님, 둘 다 맞을 때만)
    used_codes = {v["k"]["code"] for v in LINK.values() if v.get("k") and v["k"].get("code")}
    kbyplace = {}
    for code, (nm, bjd, addr, hh, ud) in K.items():
        if code in used_codes:
            continue
        d = D.get(code) or []
        park = (d[0] or 0) + (d[1] or 0) if d and (d[0] is not None or d[1] is not None) else None
        for w in (addr or "").split():
            if re.fullmatch(r"\S+[동리가읍면]", w):
                kbyplace.setdefault(w, []).append({"name": nm, "code": code, "hh": hh, "ud": (ud or "")[:8], "park": park,
                                                   "bus": num(d[2]) if d else None, "elev": d[8] if len(d) > 8 else None})
    NAME_LINK = 0
    # 1㎞ 상가 (직선거리, 행정구역 경계 밖 포함)
    import shop_score
    SP = load(R("stores-points.json"), {"points": []})["points"]
    SC = load(R("stores-count.json"), {"cats": []})["cats"]
    ci = {c: i for i, c in enumerate(SC)}
    ess_of = {ci[c]: j for j, cs in enumerate(shop_score.ESSENTIAL.values()) for c in cs if c in ci}
    KXs, KYs = 111.32 * math.cos(math.radians(36.75)), 110.57
    grid = {}
    for c_, la, lo in SP:
        grid.setdefault((int(lo * KXs), int(la * KYs)), []).append((lo * KXs, la * KYs, c_))

    def shops(lat, lng):
        x0, y0 = lng * KXs, lat * KYs
        n, ess = 0, set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for x, y_, c_ in grid.get((int(x0) + dx, int(y0) + dy), ()):
                    if (x - x0) ** 2 + (y_ - y0) ** 2 <= 1.0:
                        n += 1
                        if c_ in ess_of:
                            ess.add(ess_of[c_])
        return n, len(ess)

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
    apts, EXCL = [], {}
    for (gu, place, name), c in cx.items():
        c["jeon"] = {b: v for b, v in c["jeon"].items() if not (cityj.get(b) and med([x[0] for x in v]) < 0.4 * cityj[b])}
        u = unit_of(gu, place)
        loc = A["apts"].get(f"{gu}|{place}|{name}")
        if not (u and loc):
            continue
        lat, lng, sch, sm = loc
        ln = LINK.get((apt_match.xy(loc), name)) or {"k": None, "a": None, "note": "연결 자료 없음"}
        kk, aa = ln["k"] or {}, ln["a"] or {}
        if not kk.get("code") and aa.get("hh"):
            cands = [k for k in kbyplace.get(place.split("(")[0], []) if apt_match.core(k["name"]) == apt_match.core(name) and k["hh"] == aa["hh"]
                     and apt_match.digits(k["name"]) == apt_match.digits(name) and k["code"] not in used_codes]
            if len(cands) == 1:
                kk = cands[0]
                used_codes.add(kk["code"])
                ln = dict(ln, note="연결(이름·세대수 일치, 필지 번호 다름)")
                NAME_LINK += 1
        hh = kk.get("hh") or aa.get("hh") or None
        hh_src = "K-apt" if kk.get("hh") else ("건축물대장" if aa.get("hh") else None)
        ud = kk.get("ud") or ""
        year = c["year"] or (int(ud[:4]) if ud[:4].isdigit() else (aa.get("y") or None))
        # 가격 이상치: 같은 단지·면적 구간에서 3건 이상이면 중앙값의 0.5배 미만·2배 초과는 뺀다
        for b, v in list(c["sale"].items()):
            if len(v) >= 3:
                m_ = med(v)
                c["sale"][b] = [x for x in v if 0.5 * m_ <= x <= 2 * m_]
        sale = [[b, round(med(v)), len(v)] for b, v in sorted(c["sale"].items()) if v]
        jeon = [[b, round(med([x[0] for x in v])), len(v)] for b, v in sorted(c["jeon"].items())]
        wol = [[b, round(med([x[0] for x in v])), round(med([x[1] for x in v])), len(v)] for b, v in sorted(c["wol"].items())]
        # 가격 자료가 없어도(직거래·지분거래뿐이거나 면적 구간 밖) 실제 단지는 목록에 남긴다 — 가격 칸만 '자료 없음'
        if kk.get("park") is not None and kk.get("hh"):
            park, park_src, park_hh = kk["park"], "K-apt", kk["hh"]
        elif aa.get("park") and aa.get("hh"):   # 대장의 0대는 '안 적음'과 구분이 안 돼서 자료 없음으로 둔다
            park, park_src, park_hh = aa["park"], "건축물대장", aa["hh"]
        else:
            park, park_src, park_hh = None, None, None
            for pp, ok in ((aa.get("pnu"), ag_per_pnu.get(aa.get("pnu"), 0) == 1), (KPNU.get(kk.get("code") or ""), k_per_pnu.get(KPNU.get(kk.get("code") or ""), 0) == 1)):
                rc = RC.get(pp or "") or {}
                if ok and rc.get("park") and (hh or rc.get("hh")):
                    park, park_src, park_hh = rc["park"], "건축물대장 총괄표제부", hh or rc["hh"]
                    break
        ppp = round(park / park_hh, 2) if park and park_hh else None
        # 대장 주차는 필지·건물 단위라 단지와 어긋나게 붙는 경우가 있다(세대당 0.02대, 12대 등) → 믿기 어려운 값은 '자료 없음'으로
        if ppp is not None and park_src != "K-apt" and not (0.2 <= ppp <= 3.0):
            PARK_DROP.append([name, park_src, ppp])
            park, park_src, park_hh, ppp = None, None, None, None
        elev = kk.get("elev") if kk.get("elev") is not None else (aa.get("elev") or None)   # 대장의 0대도 자료 없음
        kb = KB.get(kk.get("code") or "") or {}
        priv = None
        try:
            if kb.get("priv") and kk.get("hh"):
                priv = round(float(kb["priv"]) / float(kk["hh"]), 1)
        except (TypeError, ValueError):
            pass
        mp = [kb.get(f) for f in ("m60", "m85", "m135", "m136")] if kb else None
        sale_n = sum(x[2] for x in sale)
        trust = "보통" if sale_n >= 5 else ("낮음" if sale_n >= 3 else ("매우 낮음" if sale_n >= 1 else "거래 없음"))
        sh_n, sh_e = shops(lat, lng) if SP else (None, None)
        key = f"{gu}|{place}|{name}"
        pk = (X.get("park") or {}).get(key) or [None, None, None]
        lots = (X.get("parking") or {}).get(key) or [None, None]
        cm = int(min(km(lat, lng, a, b) for a, b in care) * 1000) if care else None
        apts.append([u, name, place, year, lat, lng, sch, sm, hh, ppp, kk.get("bus"), sale, jeon, wol,
                     (X.get("zone") or {}).get(key) or [], pk[0], pk[1], pk[2], lots[0], cm,
                     int(min(km(lat, lng, a, b) for a, b in bigs) * 1000) if bigs else None,
                     hh_src, park, park_src, elev, kb.get("heat"), mp, priv, kb.get("dongs") or kb.get("dongs2"), kb.get("top"),
                     sale_n, trust, sh_n, sh_e, kk.get("code"), ln["note"], ud])
        EXCL[id(apts[-1])] = c.get("excl", 0)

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

    # ---- 단지별 주변 시설 (단지 좌표 기준, 직선거리) — 단지 상세·단지 점수용, 뒤에 붙임
    mids = pts(FA.get("school"), 1, 2, keep=lambda r: "중학교" in r[0])
    permits = []
    for row in J["rows"]:
        r = dict(zip(Fd, row))
        if r.get("lat") and r.get("lng") and (r["pms"] or "") >= y0 and r["gb"] in ("신축", "증축", "개축", "재축", "이전"):
            try:
                permits.append((float(r["lat"]), float(r["lng"])))
            except (TypeError, ValueError):
                pass

    def nearest(c, L):
        return int(min(km(c[0], c[1], la, lo) for _, la, lo in L) * 1000) if L else None
    for a in apts:
        c = (a[4], a[5])
        a += [nearest(c, KINDS["mart"]), nearest(c, KINDS["hospital"]), nearest(c, KINDS["pharmacy"]),
              sum(1 for _, la, lo in KINDS["academy"] if km(c[0], c[1], la, lo) <= 1.0),
              sum(1 for _, la, lo in bus if km(c[0], c[1], la, lo) <= 0.5), nearest(c, bus), nearest(c, mids),
              sum(1 for la, lo in permits if km(c[0], c[1], la, lo) <= 0.5)]
        a.append(EXCL.get(id(a), 0))   # 45 excl12n: 가격 통계에서 뺀 직거래·지분거래 수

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
                      "nr": nr, "bd": bd, "sh": (lambda v: round(med(v)) if v else None)([a[32] for a in mine if a[32] is not None])})
    out = {"meta": {"city": CITY, "months": [min(months), max(months)], "bands": ["원룸급(전용 40㎡·12평 이하)", "전용 59㎡ 안팎(24평형)", "전용 84㎡ 안팎(34평형)", "더 넓게(전용 100㎡·40평형 넘게)"],
                    "permitAsof": asof, "aptFields": ["unit", "name", "place", "year", "lat", "lng", "school", "schoolM", "households",
                                                       "parkPerHH", "busMin", "sale[band,median만원,n]", "jeonse[band,median,n]", "wolse[band,deposit,rent,n]",
                                                       "zoneSchools", "parkName", "parkM", "bigParkM", "lots500m", "careM", "bigStoreM",
                                                       "hhSrc", "parkTotal", "parkSrc", "elev", "heat", "mparea[60이하,60~85,85~135,135초과]", "privPerHH",
                                                       "dongs", "topFloor", "sale12n", "priceTrust", "shop1km", "shopEss15", "kaptCode", "linkNote", "useYmd",
                                                       "martM", "hospitalM", "pharmacyM", "academy1km", "bus500", "busM", "middleM", "permits500m12", "excl12n"],
                    "aptNote": "세대수·주차는 같은 필지의 단지를 하나씩 맞춘 경우만(apt_match.py). 못 맞추면 빈칸. privPerHH = K-apt 단지 전용면적 합계 ÷ 세대수. 건축물대장(표제부·총괄표제부)에서 온 세대당 주차가 0.2~3.0대 밖이면 단지와 어긋난 값으로 보고 빈칸(parkDropped). shop1km = 단지 좌표에서 직선 1㎞ 안 상가 수(경계 밖 포함). priceTrust: 최근 12달 매매 5건 이상 보통, 3~4 낮음, 1~2 매우 낮음, 0 거래 없음. 직거래·지분거래와 해제 거래는 가격 통계에서만 빼고 단지는 남긴다(excl12n = 뺀 직거래·지분 수).",
                    "parkDropped": PARK_DROP,
                    "unitNear": "nb = 동네 중심(단지 좌표 평균)에서 가장 가까운 시설 2곳 [이름, m], cn = 1km 안 개수(bus는 500m 안 정류장)",
                    "unitNr": "nr = 아파트가 아닌 60㎡ 이하 전월세 {offi 오피스텔, rh 연립·다세대, sh 단독·다가구: {j:[전세 중앙값,건수], w:[보증금,월세,건수]}} (3건 이상만)",
                    "sources": ["국토교통부 아파트 매매·전월세 실거래가", "K-apt 공동주택 기본·상세 정보", "전국초중등학교위치표준데이터",
                                "살기 좋은 동네 지수(우리동네 터놓고)", "국토교통부 건축HUB 건축인허가정보"]},
           "units": units, "apts": sorted(apts, key=lambda a: (a[0], a[1]))}
    json.dump(out, open(P("fit.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{CITY}: 동네 {len(units)}, 단지 {len(apts)} (주차 있음 {sum(1 for a in apts if a[9])}, 이름·세대수로 이은 단지 {NAME_LINK}), 파일 {os.path.getsize(P('fit.json')) // 1024}KB")


if __name__ == "__main__":
    main()
