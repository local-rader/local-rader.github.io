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

# 6차-3 (2026-12-17): TAGO 노선별 배차 정보 채움 비율 (아래 sweep)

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
    if q.get("routeId") == "ROUTEID":
        q["routeId"] = KAPT.get("route", "")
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
            if its[0].get("kaptCode") and not KAPT.get("code"): KAPT["code"] = its[0]["kaptCode"]
            if its[0].get("routeid"): KAPT["route"] = its[0]["routeid"]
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
# ---- TAGO 노선 전체 훑기: 배차 간격이 있는 노선 비율 (값은 저장하지 않고 개수만)
def tago(op, **q):
    q.update({"serviceKey": D, "_type": "json"})
    full = "https://apis.data.go.kr/1613000/BusRouteInfoInqireService/" + op + "?" + urllib.parse.urlencode(q)
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(full, headers={"User-Agent": "turnoko-probe"}), timeout=30) as r:
                j = json.loads(r.read().decode("utf-8", errors="replace"))
            body = j["response"]["body"]
            it = (body.get("items") or {}).get("item") if isinstance(body, dict) else None
            return body, ([it] if isinstance(it, dict) else (it or []))
        except Exception:  # noqa: BLE001
            time.sleep(3 + 5 * i)
    return None, None

cover = {}
for city, cc in (("청주", 33010), ("충주", 33020)):
    routes, page = [], 1
    while True:
        body, its = tago("getRouteNoList", cityCode=cc, pageNo=page, numOfRows=200)
        if not its:
            break
        routes += [x.get("routeid") for x in its if x.get("routeid")]
        if len(its) < 200:
            break
        page += 1
    c = {"routes": len(routes), "info_ok": 0, "weekday": 0, "sat": 0, "sun": 0, "any": 0, "fail": 0, "fields": {}}
    for rid in routes:
        _, its = tago("getRouteInfoIem", cityCode=cc, routeId=rid)
        if its is None:
            c["fail"] += 1
            continue
        if not its:
            continue
        it = its[0]
        c["info_ok"] += 1
        for k in it:
            c["fields"][k] = c["fields"].get(k, 0) + 1
        has = lambda k: str(it.get(k) or "").strip() not in ("", "0")
        c["weekday"] += has("intervaltime")
        c["sat"] += has("intervalsattime")
        c["sun"] += has("intervalsuntime")
        c["any"] += has("intervaltime") or has("intervalsattime") or has("intervalsuntime")
        time.sleep(0.15)
    cover[city] = c
    print(city, c)
out["tago_cover"] = cover
json.dump(out, open("api-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
