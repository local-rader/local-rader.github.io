"""행정안전부 식품_일반음식점(15154916) → restaurants.json (청주·충주 전체: 영업·폐업, 인허가일·폐업일, 업태, 위치)
  DATA_GO_KR_KEY=... python restaurants.py
- 주소(도로명) '충청북도 청주시'·'충청북도 충주시'로 거른 현재 자료 전체(영업 중 + 폐업). 인허가일·폐업일로 월별 개업·폐업 추세를 만든다.
- 좌표는 EPSG:5174(보정계수 없는 Bessel 중부원점 TM) → WGS84로 바꾸고, 지번주소의 동·리 이름과 함께 저장. 좌표가 청주·충주 범위를 벗어나면 좌표를 비운다.
- 음식점만의 자료다. 전체 상권의 개업·폐업으로 일반화하지 않는다.
"""
import os
import re
import time
import urllib.parse
from datetime import date

from nd_common import portal_ok, CALLS, HERE, get_json, items_of, log_run, save, total_of

URL = "https://apis.data.go.kr/1741000/general_restaurants/info"
CITIES = {"청주": "충청북도 청주시", "충주": "충청북도 충주시"}
BOX = (36.3, 37.25, 127.25, 128.25)   # 청주·충주를 넉넉히 감싸는 위경도 범위
OUT = "restaurants.json"
PART = "restaurants.partial.json"   # 받는 중인 자료. 다 받고 검증을 통과해야 restaurants.json을 바꾼다


def tm_to_wgs():
    from pyproj import Transformer
    # EPSG:5174 (Bessel 중부원점, 보정계수 없음). 국내에서 흔히 쓰는 Bessel→WGS84 7변수를 명시한다
    src = ("+proj=tmerc +lat_0=38 +lon_0=127.0028902777778 +k=1 +x_0=200000 +y_0=500000 +ellps=bessel +units=m +no_defs "
           "+towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43")
    return Transformer.from_crs(src, "EPSG:4326", always_xy=True)


def ymd(s):
    s = re.sub(r"[^0-9]", "", str(s or ""))
    return s[:8] if len(s) >= 8 else ""


def place_of(lot):
    """지번주소 '충청북도 청주시 흥덕구 가경동 1234' → ('흥덕구', '가경동'), 충주는 ('', '지현동'), 읍면은 리까지"""
    w = (lot or "").split()
    gu = next((x for x in w if x.endswith("구") and x != "충청북도"), "")
    dong = ""
    for i, x in enumerate(w):
        if re.fullmatch(r".+[동가]|.+[읍면]", x) and x not in ("충청북도",) and not x.endswith("시"):
            dong = x
            if x.endswith(("읍", "면")) and i + 1 < len(w) and re.fullmatch(r".+리", w[i + 1]):
                dong = x + " " + w[i + 1]
            break
    return gu, dong


