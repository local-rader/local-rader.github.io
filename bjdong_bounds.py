"""법정동(읍면동) 경계 → bjdong-bounds.json
브이월드 2D데이터 LT_C_ADEMD_INFO(읍면동 경계). 인증키 VWORLD_KEY, VWORLD_DOMAIN.
결과 형식은 dongs.json과 비슷하게 [{code, name, gu, city, polys}] 로 둔다(좌표 소수 5자리)."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

VWORLD = "https://api.vworld.kr/req/data"
SGG = [("43111", "청주", "상당구"), ("43112", "청주", "서원구"), ("43113", "청주", "흥덕구"),
       ("43114", "청주", "청원구"), ("43130", "충주", "충주시")]
probe = {"calls": []}


def call(key, domain, sg, page):
    q = {"service": "data", "request": "GetFeature", "data": "LT_C_ADEMD_INFO", "key": key, "domain": domain,
         "attrFilter": "emd_cd:like:" + sg, "geometry": "true", "attribute": "true", "crs": "EPSG:4326",
         "format": "json", "size": "100", "page": str(page)}
    url = VWORLD + "?" + urllib.parse.urlencode(q)
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "turnoko-bounds", "Referer": domain})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read().decode("utf-8", "replace")
            j = json.loads(raw)
            resp = j.get("response") or {}
            feats = (((resp.get("result") or {}).get("featureCollection") or {}).get("features")) or []
            probe["calls"].append({"sg": sg, "page": page, "status": resp.get("status"), "n": len(feats),
                                   "error": resp.get("error"), "total": (resp.get("page") or {}).get("total"),
                                   "props": (feats[0].get("properties") if feats else None)})
            return resp, feats
        except urllib.error.HTTPError as e:
            try: body = e.read().decode("utf-8", "replace")[:400]
            except Exception: body = ""
            last = f"{e} | {body}"; time.sleep(5 + i * 10)
        except Exception as e:
            last = str(e)[:300]; time.sleep(5 + i * 10)
    probe["calls"].append({"sg": sg, "page": page, "error": last})
    return None, []


def rnd(c):
    if isinstance(c, (int, float)): return round(c, 5)
    return [rnd(x) for x in c]


def main():
    key = os.environ.get("VWORLD_KEY", "").strip(); domain = os.environ.get("VWORLD_DOMAIN", "").strip()
    if not key:
        sys.exit("VWORLD_KEY가 없습니다.")
    out = []
    for sg, city, gu in SGG:
        page = 1
        while True:
            resp, feats = call(key, domain, sg, page)
            for f in feats:
                p = f.get("properties") or {}; g = f.get("geometry") or {}
                coords = g.get("coordinates")
                if not coords: continue
                polys = [coords] if g.get("type") == "Polygon" else coords
                out.append({"code": str(p.get("emd_cd", "")), "name": p.get("emd_kor_nm", ""), "gu": gu, "city": city,
                            "polys": rnd(polys)})
            tot = int(((resp or {}).get("page") or {}).get("total") or 1)
            if page >= tot or not feats: break
            page += 1
    if not out:
        tests = [("box", {"data": "LT_C_ADEMD_INFO", "geomFilter": "BOX(127.45,36.62,127.47,36.64)", "size": "5"}),
                 ("sigg", {"data": "LT_C_ADSIGG_INFO", "attrFilter": "sig_cd:=:43111", "size": "1"}),
                 ("nogeom", {"data": "LT_C_ADEMD_INFO", "attrFilter": "emd_cd:like:43111", "geometry": "false", "size": "5"})]
        for name, extra in tests:
            q = {"service": "data", "request": "GetFeature", "key": key, "domain": domain, "geometry": "true",
                 "attribute": "true", "crs": "EPSG:4326", "format": "json", "page": "1"}
            q.update(extra)
            try:
                req = urllib.request.Request(VWORLD + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-bounds", "Referer": domain})
                with urllib.request.urlopen(req, timeout=60) as r:
                    probe["calls"].append({"test": name, "head": r.read().decode("utf-8", "replace")[:600]})
            except urllib.error.HTTPError as e:
                probe["calls"].append({"test": name, "error": str(e), "body": e.read().decode("utf-8", "replace")[:400]})
            except Exception as e:
                probe["calls"].append({"test": name, "error": str(e)[:300]})
    json.dump(probe, open("bjdong-bounds-probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not out:
        sys.exit("경계를 받지 못했습니다. bjdong-bounds-probe.json을 확인하세요.")
    json.dump({"source": "브이월드 LT_C_ADEMD_INFO(읍면동 경계)", "units": out},
              open("bjdong-bounds.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(out), "units")


if __name__ == "__main__":
    main()
