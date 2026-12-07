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

# 4차: 세대수(통반 단위) 응답 모양, 공동주택 단지 목록·기본정보
t("세대 lv4", "https://apis.data.go.kr/1741000/stdgPpltnHhStus/selectStdgPpltnHhStus", dict(POP, stdgCd="4311100000", lv=4, regSeCd=2))
t("성연령 행정동 lv4", "https://apis.data.go.kr/1741000/admmSexdAgePpltn/selectAdmmSexdAgePpltn", dict(POP, admmCd="4311100000", lv=4, regSeCd=2))
for op in ["AptListService3/getSigunguAptList3", "AptListService2/getSigunguAptList", "AptListServiceV3/getSigunguAptListV3"]:
    t("단지목록 " + op.split("/")[0], "https://apis.data.go.kr/1613000/" + op, {"sigunguCode": "43111", "pageNo": 1, "numOfRows": 3, "type": "json"})
for op in ["AptBasisInfoServiceV5/getAphusBassInfoV5", "AptBasisInfoServiceV4/getAphusBassInfoV4", "AptBasisInfoServiceV3/getAphusBassInfoV3"]:
    t("단지기본 " + op.split("/")[0], "https://apis.data.go.kr/1613000/" + op, {"kaptCode": "KAPTCODE", "type": "json"})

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
KAPT = {}
for name, url, q, k, kn in T:
    q[kn] = k
    if q.get("kaptCode") == "KAPTCODE":
        q["kaptCode"] = KAPT.get("code", "A10027875")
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
            if its[0].get("kaptCode") and not KAPT: KAPT["code"] = its[0]["kaptCode"]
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