def main():
    if not portal_ok("https://apis.data.go.kr/1741000/general_restaurants/info", {"pageNo": 1, "numOfRows": 1, "returnType": "json"}):
        return
    T = tm_to_wgs()
    T0 = time.time()
    from nd_common import load
    prev = load(PART, {})
    pm = (prev.get("meta") or {}).get("partial")
    from datetime import timedelta
    resume = pm if pm and pm.get("day", "") >= (date.today() - timedelta(days=14)).isoformat() else None   # 14일 안에 받다 만 자료가 있으면 이어받기(포털이 며칠 응답하지 않아도 처음부터 다시 받지 않게)
    out = {"meta": {}, "rows": list(prev.get("rows", [])) if resume else []}
    fields = ["city", "gu", "place", "status", "kind", "open", "close", "lat", "lng", "area"]
    stat = {}
    for city, addr in CITIES.items():
        raw = "&" + urllib.parse.quote("cond[ROAD_NM_ADDR::LIKE]") + "=" + urllib.parse.quote(addr)
        if resume and city in resume.get("done", []):
            stat[city] = prev["meta"]["stats"].get(city)
            continue
        page, total, got, bad_xy = 1, None, 0, 0
        if resume and resume.get("city") == city:
            page, got = resume["page"], resume["got"]
        while True:
            o = get_json(URL, {"pageNo": page, "numOfRows": 100, "returnType": "json"}, raw, tries=3, timeout=25)
            if page % 10 == 0:
                print(f"  {city} {page}쪽 / 약 {((total or 0) + 99) // 100}쪽, 호출 {CALLS['n']}, {time.time() - T0:.0f}초", flush=True)
            if o is None:
                out["meta"]["error"] = f"{city} {page}쪽에서 응답 없음 — 자료 일부만 저장"
                break
            its = items_of(o)
            total = total_of(o) if total is None else total
            for it in its:
                lat = lng = None
                try:
                    x, y = float(it.get("CRD_INFO_X") or 0), float(it.get("CRD_INFO_Y") or 0)
                    if x and y:
                        lng, lat = T.transform(x, y)
                        if not (BOX[0] < lat < BOX[1] and BOX[2] < lng < BOX[3]):
                            lat = lng = None
                            bad_xy += 1
                        else:
                            lat, lng = round(lat, 6), round(lng, 6)
                except (TypeError, ValueError):
                    pass
                gu, dong = place_of(it.get("LOTNO_ADDR") or "")
                if not dong:   # 지번주소가 비면 도로명주소 괄호 속 동 이름
                    m = re.search(r"\(([^,)]+?[동가리])", it.get("ROAD_NM_ADDR") or "")
                    dong = m.group(1) if m else ""
                try:
                    area = round(float(it.get("FCLT_TOTAL_SCL") or 0), 1) or None
                except ValueError:
                    area = None
                out["rows"].append([city, gu, dong, it.get("SALS_STTS_NM") or "", it.get("BZSTAT_SE_NM") or "",
                                    ymd(it.get("LCPMT_YMD")), ymd(it.get("CLSBIZ_YMD")), lat, lng, area])
            got += len(its)
            if not its or got >= (total or 0):
                break
            page += 1
            if page % 25 == 0:   # 중간 저장(시간 제한에 걸려도 이어받을 수 있게)
                done = [c for c in CITIES if c != city and c in stat]
                save(PART, {"meta": {"partial": {"day": date.today().isoformat(), "city": city, "page": page, "got": got, "done": done}, "stats": stat}, "rows": out["rows"]})
            time.sleep(0.05)
        stat[city] = {"api_total": total, "saved": got, "coord_out_of_area": bad_xy}
        save(PART, {"meta": {"partial": {"day": date.today().isoformat(), "city": None, "page": 1, "got": 0, "done": list(stat)}, "stats": stat}, "rows": out["rows"]})
        print(city, stat[city], "호출", CALLS["n"])
    # 같은 관리번호가 없어서(응답에 MNG_NO는 있으나 저장 안 함) 완전히 같은 줄만 중복으로 본다
    seen, rows = set(), []
    for r in out["rows"]:
        k = tuple(r)
        if k in seen:
            continue
        seen.add(k)
        rows.append(r)
    dup = len(out["rows"]) - len(rows)
    out["rows"] = rows
    out["meta"] = dict(out["meta"], source="행정안전부 식품_일반음식점 조회서비스(지방행정 인허가 자료, 2일 전 기준 일간 갱신)",
                       fields=fields, updated=date.today().isoformat(), stats=stat, duplicates_removed=dup,
                       coord="EPSG:5174 → WGS84 변환(pyproj). 범위를 벗어난 좌표는 비움",
                       caution="일반음식점만의 자료. 휴게음식점·카페 일부·다른 업종은 없음. 전체 상권 변화로 일반화하지 않음",
                       with_coord=sum(1 for r in rows if r[7] is not None), with_place=sum(1 for r in rows if r[2]))
    ok = all(st and st.get("api_total") and st["saved"] >= 0.98 * st["api_total"] for st in (stat.get(c) for c in CITIES)) and not out["meta"].get("error")
    if ok:
        save(OUT, out)
        try:
            os.remove(os.path.join(HERE, PART))
        except OSError:
            pass
    else:
        out["meta"]["partial"] = {"day": date.today().isoformat(), "city": None, "page": 1, "got": 0, "done": [c for c in CITIES if (stat.get(c) or {}).get("saved")]}
        save(PART, out)
        print("다 받지 못해 restaurants.json은 그대로 두고 받는 중 자료만 저장", flush=True)
    log_run("음식점", {"complete": ok, "stats": stat})
    print("저장", len(rows), "곳, 좌표", out["meta"]["with_coord"], "동 이름", out["meta"]["with_place"], "중복 제거", dup)


if __name__ == "__main__":
    main()
