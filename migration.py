"""행정안전부 지역별 인구이동 현황(15108093) → migration.json (행정동·월별 전입·전출, 연령, 어디서 왔고 어디로 갔는지)
  DATA_GO_KR_KEY=... MIG_MONTHS=12 MIG_BUDGET=1500 python migration.py
- 청주 4개 구·충주시 각각: 들어온 이동(전입지=우리 구, 전출지=전국) / 나간 이동(전입지=전국, 전출지=우리 구)
- 행정동 단위 그대로 저장. 법정동으로 나누지 않는다.
- 같은 구 안 동끼리 옮긴 것도 그 동 입장에서는 전입·전출이라 포함하고, 범위별(같은 구·같은 시·도 안·다른 시도)로 따로 센다.
- 이어받기: 받은 달은 다시 받지 않는다(최근 2달은 늦게 고쳐질 수 있어 다시 받음). 호출 수 예산(MIG_BUDGET)을 넘으면 저장하고 멈춘다.
"""
import os
import time
from datetime import date, timedelta

from nd_common import portal_ok, CALLS, STOP, get_json, items_of, load, log_run, save, total_of

URL = "https://apis.data.go.kr/1741000/ppltnDataStus/selectPpltnDataStus"
ALL = "1000000000"   # 전국 (응답에서 확인: 전출지에 넣으면 모든 시도가 나옴)
REG = {"4311100000": "청주", "4311200000": "청주", "4311300000": "청주", "4311400000": "청주", "4313000000": "충주"}
AGES = [(0, 9), (10, 19), (20, 29), (30, 39), (40, 49), (50, 59), (60, 69), (70, 110)]
OUT = "migration.json"


def months_back(n, lag=2):
    """조회 가능한 가장 최근 달(lag달 전)부터 n달"""
    t = date.today().replace(day=1)
    y, m = t.year, t.month - lag
    while m <= 0:
        y, m = y - 1, m + 12
    out = []
    for _ in range(n):
        out.append(f"{y:04d}{m:02d}")
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        if out[-1] < "202210":
            out.pop()
            break
    return out


def ages(it):
    r = []
    for a, b in AGES:
        s = 0
        for k in range(a, b + 1):
            for sx in ("male", "feml"):
                try:
                    s += int(it.get(f"{sx}{k}AgeNmprCnt") or 0)
                except ValueError:
                    pass
        r.append(s)
    return r


def scope(ours, other):
    """이동 범위: 0 같은 구(시), 1 같은 시 다른 구, 2 충북 안 다른 시군, 3 다른 시도"""
    if ours[:5] == other[:5]:
        return 0
    if ours[:4] == other[:4] and ours[:2] == "43":
        return 1
    if ours[:2] == other[:2]:
        return 2
    return 3


def fetch(region, ym, inbound, budget):
    q = {"srchFrYm": ym, "srchToYm": ym, "lv": 3, "type": "JSON", "numOfRows": int(os.environ.get("MIG_ROWS", "1000")), "pageNo": 1,
         "mvinAdmmCd": region if inbound else ALL, "mvtAdmmCd": ALL if inbound else region}
    rows, total, page = [], None, 1
    while True:
        if CALLS["n"] >= budget:
            return None
        q["pageNo"] = page
        o = get_json(URL, q, tries=3, timeout=25)
        if o is None:
            return None
        its = items_of(o)
        total = total_of(o) if total is None else total
        rows += its
        if not its or len(rows) >= (total or 0):
            break
        page += 1
        time.sleep(0.1)
    return rows


