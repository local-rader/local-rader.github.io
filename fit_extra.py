"""맞춤 추천 추가 자료 → fit-extra.json (충주는 chungju/fit-extra.json)
  python fit_extra.py           # 청주 (TURNOKO_CITY=충주)

1) 공원: 전국도시공원정보표준데이터 API (공공데이터 15012890)  → 단지에서 가장 가까운 공원·거리
2) 주차장: 전국주차장정보표준데이터 API (15012896)            → 단지 반경 500m 안 공영 주차장 수·구획 수
3) 배정 초등학교: school-zones.json (한국교육시설안전원 초등학교통학구역 SHP 15159265을 청주·충주만 잘라 WGS84로 바꾼 것)
   단지 좌표가 들어가는 단독 학구와 공동학구를 찾는다. python fit_extra.py zone 은 이것만 다시 계산.
결과는 단지 키 "구|동네|단지명" 기준. 인증키 DATA_GO_KR_KEY.
"""
import csv, io, json, math, os, re, sys, time, urllib.parse, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)
ADDR = {"청주": "청주시", "충주": "충주시"}[CITY]
UA = {"User-Agent": "Mozilla/5.0 (turnoko-fit)"}


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


def fget(url, timeout=60):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep((3, 10, 20)[i])
    raise RuntimeError(f"{url[:80]} 실패: {last}")


def std_api(name):
    """표준데이터 API 전체를 받아 이 도시 주소만 남긴다"""
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    out, page = [], 1
    while True:
        q = urllib.parse.urlencode({"serviceKey": k, "pageNo": page, "numOfRows": 1000, "type": "json"})
        try:
            j = json.loads(fget(f"https://api.data.go.kr/openapi/{name}?{q}").decode("utf-8", errors="replace"))
        except Exception as e:  # noqa: BLE001
            print("  ", name, "실패", str(e)[:200])
            return None
        body = (j.get("response") or j).get("body") or {}
        if not body:
            print("  ", name, "응답 이상:", str(j)[:300])
            return None
        items = body.get("items") or []
        if isinstance(items, dict):
            items = items.get("item") or []
        for it in items:
            if ADDR in (it.get("rdnmadr") or "") + (it.get("lnmadr") or ""):
                out.append(it)
        total = int(body.get("totalCount") or 0)
        if page * 1000 >= total or not items:
            break
        page += 1
    print(f"  {name}: {ADDR} {len(out)}곳")
    return out


def fnum(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def portal_file(dataset):
    """공공데이터포털 파일데이터 페이지에서 첫 파일을 내려받는다"""
    html = fget(f"https://www.data.go.kr/data/{dataset}/fileData.do").decode("utf-8", errors="replace")
    m = re.search(r"atchFileId['\"]?\s*[:=]\s*['\"]?(FILE_[0-9A-Za-z]+)", html) or re.search(r"(FILE_\d{12,})", html)
    if not m:
        hints = sorted(set(re.findall(r"[A-Za-z_]*(?:atch|file|down|Detail|uddi|publicDataPk)[A-Za-z_]*\s*[:=(]\s*['\"]?[\w\-./?=&%]{3,80}", html)))[:40]
        print("  파일 단서:", hints)
        raise RuntimeError(f"{dataset} 파일 번호를 못 찾음")
    sn = re.search(r"fileDetailSn['\"]?\s*[:=]\s*['\"]?(\d+)", html)
    url = f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={m.group(1)}&fileDetailSn={sn.group(1) if sn else 1}"
    data = fget(url, timeout=300)
    print(f"  {dataset}: {len(data) // 1024}KB")
    return data


def school_zones(apts):
    """school-zones.json(초등학교 통학구역, 청주·충주만 잘라 둔 것)에서 단지 좌표가 들어가는 구역을 찾는다.
    원본: 한국교육시설안전원 초등학교통학구역 SHP(15159265) — 3월·9월 새 판이 나오면 운영자가 받아 다시 만든다."""
    Z = load(os.path.join(HERE, "school-zones.json"), {"zones": []})["zones"]
    Z = [z for z in Z if z["c"] == CITY]
    if not Z:
        raise RuntimeError("school-zones.json 없음")
    for z in Z:
        xs = [p[0] for r in z["r"] for p in r]; ys = [p[1] for r in z["r"] for p in r]
        z["bb"] = (min(xs), min(ys), max(xs), max(ys))

    def inside(z, x, y):
        if not (z["bb"][0] <= x <= z["bb"][2] and z["bb"][1] <= y <= z["bb"][3]):
            return False
        hit = False
        for ring in z["r"]:
            j = len(ring) - 1
            for i in range(len(ring)):
                xi, yi = ring[i]; xj, yj = ring[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                    hit = not hit
                j = i
        return hit
    out = {}
    for key, (lat, lng) in apts.items():
        own = [z["n"] for z in Z if z["gb"] == "0" and inside(z, lng, lat)]
        joint = [z["n"] for z in Z if z["gb"] != "0" and inside(z, lng, lat)]
        if own or joint:
            out[key] = [own[0] if own else "", joint[0] if joint else ""]
    print(f"  배정 초등학교 찾은 단지 {len(out)}/{len(apts)}")
    return out


def main():
    A = load(P("apts.json"), {"apts": {}})["apts"]
    apts = {k: (v[0], v[1]) for k, v in A.items()}
    X = load(P("fit-extra.json"), {"meta": {}})
    try:
        X["zone"] = school_zones(apts)
        X["meta"]["zone"] = "한국교육시설안전원 초등학교통학구역(2026-09-20) — 단지 필지 무게중심이 들어가는 통학구역 [단독 학구, 공동학구]"
    except Exception as e:  # noqa: BLE001
        print("  통학구역 건너뜀:", e)
    if sys.argv[1:] == ["zone"]:
        json.dump(X, open(P("fit-extra.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        return
    parks = std_api("tn_pubr_public_cty_park_info_api")
    if parks is not None:
        pk = [(it.get("parkNm") or "", fnum(it.get("latitude")), fnum(it.get("longitude")), fnum(it.get("parkAr")) or 0) for it in parks]
        pk = [p for p in pk if p[1] and p[2]]
        near = {}
        for key, (lat, lng) in apts.items():
            best = min(((km(lat, lng, p[1], p[2]), p) for p in pk), default=None)
            big = min((km(lat, lng, p[1], p[2]) for p in pk if p[3] >= 10000), default=None)
            if best:
                near[key] = [best[1][0], int(best[0] * 1000), int(big * 1000) if big is not None else None]
        X["park"] = near
        X["meta"]["park"] = f"전국도시공원정보표준데이터, 공원 {len(pk)}곳 (가장 가까운 공원·이름·거리m, 1만㎡ 넘는 큰 공원까지 m)"
    lots = std_api("tn_pubr_prkplce_info_api")
    if lots is not None:
        lt = [(fnum(it.get("latitude")), fnum(it.get("longitude")), int(fnum(it.get("prkcmprt")) or 0), it.get("prkplceSe") or "") for it in lots]
        lt = [p for p in lt if p[0] and p[1]]
        pn = {}
        for key, (lat, lng) in apts.items():
            ins = [p for p in lt if km(lat, lng, p[0], p[1]) <= 0.5]
            pn[key] = [len(ins), sum(p[2] for p in ins)]
        X["parking"] = pn
        X["meta"]["parking"] = f"전국주차장정보표준데이터, 주차장 {len(lt)}곳 (반경 500m 안 주차장 수·구획 수)"
    json.dump(X, open(P("fit-extra.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(CITY, {k: len(v) for k, v in X.items() if k != "meta"})


if __name__ == "__main__":
    main()
