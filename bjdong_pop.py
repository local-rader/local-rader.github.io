"""법정동별 주민등록 인구 → bjdong-population.json
행정안전부_법정동별(행정동 통반단위) 성/연령별 주민등록 인구수 (data.go.kr 15108074)
인증키는 DATA_GO_KR_KEY. 청주 4개 구·충주시를 읍면동 단위(lv=3)로 받는다.
첫 실행 점검용으로 원본 응답 일부를 bjdong-pop-probe.json에 남긴다(인증키는 저장하지 않음)."""
import datetime, json, os, sys, time, urllib.parse, urllib.request

BASE = "https://apis.data.go.kr/1741000/stdgSexdAgePpltn/selectStdgSexdAgePpltn"
BASE_ALT = "https://apis.data.go.kr/1741000/stdgSexdAgePpltn"
AREAS = [("청주", "4311100000", "상당구"), ("청주", "4311200000", "서원구"),
         ("청주", "4311300000", "흥덕구"), ("청주", "4311400000", "청원구"),
         ("충주", "4313000000", "충주시")]
probe = {"ran": datetime.datetime.utcnow().isoformat() + "Z", "calls": []}


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("DATA_GO_KR_KEY가 없습니다.")
    return k


def items_of(obj):
    """응답 구조를 몰라도 dict 목록을 찾아 돌려준다."""
    if isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj):
            return obj
        for x in obj:
            r = items_of(x)
            if r: return r
    if isinstance(obj, dict):
        for k in ("item", "items", "row"):
            if k in obj:
                v = obj[k]
                if isinstance(v, dict) and not items_of(v): return [v]
                r = items_of(v)
                if r: return r
        for v in obj.values():
            r = items_of(v)
            if r: return r
    return []


def call(base, k, cd, ym, page):
    q = {"serviceKey": k, "stdgCd": cd, "srchFrYm": ym, "srchToYm": ym, "lv": 3, "regSeCd": 1,
         "type": "JSON", "numOfRows": 100, "pageNo": page}
    url = base + "?" + urllib.parse.urlencode(q)
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "turnoko-bjdong-pop"})
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read().decode("utf-8", "replace")
            rec = {"base": base, "cd": cd, "ym": ym, "page": page, "len": len(raw), "head": raw[:1500]}
            try:
                j = json.loads(raw)
            except ValueError:
                rec["error"] = "not json"; probe["calls"].append(rec); return None, raw
            its = items_of(j)
            rec["n"] = len(its); rec["keys"] = sorted(its[0].keys()) if its else []
            if page == 1: probe["calls"].append(rec)
            return j, its
        except Exception as e:
            last = str(e)[:300]; time.sleep(2 + i * 3)
    probe["calls"].append({"base": base, "cd": cd, "ym": ym, "page": page, "error": last})
    return None, None


def call_range(base, k, cd, ym1, ym2, page):
    q = {"serviceKey": k, "stdgCd": cd, "srchFrYm": ym1, "srchToYm": ym2, "lv": 3, "regSeCd": 1,
         "type": "JSON", "numOfRows": 100, "pageNo": page}
    url = base + "?" + urllib.parse.urlencode(q)
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "turnoko-bjdong-pop"})
            with urllib.request.urlopen(req, timeout=25) as r:
                j = json.loads(r.read().decode("utf-8", "replace"))
            return j, items_of(j)
        except Exception:
            time.sleep(2 + i * 3)
    return None, None


def num(v):
    try: return int(str(v).replace(",", "").strip() or 0)
    except ValueError: return 0


def pick(d, *names):
    for n in names:
        if n in d: return d[n]
    return None


def main():
    k = key()
    today = datetime.date.today()
    yms = []
    y, m = today.year, today.month
    for _ in range(4):
        m -= 1
        if m == 0: y, m = y - 1, 12
        yms.append(f"{y}{m:02d}")
    base_ok, ym_ok = None, None
    for base in (BASE, BASE_ALT):
        for ym in yms:
            j, its = call(base, k, AREAS[0][1], ym, 1)
            if its:
                base_ok, ym_ok = base, ym; break
        if base_ok: break
    if not base_ok:
        json.dump(probe, open("bjdong-pop-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        sys.exit("자료를 받지 못했습니다. bjdong-pop-probe.json을 확인하세요.")
    units = {}
    for city, cd, gu in AREAS:
        page, got = 1, []
        while True:
            j, its = call(base_ok, k, cd, ym_ok, page)
            if not its: break
            got += its
            if len(its) < 100: break
            page += 1
        for it in got:
            dong = pick(it, "stdgNm", "lgldDongNm", "dongNm", "법정동명")
            if not dong or str(dong).strip() in ("", gu, "충주시", "청주시"):
                continue
            dong = str(dong).strip().split()[-1]
            tot = num(pick(it, "totNmprCnt", "tong", "totPopltnCnt", "총인구수"))
            male = num(pick(it, "maleNmprCnt", "malePopltnCnt", "남자인구수"))
            fem = num(pick(it, "femlNmprCnt", "femalePopltnCnt", "여자인구수"))
            u = units.setdefault(f"{city}:{dong}", {"city": city, "gu": gu, "pop": 0, "male": 0, "female": 0})
            u["pop"] += tot; u["male"] += male; u["female"] += fem
    # 월별 추이 (2022.11부터, API 조회는 한 번에 3달까지)
    hist_from = os.environ.get("HIST_FROM", "202211")
    def months(a, b):
        y, m = int(a[:4]), int(a[4:]); out_ = []
        while f"{y}{m:02d}" <= b:
            out_.append(f"{y}{m:02d}"); m += 1
            if m == 13: y, m = y + 1, 1
        return out_
    # 지수에 쓰는 건 처음·마지막 달뿐 (4년 증감). HIST_ALL=1 이면 모든 달
    y0 = f"{int(ym_ok[:4]) - 4}{ym_ok[4:]}"
    want = months(hist_from, ym_ok) if os.environ.get("HIST_ALL") else sorted({max(hist_from, y0), ym_ok})
    extra = [x.strip() for x in os.environ.get("HIST_EXTRA", "").split(",") if x.strip()]   # 추가로 받을 달
    # 3년 증감(살기 좋은 동네 지수 5판)과 1년 증감(참고)에 쓰는 달은 늘 받는다
    extra += [f"{int(ym_ok[:4]) - 3}{ym_ok[4:]}", f"{int(ym_ok[:4]) - 1}{ym_ok[4:]}"]
    want = sorted(set(want) | {x for x in extra if hist_from <= x <= ym_ok})
    for city, cd, gu in AREAS:
        for w in ([m] for m in want):
            page = 1
            while True:
                j, its = call_range(base_ok, k, cd, w[0], w[-1], page)
                if not its: break
                for it in its:
                    dong = str(pick(it, "stdgNm") or "").strip()
                    ymv = str(pick(it, "statsYm") or "")
                    if not dong or not ymv: continue
                    key_ = f"{city}:{dong.split()[-1]}"
                    if key_ in units:
                        h = units[key_].setdefault("hist", {})
                        h[ymv] = h.get(ymv, 0) + num(pick(it, "totNmprCnt"))
                if len(its) < 100: break
                page += 1
    out = {"ym": ym_ok, "hist_from": hist_from, "source": "행정안전부 법정동별 주민등록 인구수(15108074)", "unit": "법정동(읍·면 합산)", "units": units}
    json.dump(out, open("bjdong-population.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(probe, open("bjdong-pop-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(ym_ok, len(units), "units", sum(u["pop"] for u in units.values()), "people")


if __name__ == "__main__":
    main()
