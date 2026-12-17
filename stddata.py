"""공공데이터 표준데이터 2종 → urban-dev.json(도시개발사업), green.json(녹지)
  DATA_GO_KR_KEY=... python stddata.py
- 표준데이터는 지자체가 올린 것만 나온다. 전국 자료를 다 받아 충청북도 청주시·충주시만 남긴다.
- 청주·충주 자료가 없으면 빈 목록과 함께 '자료 없음'을 기록한다(지어내지 않음).
- 사업 단계(착공·준공)는 자료에 없으므로 판단하지 않는다. 사업 시작·종료 연월만 그대로 둔다.
"""
import time
from datetime import date

from nd_common import portal_ok, recent, CALLS, get_json, items_of, load, log_run, save, total_of

APIS = {
    "urban-dev.json": ("https://api.data.go.kr/openapi/tn_pubr_public_urban_dev_proj_api", "전국도시개발사업정보표준데이터"),
    "green.json": ("https://api.data.go.kr/openapi/tn_pubr_public_green_area_api", "전국녹지표준데이터"),
}
CITY = {"청주시": "청주", "충주시": "충주"}


def fetch_all(url):
    rows, page, total = [], 1, None
    while True:
        o = get_json(url, {"pageNo": page, "numOfRows": 100, "type": "json"}, tries=3, timeout=25)
        if o is None:
            return rows, total, f"{page}쪽에서 응답 없음"
        its = items_of(o)
        total = total_of(o) if total is None else total
        rows += its
        if not its or len(rows) >= (total or 0):
            return rows, total, None
        page += 1
        time.sleep(0.2)


def city_of(it):
    sido = it.get("ctpvNm") or it.get("ctprvnNm") or ""
    sgg = it.get("sggNm") or it.get("signguNm") or ""
    addr = " ".join(str(it.get(k) or "") for k in ("lctnRoadNmAddr", "lctnLotnoAddr", "rdnmadr", "lnmadr"))
    if "충청북도" not in sido + addr and "충북" not in sido:
        return None
    for k, v in CITY.items():
        if k in sgg or k in addr:
            return v
    return None


def main():
    if all(recent(out, 7) for out in APIS):   # 표준데이터는 자주 바뀌지 않아 일주일에 한 번만 받는다
        print("표준데이터: 7일 안에 다 받은 자료가 있어 이번에는 받지 않음")
        log_run("표준데이터 건너뜀(최근 자료 있음)", {})
        return
    if not portal_ok("https://api.data.go.kr/openapi/tn_pubr_public_urban_dev_proj_api", {"pageNo": 1, "numOfRows": 1, "type": "json"}):
        return
    for out, (url, name) in APIS.items():
        rows, total, err = fetch_all(url)
        keep = []
        sidos = {}
        for it in rows:
            sd = it.get("ctpvNm") or it.get("ctprvnNm") or "?"
            sidos[sd] = sidos.get(sd, 0) + 1
            c = city_of(it)
            if c:
                keep.append(dict(it, _city=c))
        prev = load(out, {})
        if err and prev.get("rows"):   # 이번에 끝까지 받지 못했으면 지난번 정상 자료를 그대로 둔다
            print(out, "일부만 받아 지난 자료 유지:", err)
            continue
        save(out, {"meta": {"source": name + " (공공데이터포털, 지자체 등록분)", "updated": date.today().isoformat(), "api_total": total,
                            "received": len(rows), "error": err, "sido_counts": sidos, "cheongju_chungju": len(keep),
                            "note": "청주·충주 자료가 0건이면 지자체가 아직 표준데이터로 등록하지 않은 것. 화면에는 '자료 준비 중'으로 둔다.",
                            "fields": sorted({k for it in rows[:200] for k in it})},
                   "rows": keep, "prev_count": len(prev.get("rows", []))}, indent=1)
        print(out, "전국", len(rows), "/", total, "→ 청주·충주", len(keep), "시도별", dict(sorted(sidos.items(), key=lambda x: -x[1])[:20]), err or "")
    log_run("표준데이터", {})
    print("호출", CALLS["n"])


if __name__ == "__main__":
    main()
