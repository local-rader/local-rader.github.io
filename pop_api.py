"""행정동 인구를 API로 받는다 (매달 엑셀을 손으로 받던 일을 대신함)
  → population-history.json · population-trend.json · population.json (청주)
  → chungju/ 같은 파일 (충주)

  python pop_api.py check    # 기존 자료(엑셀로 받은 달)와 API 값을 비교만 (저장 안 함)
  python pop_api.py update   # 기존 자료 다음 달부터 받을 수 있는 달까지 받아 합침

인증키: DATA_GO_KR_KEY
  인구:  행정안전부_행정동 기준 성/연령별 주민등록 인구수 (15108072)  admmSexdAgePpltn, lv=3
  세대:  행정안전부_법정동별(행정동 통반단위) 주민등록 인구 및 세대현황 (15108071)  stdgPpltnHhStus
         → lv=3으로 법정동 코드 목록을 받고, 법정동마다 lv=4(통·반)로 받아 행정동 코드별로 더한다
등록구분 REG = 2(거주자). 2026-10 엑셀 값과 비교해 인구가 모두 같았다 (1=전체는 거주불명·재외국민 포함이라 조금 많음).
API 동 이름은 가운뎃점이 없어서('율량사천동') 기존 자료의 이름('율량·사천동')에 맞춘다.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

import life

KST = timezone(timedelta(hours=9))
API = "https://apis.data.go.kr/1741000/"
CITIES = {"청주": ["4311100000", "4311200000", "4311300000", "4311400000"], "충주": ["4313000000"]}
REG = os.environ.get("POP_REG", "2")   # 2 = 거주자 (엑셀로 받던 값과 같음, 2026-10 검증)


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("DATA_GO_KR_KEY가 없습니다.")
    return k


def call(op, code_name, code, ym, lv, reg=None):
    out, page = [], 1
    while True:
        q = {"serviceKey": key(), code_name: code, "srchFrYm": ym, "srchToYm": ym, "lv": lv, "regSeCd": reg or REG,
             "type": "JSON", "numOfRows": 1000, "pageNo": page}
        last = None
        for i in range(4):
            try:
                req = urllib.request.Request(API + op + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-pop"})
                with urllib.request.urlopen(req, timeout=40) as r:
                    j = json.loads(r.read().decode("utf-8", errors="replace"))
                break
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep((3, 8, 15, 30)[i])
        else:
            raise RuntimeError(f"{op} {code} {ym} 접속 실패: {last}")
        res = j.get("Response") or j.get("response") or {}
        head = res.get("head") or res.get("header") or {}
        if str(head.get("resultCode", "0")) not in ("0", "00"):
            if "NODATA" in str(head).upper() or "데이터" in str(head.get("resultMsg", "")):
                return out
            raise RuntimeError(f"{op} {code} {ym}: {head}")
        items = ((res.get("items") or {}).get("item")) or []
        if isinstance(items, dict):
            items = [items]
        out += items
        total = int(head.get("totalCount") or 0)
        if page * 1000 >= total or not items:
            return out
        page += 1


def dong_name(nm):
    nm = str(nm or "").strip().replace(".", "·")
    nm = re.sub(r"제(\d)동$", r"\1동", nm)
    return "탑·대성동" if nm == "탑대성동" else nm


def known_names(city):
    """기존 자료의 동 이름 (가운뎃점 뺀 이름 → 원래 이름)"""
    H = life.load(hist_path(city), {"raw": {}})
    out = {}
    for mo in sorted(H["raw"])[-36:]:
        for k in H["raw"][mo]:
            if "·" in k or k.replace("·", "") not in out:
                out[k.replace("·", "")] = k
    return out


def month(ym, reg=None, only=None):
    """{도시: {행정동코드: [키 '구|동', 인구, 세대]}} — 한 달치. 자료가 없으면 None. only=도시 하나만"""
    out = {}
    for city, codes in CITIES.items():
        if only and city != only:
            continue
        rows, names = {}, known_names(city)
        for sg in codes:
            for it in call("admmSexdAgePpltn/selectAdmmSexdAgePpltn", "admmCd", sg, ym, 3, reg):
                cd, nm = str(it.get("admmCd") or ""), dong_name(it.get("dongNm"))
                if not re.fullmatch(r"\d{10}", cd) or cd.endswith("00000") or not nm:
                    continue
                gu = str(it.get("sggNm") or "").split()[-1] if city == "청주" else "충주시"
                k = f"{gu}|{nm}"
                rows[cd] = [names.get(k.replace("·", ""), k), int(it.get("totNmprCnt") or 0), 0]
            # 세대수: 통·반 단위(lv4)는 법정동 코드로만 조회된다 → 법정동마다 받아 행정동 코드로 더함 (같은 통·반은 한 번만)
            # 읍·면의 리(코드 끝 두 자리가 00이 아님)는 행정동(읍·면) 하나에만 속해 lv3 값을 그대로 더하고,
            # 여러 행정동으로 나뉠 수 있는 동 지역 법정동만 lv4(통·반)로 받아 행정동 코드별로 더한다 (호출 수를 줄임)
            seen, bj, t0 = set(), [], time.time()
            for it in call("stdgPpltnHhStus/selectStdgPpltnHhStus", "stdgCd", sg, ym, 3, reg):
                b = str(it.get("stdgCd") or "")
                if not re.fullmatch(r"\d{10}", b):
                    continue
                if b.endswith("00"):
                    if b[5:7] < "25":          # 동 (읍·면 자체 줄은 리 줄과 겹쳐 건너뜀)
                        bj.append(b)
                elif b[:8] + "00" in rows:      # 리 → 그 읍·면 행정동
                    rows[b[:8] + "00"][2] += int(it.get("hhCnt") or 0)
                else:
                    bj.append(b)
            for b in bj:
                for it in call("stdgPpltnHhStus/selectStdgPpltnHhStus", "stdgCd", b, ym, 4, reg):
                    cd = str(it.get("admmCd") or "")
                    k = (str(it.get("stdgCd")), cd, str(it.get("tong")), str(it.get("ban")), str(it.get("stdgNm")))
                    if cd in rows and k not in seen:
                        seen.add(k)
                        rows[cd][2] += int(it.get("hhCnt") or 0)
            print(f"  {sg} {ym}: 동 지역 법정동 {len(bj)}곳 통·반 조회 ({int(time.time() - t0)}초)", flush=True)
        if not rows or sum(v[1] for v in rows.values()) <= 0:
            return None
        out[city] = rows
    return out


def hist_path(city):
    return ("" if city == "청주" else "chungju/") + "population-history.json"


def check():
    H = life.load("population-history.json", {"raw": {}})
    last = max(H["raw"])
    ym = last.replace("-", "")
    for reg in (REG,):
        got = month(ym, reg, "청주")
        if not got:
            print(f"등록구분 {reg}: {last} 자료 없음")
            continue
        old = H["raw"][last]
        new = {v[0]: v[1:] for v in got["청주"].values()}
        same_p = sum(1 for k in old if k in new and new[k][0] == old[k][0])
        same_h = sum(1 for k in old if k in new and new[k][1] == old[k][1])
        miss = sorted(set(old) ^ set(new))
        print(f"등록구분 {reg}: {last} 동네 {len(old)}/{len(new)}, 인구 일치 {same_p}, 세대 일치 {same_h}, "
              f"합계 인구 {sum(v[0] for v in old.values()):,} vs {sum(v[0] for v in new.values()):,}, "
              f"세대 {sum(v[1] for v in old.values()):,} vs {sum(v[1] for v in new.values()):,}, 이름 다름 {miss[:8]}")
        for k in list(old)[:3]:
            print("   ", k, old[k], new.get(k))


def update():
    now = datetime.now(KST)
    want_to = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")   # 지난달
    for city in CITIES:
        H = life.load(hist_path(city), {"raw": {}})
        start = max(H["raw"]) if H["raw"] else "2022-10"
        y, m = map(int, start.split("-"))
        todo = []
        while True:
            m += 1
            if m > 12:
                y, m = y + 1, 1
            ym = f"{y}-{m:02d}"
            if ym > want_to:
                break
            todo.append(ym)
        if os.environ.get("POP_REFRESH_LAST") or (H["raw"] and sum(v[1] for v in H["raw"][start].values()) == 0):   # 세대가 비어 있으면 다시
            todo = [start] + todo
        names = known_names(city)   # 가운뎃점 없이 저장된 이름이 있으면 고친다
        for mo in H["raw"]:
            H["raw"][mo] = {names.get(k.replace("·", ""), k): v for k, v in H["raw"][mo].items()}
        print(f"{city}: 저장된 마지막 달 {start}, 받을 달 {todo or '없음'}")
        H["_got"] = {}
        for ym in todo:
            got = month(ym.replace("-", ""), None, city)
            if not got or city not in got:
                print(f"  {ym}: 아직 자료가 없습니다 (보통 다음 달 초에 올라옴)")
                break
            rows = got[city]
            H["raw"][ym] = {k: [p, h] for k, p, h in rows.values()}
            H["_got"][ym] = rows
            print(f"  {ym}: 행정동 {len(rows)}곳, 인구 {sum(v[1] for v in rows.values()):,}명, 세대 {sum(v[2] for v in rows.values()):,}")
        got = H.pop("_got")
        if not got:
            life.build_hist(H, city)
            continue
        last = max(got)
        d = "" if city == "청주" else "chungju/"
        life.save(d + "population.json", {"meta": {"source": "행정안전부 행정동 기준 주민등록 인구 (API)", "month": last,
                                                   "note": "매월 말일 기준"}, "pop": {cd: v[1] for cd, v in got[last].items()}})
        life.build_hist(H, city)


if __name__ == "__main__":
    {"check": check, "update": update}[(sys.argv[1:] or ["check"])[0]]()
