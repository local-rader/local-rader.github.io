"""맞춤 추천(나한테 맞는 동네는?)에 쓰는 단지 추가 정보 → kapt-detail.json
  python fit_data.py probe   # 상세 정보·관리비 서비스 응답 항목 이름만 확인 (단지 1곳)
  python fit_data.py         # 청주 (TURNOKO_CITY=충주 면 chungju/)

- 단지 목록은 apt_points.py가 만든 kapt.json(K-apt 단지코드)을 쓴다.
- 국토교통부_공동주택 기본 정보제공 서비스(공공데이터 15058453)의 상세 정보:
  주차 대수(지상·지하), 버스 정류장·지하철까지 걸리는 시간, 편의·교육·복리 시설 설명, 승강기·CCTV 수.
- 받은 단지는 다시 받지 않는다. 한 달 지난 단지만 다시 받는다.
"""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)
BASE = "https://apis.data.go.kr/1613000/"
KST = timezone(timedelta(hours=9))
DETAIL = ["AptBasisInfoServiceV6/getAphusDtlInfoV6", "AptBasisInfoServiceV5/getAphusDtlInfoV5", "AptBasisInfoServiceV4/getAphusDtlInfoV4", "AptBasisInfoServiceV3/getAphusDtlInfoV3"]
FIELDS = ["parkGround", "parkUnder", "busMin", "subwayMin", "subway", "convenient", "education", "welfare", "elevators", "cctv", "fetched"]


def load(n, d):
    try:
        return json.load(open(P(n), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def get(path, q):
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    last = None
    for i in range(2):
        try:
            req = urllib.request.Request(BASE + path + "?" + urllib.parse.urlencode(dict(q, serviceKey=k)), headers={"User-Agent": "turnoko-fit"})
            with urllib.request.urlopen(req, timeout=20) as r:
                t = r.read().decode("utf-8", errors="replace")
            try:
                return json.loads(t)
            except ValueError:
                return {"_raw": t[:300]}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep((3, 8)[i])
    return {"_err": str(last)}


def item(j):
    b = (j.get("response") or j).get("body") or {}
    it = b.get("item", b.get("items"))
    if isinstance(it, dict) and "item" in it:
        it = it["item"]
    if isinstance(it, list):
        it = it[0] if it else {}
    return it if isinstance(it, dict) else {}


def num(v):
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return None


def pick_detail(code):
    for path in DETAIL:
        it = item(get(path, {"kaptCode": code, "type": "json"}))
        if it:
            return path, it
    return None, {}


def probe():
    K = load("kapt.json", {"apts": {}})
    code = next(iter(K["apts"]), None)
    print("단지", code, K["apts"].get(code, [""])[0])
    for path in DETAIL:
        j = get(path, {"kaptCode": code, "type": "json"})
        it = item(j)
        print(path, "→", sorted(it.keys()) if it else (j.get("_raw") or j.get("_err") or str(j)[:200]))
    # 관리비: 서비스 이름 후보를 차례로 확인 (활용 신청이 안 된 서비스는 거부 응답)
    ym = (datetime.now(KST).replace(day=1) - timedelta(days=40)).strftime("%Y%m")
    for path in ["AptCmpxFeeServiceV2/getAptCmpxFeeV2", "AptCmpxFeeService/getAptCmpxFee",
                 "AptCmpxFeeService2/getAptCmpxFee2", "AptCommonMntnCostServiceV2/getHsmpCommonMntnCostV2"]:
        j = get(path, {"kaptCode": code, "searchDate": ym, "type": "json"})
        it = item(j)
        print(path, ym, "→", sorted(it.keys()) if it else (j.get("_raw") or j.get("_err") or str(j)[:200]))


def main():
    if not os.environ.get("DATA_GO_KR_KEY", "").strip():
        print("DATA_GO_KR_KEY 없음")
        return
    K = load("kapt.json", {"apts": {}})
    D = load("kapt-detail.json", {"meta": {}, "apts": {}})
    today = datetime.now(KST).strftime("%Y-%m-%d")
    old = (datetime.now(KST) - timedelta(days=30)).strftime("%Y-%m-%d")
    todo = [c for c in K["apts"] if c not in D["apts"] or (D["apts"][c][-1] or "") < old]
    print(f"{CITY} 단지 {len(K['apts'])}곳, 상세 정보 받을 곳 {len(todo)}")
    used, ok = D.get("meta", {}).get("service") or DETAIL[-1], 0
    from concurrent.futures import ThreadPoolExecutor

    def one(c):
        path, it = pick_detail(c)   # V6 → V5 → V4 → V3 순서로, 되는 것을 쓴다
        return c, path, it
    with ThreadPoolExecutor(3) as ex:
        res = list(ex.map(one, todo))
    for c, path, it in res:
        if not it:
            continue
        used = path
        D["apts"][c] = [num(it.get("kaptdPcnt")), num(it.get("kaptdPcntu")), it.get("kaptdWtimebus") or "", it.get("kaptdWtimesub") or "",
                        " ".join(x for x in [it.get("subwayLine") or "", it.get("subwayStation") or ""] if x),
                        it.get("convenientFacility") or "", it.get("educationFacility") or "", it.get("welfareFacility") or "",
                        num(it.get("kaptdEcnt")), num(it.get("kaptdCccnt")), today]
        ok += 1
    for c in list(D["apts"]):
        if c not in K["apts"]:
            D["apts"].pop(c)
    D["meta"] = {"source": "국토교통부 공동주택 기본 정보제공 서비스 상세 정보 (K-apt)", "service": used, "fields": FIELDS, "updated": today}
    json.dump(D, open(P("kapt-detail.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"상세 정보 새로 받음 {ok}, 전체 {len(D['apts'])} ({used})")


if __name__ == "__main__":
    probe() if sys.argv[1:] == ["probe"] else main()
