"""아파트 단지 좌표와 가까운 초등학교 → apts.json, 그리고 좌표를 받을 단지 필지 목록 → apt-pnus.json
  python apt_points.py          # 청주 (TURNOKO_CITY=충주 면 chungju/)

- 단지 = 실거래(trades.json)·전월세(rents.json) 아파트 기록의 (구, 동네, 지번, 단지명).
- 필지번호(PNU) = 법정동코드 10자리 + 대지/산(1/2) + 본번 4자리 + 부번 4자리. 법정동코드는 codes.json에서 찾는다.
- 좌표는 parcels.json(필지 무게중심)에서 가져온다. 브이월드가 해외 서버 접속을 막아서,
  새 단지 필지는 apt-pnus.json에 적어 두고 한국에서 parcels-tool.html을 열어 받는다.
- 거래가 없던 단지도 넣으려고 공동주택관리정보시스템(K-apt) 단지 목록을 받는다 (DATA_GO_KR_KEY가 있을 때):
  국토교통부_공동주택 단지 목록제공 서비스 AptListService4/getSigunguAptList4 → 단지코드
  국토교통부_공동주택 기본 정보제공 서비스 AptBasisInfoServiceV5/getAphusBassInfoV5 → 주소(지번)·세대수·사용승인일
  받은 단지 정보는 kapt.json에 모아 두고 새 단지만 더 받는다.
- 가까운 초등학교 = schools.json(전국초중등학교위치표준데이터)에서 직선거리로 가장 가까운 운영 중 초등학교.
"""
import json, math, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
GU = {"청주": {"43111": "상당구", "43112": "서원구", "43113": "흥덕구", "43114": "청원구"}, "충주": {"43130": "충주시"}}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)
BASIC = ["AptBasisInfoServiceV6/getAphusBassInfoV6", "AptBasisInfoServiceV5/getAphusBassInfoV5"]


