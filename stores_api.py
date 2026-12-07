"""학교 좌표·상가정보를 API로 받아 생활권 시설 파일을 만든다 (CSV를 손으로 받던 일을 대신함)
  → facilities.json (학교·병원·약국·슈퍼), extra.json (학원·대형점), schools.json (학교급까지 든 학교 목록)
  python stores_api.py          # 청주 (TURNOKO_CITY=충주 면 chungju/)
인증키: DATA_GO_KR_KEY
  전국초중등학교위치표준데이터 API  api.data.go.kr/openapi/tn_pubr_public_elesch_mskul_lc_api
  소상공인시장진흥공단_상가(상권)정보_API (15012005)  B553077/api/open/sdsc2/storeListInDong (시군구 단위)
받은 자료를 내려받기 CSV와 같은 열 이름으로 바꿔 make_facilities.py·make_extra.py를 그대로 돌린다.
"""
import csv, json, os, sys, tempfile, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
SGG = {"청주": ["43111", "43112", "43113", "43114"], "충주": ["43130"]}[CITY]
KST = timezone(timedelta(hours=9))


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("DATA_GO_KR_KEY가 없습니다.")
    return k


def get(url, q):
    q = dict(q, serviceKey=key())
    last = None
    for i in range(5):
        try:
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-stores"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8", errors="replace"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep((3, 8, 15, 30, 45)[i])
    raise RuntimeError(f"{url} 접속 실패: {last}")


def schools():
    url = "https://api.data.go.kr/openapi/tn_pubr_public_elesch_mskul_lc_api"
    out, page, ref = [], 1, ""
    while True:
        j = get(url, {"pageNo": page, "numOfRows": 1000, "type": "json"})
        body = (j.get("response") or j).get("body") or {}
        items = (body.get("items") or {})
        items = items.get("item", []) if isinstance(items, dict) else items
        for it in items:
            if CITY + "시" in (it.get("lnmadr") or "") + " " + (it.get("rdnmadr") or ""):
                out.append(it)
                ref = max(ref, it.get("referenceDate") or "")
        total = int(body.get("totalCount") or 0)
        if not items or page * 1000 >= total:
            break
        page += 1
    print(f"학교: 전국 {total}곳 중 {CITY} {len(out)}곳 (기준일 {ref})")
    return out, ref


def stores():
    url = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong"
    out = []
    for sg in SGG:
        page = 1
        while True:
            j = get(url, {"divId": "signguCd", "key": sg, "numOfRows": 1000, "pageNo": page, "type": "json"})
            body = j.get("body") or {}
            items = body.get("items") or []
            out += items
            total = int(body.get("totalCount") or 0)
            if not items or page * 1000 >= total:
                break
            page += 1
            time.sleep(0.2)
        print(f"상가 {sg}: {total}곳", flush=True)
    return out


def write_csv(path, rows, cols):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([c for c, _ in cols])
        for it in rows:
            w.writerow([it.get(k, "") for _, k in cols])


def main():
    sc, ref = schools()
    st = stores()
    if len(sc) < 20 or len(st) < 1000:
        sys.exit(f"받은 자료가 너무 적어 저장하지 않습니다 (학교 {len(sc)}, 상가 {len(st)}).")
    tmp = tempfile.mkdtemp()
    sp, cp = os.path.join(tmp, "school.csv"), os.path.join(tmp, "stores.csv")
    write_csv(sp, sc, [("학교명", "schoolNm"), ("학교급구분", "schoolSe"), ("운영상태", "operSttus"), ("소재지지번주소", "lnmadr"),
                       ("소재지도로명주소", "rdnmadr"), ("위도", "latitude"), ("경도", "longitude")])
    write_csv(cp, st, [("상호명", "bizesNm"), ("지점명", "brchNm"), ("상권업종대분류명", "indsLclsNm"), ("상권업종중분류명", "indsMclsNm"),
                       ("상권업종소분류명", "indsSclsNm"), ("시도명", "ctprvnNm"), ("시군구명", "signguNm"), ("법정동명", "ldongNm"),
                       ("위도", "lat"), ("경도", "lon")])
    ym = datetime.now(KST).strftime("%Y-%m-%d")
    import make_facilities, make_extra
    sys.argv = ["make_facilities.py", sp, cp]
    make_facilities.main()
    make_extra.main(cp)
    fp, ep = os.path.join(HERE, CITY_DIR, "facilities.json"), os.path.join(HERE, CITY_DIR, "extra.json")
    F = json.load(open(fp, encoding="utf-8"))
    F["meta"]["sources"] = {
        "school": f"전국초중등학교위치표준데이터 API (한국교육시설안전원, 기준일 {ref})",
        "hospital": f"소상공인시장진흥공단 상가(상권)정보 API, {ym} 받음 (보건의료 › 병원·의원, 치과·한의원 제외)",
        "pharmacy": f"소상공인시장진흥공단 상가(상권)정보 API, {ym} 받음 (의약·화장품 소매 › 약국)",
        "mart": f"소상공인시장진흥공단 상가(상권)정보 API, {ym} 받음 (종합 소매 › 슈퍼마켓·편의점)"}
    json.dump(F, open(fp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    E = json.load(open(ep, encoding="utf-8"))
    E["meta"]["source"] = f"소상공인시장진흥공단 상가(상권)정보 API, {ym} 받음"
    json.dump(E, open(ep, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # 학교급까지 든 목록 (단지에서 가까운 초등학교 거리 계산용)
    S = [[it["schoolNm"], it.get("schoolSe", ""), round(float(it["latitude"]), 6), round(float(it["longitude"]), 6),
          it.get("rdnmadr") or it.get("lnmadr") or ""]
         for it in sc if it.get("operSttus") == "운영" and it.get("latitude") and it.get("longitude")]
    json.dump({"meta": {"source": f"전국초중등학교위치표준데이터 API (기준일 {ref})", "fields": ["name", "level", "lat", "lng", "addr"]},
               "schools": sorted(S)}, open(os.path.join(HERE, CITY_DIR, "schools.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print(f"schools.json: {len(S)}곳 (초 {sum(1 for s in S if s[1] == '초등학교')})")


if __name__ == "__main__":
    main()
