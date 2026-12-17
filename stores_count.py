"""상가(상권)정보 전 업종 개수를 동네별로 센다 (땅따먹기 릴스 지표용, 사이트는 아직 안 씀)
  python stores_count.py   → stores-count.json, stores-points.json
stores-points.json: 가게마다 [업종 번호, 위도, 경도]만 (가게 이름·주소 없음). 상권 점수 '집에서 1㎞ 안' 계산용 (2026-12-17).
인증키: DATA_GO_KR_KEY  ·  소상공인시장진흥공단_상가(상권)정보_API storeListInDong (시군구 단위)
저장: 업종(대|중|소분류) 목록 + [시군구코드|행정동|법정동] 별 업종 개수. 가게 이름은 저장하지 않음.
"""
import gzip, hashlib, json, os, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from stores_api import get

HERE = os.path.dirname(os.path.abspath(__file__))
SGG = ["43111", "43112", "43113", "43114", "43130"]
URL = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong"


def main():
    cats, cnt, total = {}, defaultdict(lambda: defaultdict(int)), {}
    pts, nopos = [], 0
    snap = []   # 월별 스냅샷: [상가업소번호, 업종 소분류 코드, 위도, 경도, 이름 해시 8자] (상호·주소는 저장 안 함)
    for sg in SGG:
        page, n = 1, 0
        while True:
            j = get(URL, {"divId": "signguCd", "key": sg, "numOfRows": 1000, "pageNo": page, "type": "json"})
            body = j.get("body") or {}
            items = body.get("items") or []
            for it in items:
                c = f'{it.get("indsLclsNm","")}|{it.get("indsMclsNm","")}|{it.get("indsSclsNm","")}'
                ci = cats.setdefault(c, len(cats))
                cnt[f'{sg}|{it.get("adongNm","")}|{it.get("ldongNm","")}'][ci] += 1
                try:
                    pts.append([ci, round(float(it["lat"]), 5), round(float(it["lon"]), 5)])
                except (KeyError, TypeError, ValueError):
                    nopos += 1
                if it.get("bizesId"):
                    try:
                        la, lo = round(float(it["lat"]), 5), round(float(it["lon"]), 5)
                    except (KeyError, TypeError, ValueError):
                        la = lo = None
                    nh = hashlib.sha1((it.get("bizesNm") or "").strip().encode("utf-8")).hexdigest()[:8]
                    snap.append([it["bizesId"], it.get("indsSclsCd") or "", la, lo, nh])
                n += 1
            tc = int(body.get("totalCount") or 0)
            if not items or page * 1000 >= tc:
                break
            page += 1
            time.sleep(0.2)
        total[sg] = n
        print(f"상가 {sg}: {n}곳 (totalCount {tc})", flush=True)
    if sum(total.values()) < 20000:
        sys.exit(f"받은 자료가 너무 적어 저장하지 않습니다 ({total}).")
    out = {"meta": {"source": "소상공인시장진흥공단 상가(상권)정보 API",
                    "got": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d"),
                    "total": total, "key": "시군구코드|행정동|법정동", "note": "업종 = 대분류|중분류|소분류"},
           "cats": sorted(cats, key=cats.get),
           "places": {k: dict(sorted(v.items())) for k, v in sorted(cnt.items())}}
    json.dump(out, open(os.path.join(HERE, "stores-count.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"stores-count.json: 업종 {len(cats)}개, 동네 {len(cnt)}곳")
    if len(pts) < 0.95 * sum(total.values()):
        sys.exit(f"좌표 있는 가게가 너무 적어 stores-points.json을 저장하지 않습니다 ({len(pts)}/{sum(total.values())}).")
    json.dump({"meta": {"source": out["meta"]["source"], "got": out["meta"]["got"], "fields": ["업종 번호(stores-count.json cats)", "위도", "경도"],
                        "no_position": nopos},
               "points": sorted(pts)},
              open(os.path.join(HERE, "stores-points.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"stores-points.json: {len(pts)}곳 (좌표 없음 {nopos})")
    # 월별 스냅샷 (자료 전용 브랜치 data-stores 에 보관, 사이트 저장소에는 올리지 않음)
    ids = {r[0] for r in snap}
    codes = sorted({r[1] for r in snap})
    meta = {"source": out["meta"]["source"], "got": out["meta"]["got"], "count": len(snap), "unique_ids": len(ids),
            "by_sgg": total, "fields": ["상가업소번호", "업종 소분류 코드", "위도", "경도", "상호 해시(sha1 앞 8자)"],
            "codes_hash": hashlib.sha1("|".join(codes).encode()).hexdigest()[:12], "codes_n": len(codes)}
    with gzip.open(os.path.join(HERE, "stores-snap.json.gz"), "wt", encoding="utf-8") as f:
        json.dump({"meta": meta, "rows": sorted(snap)}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"stores-snap.json.gz: {len(snap)}곳 (번호 중복 {len(snap) - len(ids)}), 업종 코드 {len(codes)}개")


if __name__ == "__main__":
    main()
