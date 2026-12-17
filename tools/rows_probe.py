"""한 번에 받을 수 있는 줄 수(numOfRows) 시험: 100줄과 1000줄을 각각 1번씩 호출해 받은 건수와 시간을 비교 (호출 4번)."""
import json, os, sys, time
sys.path.insert(0, ".")
from nd_common import get_json, items_of, total_of
R = {}
for name, url, base in (
    ("인구이동", "https://apis.data.go.kr/1741000/ppltnDataStus/selectPpltnDataStus",
     {"srchFrYm": "202610", "srchToYm": "202610", "lv": 3, "type": "JSON", "pageNo": 1, "mvinAdmmCd": "4311100000", "mvtAdmmCd": "1000000000"}),
    ("일반음식점", "https://apis.data.go.kr/1741000/general_restaurants/info", {"pageNo": 1, "returnType": "json"})):
    for n in (100, 1000):
        t0 = time.time()
        o = get_json(url, {**base, "numOfRows": n}, tries=1, timeout=60)
        s = json.dumps(o, ensure_ascii=False) if o else ""
        R[f"{name} {n}줄"] = {"응답": bool(o), "초": round(time.time() - t0, 1), "받은항목": len(items_of(o)) if o else 0, "전체": total_of(o) if o else None}
        print(name, n, R[f"{name} {n}줄"], flush=True)
os.makedirs("audit", exist_ok=True)
json.dump(R, open("audit/rows-probe.json", "w"), ensure_ascii=False, indent=1)
