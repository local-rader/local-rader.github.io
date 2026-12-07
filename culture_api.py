"""문화기반시설 총람을 API로 확인해, 지금 culture.json보다 새 판이 나왔을 때만 바꾼다
  python culture_api.py          # 청주 (TURNOKO_CITY=충주 면 chungju/culture.json)
인증키: DATA_GO_KR_KEY
  한국문화정보원_전국문화기반시설총람 정보 조회서비스 (15125097)  B553457/rgnCltrFcltExmnv1/clif*
  필수 변수: instNm(빈칸이면 전체), pblshYr(발행연도)
culture.json 형식: [이름, 종류, 주소]. 공공도서관(생활권 도서관과 겹침)·지역문화재단(사무실)·국립도서관은 뺀다.
좌표는 newdata.py가 주소로 찾는다.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
OUT = os.path.join(HERE, CITY_DIR, "culture.json")
BASE = "https://apis.data.go.kr/B553457/rgnCltrFcltExmnv1/"
OPS = [("clifMsmv1", "박물관"), ("clifArglv1", "미술관"), ("clifClcnv1", "문예회관"), ("clifLclcv1", "지방문화원"),
       ("clifClhsv1", "문화의집"), ("clifLvclCntrv1", "생활문화센터"), ("clifLtrm1", "문학관")]
SKIP_NM = re.compile(r"Fndn|Mnbd|^inst|^sgg|^ctpv|Oper|Mng|Rprs|^telno|^hmpg", re.I)


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("DATA_GO_KR_KEY가 없습니다.")
    return k


def get(op, yr, page):
    q = {"serviceKey": key(), "instNm": "", "pblshYr": yr, "pageNo": page, "numOfRows": 1000, "resultType": "json"}
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(BASE + op + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-culture"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read().decode("utf-8", errors="replace"))
            body = (j.get("response") or {}).get("body") or {}
            data = body.get("data") or body.get("items") or []
            if isinstance(data, dict):
                data = data.get("item", [])
            return int(body.get("totalCount") or 0), data
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep((3, 8, 15, 30)[i])
    raise RuntimeError(f"{op} {yr} 접속 실패: {last}")


def fetch_all(op, yr):
    out, page = [], 1
    while True:
        total, data = get(op, yr, page)
        out += data
        if not data or page * 1000 >= total:
            return out
        page += 1


def name_of(it):
    for k, v in it.items():
        if k.endswith("Nm") and not SKIP_NM.search(k) and isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def main():
    cur = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"meta": {}, "culture": []}
    m = re.search(r"\((\d{4})\.1\.1 기준\)|발행 (\d{4})", cur["meta"].get("source", ""))
    have = int(m.group(1) or m.group(2)) if m else 0          # 지금 파일의 발행연도
    this = datetime.now(timezone(timedelta(hours=9))).year
    yr = next((y for y in range(this, this - 4, -1) if get("clifMsmv1", y, 1)[0] > 0), None)
    print(f"API 최신 발행연도 {yr}, 지금 culture.json 발행연도 {have}")
    if not yr or yr <= have:
        print("새 판이 아니라 culture.json을 그대로 둡니다.")
        return
    rows = []
    for op, typ in OPS:
        got = [it for it in fetch_all(op, yr) if f"{CITY}시" in str(it.get("instAddr") or "")]
        for it in got:
            nm, addr = name_of(it), re.sub(r"\s+", " ", str(it.get("instAddr") or "")).strip()
            if nm and addr:
                rows.append([nm, typ, addr])
        print(f"  {typ}: {CITY} {len(got)}곳")
    if len(rows) < max(5, len(cur["culture"]) // 2):
        sys.exit(f"받은 시설이 너무 적어({len(rows)}곳) 저장하지 않습니다.")
    cur = {"meta": {"source": f"한국문화정보원 전국문화기반시설총람 API (발행 {yr})",
                    "note": "공공도서관은 생활권 도서관(lib)과 겹쳐 제외, 지역문화재단은 사무실이라 제외", "fields": ["name", "type", "addr"]},
           "culture": sorted(rows, key=lambda r: (r[1], r[0]))}
    json.dump(cur, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"culture.json 저장: {len(rows)}곳")


if __name__ == "__main__":
    main()