def load(n, d):
    try:
        return json.load(open(P(n), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def pnu(sg, umd, jibun):
    m = re.fullmatch(r"(산)?\s*(\d+)(?:-(\d+))?", (jibun or "").strip())
    if not (umd and m):
        return None
    return f"{sg}{umd}{'2' if m.group(1) else '1'}{int(m.group(2)):04d}{int(m.group(3) or 0):04d}"


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


def api_get(url, q):
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(dict(q, serviceKey=k)), headers={"User-Agent": "turnoko-apt"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8", errors="replace"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep((3, 8, 15, 30)[i])
    raise RuntimeError(f"{url} 접속 실패: {last}")


def items_of(j):
    b = (j.get("response") or j).get("body") or {}
    it = b.get("items", b.get("item"))
    if isinstance(it, dict):
        it = it.get("item", it)
    if isinstance(it, dict):
        it = [it]
    return it or [], int(b.get("totalCount") or 0)


def households(it):
    """총세대수. 새 버전(V6)의 kaptdaCnt는 면적별 세대수를 두 번 더해 부풀려진 단지가 많아 hoCnt를 쓴다. hoCnt 칸이 아예 없는 예전 응답만 kaptdaCnt"""
    v = it.get("hoCnt") if "hoCnt" in it else it.get("kaptdaCnt")
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0


def kapt():
    """K-apt 단지 목록 + 기본 정보 → kapt.json {단지코드: [이름, 법정동코드, 주소, 세대수, 사용승인일]}"""
    K = load("kapt.json", {"meta": {}, "apts": {}})
    if not os.environ.get("DATA_GO_KR_KEY", "").strip():
        return K
    base = "https://apis.data.go.kr/1613000/"
    codes = {}
    for sg in GU:
        page = 1
        while True:
            its, total = items_of(api_get(base + "AptListService4/getSigunguAptList4", {"sigunguCode": sg, "pageNo": page, "numOfRows": 1000, "type": "json"}))
            for it in its:
                codes[it["kaptCode"]] = (it.get("kaptName") or "", str(it.get("bjdCode") or ""))
            if not its or page * 1000 >= total:
                break
            page += 1
    new = [c for c in codes if c not in K["apts"]]
    print(f"K-apt 단지 {len(codes)}곳, 기본 정보 새로 받을 곳 {len(new)}")
    for i, c in enumerate(new):
        its, err = [], None
        for path in BASIC:   # 새 버전(V6)을 먼저 부르고, 안 되면 예전 버전으로
            try:
                its, _ = items_of(api_get(base + path, {"kaptCode": c, "type": "json"}))
            except Exception as e:  # noqa: BLE001
                err = e
                continue
            if its:
                break
        if not its and err:
            print("  기본 정보 실패", c, err)
            continue
        it = its[0] if its else {}
        K["apts"][c] = [it.get("kaptName") or codes[c][0], str(it.get("bjdCode") or codes[c][1]), it.get("kaptAddr") or "",
                        households(it), str(it.get("kaptUsedate") or "")]
        time.sleep(0.1)
    for c in list(K["apts"]):
        if c not in codes:   # 목록에서 빠진 단지
            K["apts"].pop(c)
    K["meta"] = {"source": "국토교통부 공동주택 단지 목록·기본 정보 (K-apt)", "fields": ["name", "bjdCode", "addr", "households", "useDate"],
                 "fetched": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")}
    json.dump(K, open(P("kapt.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return K


def kapt_pnu(bjd, addr):
    """'충청북도 청주시 상당구 북문로2가 116-1 아트에비뉴198' → 지번 116-1 → PNU"""
    m = re.search(r"\s(산\s?)?(\d+)(?:-(\d+))?(?:\s|$)", addr or "")
    if not (re.fullmatch(r"\d{10}", bjd or "") and m):
        return None
    return f"{bjd}{'2' if m.group(1) else '1'}{int(m.group(2)):04d}{int(m.group(3) or 0):04d}"


def main():
    codes = load("codes.json", {"areas": {}})
    rev = {sg: {v: k for k, v in a.get("codes", {}).items()} for sg, a in codes.get("areas", {}).items()}
    cx = {}   # PNU → {구, 동네, 지번, 이름들}
    for fname, ni in (("trades.json", 4), ("rents.json", 5)):
        for k, rows in load(fname, {"data": {}}).get("data", {}).items():
            kind, sg, _ = k.split("|")
            if kind != "apt" or sg not in GU:
                continue
            for r in rows:
                p = pnu(sg, rev.get(sg, {}).get(r[1]), r[8] if fname == "trades.json" else r[9])
                if not p:
                    continue
                c = cx.setdefault(p, {"gu": GU[sg], "place": r[1], "names": {}})
                c["names"][r[ni]] = c["names"].get(r[ni], 0) + 1
    K = kapt()
    fwd = {sg: a.get("codes", {}) for sg, a in codes.get("areas", {}).items()}
    info = {}
    n_k = 0
    for c, (nm, bjd, addr, hh, ud) in K["apts"].items():
        p = kapt_pnu(bjd, addr)
        if not p or bjd[:5] not in GU:
            continue
        n_k += 1
        place = fwd.get(bjd[:5], {}).get(bjd[5:10], "")
        cc = cx.setdefault(p, {"gu": GU[bjd[:5]], "place": place, "names": {}})
        cc["names"].setdefault(nm, 0)
        info[p] = [nm, hh, ud[:8]]
    parcels = load("parcels.json", {"parcels": {}}).get("parcels", {})
    S = [s for s in load("schools.json", {"schools": []}).get("schools", []) if s[1] == "초등학교"]
    out, todo, kl = {}, [], []
    for p, c in cx.items():
        name = max(c["names"], key=c["names"].get)
        v = parcels.get(p)
        if not v:
            todo.append(p)
            continue
        lat, lng = v[0], v[1]
        best = min(((km(lat, lng, s[2], s[3]), s[0]) for s in S), default=None)
        rec = [round(lat, 6), round(lng, 6)] + ([best[1], int(round(best[0] * 1000))] if best else ["", 0])
        for nm in c["names"]:
            out[f"{c['gu']}|{c['place']}|{nm}"] = rec
        if p in info:
            kl.append(info[p] + [c["gu"], c["place"]] + rec)
    json.dump(sorted(todo), open(P("apt-pnus.json"), "w", encoding="utf-8"), separators=(",", ":"))
    json.dump({"meta": {"fields": ["lat", "lng", "school", "meters"], "note": "단지 필지 무게중심에서 가장 가까운 초등학교까지 직선거리",
                        "sources": ["국토교통부 실거래·전월세 자료의 지번", "브이월드 연속지적도(필지 좌표)", "전국초중등학교위치표준데이터"]},
               "apts": out,
               "kaptFields": ["name", "households", "useDate", "gu", "place", "lat", "lng", "school", "meters"], "kapt": sorted(kl)},
              open(P("apts.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"K-apt 단지 중 필지번호를 만든 곳 {n_k}")
    print(f"아파트 단지 필지 {len(cx)}곳: 좌표 있음 {len(cx) - len(todo)}, 좌표 받을 것 {len(todo)} (apt-pnus.json), 초등학교 {len(S)}곳")


if __name__ == "__main__":
    main()
