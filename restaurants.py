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
from datetime import date, timedelta

from nd_common import portal_ok, CALLS, get_json, items_of, log_run, save, total_of

# 2026-12-22 행정안전부 공지: 개방자치단체코드(OPN_ATMY_GRP_CD)가 필수인 새 주소(_v2)로 변경. 예전 주소는 변경일부터 90일만 열림
URL = "https://apis.data.go.kr/1741000/general_restaurants_v2/info_v2"
ORG = {"청주": "5710000", "충주": "4390000"}   # 개방자치단체코드(행정안전부 2026-07-02 목록)
CITIES = {"청주": "충청북도 청주시", "충주": "충청북도 충주시"}
BOX = (36.3, 37.25, 127.25, 128.25)   # 청주·충주를 넉넉히 감싸는 위경도 범위
OUT = "restaurants.json"
PART = "restaurants.partial.json"   # 받는 중인 자료(도시별 진행 기록 포함). 두 도시 모두 다 받고 검증을 통과해야 restaurants.json을 바꾼다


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


REFRESH_DAYS = int(os.environ.get("RES_REFRESH_DAYS", "30"))   # 다 받아 검증한 자료가 이보다 새로우면 다시 받지 않음(월별 개업·폐업 추세용)
RESUME_DAYS = 14     # 이 기간 안이면 보통 확인만 하고 이어받음. 지나면 더 엄격하게 확인하고, 일관성이 깨졌을 때만 그 도시를 다시 받음
SAVE_EVERY = 10      # 몇 쪽마다 중간 저장
FIELDS = ["city", "gu", "place", "status", "kind", "open", "close", "lat", "lng", "area"]


def now():
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


def key_of(r):
    return "|".join("" if v is None else str(v) for v in r)


def convert(T, city, it):
    lat = lng = None
    bad = 0
    try:
        x, y = float(it.get("CRD_INFO_X") or 0), float(it.get("CRD_INFO_Y") or 0)
        if x and y:
            lng, lat = T.transform(x, y)
            if not (BOX[0] < lat < BOX[1] and BOX[2] < lng < BOX[3]):
                lat = lng = None
                bad = 1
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
    row = [city, gu, dong, it.get("SALS_STTS_NM") or "", it.get("BZSTAT_SE_NM") or "",
           ymd(it.get("LCPMT_YMD")), ymd(it.get("CLSBIZ_YMD")), lat, lng, area]
    return row, (str(it.get("MNG_NO") or "").strip() or None), bad


def load_state():
    """받는 중 자료. 예전 형식(meta.partial: 한 도시만 기록)이면 도시별 진행 기록으로 바꾼다(받은 줄은 그대로)"""
    from nd_common import load
    P = load(PART, {})
    rows = list(P.get("rows", []))
    ids = list(P.get("ids") or [None] * len(rows))
    meta = P.get("meta") or {}
    prog = meta.get("progress")
    if prog is None:
        prog = {}
        pm = meta.get("partial")
        if pm and rows:
            for c in pm.get("done", []):
                n = sum(1 for r in rows if r[0] == c)
                prog[c] = {"status": "완료", "base": pm.get("day"), "got": n, "page": None}
            c = pm.get("city")
            if c:
                cr = [r for r in rows if r[0] == c]
                prog[c] = {"status": "수집 중", "base": pm.get("day"), "started": pm.get("day"), "page": pm.get("page", 1), "got": pm.get("got", len(cr)),
                           "api_total0": None, "api_total": None, "last_ok": pm.get("day"), "pages": max(0, pm.get("page", 1) - 1),
                           "last_page": [key_of(r) for r in cr[-100:]], "total_changes": [], "checks": [], "converted": "예전 형식에서 옮김(관리번호 없는 줄)"}
    return {"meta": {"progress": prog, "log": meta.get("log", [])}, "rows": rows, "ids": ids}


def save_state(S):
    for p in S["meta"]["progress"].values():
        p.pop("_legacy", None)
    S["meta"]["saved"] = now()
    S["meta"]["log"] = S["meta"].get("log", [])[-30:]
    save(PART, S)


