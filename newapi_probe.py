"""7차 접속 확인 (2026-12-17): 새로 승인된 API 5개 + 건축물대장 총괄표제부 → newapi-probe.json
인증키는 저장·출력하지 않음. 응답의 필드 이름, 건수, 앞부분 표본만 남긴다.
  DATA_GO_KR_KEY=... python newapi_probe.py
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
ym = (now.replace(day=1) - timedelta(days=1)).strftime("%Y%m")    # 지난달
ym2 = (now.replace(day=1) - timedelta(days=40)).strftime("%Y%m")  # 두 달 전
D = os.environ.get("DATA_GO_KR_KEY", "").strip()
OUT = "newapi-probe.json"


def mask(s):
    return s.replace(D, "***").replace(urllib.parse.quote(D, safe=""), "***") if D else s


def call(url, q, raw_q=""):
    q = dict(q)
    q["serviceKey"] = D
    full = url + "?" + urllib.parse.urlencode(q) + raw_q
    rec = {"url": url, "q": {k: v for k, v in q.items() if k != "serviceKey"}, "raw": raw_q}
    for i in range(3):
        try:
            req = urllib.request.Request(full, headers={"User-Agent": "turnoko-probe"})
            with urllib.request.urlopen(req, timeout=40) as r:
                rec["http"] = r.status
                body = r.read().decode("utf-8", errors="replace")
            break
        except urllib.error.HTTPError as e:
            rec["http"] = e.code
            body = e.read().decode("utf-8", errors="replace")
            break
        except Exception as e:  # noqa: BLE001
            rec["err"] = mask(str(e))[:200]
            body = ""
            time.sleep(3)
    rec["len"] = len(body)
    try:
        o = json.loads(body)
        rec["json"] = True
        rec["top_keys"] = list(o.keys())[:10] if isinstance(o, dict) else None
        items = find_items(o)
        rec["n_items"] = len(items) if items is not None else None
        rec["fields"] = sorted({k for it in (items or [])[:50] for k in it.keys()}) if items else None
        rec["sample"] = (items or [])[:3]
        rec["total"] = find_key(o, ("totalCount", "total_count", "totCnt", "totalcount"))
        rec["result"] = find_key(o, ("resultMsg", "resultCode", "returnReasonCode", "message"))
    except ValueError:
        rec["json"] = False
        rec["head"] = mask(body[:600])
    return rec


def find_items(o):
    if isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o):
            return o
        for x in o:
            r = find_items(x)
            if r:
                return r
    if isinstance(o, dict):
        for kk in ("item", "items", "row", "data", "list"):
            if kk in o:
                r = find_items(o[kk])
                if r is not None:
                    return r
        for v in o.values():
            r = find_items(v)
            if r:
                return r
    return None


def find_key(o, keys):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in keys and not isinstance(v, (dict, list)):
                return v
            r = find_key(v, keys)
            if r is not None:
                return r
    if isinstance(o, list):
        for x in o:
            r = find_key(x, keys)
            if r is not None:
                return r
    return None


R = {"ran": now.isoformat(), "ym": ym, "tests": []}


def t(name, url, q, raw=""):
    rec = call(url, q, raw)
    rec["name"] = name
    R["tests"].append(rec)
    print(name, rec.get("http"), rec.get("n_items"), rec.get("total"), rec.get("result"), (rec.get("fields") or [])[:12])
    time.sleep(0.5)
    return rec


# 1) 인구이동
PM = "https://apis.data.go.kr/1741000/ppltnDataStus/selectPpltnDataStus"
PMB = "https://apis.data.go.kr/1741000/ppltnDataStus"
base = {"srchFrYm": ym2, "srchToYm": ym2, "lv": 3, "type": "JSON", "numOfRows": 100, "pageNo": 1}
for path in (PMB, PM, PMB + "/getPpltnDataStus", PMB + "/selectPpltnDataStusList"):
    r = t("인구이동 경로 " + path.rsplit("/", 1)[-1], path, dict(base, mvinAdmmCd="4311100000", mvtAdmmCd="4311200000"))
    if r.get("n_items"):
        PM = path
        break
for mi, mo in (("4311100000", "0000000000"), ("4311100000", "1000000000"), ("4311100000", "4300000000"), ("4311100000", "4311100000"), ("4313000000", "4311100000")):
    t(f"인구이동 전입{mi}←전출{mo}", PM, dict(base, mvinAdmmCd=mi, mvtAdmmCd=mo))
t("인구이동 lv2 시군구", PM, dict(base, lv=2, mvinAdmmCd="4311100000", mvtAdmmCd="4300000000"))
t("인구이동 과거 2022-10", PM, dict(base, srchFrYm="202210", srchToYm="202212", mvinAdmmCd="4311100000", mvtAdmmCd="4311200000"))

# 2) 도로명별 인구
RN = "https://apis.data.go.kr/1741000/rnPpltnHhStus"
rb = {"srchFrYm": ym2, "srchToYm": ym2, "type": "JSON", "numOfRows": 100, "pageNo": 1}
for path in (RN, RN + "/selectRnPpltnHhStus", RN + "/getRnPpltnHhStus"):
    r = t("도로명 경로 " + path.rsplit("/", 1)[-1], path, dict(rb, roadNmCd="431130000000"))
    if r.get("n_items"):
        RN = path
        break
t("도로명 충주 전체", RN, dict(rb, roadNmCd="431300000000"))
t("도로명 regSeCd=1 거주자", RN, dict(rb, roadNmCd="431130000000", regSeCd=1))

# 3) 일반음식점
GR = "https://apis.data.go.kr/1741000/general_restaurants"
gb = {"pageNo": 1, "numOfRows": 100, "returnType": "json"}
raw_cj = "&" + urllib.parse.quote("cond[ROAD_NM_ADDR::LIKE]") + "=" + urllib.parse.quote("충청북도 청주시")
for path in (GR, GR + "/info", GR + "/getGeneralRestaurants", GR + "/general_restaurants"):
    r = t("음식점 경로 " + path.rsplit("/", 1)[-1], path, gb, raw_cj)
    if r.get("n_items"):
        GR = path
        break
t("음식점 충주", GR, gb, "&" + urllib.parse.quote("cond[ROAD_NM_ADDR::LIKE]") + "=" + urllib.parse.quote("충청북도 충주시"))
t("음식점 청주 최근 인허가", GR, gb, raw_cj + "&" + urllib.parse.quote("cond[LCPMT_YMD::GTE]") + "=20261101")
for path in (GR.rstrip("/") + "/history", GR.rsplit("/", 1)[0] + "/history", "https://apis.data.go.kr/1741000/general_restaurants/history"):
    t("음식점 이력 " + path.rsplit("/", 1)[-1], path, gb, "&" + urllib.parse.quote("cond[BASE_DATE::EQ]") + "=20260105&" + urllib.parse.quote("cond[OPN_ATMY_GRP_CD::EQ]") + "=4390000")

# 4) 도시개발사업 표준데이터
std = {"pageNo": 1, "numOfRows": 100, "type": "json"}
for nm in ("tn_pubr_public_urban_dvlp_bsns_api", "tn_pubr_public_city_dvlp_bsns_api", "tn_pubr_public_urbn_dvlp_bsns_api",
           "tn_pubr_public_city_devlop_bsns_api", "tn_pubr_public_urban_devlop_bsns_api", "tn_pubr_public_city_dvlp_api",
           "tn_pubr_public_urban_dvlp_api", "tn_pubr_public_dvlp_bsns_api"):
    r = t("도시개발 " + nm, "https://api.data.go.kr/openapi/" + nm, std)
    if r.get("n_items"):
        t("도시개발 충북 " + nm, "https://api.data.go.kr/openapi/" + nm, dict(std, ctprvnNm="충청북도"))
        break

# 5) 녹지 표준데이터
GA = "https://api.data.go.kr/openapi/tn_pubr_public_green_area_api"
t("녹지 전체", GA, std)
t("녹지 충북", GA, dict(std, ctprvnNm="충청북도"))

# 6) 건축물대장 총괄표제부 (가경자이 가경동 1258)
BR = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrRecapTitleInfo"
t("총괄표제부 가경자이", BR, {"sigunguCd": "43113", "bjdongCd": "11300", "platGbCd": "0", "bun": "1258", "ji": "0000", "_type": "json", "numOfRows": 10, "pageNo": 1})

json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
txt = open(OUT, encoding="utf-8").read()
assert not D or D not in txt
