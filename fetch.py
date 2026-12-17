"""
동네레이더 데이터 수집기

건축HUB 건축인허가정보(국토교통부) API에서 청주시 4개 구(상당·서원·흥덕·청원)의 인허가 기록을 받아
permits.json(원장)에 합치고, 웹사이트가 읽는 data.js를 만든다.
새 구를 AREAS에 넣으면 다음 실행 때 그 구의 동·읍·면·리 코드를 찾고 2023년 이후 자료를 받는다.

사용법
  python fetch.py discover            아직 코드를 찾지 않은 구의 법정동·리 코드를 찾아 codes.json에 저장
  python fetch.py update              최근 14일 사이 바뀐 기록을 받아 합치기 (매일 자동 실행용)
  python fetch.py update --since 20230101   그 날짜 이후 바뀐 기록을 모두 받기 (처음 한 번)
  python fetch.py build               permits.json으로 data.js만 다시 만들기
  python fetch.py parcels             필지번호로 필지 중심 좌표와 개별공시지가를 받아 parcels.json에 저장

인증키는 환경변수로 받는다. 코드에 직접 적지 않는다.
  DATA_GO_KR_KEY  공공데이터포털 일반 인증키 (건축인허가)
  VWORLD_KEY      브이월드 인증키 (국토교통부 2D데이터 API, 연속지적도). 없으면 parcels는 건너뛴다.
표준 라이브러리만 사용하므로 설치할 패키지가 없다.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://apis.data.go.kr/1613000/ArchPmsHubService/getApBasisOulnInfo"
HERE = os.path.dirname(os.path.abspath(__file__))

# 도시 선택: TURNOKO_CITY=충주 로 실행하면 충주 자료를 chungju/ 폴더에 따로 저장 (기본 청주)
CITYK = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITYK]
CITY_ALL = CITYK + "시 전체"
BB = {"청주": (36.4, 36.95, 127.2, 127.8), "충주": (36.75, 37.25, 127.6, 128.2)}[CITYK]
CODES = os.path.join(HERE, CITY_DIR, "codes.json")
STORE = os.path.join(HERE, CITY_DIR, "permits.json")
SITE = os.path.join(HERE, CITY_DIR, "data.js")
PARCELS = os.path.join(HERE, CITY_DIR, "parcels.json")
TRADE_SUMMARY = os.path.join(HERE, CITY_DIR, "trades-summary.json")
PNUS = os.path.join(HERE, CITY_DIR, "pnus.json")  # 관리자 페이지(parcels-tool.html)가 받을 필지번호 목록
VWORLD = "https://api.vworld.kr/req/data"
KST = timezone(timedelta(hours=9))
PAUSE = 0.25  # 호출 사이 간격(초). 서버에 부담을 주지 않기 위함
MAX_EVENTS = 800
# 수집 지역 (시군구 코드, 이름). 순서대로 받는다.
AREAS = {"청주": [("43114", "청원구"), ("43111", "상당구"), ("43112", "서원구"), ("43113", "흥덕구")],
         "충주": [("43130", "충주시")]}[CITYK]
BACKFILL_FROM = "20230101"  # 새로 넣은 구는 이 날짜 이후 바뀐 기록을 모두 받는다
BUDGET = int(os.environ.get("FETCH_BUDGET", 40 * 60))  # 한 번 실행에서 쓸 시간(초). GitHub 실행 한도(90분) 안에서 넉넉히 저장하고 다음 실행 때 이어 받는다


# ---------------------------------------------------------------- 공통 도구

def now_kst() -> datetime:
    return datetime.now(KST)


def load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def api_key() -> str:
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        sys.exit("인증키가 없습니다. 환경변수 DATA_GO_KR_KEY 를 설정하세요 (GitHub에서는 Secrets).")
    return key


def call(key, sigungu, bjdong, page=1, rows=100, since=None, until=None, tries=5):
    """API를 한 번 호출해 (전체 건수, 기록 목록)을 돌려준다."""
    params = {
        "serviceKey": key, "sigunguCd": sigungu, "bjdongCd": bjdong,
        "numOfRows": rows, "pageNo": page, "_type": "json",
    }
    if since:
        params["startDate"] = since
        params["endDate"] = until or now_kst().strftime("%Y%m%d")
    url = BASE + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dongne-radar-collector"})
            with urllib.request.urlopen(req, timeout=15) as r:
                text = r.read().decode("utf-8", errors="replace")
            if text.lstrip().startswith("<"):
                # 인증 오류 등은 JSON을 요청해도 XML로 온다
                msg = re.search(r"<returnAuthMsg>(.*?)</returnAuthMsg>|<resultMsg>(.*?)</resultMsg>", text)
                raise RuntimeError("API가 XML 오류를 돌려줬습니다: " + (msg.group(0) if msg else text[:300]))
            data = json.loads(text)
            head = data.get("response", {}).get("header", {})
            if str(head.get("resultCode", "00")) not in ("00", "0"):
                raise RuntimeError(f"API 오류: {head}")
            body = data["response"].get("body", {}) or {}
            total = int(body.get("totalCount") or 0)
            items = body.get("items") or []
            if isinstance(items, dict):
                items = items.get("item", [])
            if isinstance(items, dict):
                items = [items]
            return total, items
        except (OSError, json.JSONDecodeError) as e:  # 503, 빈 응답, 연결 끊김 등은 잠시 뒤 다시
            last = e
            time.sleep((3, 8, 15, 25, 40)[min(attempt, 4)])
    raise RuntimeError(f"접속 실패({sigungu}-{bjdong}, {page}쪽): {last}")


def fetch_all(key, sigungu, bjdong, since=None, until=None):
    items, page = [], 1
    while True:
        total, got = call(key, sigungu, bjdong, page=page, since=since, until=until)
        items.extend(got)
        if not got or len(items) >= total:
            return total, items
        page += 1
        time.sleep(PAUSE)


# ---------------------------------------------------------------- 코드 찾기

def place_name(item):
    """대지위치에서 동(…동, …가) 또는 '읍면 리' 이름을 뽑는다."""
    plc = re.sub(r"\s+", " ", item.get("platPlc") or "")
    m = re.search(r"구 ?(\S+[읍면]) ?(\S+리)", plc)
    if m:
        return f"{m.group(1)} {m.group(2)}"
    m = re.search(r"구 ?([가-힣]+\d*가|[가-힣]+동)(?=[\s\d-]|$)", plc)
    return m.group(1) if m else ""


def probe(key, sigungu, bjdong, failed=None):
    try:
        total, items = call(key, sigungu, bjdong, rows=1)
    except RuntimeError as e:
        print("  확인 실패", bjdong, e)
        if failed is not None:
            failed.append(bjdong)
        return 0, ""
    time.sleep(PAUSE)
    return total, (place_name(items[0]) if items else "")


def name_towns(found):
    """읍·면 자체 코드(예: 25300)는 이름이 없으니 같은 읍·면의 리 이름에서 가져온다."""
    for b, name in list(found.items()):
        if name and not name.isdigit():
            continue
        for other, oname in found.items():
            if other != b and other[:3] == b[:3] and oname and not oname.isdigit():
                found[b] = oname.split()[0]
                break
    return found


def load_codes():
    """codes.json을 읽는다. 예전 형식(청원구 하나)이면 구별 형식으로 바꾼다."""
    c = load(CODES, {})
    if "areas" not in c:
        old, c = c, {"areas": {}}
        if old.get("codes"):
            c["areas"][old.get("sigungu", "43114")] = {
                "gu": "청원구", "codes": old["codes"],
                "discovered": old.get("discovered", ""), "backfilled": old.get("discovered", "")}
    for sg, gu in AREAS:
        a = c["areas"].setdefault(sg, {"codes": {}})
        a["gu"] = gu
    c["note"] = ("구마다 discovered 값이 없으면 다음 실행 때 그 구의 동·읍·면·리 코드를 찾고, "
                 "backfilled 값이 없으면 2023년 이후 자료를 받습니다.")
    return c


def discover(key, sg, area):
    """한 구의 법정동·리 코드를 찾는다. 동은 10100~16000, 읍·면은 250~399 범위를 확인한다."""
    found = dict(area.get("codes", {}))
    failed = []
    print(f"[{area['gu']}] 동 지역 확인 중", flush=True)
    for n in range(10100, 16001, 100):
        b = f"{n:05d}"
        total, name = probe(key, sg, b, failed)
        if total:
            found[b] = name or found.get(b, b)
            print(f"  {b} {found[b]} {total}건", flush=True)
    print(f"[{area['gu']}] 읍·면 지역 확인 중", flush=True)
    for p in range(250, 400):
        hit = False
        for r in (0, 21):
            total, _ = probe(key, sg, f"{p}{r:02d}")
            if total:
                hit = True
                break
        if not hit:
            continue
        print(f"  {p}00 읍·면 발견, 리 확인 중", flush=True)
        for r in range(0, 70):
            b = f"{p}{r:02d}"
            total, name = probe(key, sg, b, failed)
            if total:
                found[b] = name or found.get(b, b)
                print(f"    {b} {found[b]} {total}건", flush=True)
    if failed:
        print(f"확인 실패 {len(failed)}곳 다시 확인", flush=True)
        time.sleep(30)
        for b in failed:
            total, name = probe(key, sg, b)
            if total:
                found[b] = name or found.get(b, b)
    area["codes"] = name_towns(dict(sorted(found.items())))
    area["discovered"] = now_kst().strftime("%Y-%m-%d")
    print(f"[{area['gu']}] 코드 {len(found)}개", flush=True)


# ---------------------------------------------------------------- 정리

def ymd(v):
    v = re.sub(r"\D", "", str(v or ""))
    return f"{v[:4]}-{v[4:6]}-{v[6:8]}" if len(v) == 8 and v[:4] > "1900" else ""


def clean(v):
    return re.sub(r"\s+", "", str(v or "")).strip()


def num(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return 0


def toint(v):
    d = re.sub(r"\D", "", str(v or ""))
    return int(d) if d else 0


# 건물 이름에는 개인 이름이 들어 있는 경우가 많다(예: "○○동 1-2 단독주택 (홍길동)").
# 공개 사이트에는 병원·교회·빌딩처럼 기관·시설 이름으로 보이는 것만 남긴다.
PUBLIC_NAME = re.compile(
    r"(병원|의원|교회|성당|사$|사찰|센터|빌딩|타워|학교|대학|재단|관$|청사|창고|공장|아파트|"
    r"오피스텔|호텔|마트|상가|교육|도서관|복지|어린이집|유치원|요양|공원|주민|행정|체육|문화)"
)


def public_name(name, purp, place):
    n = re.sub(r"\([^)]*\)", "", re.sub(r"\s+", " ", str(name or ""))).strip()
    if not n or "주택" in (purp or "") or "씨" in n or (place and n.startswith(place)):
        return ""
    # 이름 칸에 주소를 적은 경우(예: '충청북도 청주시 … 필지 공장')는 이름으로 보지 않는다
    if re.search(r"(청주시|충주시|[가-힣]+구) ", n) or re.search(r"(번지|필지)", n):
        return ""
    return n if PUBLIC_NAME.search(n) else ""


def normalize(item, names):
    b = str(item.get("bjdongCd") or "").zfill(5)
    bun, ji = toint(item.get("bun")), toint(item.get("ji"))
    place = names.get(b) or place_name(item) or b
    if bun:
        addr = f"{place} {bun}" + (f"-{ji}" if ji else "")
    else:
        blk, lot = clean(item.get("block")), clean(item.get("lot"))
        blk = blk if re.search(r"블[럭록]$", blk) else blk + "블록"
        lot = lot if not lot or re.search(r"(로트|롯트)$", lot) else lot + "롯트"
        addr = f"{place} {blk} {lot}".strip() if clean(item.get("block")) else place
    return {
        "pk": str(item.get("mgmPmsrgstPk") or ""),
        "sg": re.sub(r"\D", "", str(item.get("sigunguCd") or "")),
        "b": b,
        "place": place,
        "addr": addr,
        "name": public_name(item.get("bldNm"), clean(item.get("mainPurpsCdNm")), place),
        "gb": clean(item.get("archGbCdNm")),
        "purp": clean(item.get("mainPurpsCdNm")),
        "area": num(item.get("totArea")),
        "plat": num(item.get("platArea")),
        "fmly": toint(item.get("fmlyCnt")),
        "hhld": toint(item.get("hhldCnt")),
        "jiyuk": clean(item.get("jiyukCdNm")),
        "jimok": clean(item.get("jimokCdNm")),
        "pms": ymd(item.get("archPmsDay")),
        "sched": ymd(item.get("stcnsSchedDay")),
        "stcns": ymd(item.get("realStcnsDay")),
        "delay": ymd(item.get("stcnsDelayDay")),
        "apr": ymd(item.get("useAprDay")),
        "crtn": ymd(item.get("crtnDay")),
        "ho": toint(item.get("hoCnt")),
        "pnu": make_pnu(item),
    }


def make_pnu(item):
    """필지고유번호(19자리) = 시군구 5 + 법정동 5 + 대지구분 1(일반 1, 산 2) + 본번 4 + 부번 4.
    공시지가를 붙일 때 쓴다. 블록·롯트 주소(platGbCd 2)는 지번이 아니라서 만들지 않는다."""
    sg = re.sub(r"\D", "", str(item.get("sigunguCd") or ""))
    b = re.sub(r"\D", "", str(item.get("bjdongCd") or ""))
    land = {"0": "1", "1": "2"}.get(str(item.get("platGbCd") or "0").strip())
    bun, ji = toint(item.get("bun")), toint(item.get("ji"))
    if len(sg) != 5 or len(b) != 5 or not land or not bun or bun > 9999 or ji > 9999:
        return ""
    return f"{sg}{b}{land}{bun:04d}{ji:04d}"


def merge(store, items, names, today, quiet=False):
    """quiet=True(과거 자료 일괄 받기)면 '새 변화' 기록을 남기지 않는다."""
    recs = store.setdefault("records", {})
    events = store.setdefault("events", [])
    new = changed = 0
    for it in items:
        r = normalize(it, names)
        if not r["pk"]:
            continue
        old = recs.get(r["pk"])
        if old is None:
            r["seen"] = today
            recs[r["pk"]] = r
            new += 1
            if not quiet and r["pms"] and r["pms"] >= "2023-01-01":
                events.append({"d": today, "pk": r["pk"], "t": "new"})
            continue
        r["seen"] = old.get("seen", today)
        for field, t in (("stcns", "stcns"), ("apr", "apr")):
            if not quiet and r[field] and not old.get(field):
                events.append({"d": today, "pk": r["pk"], "t": t})
        if r != old:
            changed += 1
        recs[r["pk"]] = r
    store["events"] = events[-MAX_EVENTS:]
    return new, changed


def update(key, since=None):
    t0 = time.time()
    codes = load_codes()
    store = load(STORE, {"records": {}, "events": []})
    today = now_kst().strftime("%Y-%m-%d")
    quiet = bool(since)  # 날짜를 직접 준 경우 = 과거 자료 일괄 받기
    # 건축HUB 자료는 한 달 단위로 늦게 들어온다(예: 11월 초에 9월 말까지).
    # 새 묶음이 들어올 때 빠뜨리지 않도록, 가지고 있는 가장 최근 변경일 일주일 전부터 다시 받는다.
    if not since:
        latest = max((r.get("crtn", "") for r in store.get("records", {}).values()), default="")
        start = now_kst() - timedelta(days=14)
        if latest:
            start = min(start, datetime.strptime(latest, "%Y-%m-%d").replace(tzinfo=KST) - timedelta(days=7))
        start = max(start, now_kst() - timedelta(days=150))
        since = start.strftime("%Y%m%d")
    pending = store.setdefault("pending", {})  # {"시군구-코드": 다시 받을 시작 날짜}
    for k in list(pending):  # 예전 형식(청원구 코드만)
        if "-" not in k:
            pending["43114-" + k] = pending.pop(k)
    totals = {"new": 0, "changed": 0}
    failed, unfinished = [], []

    def late():
        return time.time() - t0 > BUDGET

    def get(sg, b, start, q):
        area = codes["areas"][sg]
        names = area["codes"]
        total, items = fetch_all(key, sg, b, since=start)
        if items and b not in names:
            names[b] = place_name(items[0]) or b
            area["codes"] = name_towns(dict(sorted(names.items())))
            names = area["codes"]
            save(CODES, codes)
        n, c = merge(store, items, names, today, quiet=q)
        totals["new"] += n
        totals["changed"] += c
        print(f"{area['gu']} {b} {names.get(b, b)}: 받은 기록 {len(items)}건 (새 기록 {n}, 바뀐 기록 {c})", flush=True)
        time.sleep(PAUSE)

    if pending:
        print(f"지난번에 못 받은 {len(pending)}곳 다시 받기", flush=True)
    for k, p_since in sorted(pending.items()):
        sg, b = k.split("-", 1)
        if sg not in codes["areas"] or late():
            continue
        try:
            get(sg, b, p_since, True)
            del pending[k]
        except RuntimeError as e:
            print("  아직 실패:", k, e, flush=True)

    for sg, gu in AREAS:
        area = codes["areas"][sg]
        if not area.get("discovered"):
            if late():
                unfinished.append(gu)
                continue
            discover(key, sg, area)
            save(CODES, codes)
        if not area.get("backfilled"):
            # 새로 넣은 구: 2023년 이후 자료를 모두 받는다. 시간이 모자라면 다음 실행 때 이어서
            done = set(area.get("filled", []))
            for b in area["codes"]:
                if b in done:
                    continue
                if late():
                    break
                try:
                    get(sg, b, BACKFILL_FROM, True)
                    done.add(b)
                except RuntimeError as e:
                    print("실패:", gu, b, e, flush=True)
                    failed.append(f"{sg}-{b}")
            area["filled"] = sorted(done)
            if done >= set(area["codes"]):
                area["backfilled"] = today
                area.pop("filled", None)
            else:
                unfinished.append(gu)
            save(CODES, codes)
            continue
        for b in list(area["codes"]):
            if late():
                pending.setdefault(f"{sg}-{b}", since)
                continue
            try:
                get(sg, b, since, quiet)
            except RuntimeError as e:
                print("실패:", gu, b, e, flush=True)
                failed.append(f"{sg}-{b}")
                k = f"{sg}-{b}"
                pending[k] = min(pending.get(k, since), since) if quiet else pending.get(k, since)
    store["meta"] = {
        "checked": now_kst().strftime("%Y-%m-%d %H:%M"),
        "since": since,
        "failed": failed,
        "unfinished": unfinished,
        "source": "국토교통부 건축HUB 건축인허가정보 서비스",
    }
    save(CODES, codes)
    build(store, codes)  # 이름 정리가 원장에도 반영되도록 저장보다 먼저
    save(STORE, store)
    print(f"완료: 새 기록 {totals['new']}, 바뀐 기록 {totals['changed']}, 실패 {len(failed)}, "
          f"다음 실행에 이어 받을 구 {unfinished or '없음'} ({round((time.time() - t0) / 60)}분)", flush=True)
    n_codes = sum(len(codes["areas"][sg]["codes"]) for sg, _ in AREAS)
    if failed and len(failed) >= n_codes:
        sys.exit("모든 지역에서 실패했습니다. 인증키와 접속 상태를 확인하세요.")


# ---------------------------------------------------------------- 필지 위치와 개별공시지가
# 국토교통부 2D데이터 API의 연속지적도(LP_PA_CBND_BUBUN)는 공공누리 제1유형(출처표시)이라
# 필지 경계에서 계산한 중심 좌표와 개별공시지가를 저장해 사이트에 실을 수 있다. 출처는 화면에 적는다.

class FatalVworld(RuntimeError):
    pass


def centroid(geom):
    """다각형(또는 다중 다각형) 중 가장 큰 바깥 고리의 무게중심 (위도, 경도)."""
    if not geom:
        return None
    t, c = geom.get("type"), geom.get("coordinates") or []
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    best, best_a = None, -1.0
    for poly in polys:
        if not poly or not poly[0]:
            continue
        ring = poly[0]
        x0, y0 = ring[0][0], ring[0][1]  # 원점을 옮겨 계산해야 소수점 오차가 작다
        pts = [(x - x0, y - y0) for x, y in (q[:2] for q in ring)]
        a = cx = cy = 0.0
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            cr = x1 * y2 - x2 * y1
            a += cr
            cx += (x1 + x2) * cr
            cy += (y1 + y2) * cr
        if abs(a) > 1e-18:
            pt = (y0 + cy / (3 * a), x0 + cx / (3 * a))
        else:
            pt = (sum(p[1] for p in ring) / len(ring), sum(p[0] for p in ring) / len(ring))
        if abs(a) > best_a:
            best, best_a = pt, abs(a)
    return best


def vworld_parcel(key, domain, pnu, tries=4):
    """필지번호 하나를 조회해 [위도, 경도, 개별공시지가(원/㎡), 기준연도]를 돌려준다. 없으면 None."""
    params = {
        "service": "data", "request": "GetFeature", "data": "LP_PA_CBND_BUBUN",
        "key": key, "domain": domain, "attrFilter": "pnu:=:" + pnu,
        "geometry": "true", "attribute": "true", "crs": "EPSG:4326", "format": "json", "size": "5", "page": "1",
    }
    url = VWORLD + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dongne-radar-collector", "Referer": domain})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8", errors="replace"))
            resp = data.get("response") or {}
            st = str(resp.get("status", "")).upper()
            if st == "NOT_FOUND":
                return None
            if st == "ERROR":
                err = resp.get("error") or {}
                code = str(err.get("code", ""))
                if code in ("INCORRECT_KEY", "UNAVAILABLE_KEY", "OVER_REQUEST_LIMIT", "INVALID_KEY", "NOT_AUTHORIZED"):
                    raise FatalVworld(f"브이월드 오류 {code}: {err.get('text', '')}")
                raise OSError(f"{code} {err.get('text', '')}")
            feats = (((resp.get("result") or {}).get("featureCollection") or {}).get("features")) or []
            for f in feats:
                props = f.get("properties") or {}
                if props.get("pnu") and str(props.get("pnu")) != pnu:
                    continue
                pt = centroid(f.get("geometry"))
                if not pt:
                    continue
                return [round(pt[0], 6), round(pt[1], 6), toint(props.get("jiga")), str(props.get("gosi_year") or "")[:4]]
            return None
        except (OSError, json.JSONDecodeError, ValueError) as e:
            last = e
            time.sleep((2, 5, 10, 20)[min(attempt, 3)])
    raise OSError(f"브이월드 접속 실패({pnu}): {last}")


def parcels(limit=9000, workers=4, budget=35 * 60):
    """좌표가 없는 필지만 조회한다. 매일 실행하면 새로 생긴 필지만 받는다.
    한 번에 budget초까지만 받고 저장한다(남은 건 다음 실행에서). 처음 묶음이 모두 실패하면 바로 멈춘다."""
    key = os.environ.get("VWORLD_KEY", "").strip()
    if not key:
        print("VWORLD_KEY가 없어 필지 위치 받기를 건너뜁니다.")
        return
    domain = os.environ.get("VWORLD_DOMAIN", "").strip() or "https://local-rader.github.io"
    store = load(STORE, {"records": {}, "events": []})
    par = load(PARCELS, {"parcels": {}, "missing": {}})
    have, miss = par.setdefault("parcels", {}), par.setdefault("missing", {})
    today = now_kst().strftime("%Y-%m-%d")
    retry_after = (now_kst() - timedelta(days=30)).strftime("%Y-%m-%d")
    want = sorted({r.get("pnu") for r in store.get("records", {}).values()
                   if r.get("pnu") and r.get("pms", "") >= "2023-01-01"}
                  - set(have) - {p for p, d in miss.items() if d > retry_after})
    print(f"필지 위치: 저장된 {len(have)}개, 이번에 받을 최대 {min(len(want), limit)}개 (남은 {len(want)}개)", flush=True)
    want = want[:limit]

    def one(p):
        try:
            return p, "ok", vworld_parcel(key, domain, p, tries=3)
        except FatalVworld as e:
            return p, "fatal", e
        except OSError as e:
            return p, "fail", e

    from concurrent.futures import ThreadPoolExecutor
    t0, done, found, failed, fatal, first_err = time.time(), 0, 0, 0, None, None
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for start in range(0, len(want), 100):
            if time.time() - t0 > budget:
                print(f"  시간 한도({budget // 60}분)에 닿아 여기까지 저장하고 나머지는 다음 실행에서 받습니다.", flush=True)
                break
            chunk = want[start:start + 100]
            res = list(ex.map(one, chunk))
            for p, kind, v in res:
                if kind == "fatal":
                    fatal = v
                elif kind == "fail":
                    failed += 1
                    first_err = first_err or v
                else:
                    done += 1
                    if v:
                        have[p] = v
                        miss.pop(p, None)
                        found += 1
                    else:
                        miss[p] = today
            if fatal:
                break
            if start == 0 and failed == len(chunk):
                fatal = RuntimeError(f"첫 {len(chunk)}개 조회가 모두 실패했습니다. 브이월드 접속이 막혔을 수 있습니다: {first_err}")
                break
            print(f"  {start + len(chunk)}개 조회, 좌표 {found}개, 실패 {failed}개 ({int(time.time() - t0)}초)", flush=True)
            if (start // 100) % 5 == 4:
                save(PARCELS, par)
    par["checked"] = now_kst().strftime("%Y-%m-%d %H:%M")
    save(PARCELS, par)
    print(f"필지 위치 완료: 이번에 {done}개 처리, 좌표 {found}개, 실패 {failed}개, 전체 {len(have)}개", flush=True)
    build(store)
    if fatal:
        sys.exit(str(fatal))


# ---------------------------------------------------------------- 사이트용 데이터

FIELDS = ["pk", "sg", "place", "addr", "name", "gb", "purp", "area", "plat", "fmly", "hhld",
          "jiyuk", "jimok", "pms", "sched", "stcns", "delay", "apr", "crtn", "seen",
          "lat", "lng", "jiga", "jy"]
PARCEL_FIELDS = ("lat", "lng", "jiga", "jy")


def build(store=None, codes=None):
    store = store or load(STORE, {"records": {}, "events": []})
    codes = codes or load_codes()
    gus = {sg: a["gu"] for sg, a in codes["areas"].items()}
    for r in store.get("records", {}).values():  # 예전에 저장된 기록도 같은 기준으로 정리
        if not r.get("sg"):
            r["sg"] = (r.get("pnu") or "")[:5] or "43114"
        names = codes["areas"].get(r["sg"], {}).get("codes", {})
        r["name"] = public_name(r.get("name"), r.get("purp"), r.get("place"))
        r["addr"] = re.sub(r"\s(로트|롯트)$", "", re.sub(r"(블[럭록])블록", r"\1", re.sub(r"(로트|롯트)롯트", r"\1", r.get("addr", ""))))
        good = names.get(r.get("b", ""), "")
        if r.get("place", "").isdigit() and good and not good.isdigit():
            r["addr"] = r.get("addr", "").replace(r["place"], good, 1)
            r["place"] = good
    rows = [r for r in store.get("records", {}).values() if r.get("pms", "") >= "2023-01-01"]
    rows.sort(key=lambda r: (r.get("pms", ""), r.get("pk", "")), reverse=True)
    keep = {r["pk"] for r in rows}
    # 필지 중심 좌표와 개별공시지가는 parcels.json에서 붙인다 (원장에는 넣지 않음)
    # 청주시 밖으로 찍히는 좌표(브이월드 도형 오류)는 버리고, 사이트가 주소로 위치를 찾게 둔다
    have = {k: v for k, v in load(PARCELS, {}).get("parcels", {}).items()
            if v and BB[0] < float(v[0] or 0) < BB[1] and BB[2] < float(v[1] or 0) < BB[3]}

    def cell(r, f):
        if f in PARCEL_FIELDS:
            v = have.get(r.get("pnu") or "")
            return v[PARCEL_FIELDS.index(f)] if v else ""
        return r.get(f, "")
    out = {
        "meta": dict(store.get("meta", {}), asof=max((r.get("crtn", "") for r in rows), default=""),
                     parcels=sum(1 for r in rows if have.get(r.get("pnu") or "")),
                     gus={sg: gus[sg] for sg in sorted({r["sg"] for r in rows}) if sg in gus}),
        "places": sorted({r["place"] for r in rows}),
        "fields": FIELDS,
        "rows": [[cell(r, f) for f in FIELDS] for r in rows],
        "events": [e for e in store.get("events", []) if e["pk"] in keep][-300:],
    }
    # 브이월드는 해외 서버(GitHub) 접속을 막아서, 필지 위치는 한국에서 여는 관리자 페이지가 받는다.
    # 그 페이지가 읽을 필지번호 목록을 함께 만든다.
    with open(PNUS, "w", encoding="utf-8") as f:
        json.dump(sorted({r.get("pnu") for r in rows if r.get("pnu")}), f, separators=(",", ":"))
    ts = load(TRADE_SUMMARY, None)  # trades.py가 만든 실거래 요약 (없으면 건너뜀)
    if ts and ts.get("brief"):
        out["tradeBrief"] = ts["brief"]
    with open(SITE, "w", encoding="utf-8") as f:
        f.write("// 자동 생성 파일입니다. 직접 고치지 마세요 (fetch.py build).\n")
        f.write("window.PERMITS = ")
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print(f"data.js 저장: 2023년 이후 허가 {len(rows)}건")
    ai_context(out)


# ---------------------------------------------------------------- AI 질문용 요약

AI_CONTEXT = os.path.join(HERE, CITY_DIR, "ai-context.json")
# 사이트(index.html)의 용도 분류와 같은 기준
USE_CATS = [("주택", r"주택|기숙사"), ("가게·음식점·사무실", r"근린|근생"),
            ("학교·업무·공공", r"교육|연구|업무|노유자|공공"),
            ("병원·종교·문화", r"의료|종교|문화|집회|운동|관광|장례|숙박|판매"),
            ("공장·창고·축사", r"공장|창고|위험물|자동차|분뇨|자원|동물|식물")]
BUILD_GB = {"신축", "증축", "개축", "재축", "이전"}  # 착공 신고를 하는 공사
NEW_GB = {"신축", "개축", "재축", "이전"}  # 새로 짓는 공사


def use_cat(r):
    p = r.get("purp") or ""
    if not p:
        return "기타" if r.get("gb") else ""
    for name, pat in USE_CATS:
        if re.search(pat, p):
            return name
    return "기타"


def _month_add(ym, k):
    y, m = int(ym[:4]), int(ym[5:7]) - 1 + k
    y += m // 12
    return f"{y:04d}-{m % 12 + 1:02d}"


def _month_end(ym):
    nxt = _month_add(ym, 1)
    return (datetime(int(nxt[:4]), int(nxt[5:7]), 1) - timedelta(days=1)).strftime("%Y-%m-%d")


def _back(d, months):
    """사이트의 '최근 n달'과 같은 시작일: 기준일이 달 마지막 날이면 달력 달 단위."""
    if _month_end(d[:7]) == d:
        return _month_add(d[:7], -(months - 1)) + "-01"
    y, m = int(d[:4]), int(d[5:7]) - months
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    day = min(int(d[8:10]), int(_month_end(f"{y:04d}-{m:02d}")[8:10]))
    return (datetime(y, m, day) + timedelta(days=1)).strftime("%Y-%m-%d")


def _median(xs):
    if not xs:
        return None
    xs = sorted(xs)
    n = len(xs) // 2
    return xs[n] if len(xs) % 2 else round((xs[n - 1] + xs[n]) / 2)


def _days(a, b):
    return (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days


def ai_context(out):
    """AI 질문 기능이 읽는 작은 요약. 구·동네(동·읍·면)마다 핵심 숫자만 담는다."""
    F = out["fields"]
    rows = [dict(zip(F, r)) for r in out["rows"]]
    gus = out["meta"].get("gus", {})
    asof = out["meta"].get("asof") or ""
    if not asof:
        return
    bm = asof[:7] if _month_end(asof[:7]) == asof else _month_add(asof[:7], -1)
    f3, f12 = _back(asof, 3), _back(asof, 12)
    cut2 = f"{int(asof[:4]) - 2}{asof[4:]}"
    for r in rows:
        for k in ("pms", "stcns", "apr", "addr", "place"):
            r[k] = r.get(k) or ""
        r["gu"] = gus.get(r.get("sg") or "", "청원구")
        r["area1"] = (r.get("place") or "").split(" ")[0]
        r["cat"] = use_cat(r)
        r["area"] = float(r.get("area") or 0)

    def inr(d, a, b=asof):
        return bool(d) and a <= d <= b

    def summary(rs):
        kn = [r for r in rs if r["cat"]]
        s = {"records": len(kn)}
        for key, a in (("last3m", f3), ("last12m", f12)):
            s[key] = {"신규허가": sum(inr(r["pms"], a) for r in kn), "착공": sum(inr(r["stcns"], a) for r in kn),
                      "사용승인": sum(inr(r["apr"], a) for r in kn)}
        mo = {}
        for label, ym in (("이번달", bm), ("전달", _month_add(bm, -1)), ("작년같은달", _month_add(bm, -12))):
            mo[label] = {"month": ym, "신규허가": sum((r["pms"] or "")[:7] == ym for r in kn),
                         "착공": sum((r["stcns"] or "")[:7] == ym for r in kn),
                         "사용승인": sum((r["apr"] or "")[:7] == ym for r in kn)}
        s["month"] = mo
        years = {}
        for r in kn:
            if r["pms"]:
                years[r["pms"][:4]] = years.get(r["pms"][:4], 0) + 1
        s["permitsByYear"] = dict(sorted(years.items()))
        uses = {}
        for r in kn:
            if inr(r["pms"], f12):
                uses[r["cat"]] = uses.get(r["cat"], 0) + 1
        s["usesLast12m"] = dict(sorted(uses.items(), key=lambda x: -x[1]))
        new12 = [r for r in kn if r.get("gb") in NEW_GB and inr(r["pms"], f12)]
        s["newHomesLast12m"] = {"단독다가구가구": sum(int(float(r.get("fmly") or 0)) for r in new12 if r["cat"] == "주택"),
                                "세대": sum(int(float(r.get("hhld") or 0)) for r in new12)}
        mat = [r for r in kn if r.get("gb") in BUILD_GB and r["pms"] and r["pms"] <= cut2]
        gaps = [_days(r["pms"], r["stcns"]) for r in kn if r.get("gb") in BUILD_GB and r["pms"] and r["stcns"] and r["stcns"] >= r["pms"]]
        s["progress"] = {"허가후2년지난곳": len(mat),
                         "착공비율": round(100 * sum(1 for r in mat if r["stcns"]) / len(mat)) if mat else None,
                         "사용승인비율": round(100 * sum(1 for r in mat if r["apr"]) / len(mat)) if mat else None,
                         "2년넘게착공기록없음": sum(1 for r in mat if not r["stcns"]),
                         "허가에서착공까지중앙값일": _median(gaps)}
        work = [r for r in kn if r.get("gb") in NEW_GB and r["stcns"] and not r["apr"]]
        by_year = {}
        for r in work:
            by_year[r["stcns"][:4]] = by_year.get(r["stcns"][:4], 0) + 1
        s["underConstruction"] = {"새건물공사중": len(work), "착공연도별": dict(sorted(by_year.items()))}
        seen, big = set(), []
        for r in sorted(new12, key=lambda r: -r["area"]):
            if r["area"] <= 0 or r["addr"] in seen:
                continue
            seen.add(r["addr"])
            stage = "사용승인" if r["apr"] else "착공" if r["stcns"] else "허가"
            big.append({"주소": r["addr"], "이름": r.get("name") or "", "용도": r.get("purp") or "", "공사": r.get("gb") or "",
                        "연면적㎡": round(r["area"]), "세대": int(float(r.get("hhld") or 0)), "허가일": r["pms"], "단계": stage})
            if len(big) >= 5:
                break
        s["biggestNewLast12m"] = big
        once, jg = set(), []
        for r in rs:
            k = (r.get("sg"), r.get("addr"))
            if r.get("jiga") and k not in once:
                once.add(k)
                jg.append(float(r["jiga"]))
        s["permitParcelLandPriceMedianWonPerM2"] = _median(jg)
        return s

    places = {CITY_ALL: dict(level="시", **summary(rows))}
    for g in sorted({r["gu"] for r in rows}):
        places[g] = dict(level="구", **summary([r for r in rows if r["gu"] == g]))
    for a in sorted({r["area1"] for r in rows if r["area1"]}):
        rs = [r for r in rows if r["area1"] == a]
        places[a] = dict(level="읍면" if re.search(r"[읍면]$", a) else "동", gu=rs[0]["gu"], **summary(rs))

    def rank(a):
        c = {}
        for r in rows:
            if r["cat"] and r["area1"] and inr(r["pms"], a):
                c[r["area1"]] = c.get(r["area1"], 0) + 1
        return [{"동네": k, "신규허가": v} for k, v in sorted(c.items(), key=lambda x: -x[1])[:10]]

    ctx = {
        "asof": asof, "briefMonth": bm, "periods": {"last3m": [f3, asof], "last12m": [f12, asof]},
        "definitions": {
            "신규허가/착공/사용승인": "그 기간에 건축허가일·실제 착공일·사용승인일이 있는 기록 수 (용도나 공사 종류가 기록된 것만)",
            "progress": f"신축·증축·개축·재축·이전 중 {cut2} 이전에 허가된 곳(허가 후 2년 지남)이 기준일 현재 착공·사용승인 기록이 있는 비율",
            "underConstruction": "새로 짓는 공사(신축·개축·재축·이전) 중 착공 기록이 있고 사용승인 기록이 아직 없는 곳",
            "permitParcelLandPriceMedianWonPerM2": "인허가가 있었던 필지만 모은 개별공시지가 중앙값(원/㎡). 지역 전체 땅값이나 시세가 아님",
            "자료": "국토교통부 건축HUB 건축인허가정보, 2023년 1월 이후 허가된 기록. 공공데이터는 한 달가량 늦게 채워짐",
        },
        "rankings": {"신규허가_최근3달": rank(f3), "신규허가_최근1년": rank(f12)},
        "places": places,
    }
    ts = load(TRADE_SUMMARY, None)
    if ts:
        for key, val in ts.get("places", {}).items():
            name = CITY_ALL if key == "all" else key
            if name in places:
                places[name]["실거래"] = val
        ctx["tradesComplete"] = ts.get("complete")
        ctx["definitions"]["실거래"] = (ts.get("기준", "") + " 출처: 국토교통부 실거래가 공개 자료(매매). "
                                     "종류별(아파트·토지 등) 거래 건수와 ㎡당 가격 중앙값(근사). 시세 전망이나 투자 판단 근거가 아님")
    add_aging(ctx, places)
    add_life(ctx, places)
    add_pop(ctx, places)
    with open(AI_CONTEXT, "w", encoding="utf-8") as f:
        json.dump(ctx, f, ensure_ascii=False, separators=(",", ":"))
    print(f"ai-context.json 저장: 지역 {len(places)}곳")


def add_pop(ctx, places):
    """population-trend.json(행정동 월별 주민등록 인구)이 있으면 동네마다 인구 변화를 붙인다."""
    po = load(os.path.join(HERE, CITY_DIR, "population-trend.json"), None)
    lf = load(os.path.join(HERE, CITY_DIR, "life.json"), None)
    if not po or not po.get("units"):
        return
    ms = po["months"]
    n = len(ms)

    def pct(a, b):
        return round((b - a) / a * 100, 1) if a else None

    def brief(name, s):
        p = s["pop"]
        return {"행정동": name, "기준월": ms[-1], "인구": p[-1], "세대": s["hh"][-1],
                f"{ms[0]}대비증감률": pct(p[0], p[-1]), f"{ms[0]}인구": p[0], "최근1년증감률": pct(p[max(0, n - 13)], p[-1])}
    U = po["units"]
    for place, unit in ((lf or {}).get("places") or {}).items():
        key = place.split(" ")[0]
        if key in places and unit in U:
            places[key]["인구"] = brief(unit, U[unit])
    for name, s in U.items():
        if name in places:
            places[name]["인구"] = brief(name, s)
    if CITY_ALL in places:
        places[CITY_ALL]["인구"] = brief(CITY_ALL, po["city"])
    ch = sorted(({"행정동": k, "증감률": pct(v["pop"][0], v["pop"][-1]), "인구": v["pop"][-1]} for k, v in U.items()), key=lambda x: -x["증감률"])
    ctx.setdefault("rankings", {})[f"인구증가율_상위({ms[0]}~{ms[-1]})"] = ch[:5]
    ctx["rankings"][f"인구감소율_상위({ms[0]}~{ms[-1]})"] = ch[::-1][:5]
    ctx["definitions"]["인구"] = (f"행정안전부 행정동별 주민등록 인구(매월 말일). {ms[0]}{'(청주·청원 통합)' if CITYK == '청주' else ''}~{ms[-1]}. "
                                "한 법정동이 나뉜 행정동은 합침. 주민등록 기준이라 실제 거주와 다를 수 있고, 늘고 준 이유는 자료에 없음")


def add_life(ctx, places):
    """life.json(우리동네 생활권 점수, 행정동 단위)이 있으면 동네마다 점수를 붙인다."""
    lf = load(os.path.join(HERE, CITY_DIR, "life.json"), None)
    if not lf or not lf.get("units"):
        return
    names = dict(lf["meta"]["kinds"])
    by = {u["name"]: u for u in lf["units"]}

    def brief(u):
        return {"행정동": u["name"], "점수": u["score"], "순위": f"{len(lf['units'])}곳 중 {u['rank']}위",
                "면적당점수": u["sa"], "인구당점수": u["sp"], "인구": u["pop"],
                "시설수": {names[k]: v for k, v in u["n"].items()}}
    for place, unit in (lf.get("places") or {}).items():
        key = place.split(" ")[0]
        if key in places and unit in by:
            places[key]["생활권점수"] = brief(by[unit])
    for u in lf["units"]:
        if u["name"] in places:
            places[u["name"]]["생활권점수"] = brief(u)
    ctx.setdefault("rankings", {})["생활권점수_상위"] = [{"행정동": u["name"], "점수": u["score"]} for u in lf["units"][:10]]
    ctx.setdefault("rankings", {})["생활권점수_하위"] = [{"행정동": u["name"], "점수": u["score"]} for u in lf["units"][-5:]]
    ctx["definitions"]["생활권점수"] = ("우리동네 터놓고가 정한 자체 기준(공식 지표 아님). 행정동 37곳(한 법정동이 나뉜 행정동은 합침)마다 "
                                    "버스정류소·공원·도서관·전통시장·경로당 수를 1㎢당(면적당)과 주민 1천 명당(인구당)으로 바꿔 "
                                    "청주 동네끼리 백분위로 비교하고, 10개 백분위를 평균한 100점 만점 점수. 동네끼리 상대 비교라 "
                                    "높을수록 시설이 촘촘하고 넉넉한 편이라는 뜻일 뿐 살기 좋은 정도의 판정이 아님. "
                                    f"인구 {lf['meta'].get('pop_month', '')} 기준. 도서관은 공공도서관만, 공원은 일부 빠진 동네가 있음")


def add_aging(ctx, places):
    """aging.json(건축물대장 사용승인 연도 집계)이 있으면 동네마다 노후도 요약을 붙인다."""
    ag = load(os.path.join(HERE, CITY_DIR, "aging.json"), None)
    if not ag or not ag.get("places"):
        return
    year = now_kst().year

    def agg(ps):
        t = {"n": 0, 30: 0, 40: 0, 50: 0}
        for p in ps:
            for ys in (p.get("y") or {}).values():
                for y, c in ys.items():
                    age = year - int(y)
                    t["n"] += c
                    for th in (30, 40, 50):
                        if age >= th:
                            t[th] += c
        return t

    def pct(a, n):
        return round(100 * a / n) if n else None

    cx_all = ag.get("complexes") or []

    def summary(ps, test):
        t = agg(ps)
        if not t["n"]:
            return None
        cx = sorted([c for c in cx_all if test(c) and year - c["y"] >= 30], key=lambda c: (c["y"], -c["hh"]))
        return {"사용승인연도있는건물": t["n"], "30년이상비율": pct(t[30], t["n"]), "40년이상비율": pct(t[40], t["n"]),
                "50년이상비율": pct(t[50], t["n"]), "30년지난공동주택단지수": len(cx),
                "오래된공동주택단지": [{"이름": c["name"] or "이름 없음", "동네": c["place"], "사용승인연도": c["y"], "세대": c["hh"]} for c in cx[:3]]}

    allp = ag["places"]
    city = summary(allp, lambda c: True)
    if city:
        places.setdefault(CITY_ALL, {"level": "시"})["노후도"] = city
    groups = {}
    for p in allp:
        groups.setdefault(("gu", p["gu"]), []).append(p)
        groups.setdefault(("area", p["place"].split(" ")[0], p["gu"]), []).append(p)
    rank = []
    for key, ps in groups.items():
        if key[0] == "gu":
            name, test = key[1], (lambda c, g=key[1]: c["gu"] == g)
        else:
            name, test = key[1], (lambda c, a=key[1]: c["place"].split(" ")[0] == a)
        s = summary(ps, test)
        if not s:
            continue
        if name not in places:
            places[name] = {"level": "구" if key[0] == "gu" else ("읍면" if re.search(r"[읍면]$", name) else "동")}
            if key[0] == "area":
                places[name]["gu"] = key[2]
        places[name]["노후도"] = s
        if key[0] == "area" and s["사용승인연도있는건물"] >= 30:
            rank.append({"동네": name, "30년이상비율": s["30년이상비율"], "건물": s["사용승인연도있는건물"]})
    rank.sort(key=lambda x: -x["30년이상비율"])
    ctx.setdefault("rankings", {})["노후도_30년이상비율_상위"] = rank[:10]
    ctx["definitions"]["노후도"] = ("국토교통부 건축물대장(표제부)의 사용승인 연도로 센 주 건물(부속건물 제외)의 나이. "
                                  f"{year}년 기준. 사용승인일이 빈 건물은 빠짐. 30년은 재건축 연한으로 자주 쓰이는 기준일 뿐 "
                                  "재건축 가능 여부가 아님. 공동주택 단지는 같은 지번 공동주택을 묶은 20세대 이상만")
    ctx["definitions"]["생활권"] = "주소마다 다른 '걸어서 갈 수 있는 시설'은 이 자료에 없음. 사이트 '동네 진단 > 생활권'에서 주소를 넣으면 걸어서 5·10·15분 안 시설을 볼 수 있음. 동네 단위 비교는 '생활권점수' 참고"
    ctx["agingAsof"] = (ag.get("meta") or {}).get("newest")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "update"
    since = None
    if "--since" in argv:
        since = re.sub(r"\D", "", argv[argv.index("--since") + 1])
    if cmd == "discover":
        key, codes = api_key(), load_codes()
        for sg, _ in AREAS:
            if not codes["areas"][sg].get("discovered"):
                discover(key, sg, codes["areas"][sg])
                save(CODES, codes)
    elif cmd == "update":
        update(api_key(), since)
    elif cmd == "keys":
        # 점검용: 응답 항목 이름만 출력한다 (값·이름은 출력하지 않음)
        key, codes = api_key(), load_codes()
        sg, area = next(iter(AREAS))
        bj = next(iter(codes["areas"][sg]["codes"].keys()))  # 법정동 코드 하나
        total, items = call(key, sg, bj, rows=3, since=since or "20260901")
        print("총건수", total, "표본", len(items))
        names = sorted({k for it in items for k in it.keys()})
        print("응답 항목:", ", ".join(names))
    elif cmd == "parcels":
        parcels()
    elif cmd == "build":
        store = load(STORE, {"records": {}, "events": []})
        build(store)
        save(STORE, store)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
