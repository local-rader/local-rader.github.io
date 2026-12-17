"""건축물대장 총괄표제부(getBrRecapTitleInfo)로 아파트 필지의 주차 대수 보완 → recap-park.json / chungju/recap-park.json
  DATA_GO_KR_KEY=... TURNOKO_CITY=청주 RECAP_BUDGET=1200 python recap_park.py
- 대상: aging.json의 아파트 단지 필지(건축물대장 기준)와 K-apt 주소 필지.
- 총괄표제부는 필지(대지) 전체의 합계라서, 한 필지에 단지가 여럿이면 fit_build에서 쓰지 않는다(같은 주차 합계를 여러 단지에 반복하지 않음).
- 주차 칸이 모두 비었거나 0이면 '자료 없음'(0대로 보지 않음).
- 이어받기: 90일 안에 받은 필지는 건너뜀.
"""
import os
import time
from datetime import date, timedelta

import apt_match
from nd_common import portal_ok, CALLS, get_json, items_of, load, log_run, save

URL = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrRecapTitleInfo"
CITY = os.environ.get("TURNOKO_CITY", "청주")
D = "" if CITY == "청주" else "chungju/"
PARK = ("indrAutoUtcnt", "oudrAutoUtcnt", "indrMechUtcnt", "oudrMechUtcnt")


def num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def main():
    if not portal_ok("https://apis.data.go.kr/1613000/BldRgstHubService/getBrRecapTitleInfo", {"sigunguCd": "43113", "bjdongCd": "11300", "platGbCd": "0", "bun": "1258", "ji": "0000", "_type": "json", "numOfRows": 1, "pageNo": 1}):
        return
    budget = int(os.environ.get("RECAP_BUDGET", "1200"))
    out = load(D + "recap-park.json", {"meta": {}, "pnu": {}})
    stale = (date.today() - timedelta(days=90)).isoformat()
    AG = load(D + "aging.json", {"complexes": []})["complexes"]
    K = load(D + "kapt.json", {"apts": {}})["apts"]
    pnus = {c["pnu"] for c in AG if c.get("pnu")}
    for code, (nm, bjd, addr, hh, ud) in K.items():
        p = apt_match.kapt_pnu(bjd, addr)
        if p:
            pnus.add(p)
    # 주차 자료가 없는 대장 단지의 필지를 먼저 받는다(순위 공개 조건의 병목이 주차라서)
    prio = {c["pnu"] for c in AG if c.get("pnu") and not c.get("park")}
    todo = sorted([p for p in pnus if (out["pnu"].get(p) or {}).get("got", "") < stale], key=lambda p: (p not in prio, p))
    print(CITY, "주차 없는 단지 필지 먼저:", sum(1 for p in todo if p in prio))
    print(CITY, "필지", len(pnus), "받을 곳", len(todo))
    for p in todo:
        if CALLS["n"] >= budget:
            out["meta"]["stopped"] = "호출 예산에서 멈춤 — 다음 실행 때 이어받음"
            break
        q = {"sigunguCd": p[:5], "bjdongCd": p[5:10], "platGbCd": str(int(p[10]) - 1) if p[10] in "12" else "0", "bun": p[11:15], "ji": p[15:19],
             "_type": "json", "numOfRows": 20, "pageNo": 1}
        o = get_json(URL, q, tries=3, timeout=25)
        if CALLS["n"] % 50 == 0:
            print(f"  {CITY} 호출 {CALLS['n']}, 받은 필지 {sum(1 for v in out['pnu'].values() if v.get('got') == date.today().isoformat())}", flush=True)
        if o is None:
            continue
        its = items_of(o)
        prev = out["pnu"].get(p) or {}
        if not its and prev.get("park"):   # 이번 응답이 비었으면 지난번 주차 자료를 지우지 않고 확인 날짜만 남긴다
            prev["checked_empty"] = date.today().isoformat()
            continue
        rec = {"got": date.today().isoformat(), "n": len(its)}
        if its:
            park = sum(num(it.get(k)) for it in its for k in PARK) or sum(num(it.get("totPkngCnt")) for it in its)   # 칸별이 비면 총주차수
            rec.update(park=park or None, hh=sum(num(it.get("hhldCnt")) for it in its) or None,
                       name=(its[0].get("bldNm") or "").strip(), fields=sorted(its[0].keys()) if not out["meta"].get("fields") else None)
            if rec.get("fields"):
                out["meta"]["fields"] = rec.pop("fields")
            else:
                rec.pop("fields", None)
        out["pnu"][p] = rec
        if len(out["pnu"]) % 50 == 0:
            save(D + "recap-park.json", out)   # 중간 저장
        time.sleep(0.05)
    else:
        out["meta"].pop("stopped", None)
    have = sum(1 for v in out["pnu"].values() if v.get("park"))
    out["meta"].update(source="국토교통부 건축HUB 건축물대장 총괄표제부", updated=date.today().isoformat(), pnus=len(out["pnu"]), with_park=have,
                       note="필지 전체 합계. 주차 칸이 비거나 0이면 자료 없음", calls=CALLS["n"])
    save(D + "recap-park.json", out, indent=None)
    log_run("총괄표제부 " + CITY, {"pnus": len(out["pnu"]), "with_park": have})
    print("저장: 필지", len(out["pnu"]), "주차 있음", have, "호출", CALLS["n"])


if __name__ == "__main__":
    main()
