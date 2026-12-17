"""행정안전부 도로명별 주민등록 인구·세대(15108092) → roadpop.json + 위치 매칭 실험
  DATA_GO_KR_KEY=... VWORLD_KEY=... VWORLD_DOMAIN=... python roadpop.py
1) 청주 4개 구·충주시의 모든 도로명 인구·세대(가장 최근 달)
2) 브이월드 도로명주소 도로(LT_L_SPRD)에서 같은 도로명 코드의 선 모양을 받아 대표 지점(선 위 점들의 평균)을 붙인다.
   못 찾은 도로는 좌표 없이 둔다(지어내지 않음).
결과는 실험용이다. 생활권·지수에 쓰지 않는다(정확도 개선이 확인된 뒤 운영자 판단).
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import date

from nd_common import portal_ok, recent, CALLS, get_json, items_of, load, log_run, mask, save, total_of

URL = "https://apis.data.go.kr/1741000/rnPpltnHhStus/selectRnPpltnHhStus"
SGG = {"43111": ("청주", "상당구"), "43112": ("청주", "서원구"), "43113": ("청주", "흥덕구"), "43114": ("청주", "청원구"), "43130": ("충주", "")}
VW = "https://api.vworld.kr/req/data"
VKEY = os.environ.get("VWORLD_KEY", "").strip()
VDOM = os.environ.get("VWORLD_DOMAIN", "").strip() or "https://local-rader.github.io"


def latest_ym():
    t = date.today().replace(day=1)
    y, m = t.year, t.month - 2
    while m <= 0:
        y, m = y - 1, m + 12
    return f"{y:04d}{m:02d}"


def roads(sgg, ym):
    rows, page, total = [], 1, None
    while True:
        o = get_json(URL, {"roadNmCd": sgg + "0000000", "srchFrYm": ym, "srchToYm": ym, "type": "JSON", "numOfRows": 100, "pageNo": page})
        if o is None:
            return rows, "응답 없음"
        its = items_of(o)
        total = total_of(o) if total is None else total
        rows += its
        if not its or len(rows) >= (total or 0):
            return rows, None
        page += 1
        time.sleep(0.05)


def vworld_lines(sgg):
    """시군구의 도로명주소 도로 선 → {도로명코드 12자리: [평균 위도, 평균 경도, 점 수]}"""
    if not VKEY:
        return {}, "브이월드 키 없음"
    acc, page, err = {}, 1, None
    while page <= 60:
        q = {"service": "data", "request": "GetFeature", "data": "LT_L_SPRD", "key": VKEY, "domain": VDOM, "attrFilter": "sig_cd:=:" + sgg,
             "geometry": "true", "attribute": "true", "crs": "EPSG:4326", "format": "json", "size": "1000", "page": str(page)}
        try:
            req = urllib.request.Request(VW + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-data", "Referer": VDOM})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8", errors="replace"))
        except Exception as e:  # noqa: BLE001
            err = mask(str(e)).replace(VKEY, "***")[:150] if VKEY else str(e)[:150]
            break
        resp = d.get("response") or {}
        if str(resp.get("status", "")).upper() != "OK":
            err = json.dumps(resp.get("error") or resp.get("status"), ensure_ascii=False)[:200]
            break
        feats = (((resp.get("result") or {}).get("featureCollection") or {}).get("features")) or []
        for f in feats:
            p = f.get("properties") or {}
            code = str(p.get("rn_cd") or "")
            sig = str(p.get("sig_cd") or sgg)
            key = (sig + code) if len(code) == 7 else code
            g = f.get("geometry") or {}
            cs = g.get("coordinates") or []
            pts = []

            def walk(c):
                if c and isinstance(c[0], (int, float)):
                    pts.append(c)
                else:
                    for x in c:
                        walk(x)
            walk(cs)
            if not pts or not key:
                continue
            a = acc.setdefault(key, [0.0, 0.0, 0, p.get("rn") or ""])
            for x, y in pts[:: max(1, len(pts) // 20)]:
                a[0] += y
                a[1] += x
                a[2] += 1
        pg = (resp.get("page") or {})
        if page >= int(pg.get("total") or 1):
            break
        page += 1
        time.sleep(0.2)
    return {k: [round(v[0] / v[2], 6), round(v[1] / v[2], 6), v[2], v[3]] for k, v in acc.items() if v[2]}, err


def main():
    if recent("roadpop.json", 7):
        print("도로명 인구: 7일 안에 받은 자료가 있어 이번에는 받지 않음")
        return
    if not portal_ok():
        return
    ym = latest_ym()
    out = {"meta": {}, "roads": []}
    stats = {}
    for sgg, (city, gu) in SGG.items():
        rows, err = roads(sgg, ym)
        lines, verr = vworld_lines(sgg)
        n_xy = pop_xy = pop_all = 0
        for it in rows:
            code = str(it.get("roadNmCd") or "")
            try:
                pop, hh = int(it.get("totNmprCnt") or 0), int(it.get("hhCnt") or 0)
            except ValueError:
                continue
            xy = lines.get(code)
            out["roads"].append([city, gu, code, it.get("roadNm") or "", pop, hh, xy[0] if xy else None, xy[1] if xy else None])
            pop_all += pop
            if xy:
                n_xy += 1
                pop_xy += pop
        stats[sgg] = {"city": city, "gu": gu, "roads": len(rows), "pop": pop_all, "matched_roads": n_xy, "matched_pop_share": round(pop_xy / pop_all, 3) if pop_all else None,
                      "error": err, "vworld_lines": len(lines), "vworld_error": verr}
        print(sgg, stats[sgg], "호출", CALLS["n"])
    out["meta"] = {"source": "행정안전부 도로명별 주민등록 인구 및 세대현황 + 브이월드 도로명주소 도로(LT_L_SPRD)", "ym": ym, "updated": date.today().isoformat(),
                   "fields": ["city", "gu", "roadNmCd", "roadNm", "pop", "hh", "lat", "lng"], "stats": stats,
                   "error": "; ".join(f"{k} {v.get('error') or ''} {v.get('vworld_error') or ''}".strip() for k, v in stats.items() if v.get("error") or v.get("vworld_error")) or None,
                   "note": "실험 자료. 도로 대표 지점은 도로 선 위 점들의 평균이라 긴 도로는 실제 거주지와 멀 수 있음. 아파트 세대도 해당 도로에 포함돼 있음."}
    if any(v.get("error") for v in stats.values()) and load("roadpop.json", {}).get("roads"):
        print("일부 시군구를 못 받아 기존 roadpop.json을 그대로 둠", flush=True)   # 불완전한 자료로 덮어쓰지 않음
    else:
        save("roadpop.json", out)
    log_run("도로명 인구", {"stats": stats})


if __name__ == "__main__":
    main()
