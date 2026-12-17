"""TAGO 버스 노선별 배차 정보 확보율 → tago-cover.json (나눠 받기·이어 받기)
  python tago_cover.py      # 청주(33010)·충주(33020) 노선 목록 → 노선마다 노선정보(getRouteInfoIem)
저장: 노선마다 [노선번호, 종류, 평일·토·일 배차 간격(분), 첫차, 막차]. 한 번에 TAGO_BUDGET초까지, 다음 실행 때 이어 받음.
배차 간격이 비어 있으면 '자료 없음'으로 두고 운행 없음으로 보지 않는다.
"""
import json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tago-cover.json")
BASE = "https://apis.data.go.kr/1613000/BusRouteInfoInqireService/"
CITIES = {"청주": 33010, "충주": 33020}
BUDGET = int(os.environ.get("TAGO_BUDGET", 15 * 60))


def get(op, **q):
    q.update({"serviceKey": os.environ["DATA_GO_KR_KEY"].strip(), "_type": "json"})
    url = BASE + op + "?" + urllib.parse.urlencode(q)
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "turnoko-tago"}), timeout=25) as r:
                j = json.loads(r.read().decode("utf-8", errors="replace"))
            body = j["response"].get("body")
            if not isinstance(body, dict):
                raise ValueError(str(j["response"].get("header")))
            it = (body.get("items") or {}).get("item") if isinstance(body.get("items"), dict) else None
            return int(body.get("totalCount") or 0), ([it] if isinstance(it, dict) else (it or []))
        except Exception:  # noqa: BLE001
            time.sleep(4 + 6 * i)
    return None, None


def main():
    try:
        D = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError):
        D = {"routes": {}, "lists": {}}
    deadline = time.time() + BUDGET
    for city, cc in CITIES.items():
        if city not in D["lists"]:
            ids, page = {}, 1
            while True:
                tot, its = get("getRouteNoList", cityCode=cc, pageNo=page, numOfRows=200)
                if its is None:
                    print(city, "노선 목록 실패 → 다음 실행 때 다시"); break
                for x in its:
                    if x.get("routeid"):
                        ids[x["routeid"]] = [x.get("routeno"), x.get("routetp")]
                if len(its) < 200:
                    D["lists"][city] = ids; break
                page += 1
    for city, cc in CITIES.items():
        for rid, (no, tp) in (D["lists"].get(city) or {}).items():
            if rid in D["routes"]:
                continue
            if time.time() > deadline:
                break
            _, its = get("getRouteInfoIem", cityCode=cc, routeId=rid)
            if its is None:
                continue
            it = its[0] if its else {}
            D["routes"][rid] = [city, no, tp, it.get("intervaltime"), it.get("intervalsattime"), it.get("intervalsuntime"),
                                it.get("startvehicletime"), it.get("endvehicletime")]
            time.sleep(0.12)
    summ = {}
    for city in CITIES:
        R = [v for v in D["routes"].values() if v[0] == city]
        has = lambda v, i: str(v[i] or "").strip() not in ("", "0")
        n = len(D["lists"].get(city) or {})
        summ[city] = {"routes": n, "checked": len(R), "weekday": sum(has(v, 3) for v in R), "sat": sum(has(v, 4) for v in R),
                      "sun": sum(has(v, 5) for v in R), "first_last": sum(has(v, 6) and has(v, 7) for v in R)}
    D["summary"] = summ
    json.dump(D, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main()