def main():
    if not portal_ok("https://apis.data.go.kr/1741000/ppltnDataStus/selectPpltnDataStus", {"srchFrYm": "202610", "srchToYm": "202610", "lv": 2, "type": "JSON", "numOfRows": 1, "pageNo": 1, "mvinAdmmCd": "4311000000", "mvtAdmmCd": "4300000000"}):
        return
    n = int(os.environ.get("MIG_MONTHS", "12"))
    budget = int(os.environ.get("MIG_BUDGET", "1500"))
    t_end = time.time() + int(os.environ.get("MIG_SECONDS", "1080"))   # 단계 시간 제한(timeout 1200)보다 먼저 멈추고 저장
    D = load(OUT, {"meta": {}, "units": {}, "done": {}})
    want = months_back(n)
    recent = set(want[:2])
    memo = {}   # 청주 구 코드 4개는 포털이 매번 청주시 전체 행을 돌려줌(2026-12-19 확인: 구마다 같은 3,612건) → 한 번 받은 응답을 같은 달·방향의 다른 구에 다시 씀
    for ym in want:
        for region, city in REG.items():
            for inbound in (True, False):
                key = f"{region}|{ym}|{'in' if inbound else 'out'}"
                dn = D["done"].get(key)
                got = dn.get("got", "") if isinstance(dn, dict) else ""
                if dn is not None and (ym not in recent or got >= (date.today() - timedelta(days=7)).isoformat()):
                    continue   # 받은 달은 건너뜀. 최근 2달만 일주일에 한 번 다시 받음(늦은 신고 반영)
                if time.time() > t_end:
                    D["meta"]["stopped"] = f"시간 제한으로 {key} 앞에서 멈춤 (다음 실행 때 이어받음)"
                    return finish(D)
                mk = (city, ym, inbound)
                rows = None
                if mk in memo:
                    side = "mvinAdmmCd" if inbound else "mvtAdmmCd"
                    if any(str(it.get(side, "")).startswith(region[:5]) for it in memo[mk]):
                        rows = memo[mk]   # 이미 받은 응답에 이 구의 행정동이 들어 있음 → 다시 요청하지 않음
                if rows is None:
                    rows = fetch(region, ym, inbound, budget)
                    if rows is not None:
                        memo[mk] = rows
                if rows is None:
                    D["meta"]["stopped"] = f"예산·오류로 {key}에서 멈춤 (다음 실행 때 이어받음)"
                    return finish(D)
                agg = {}
                for it in rows:
                    ours = it["mvinAdmmCd"] if inbound else it["mvtAdmmCd"]
                    other = it["mvtAdmmCd"] if inbound else it["mvinAdmmCd"]
                    if not ours.startswith(region[:5]):
                        continue
                    nm = (it.get("mvinDongNm") if inbound else it.get("mvtDongNm")) or ""
                    try:
                        tot = int(it.get("totNmprCnt") or 0)
                    except ValueError:
                        tot = 0
                    if not tot or not nm:
                        continue
                    a = agg.setdefault(ours, {"name": nm, "t": 0, "age": [0] * 8, "sc": [0] * 4, "p": {}})
                    a["t"] += tot
                    a["age"] = [x + y for x, y in zip(a["age"], ages(it))]
                    a["sc"][scope(ours, other)] += tot
                    pn = ((it.get("mvtCtpvNm") if inbound else it.get("mvinCtpvNm")) or "") + " " + ((it.get("mvtSggNm") if inbound else it.get("mvinSggNm")) or "")
                    a["p"][pn.strip()] = a["p"].get(pn.strip(), 0) + tot
                for code, a in agg.items():
                    u = D["units"].setdefault(code, {"city": city, "name": a["name"], "m": {}})
                    u["name"] = a["name"]
                    mm = u["m"].setdefault(ym, {})
                    mm["i" if inbound else "o"] = [a["t"], a["age"], a["sc"], dict(sorted(a["p"].items(), key=lambda x: -x[1])[:8])]
                D["done"][key] = {"n": len(rows), "got": date.today().isoformat()}
                print(key, len(rows), "건, 호출", CALLS["n"], flush=True)
                finish(D)   # 한 묶음(지역·달·방향)을 받을 때마다 저장 — 단계가 강제로 끝나도 받은 만큼은 남는다
    D["meta"].pop("stopped", None)
    finish(D)


def finish(D):
    ms = sorted({m for u in D["units"].values() for m in u["m"]})
    D["meta"].update({"source": "행정안전부 지역별 인구이동 현황(주민등록 전입신고 기준, 매월 말 집계)", "months": [ms[0], ms[-1]] if ms else None,
                      "updated": date.today().isoformat(), "unit": "행정동(법정동으로 나누지 않음)",
                      "fields": "m[YYYYMM] = {i: 들어옴, o: 나감} 각각 [합계, 연령 0-9…70+ 8칸, 범위(같은 구·같은 시 다른 구·충북 다른 시군·다른 시도), 상위 8개 상대 지역]",
                      "calls": CALLS["n"]})
    save(OUT, D)
    log_run("인구이동", {"months": D["meta"]["months"], "units": len(D["units"]), "stopped": D["meta"].get("stopped")})
    print("저장:", len(D["units"]), "개 행정동,", D["meta"]["months"], "호출", CALLS["n"], D["meta"].get("stopped", ""))


if __name__ == "__main__":
    main()
