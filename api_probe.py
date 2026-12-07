"""새로 활용신청한 API들이 기존 인증키로 불리는지 확인 → api-probe.json (인증키는 저장하지 않음)
  python api_probe.py
인증키: DATA_GO_KR_KEY, RTMS_KEY, VWORLD_KEY (GitHub Secrets)"""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
ym = (now.replace(day=1) - timedelta(days=40)).strftime("%Y%m")   # 두 달 전(자료가 확실히 있는 달)
D = os.environ.get("DATA_GO_KR_KEY", "").strip()
R = os.environ.get("RTMS_KEY", "").strip() or D
V = os.environ.get("VWORLD_KEY", "").strip()
DOM = os.environ.get("VWORLD_DOMAIN", "").strip() or "https://local-rader.github.io"
POP = {"srchFrYm": ym, "srchToYm": ym, "lv": 3, "regSeCd": 1, "type": "JSON", "numOfRows": 5, "pageNo": 1}
STD = {"pageNo": 1, "numOfRows": 3, "type": "json"}
CL = "https://apis.data.go.kr/B553457/rgnCltrFcltExmnv1/"
T = []
def t(name, url, q, k=D, keyname="serviceKey"):
    T.append((name, url, dict(q), k, keyname))

# 2차: 문화시설 필수 변수 찾기, 전월세 키 둘 다, 박물관 재시도, 브이월드 필지
for tk in ["type", "returnType", "dataType", "_type", None]:
    for rk, rv in [(None, None), ("ctprvnNm", "충청북도"), ("ctpvNm", "충청북도"), ("sidoNm", "충청북도"),
                   ("signguNm", "청주시"), ("keyword", "청주"), ("fcltyNm", "청주"), ("addr", "청주")]:
        q = {"pageNo": 1, "numOfRows": 3}
        if tk: q[tk] = "json"
        if rk: q[rk] = rv
        t(f"문화 {tk}/{rk}", CL + "clifMsmv1", q)
for kn, kk in [("RTMS", R), ("DATA", D)]:
    for k, op in [("아파트", "RTMSDataSvcAptRent/getRTMSDataSvcAptRent"), ("연립다세대", "RTMSDataSvcRHRent/getRTMSDataSvcRHRent"),
                  ("단독다가구", "RTMSDataSvcSHRent/getRTMSDataSvcSHRent"), ("오피스텔", "RTMSDataSvcOffiRent/getRTMSDataSvcOffiRent"),
                  ("연립매매", "RTMSDataSvcRHTrade/getRTMSDataSvcRHTrade")]:
        t(f"{kn} 전월세 {k}", "https://apis.data.go.kr/1613000/" + op, {"LAWD_CD": "43111", "DEAL_YMD": ym, "pageNo": 1, "numOfRows": 3}, kk)
t("박물관·미술관", "https://api.data.go.kr/openapi/tn_pubr_public_museum_artgr_info_api", STD)
t("브이월드 필지", "https://api.vworld.kr/req/data",
  {"service": "data", "request": "GetFeature", "data": "LP_PA_CBND_BUBUN", "domain": DOM, "attrFilter": "pnu:=:4311110100100100003",
   "geometry": "true", "attribute": "true", "crs": "EPSG:4326", "format": "json", "size": "1", "page": "1"}, V, "key")
t("브이월드 지번→좌표", "https://api.vworld.kr/req/address",
  {"service": "address", "request": "getcoord", "version": "2.0", "crs": "epsg:4326", "type": "parcel", "refine": "true",
   "format": "json", "address": "충청북도 청주시 흥덕구 복대동 3376", "domain": DOM}, V, "key")

def mask(s):
    for k in (D, R, V):
        if k: s = s.replace(k, "***").replace(urllib.parse.quote(k, safe=""), "***")
    return s

def first_items(o):
    if isinstance(o, list):
        if o and all(isinstance(x, dict) for x in o): return o
        for x in o:
            r = first_items(x)
            if r: return r
    if isinstance(o, dict):
        for kk in ("item", "items", "row", "data", "featureCollection"):
            if kk in o:
                r = first_items(o[kk])
                if r: return r
        for v in o.values():
            r = first_items(v)
            if r: return r
    return None

out = {"ran": now.isoformat(), "ym": ym, "results": []}
for name, url, q, k, kn in T:
    q[kn] = k
    full = url + "?" + urllib.parse.urlencode(q)
    rec = {"name": name, "url": url}
    try:
        req = urllib.request.Request(full, headers={"User-Agent": "turnoko-probe", "Referer": DOM})
        with urllib.request.urlopen(req, timeout=30) as r:
            rec["http"] = r.status
            body = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        rec["http"] = e.code
        body = e.read().decode("utf-8", errors="replace")
    except Exception as e:  # noqa: BLE001
        rec["http"] = None
        body = "ERR " + str(e)
    body = mask(body)
    rec["head"] = body[:400]
    try:
        j = json.loads(body)
        its = first_items(j) or []
        rec["ok_items"] = len(its)
        if its:
            rec["fields"] = list(its[0].keys())
            rec["sample"] = its[0]
        m = re.search(r'"totalCount"\s*:\s*"?(\d+)', body)
        if m: rec["total"] = int(m.group(1))
    except Exception:  # noqa: BLE001
        m = re.search(r"<totalCount>(\d+)</totalCount>", body)
        if m: rec["total"] = int(m.group(1))
        rec["ok_items"] = body.count("<item>")
        mm = re.search(r"<item>(.*?)</item>", body, re.S)
        if mm: rec["sample_xml"] = mm.group(1)[:900]
    print(f"{name:28s} http={rec['http']} items={rec.get('ok_items')} total={rec.get('total')} | {rec['head'][:160]!r}")
    out["results"].append(rec)
    time.sleep(0.4)
json.dump(out, open("api-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