def finalize(rows, ids):
    """중복 정리: 관리번호가 있는 줄은 관리번호마다 마지막(가장 최근에 받은) 줄만 남긴다.
    관리번호 없는 예전 줄(2026-12-17 이전 형식)은 그대로 둔다 — 이어받기 때 다시 받은 같은 줄은 받을 때 관리번호를 붙여 하나로 합쳤다"""
    last = {}
    for i, k in enumerate(ids):
        if k:
            last[k] = i
    keep = set(last.values())
    return [r for i, (r, k) in enumerate(zip(rows, ids)) if not k or i in keep]


def main():
    from nd_common import load
    S = load_state()
    prog = S["meta"]["progress"]
    R = load(OUT, {})
    fresh = (R.get("meta") or {}).get("updated", "") >= (date.today() - timedelta(days=REFRESH_DAYS)).isoformat() and R.get("rows")
    if fresh and not any(p.get("status") == "수집 중" for p in prog.values()):
        print(f"음식점: 검증을 마친 자료({R['meta']['updated']})가 {REFRESH_DAYS}일 안이라 이번에는 받지 않음", flush=True)
        log_run("음식점 건너뜀(최근 자료 있음)", {"updated": R["meta"]["updated"]})
        return
    if not portal_ok(URL, {"pageNo": 1, "numOfRows": 1, "returnType": "json", "cond[OPN_ATMY_GRP_CD::EQ]": ORG["청주"]}):
        return
    if prog and all(p.get("status") in ("완료", "반영") for p in prog.values()) and all(c in prog for c in CITIES):
        # 지난번에 모두 받아 반영했고 새로 받을 때가 됨 → 새로 시작(반영된 restaurants.json은 새 자료가 검증을 통과할 때까지 그대로)
        prog.clear()
        S["rows"], S["ids"] = [], []
    T = tm_to_wgs()
    t_end = time.time() + int(os.environ.get("RES_SECONDS", "3300"))
    stopped = None
    for city, addr in CITIES.items():
        raw = ("&" + urllib.parse.quote("cond[OPN_ATMY_GRP_CD::EQ]") + "=" + ORG[city]
               + "&" + urllib.parse.quote("cond[ROAD_NM_ADDR::LIKE]") + "=" + urllib.parse.quote(addr))
        P = prog.get(city)
        if P and P.get("status") == "완료":
            continue

        def page_of(n):
            return get_json(URL, {"pageNo": n, "numOfRows": 100, "returnType": "json"}, raw, tries=3, timeout=25)

        def take(o, n):
            its = items_of(o)
            keys, bad = [], 0
            claim = n <= P.get("claim_until", 0)
            if claim and "_legacy" not in P:
                # 관리번호 없는 예전 줄: 이어받기 직후 몇 쪽은 순서가 밀려 같은 가게를 다시 받을 수 있어, 같은 줄이면 새로 넣지 않고 예전 줄에 관리번호를 붙인다
                P["_legacy"] = {}
                for i, (r0, k0) in enumerate(zip(S["rows"], S["ids"])):
                    if not k0 and r0[0] == city:
                        P["_legacy"].setdefault(key_of(r0), []).append(i)
            for it in its:
                r, k, b = convert(T, city, it)
                kk = key_of(r)
                if claim and k and P["_legacy"].get(kk):
                    S["ids"][P["_legacy"][kk].pop()] = k
                    P["claimed"] = P.get("claimed", 0) + 1
                else:
                    S["rows"].append(r)
                    S["ids"].append(k)
                keys.append(kk)
                bad += b
            P["got"] = P.get("got", 0) + len(its)
            P["bad_xy"] = P.get("bad_xy", 0) + bad
            P["last_page"] = keys
            P["last_ok"] = now()
            P["pages"] = P.get("pages", 0) + 1
            tot = total_of(o)
            if tot is not None:
                if P.get("api_total0") is None:
                    P["api_total0"] = tot
                if P.get("api_total") is not None and tot != P["api_total"]:
                    P.setdefault("total_changes", []).append([now(), P["api_total"], tot, n])   # 받는 도중 원본 전체 건수가 바뀜
                    P["total_changes"] = P["total_changes"][-20:]
                P["api_total"] = tot
            return its

        if P and P.get("status") == "수집 중" and P.get("page", 1) > 1:
            # 이어받기 전 확인: 마지막으로 받은 쪽을 다시 받아 지난번과 같은 줄인지 본다(원본 순서가 밀렸는지)
            age = (date.today() - date.fromisoformat(P.get("base") or date.today().isoformat())).days
            o = page_of(P["page"] - 1)
            if o is None:
                stopped = f"{city} 이어받기 확인({P['page'] - 1}쪽)에서 응답 없음 — 받은 자료는 그대로 두고 다음에 다시"
                break
            before = set(P.get("last_page") or [])
            its_check = items_of(o)
            now_keys = [key_of(convert(T, city, it)[0]) for it in its_check]
            same = len(before & set(now_keys)) / max(1, len(before))
            tot = total_of(o)
            t0 = P.get("api_total") or P.get("api_total0")
            dtot = abs((tot or 0) - (t0 or tot or 0)) / max(1, t0 or tot or 1)
            need = 0.5 if age <= RESUME_DAYS else 0.9
            ok = same >= need and (age <= RESUME_DAYS or dtot <= 0.01)
            P.setdefault("checks", []).append({"at": now(), "page": P["page"] - 1, "same_share": round(same, 3), "age_days": age,
                                               "total_before": t0, "total_now": tot, "ok": ok})
            P["checks"] = P["checks"][-10:]
            print(f"  {city} 이어받기 확인: {P['page'] - 1}쪽 같은 줄 {same:.0%}, 시작 후 {age}일, 전체 {t0}→{tot}, {'이어받음' if ok else '다시 받음'}", flush=True)
            if ok:
                P["claim_until"] = P["page"] + 2
                take(o, P["page"] - 1)   # 순서가 조금 밀렸어도 빠지지 않게 확인한 쪽의 줄도 넣는다(중복은 마지막에 정리)
            else:
                keep = [(r, k) for r, k in zip(S["rows"], S["ids"]) if r[0] != city]
                n_old = len(S["rows"]) - len(keep)
                S["rows"], S["ids"] = [r for r, _ in keep], [k for _, k in keep]
                S["meta"]["log"].append(f"{now()} {city}: 원본 순서·건수가 많이 바뀌어(같은 줄 {same:.0%}, 전체 {t0}→{tot}, {age}일) 받던 {n_old}줄을 버리고 처음부터 다시 받음(이전 자료는 저장소 기록에 남음)")
                P = None
        if not P or P.get("status") != "수집 중":
            P = prog[city] = {"status": "수집 중", "base": date.today().isoformat(), "started": now(), "page": 1, "got": 0, "pages": 0,
                              "api_total0": None, "api_total": None, "total_changes": [], "checks": []}
        else:
            prog[city] = P
        while True:
            if time.time() > t_end:
                stopped = f"시간 제한으로 {city} {P['page']}쪽 앞에서 멈춤(다음 실행 때 이어받음)"
                break
            o = page_of(P["page"])
            if o is None:
                stopped = f"{city} {P['page']}쪽에서 응답 없음(다음 실행 때 이어받음)"
                break
            its = take(o, P["page"])
            if P["page"] % 10 == 0:
                print(f"  {city} {P['page']}쪽 / 약 {((P.get('api_total') or 0) + 99) // 100}쪽, 호출 {CALLS['n']}", flush=True)
            if not its or P["page"] * 100 >= (P.get("api_total") or 0):
                P["status"] = "다 받음"
                P["finished"] = now()
                break
            P["page"] += 1
            if P["page"] % SAVE_EVERY == 0:
                save_state(S)
            time.sleep(0.05)
        if P["status"] == "다 받음":
            # 도시별 검증: 중복을 정리한 건수가 원본 전체 건수와 맞는지
            mine = [(r, k) for r, k in zip(S["rows"], S["ids"]) if r[0] == city]
            uniq = finalize([r for r, _ in mine], [k for _, k in mine])
            T1 = P.get("api_total") or 0
            P["unique"] = len(uniq)
            P["dup_removed"] = len(mine) - len(uniq)
            P["missing"] = max(0, T1 - len(uniq))
            P["with_coord"] = sum(1 for r in uniq if r[7] is not None)
            ok = T1 > 0 and 0.98 * T1 <= len(uniq) <= 1.02 * T1
            P["status"] = "완료" if ok else "수집 중"
            if not ok:
                P["refill"] = P.get("refill", 0) + 1
                if len(uniq) < 0.98 * T1 and P["refill"] <= 2:
                    # 빠진 줄이 많음: 받은 줄은 두고 1쪽부터 한 번 더 훑어 빠진 줄을 채운다(중복은 관리번호로 정리)
                    P["page"], P["last_page"] = 1, []
                    S["meta"]["log"].append(f"{now()} {city}: 다 받았지만 빠진 줄이 많음(정리 후 {len(uniq)} / 원본 {T1}) — 받은 줄은 두고 1쪽부터 다시 훑어 채움({P['refill']}번째), 그 전까지 반영 안 함")
                else:
                    # 중복이 너무 많거나 채워도 맞지 않음: 이 도시만 처음부터 다시(이전 자료는 저장소 기록에 남음)
                    keep = [(r, k) for r, k in zip(S["rows"], S["ids"]) if r[0] != city]
                    S["rows"], S["ids"] = [r for r, _ in keep], [k for _, k in keep]
                    prog.pop(city, None)
                    S["meta"]["log"].append(f"{now()} {city}: 건수가 맞지 않아(정리 후 {len(uniq)} / 원본 {T1}) 이 도시만 처음부터 다시 받음, 그 전까지 반영 안 함")
            print(city, "검증:", {k: P.get(k) for k in ("api_total0", "api_total", "got", "unique", "dup_removed", "missing", "with_coord", "status")}, flush=True)
        save_state(S)
        if stopped:
            break
    done = all((prog.get(c) or {}).get("status") == "완료" for c in CITIES)
    stats = {c: {k: (prog.get(c) or {}).get(k) for k in ("status", "base", "page", "got", "api_total0", "api_total", "unique", "dup_removed", "missing", "with_coord", "last_ok")} for c in CITIES}
    if done:
        rows = finalize(S["rows"], S["ids"])
        out = {"meta": {"source": "행정안전부 식품_일반음식점 조회서비스(지방행정 인허가 자료, 2일 전 기준 일간 갱신)",
                        "fields": FIELDS, "updated": date.today().isoformat(),
                        "base": {c: prog[c].get("base") for c in CITIES},
                        "stats": {c: {"api_total": prog[c].get("api_total"), "saved": prog[c].get("unique"), "received": prog[c].get("got"),
                                      "duplicates_removed": prog[c].get("dup_removed"), "missing": prog[c].get("missing"),
                                      "total_changes_while_collecting": len(prog[c].get("total_changes") or []),
                                      "coord_out_of_area": prog[c].get("bad_xy", 0)} for c in CITIES},
                        "duplicates_removed": len(S["rows"]) - len(rows),
                        "coord": "EPSG:5174 → WGS84 변환(pyproj). 범위를 벗어난 좌표는 비움",
                        "caution": "일반음식점만의 자료. 휴게음식점·카페 일부·다른 업종은 없음. 전체 상권 변화로 일반화하지 않음",
                        "with_coord": sum(1 for r in rows if r[7] is not None), "with_place": sum(1 for r in rows if r[2])},
               "rows": rows}
        save(OUT, out)
        for c in CITIES:
            prog[c]["status"] = "반영"
            prog[c]["reflected"] = date.today().isoformat()
        S["rows"], S["ids"] = [], []   # 반영한 줄은 restaurants.json에 있으므로 받는 중 파일은 기록만 남김
        S["meta"]["log"].append(f"{now()} 두 도시 모두 검증 통과 → restaurants.json 반영({len(rows)}곳)")
        save_state(S)
        print("반영:", len(rows), "곳, 좌표", out["meta"]["with_coord"], flush=True)
    else:
        print("아직 다 받지 못했거나 검증 전이라 restaurants.json은 그대로 둠", stopped or "", flush=True)
    log_run("음식점", {"complete": done, "stopped": stopped, "stats": stats})


if __name__ == "__main__":
    main()
