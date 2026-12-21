"""EP.06 일회성 분석: 청주·충주 용도지역(브이월드 2D데이터) 수집·면적 분석.
사이트와 무관한 ep06-zoning 브랜치에서만 실행. 인증키는 환경변수로만 받고 어디에도 쓰지 않는다.
"""
import os, sys, json, time, math, gzip, csv, re, traceback, urllib.parse, urllib.request, collections, datetime

import geopandas as gpd
import pandas as pd
from shapely.geometry import shape, mapping, box, Point, MultiPolygon, Polygon, LineString
from shapely.ops import unary_union, polygonize
from shapely.validation import make_valid

KEY = os.environ.get("VWORLD_KEY", "").strip()
DOM = os.environ.get("VWORLD_DOMAIN", "").strip() or "https://local-rader.github.io"
OUT = "out"; RAW = "out/raw"
os.makedirs(RAW, exist_ok=True)
LOG = open(f"{OUT}/run_log.txt", "w", encoding="utf-8")
CALLS = collections.Counter()
MAX_CALLS = int(os.environ.get("MAX_CALLS", "2500"))
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST")


def log(*a):
    s = " ".join(str(x) for x in a)
    if KEY:
        s = s.replace(KEY, "***")
    print(s); LOG.write(s + "\n"); LOG.flush()


def safe(fn, name):
    try:
        return fn()
    except Exception as e:
        log(f"[오류] {name}: {e}")
        log(traceback.format_exc().replace(KEY or "\0", "***"))
        return None


# ---------------- 브이월드 호출 ----------------
def vw(layer, bbox, page=1, size=1000, tries=3):
    if sum(CALLS.values()) >= MAX_CALLS:
        raise RuntimeError("호출 상한 도달")
    p = {"service": "data", "request": "GetFeature", "data": layer, "key": KEY, "domain": DOM,
         "geomFilter": "BOX(%.6f,%.6f,%.6f,%.6f)" % bbox, "geometry": "true", "attribute": "true",
         "crs": "EPSG:4326", "format": "json", "size": str(size), "page": str(page)}
    url = "https://api.vworld.kr/req/data?" + urllib.parse.urlencode(p)
    last = None
    for t in range(tries):
        CALLS[layer] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "turnoko-ep06", "Referer": DOM})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            resp = d.get("response") or {}
            st = str(resp.get("status", "")).upper()
            if st == "NOT_FOUND":
                return [], 0, 0, "NOT_FOUND"
            if st == "ERROR":
                err = resp.get("error") or {}
                code = str(err.get("code", ""))
                if code in ("INCORRECT_KEY", "UNAVAILABLE_KEY", "OVER_REQUEST_LIMIT", "INVALID_KEY", "NOT_AUTHORIZED"):
                    raise SystemExit("브이월드 키 오류 " + code)
                return None, 0, 0, "ERROR " + code + " " + str(err.get("text", ""))[:120]
            feats = (((resp.get("result") or {}).get("featureCollection") or {}).get("features")) or []
            pg = resp.get("page") or {}; rec = resp.get("record") or {}
            return feats, int(pg.get("total", 1) or 1), int(rec.get("total", len(feats)) or 0), "OK"
        except SystemExit:
            raise
        except Exception as e:
            last = e; time.sleep((2, 5, 10)[t])
    return None, 0, 0, "FAIL " + str(last)[:120]


def tiles(geom4326, step):
    x0, y0, x1, y1 = geom4326.bounds
    out = []
    x = x0
    while x < x1:
        y = y0
        while y < y1:
            b = (x, y, min(x + step, x1), min(y + step, y1))
            if box(*b).intersects(geom4326):
                out.append(b)
            y += step
        x += step
    return out


def fetch_layer(layer, area4326, step=0.05):
    feats = {}; stat = collections.Counter(); bad = []
    for b in tiles(area4326, step):
        page = 1
        while True:
            fs, ptot, rtot, st = vw(layer, b, page)
            stat[st.split()[0]] += 1
            if fs is None:
                # 큰 칸에서 실패하면 4등분해서 다시
                if step > 0.0125:
                    sub = fetch_layer_box(layer, b, step / 2)
                    for k, v in sub[0].items(): feats[k] = v
                    stat.update(sub[1]); bad += sub[2]
                else:
                    bad.append((b, page, st))
                break
            for f in fs:
                fid = f.get("id") or json.dumps(f.get("properties"), sort_keys=True, ensure_ascii=False)
                feats[fid] = f
            if page >= ptot:
                break
            page += 1
            time.sleep(0.15)
        time.sleep(0.15)
    return feats, stat, bad


def fetch_layer_box(layer, b, step):
    return fetch_layer(layer, box(*b), step)


# ---------------- 기준 자료 ----------------
B = json.load(open("in/bjdong-bounds.json", encoding="utf-8"))
units = []
for u in B["units"]:
    polys = []
    for poly in u["polys"]:
        try:
            polys.append(Polygon(poly[0], poly[1:]))
        except Exception:
            pass
    g = make_valid(MultiPolygon(polys)) if polys else None
    units.append({"code": u["code"], "name": u["name"], "gu": u["gu"], "city": u["city"], "geometry": g})
U = gpd.GeoDataFrame(units, crs="EPSG:4326")
U5 = U.to_crs(5186)
CITY = {c: unary_union(list(U[U.city == c].geometry)) for c in ("청주", "충주")}
CITY5 = {c: unary_union(list(U5[U5.city == c].geometry)) for c in ("청주", "충주")}
for c in CITY5:
    log(f"{c} 행정구역(법정동 경계 합) 면적 {CITY5[c].area/1e6:.3f}㎢, 법정동 {int((U.city==c).sum())}개")

ZN = ["제1종전용주거지역", "제2종전용주거지역", "제1종일반주거지역", "제2종일반주거지역", "제3종일반주거지역", "준주거지역",
      "중심상업지역", "일반상업지역", "근린상업지역", "유통상업지역", "전용공업지역", "일반공업지역", "준공업지역",
      "보전녹지지역", "생산녹지지역", "자연녹지지역", "보전관리지역", "생산관리지역", "계획관리지역", "농림지역", "자연환경보전지역"]
APT = {"제2종전용주거지역": "A", "제2종일반주거지역": "A", "제3종일반주거지역": "A", "준주거지역": "A",
       "중심상업지역": "B", "일반상업지역": "B", "근린상업지역": "B", "준공업지역": "B"}
GROUP = {}
for z in ZN:
    GROUP[z] = ("주거지역" if "주거" in z else "상업지역" if "상업" in z else "공업지역" if "공업" in z else
                "녹지지역" if "녹지" in z else "관리지역" if "관리" in z else z)
UNSUB = {"주거지역": "주거지역(세분 안 됨)", "상업지역": "상업지역(세분 안 됨)", "공업지역": "공업지역(세분 안 됨)",
         "녹지지역": "녹지지역(세분 안 됨)", "관리지역": "관리지역(세분 안 됨)", "도시지역": "도시지역(세분 안 됨)"}


def classify(name):
    n = re.sub(r"\s", "", str(name or ""))
    for z in ZN:
        if z in n:
            return z
    for k, v in UNSUB.items():
        if n.endswith(k) or n == k:
            return v
    return "미분류:" + (n or "(빈값)")


def apt_class(z):
    if z in APT: return APT[z]
    if z in ZN: return "C"
    return "D"


# ---------------- 1. 레이어 점검 ----------------
CORE = {"LT_C_UQ111": "도시지역", "LT_C_UQ112": "관리지역", "LT_C_UQ113": "농림지역", "LT_C_UQ114": "자연환경보전지역"}
EXTRA = {"LT_C_UPISUQ151": "도시계획시설(도로)", "LT_C_UPISUQ161": "지구단위계획구역", "LT_C_UD801": "개발제한구역",
         "LT_C_UQ121": "경관지구", "LT_C_UQ123": "고도지구", "LT_C_UQ126": "보호지구", "LT_C_UQ127": "취락지구",
         "LT_C_UQ128": "개발진흥지구", "LT_C_UQ129": "특정용도제한지구", "LT_C_AGRIXUE101": "농업진흥지역",
         "LT_C_UM710": "상수원보호구역", "LT_C_UO101": "국가유산(문화재)보호구역 후보", "LT_C_UO301": "국가유산 후보2",
         "LT_C_WKMSTRM": "하천망", "LT_C_UPISUQ153": "도시계획시설(공간시설)", "LT_C_FSDIFRSTS": "산림입지 후보",
         "LT_C_UPISUQ171": "개발행위허가제한지역", "LT_C_UF151": "산지(보전산지) 후보", "LT_C_UH701": "군사시설 후보"}
CACHE = os.path.exists(f"{OUT}/layer_probe.json") and os.environ.get("FETCH", "") != "1"
probe = json.load(open(f"{OUT}/layer_probe.json", encoding="utf-8")) if CACHE else {}
cen = CITY["청주"].centroid
pbox = (cen.x - 0.05, cen.y - 0.05, cen.x + 0.05, cen.y + 0.05)
cz = CITY["충주"].centroid
pbox2 = (cz.x - 0.08, cz.y - 0.08, cz.x + 0.08, cz.y + 0.08)
for lay, nm in ({} if CACHE else {**CORE, **EXTRA}).items():
    res = {}
    for tag, bb in (("청주중심", pbox), ("충주중심", pbox2)):
        fs, ptot, rtot, st = vw(lay, bb, 1, 50)
        keys = sorted({k for f in (fs or []) for k in (f.get("properties") or {})})
        sample = [(f.get("properties") or {}) for f in (fs or [])[:3]]
        res[tag] = {"status": st, "record_total": rtot, "fields": keys, "sample": sample}
        time.sleep(0.2)
    probe[lay] = {"name": nm, **res}
    if lay == "LT_C_UQ111" and all(v["status"] != "OK" for v in res.values()):
        log("첫 레이어부터 응답 없음:", {k: v["status"] for k, v in res.items()}, "— 수집을 멈춥니다."); sys.exit(3)
    log("점검", lay, nm, {k: (v["status"], v["record_total"]) for k, v in res.items()}, res["청주중심"]["fields"][:15])
if not CACHE and not any(v[t]["status"] == "OK" for v in probe.values() for t in ("청주중심", "충주중심")):
    log("브이월드가 이 서버에 응답하지 않습니다(전 레이어 실패). 수집을 멈춥니다."); sys.exit(3)
if not CACHE: json.dump(probe, open(f"{OUT}/layer_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------------- 2. 수집 ----------------
AREA = unary_union([CITY["청주"].buffer(0.01), CITY["충주"].buffer(0.01)])
layers = {}
fetch_list = list(CORE)
for lay in EXTRA:
    ok = any(probe[lay][t]["status"] == "OK" for t in ("청주중심", "충주중심"))
    if ok and lay not in ("LT_C_WKMSTRM",):
        fetch_list.append(lay)
log("수집 대상:", fetch_list)
for lay in fetch_list:
    if CACHE and os.path.exists(f"{RAW}/{lay}.geojson.gz"):
        with gzip.open(f"{RAW}/{lay}.geojson.gz", "rt", encoding="utf-8") as fp:
            fc = json.load(fp)
        layers[lay] = {(f.get("id") or str(i)): f for i, f in enumerate(fc["features"])}
        log(f"저장본 사용 {lay}: 도형 {len(layers[lay])}개")
        continue
    allf = {}
    st_all = collections.Counter(); bad_all = []
    for c in ("청주", "충주"):
        f, st, bad = fetch_layer(lay, CITY[c].buffer(0.005), 0.05)
        allf.update(f); st_all.update(st); bad_all += bad
    layers[lay] = allf
    log(f"수집 {lay} {probe[lay]['name']}: 도형 {len(allf)}개, 응답 {dict(st_all)}, 실패칸 {len(bad_all)}")
    if bad_all:
        log("  실패칸:", bad_all[:10])
    with gzip.open(f"{RAW}/{lay}.geojson.gz", "wt", encoding="utf-8") as fp:
        json.dump({"type": "FeatureCollection", "name": lay, "crs_note": "EPSG:4326",
                   "source": f"브이월드 2D데이터 API {lay} ({probe[lay]['name']}), 수집 {TODAY}",
                   "features": list(allf.values())}, fp, ensure_ascii=False)
log("호출 수:", dict(CALLS), "합계", sum(CALLS.values()))


def to_gdf(feats, layer):
    rows = []
    for f in feats.values():
        try:
            g = make_valid(shape(f["geometry"]))
            if g.is_empty: continue
            p = dict(f.get("properties") or {}); p["_layer"] = layer; p["_fid"] = f.get("id"); p["geometry"] = g
            rows.append(p)
        except Exception:
            pass
    return gpd.GeoDataFrame(rows, crs="EPSG:4326") if rows else None


# 용도지역명 칸 찾기
Z = []
for lay in CORE:
    g = to_gdf(layers.get(lay, {}), lay)
    if g is None: continue
    Z.append(g)
Z = gpd.GeoDataFrame(pd.concat(Z, ignore_index=True), crs="EPSG:4326")
namecol = None
for c in ["uname", "UNAME", "dgm_nm", "prpos_area_dstrc_nm"]:
    if c in Z.columns: namecol = c; break
if not namecol:
    best = 0
    for c in Z.columns:
        if c in ("geometry",): continue
        v = Z[c].astype(str)
        s = v.str.contains("지역").mean()
        if s > best: best, namecol = s, c
log("용도지역명 칸:", namecol)
Z["zone"] = Z[namecol].map(classify)
log("원자료 용도지역명 값:", Z.groupby(["_layer", namecol]).size().to_dict())
Z5 = Z.to_crs(5186)
Z5["geometry"] = Z5.geometry.buffer(0)

# ---------------- 3. 겹침·누락 검증, 우선순위로 평탄화 ----------------
PRI = {z: i for i, z in enumerate(ZN)}
def pri(z): return PRI.get(z, 99)
check = {}
flat = {}
for c in ("청주", "충주"):
    cb = CITY5[c]
    zc = Z5[Z5.intersects(cb)].copy()
    zc["geometry"] = zc.geometry.intersection(cb)
    zc = zc[~zc.geometry.is_empty & (zc.geometry.area > 0.01)]
    s_sum = zc.geometry.area.sum()
    uni = unary_union(list(zc.geometry))
    check[c] = {"행정구역㎡": cb.area, "도형면적합㎡": s_sum, "합집합㎡": uni.area, "겹침㎡": s_sum - uni.area,
                "빈곳(미지정)㎡": cb.difference(uni).area, "도형수": int(len(zc))}
    # 겹침 상세: 다른 용도지역끼리
    ov = collections.Counter()
    sj = gpd.sjoin(zc[["zone", "geometry"]], zc[["zone", "geometry"]], predicate="intersects")
    sj = sj[sj.index < sj["index_right"]]
    for i, r in sj.iterrows():
        a = zc.geometry.loc[i].intersection(zc.geometry.loc[r["index_right"]]).area
        if a > 1: ov[(r["zone_left"], r["zone_right"])] += a
    check[c]["겹침상세㎡"] = {f"{a}|{b}": round(v, 1) for (a, b), v in ov.most_common(20)}
    # 평탄화: 세부 용도지역 순서대로(주거→…→자연환경보전), 앞선 것이 겹친 곳을 가진다
    covered = None; parts = []
    for z in sorted(zc.zone.unique(), key=pri):
        g = unary_union(list(zc[zc.zone == z].geometry))
        if covered is not None:
            g = g.difference(covered)
        if g.area <= 0: continue
        parts.append({"zone": z, "geometry": g})
        covered = g if covered is None else covered.union(g)
    gap = cb.difference(covered) if covered is not None else cb
    if gap.area > 0:
        parts.append({"zone": "미지정(자료 없음)", "geometry": gap})
    F = gpd.GeoDataFrame(parts, crs=5186)
    F["apt"] = F.zone.map(apt_class)
    flat[c] = F
    # 원자료 단위(개별 도형) 보관
    zc["apt"] = zc.zone.map(apt_class)
    zc_out = zc[["zone", "apt", namecol, "_layer", "geometry"]].rename(columns={namecol: "원자료명"})
    flat[c + "_raw"] = zc_out
    log(c, "검증", {k: (round(v / 1e6, 4) if isinstance(v, float) else v) for k, v in check[c].items() if k != "겹침상세㎡"})
json.dump(check, open(f"{OUT}/검증_겹침누락.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------------- 물(수면) : OSM ----------------
def overpass(bb):
    q = f'[out:json][timeout:240];(way["natural"="water"]({bb[1]},{bb[0]},{bb[3]},{bb[2]});relation["natural"="water"]({bb[1]},{bb[0]},{bb[3]},{bb[2]});way["waterway"="riverbank"]({bb[1]},{bb[0]},{bb[3]},{bb[2]});relation["waterway"="riverbank"]({bb[1]},{bb[0]},{bb[3]},{bb[2]});way["landuse"="reservoir"]({bb[1]},{bb[0]},{bb[3]},{bb[2]});relation["landuse"="reservoir"]({bb[1]},{bb[0]},{bb[3]},{bb[2]}););out geom;'
    for ep in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "turnoko-ep06"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read())
        except Exception as e:
            log("overpass 실패", ep, e)
    return None


def water_polys(d):
    out = []
    for el in d.get("elements", []):
        try:
            if el["type"] == "way" and el.get("geometry"):
                pts = [(p["lon"], p["lat"]) for p in el["geometry"]]
                if len(pts) > 3 and pts[0] == pts[-1]:
                    out.append(make_valid(Polygon(pts)))
            elif el["type"] == "relation":
                outer, inner = [], []
                for m in el.get("members", []):
                    if m.get("type") != "way" or not m.get("geometry"): continue
                    ln = LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
                    (inner if m.get("role") == "inner" else outer).append(ln)
                po = unary_union(list(polygonize(unary_union(outer)))) if outer else None
                pi = unary_union(list(polygonize(unary_union(inner)))) if inner else None
                if po is not None and not po.is_empty:
                    out.append(po.difference(pi) if pi is not None else po)
        except Exception:
            pass
    return out


WATER = {}
def get_water():
    for c in ("청주", "충주"):
        d = overpass(CITY[c].buffer(0.01).bounds)
        if not d:
            continue
        ps = water_polys(d)
        g = gpd.GeoSeries(ps, crs=4326).to_crs(5186)
        w = unary_union(list(g.buffer(0))).intersection(CITY5[c])
        WATER[c] = w
        log(f"{c} 수면(OSM) {w.area/1e6:.3f}㎢")
        gpd.GeoDataFrame([{"name": "수면(OSM)", "geometry": w}], crs=5186).to_crs(4326).to_file(f"{RAW}/{c}_수면_OSM.geojson", driver="GeoJSON")
safe(get_water, "수면")

# ---------------- 4. 면적표 ----------------
rows = []
for c in ("청주", "충주"):
    F = flat[c]; tot = CITY5[c].area
    urban = F[F.zone.map(lambda z: GROUP.get(z) in ("주거지역", "상업지역", "공업지역", "녹지지역") or z.startswith(("주거지역(", "상업지역(", "공업지역(", "녹지지역(", "도시지역(")))].geometry.area.sum()
    land = tot - (WATER[c].area if c in WATER else 0)
    for z in ZN + sorted(set(F.zone) - set(ZN)):
        a = F[F.zone == z].geometry.area.sum()
        if z not in ZN and a == 0: continue
        rows.append({"도시": c, "용도지역": z, "대분류": GROUP.get(z, "기타"), "면적㎡": round(a), "면적㎢": round(a / 1e6, 4),
                     "행정구역대비%": round(a / tot * 100, 3), "아파트분류": apt_class(z)})
    log(c, "도시지역 면적", round(urban / 1e6, 3))
    check[c]["도시지역㎡"] = urban; check[c]["육지㎡"] = land
A = pd.DataFrame(rows)
A.to_csv(f"{OUT}/청주충주_용도지역면적.csv", index=False, encoding="utf-8-sig")

# 아파트 분류 합계 + 세 기준
sumrows = []
for c in ("청주", "충주"):
    F = flat[c]; tot = CITY5[c].area; urban = check[c]["도시지역㎡"]; land = check[c]["육지㎡"]
    for k in ("A", "B", "C", "D"):
        a = F[F.apt == k].geometry.area.sum()
        aw = F[F.apt == k].geometry.intersection(WATER[c]).area.sum() if c in WATER else 0
        sumrows.append({"도시": c, "분류": k, "면적㎢": round(a / 1e6, 4), "행정구역대비%": round(a / tot * 100, 3),
                        "도시지역대비%": round(a / urban * 100, 3) if k in ("A", "B") else "",
                        "육지대비%(수면 제외)": round((a - aw) / land * 100, 3) if c in WATER else "수면자료없음"})
pd.DataFrame(sumrows).to_csv(f"{OUT}/청주충주_아파트허용분류면적.csv", index=False, encoding="utf-8-sig")

# ---------------- 5. 단계별 제거 ----------------
STEPS = [("STEP0 전체 행정구역", None),
         ("STEP1 용도지역 미지정·미분류 제외", lambda z: not (z in ZN or "세분" in z)),
         ("STEP2 자연환경보전지역 제거", lambda z: z == "자연환경보전지역"),
         ("STEP3 농림지역 제거", lambda z: z == "농림지역"),
         ("STEP4 관리지역(보전·생산·계획) 제거", lambda z: "관리" in z),
         ("STEP5 녹지지역(보전·생산·자연) 제거", lambda z: "녹지" in z),
         ("STEP6 공업지역 제거(준공업 포함)", lambda z: "공업" in z),
         ("STEP7 상업지역 제거(주상복합만 가능한 곳)", lambda z: "상업" in z),
         ("STEP8 제1종전용·제1종일반주거 제거(아파트 불가 주거지역)", lambda z: z in ("제1종전용주거지역", "제1종일반주거지역") or "세분" in z)]
srows = []
for c in ("청주", "충주"):
    F = flat[c].copy(); tot = CITY5[c].area; urban = check[c]["도시지역㎡"]; land = check[c]["육지㎡"]
    remain = F.copy(); w = WATER.get(c)
    for nm, fn in STEPS:
        if fn is None:
            rem_a = tot; removed = 0
        else:
            m = remain.zone.map(fn)
            removed = remain[m].geometry.area.sum(); remain = remain[~m]; rem_a = remain.geometry.area.sum()
        rw = remain.geometry.intersection(w).area.sum() if w is not None else None
        srows.append({"도시": c, "단계": nm, "이번 단계 제거㎢": round(removed / 1e6, 4), "남은 면적㎢": round(rem_a / 1e6, 4),
                      "남은 비율(행정구역 대비)%": round(rem_a / tot * 100, 3),
                      "남은 비율(도시지역 대비)%": round(remain[remain.zone.map(lambda z: GROUP.get(z) in ("주거지역", "상업지역", "공업지역", "녹지지역"))].geometry.area.sum() / urban * 100, 3),
                      "남은 비율(수면 제외 육지 대비)%": (round((rem_a - rw) / land * 100, 3) if w is not None else "")})
    # 단계 지도용 GeoJSON
    remain_g = F.copy()
    for i, (nm, fn) in enumerate(STEPS):
        if fn is not None:
            remain_g = remain_g[~remain_g.zone.map(fn)]
        gg = unary_union(list(remain_g.geometry)) if len(remain_g) else None
        if gg is not None:
            os.makedirs(f"{OUT}/steps", exist_ok=True)
            gpd.GeoDataFrame([{"step": nm, "남은면적㎡": round(gg.area), "geometry": gg.simplify(15).buffer(0)}], crs=5186).to_crs(4326).to_file(
                f"{OUT}/steps/{c}_STEP{i}.geojson", driver="GeoJSON")
pd.DataFrame(srows).to_csv(f"{OUT}/청주충주_단계별제거통계.csv", index=False, encoding="utf-8-sig")

# ---------------- 6. 구·읍면동별 ----------------
erows = []
for c in ("청주", "충주"):
    F = flat[c]
    uu = U5[U5.city == c][["code", "name", "gu", "geometry"]]
    Fx = F.explode(index_parts=False).reset_index(drop=True)
    ov = gpd.overlay(Fx, uu, how="intersection", keep_geom_type=True)
    ov["a"] = ov.geometry.area
    for _, u in uu.iterrows():
        tot = u.geometry.area
        d = collections.Counter()
        for z, ap, a in ov[ov.code == u.code][["zone", "apt", "a"]].itertuples(index=False):
            if a <= 0: continue
            d["z:" + GROUP.get(z, z if "세분" not in z else z.split("(")[0])] += a; d["a:" + ap] += a; d["s:" + z] += a
        r = {"도시": c, "구": u.gu, "읍면동": u["name"], "법정동코드": u.code, "면적㎢": round(tot / 1e6, 4)}
        for k in ("A", "B", "C", "D"):
            r[f"아파트{k}㎢"] = round(d["a:" + k] / 1e6, 4); r[f"아파트{k}%"] = round(d["a:" + k] / tot * 100, 2)
        for gname in ("주거지역", "상업지역", "공업지역", "녹지지역", "관리지역", "농림지역", "자연환경보전지역", "미지정(자료 없음)"):
            r[gname + "%"] = round(d["z:" + gname] / tot * 100, 2)
        r["상업지역㎢"] = round(d["z:상업지역"] / 1e6, 4)
        r["주거지역㎢"] = round(d["z:주거지역"] / 1e6, 4)
        r["최다용도지역"] = max((k for k in d if k.startswith("s:")), key=lambda k: d[k])[2:] if any(k.startswith("s:") for k in d) else ""
        erows.append(r)
E = pd.DataFrame(erows)
# 구 합계 (청주)
grows = []
for (c, gu), g in E.groupby(["도시", "구"]):
    tot = g["면적㎢"].sum()
    r = {"도시": c, "구": gu, "읍면동": "(구 합계)", "법정동코드": "", "면적㎢": round(tot, 4)}
    for k in ("A", "B", "C", "D"):
        r[f"아파트{k}㎢"] = round(g[f"아파트{k}㎢"].sum(), 4); r[f"아파트{k}%"] = round(r[f"아파트{k}㎢"] / tot * 100, 2)
    for gname in ("주거지역", "상업지역", "공업지역", "녹지지역", "관리지역", "농림지역", "자연환경보전지역", "미지정(자료 없음)"):
        r[gname + "%"] = round((g[gname + "%"] * g["면적㎢"]).sum() / tot, 2)
    r["상업지역㎢"] = round(g["상업지역㎢"].sum(), 4); r["주거지역㎢"] = round(g["주거지역㎢"].sum(), 4)
    grows.append(r)
E2 = pd.concat([pd.DataFrame(grows), E], ignore_index=True)

# ---------------- 7. 아파트 중첩 ----------------
ap = pd.read_csv("in/apts.csv")
P = gpd.GeoDataFrame(ap, geometry=[Point(xy) for xy in zip(ap.lng, ap.lat)], crs=4326).to_crs(5186)
out_ap = []
for c in ("청주", "충주"):
    pc = P[P.city == c].copy()
    j = gpd.sjoin(pc, flat[c][["zone", "apt", "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated()]
    # 경계 30m 이내 표시 (좌표가 필지 무게중심이라 경계 근처면 오판 가능)
    bnd = unary_union([g.boundary for g in flat[c].geometry])
    j["경계까지m"] = j.geometry.distance(bnd).round(1)
    out_ap.append(j)
J = pd.concat(out_ap)
Jo = J.to_crs(4326)
Jo["위도"] = Jo.geometry.y.round(6); Jo["경도"] = Jo.geometry.x.round(6)
Jo = Jo.rename(columns={"city": "도시", "name": "단지명", "gu": "구", "dong": "법정동", "year": "준공연도", "hh": "세대수", "counted": "집계포함",
                        "src": "자료출처", "zone": "용도지역(현행)", "apt": "아파트허용분류"})
Jo["좌표주의"] = Jo["경계까지m"].map(lambda d: "경계 30m 이내 — 지도 확인 필요" if d < 30 else "")
cols = ["도시", "단지명", "구", "법정동", "위도", "경도", "준공연도", "세대수", "용도지역(현행)", "아파트허용분류", "경계까지m", "좌표주의", "집계포함", "자료출처"]
Jo[cols].to_csv(f"{OUT}/청주충주_아파트좌표.csv", index=False, encoding="utf-8-sig")
# 읍면동별 단지 수
cnt = Jo.groupby(["도시", "법정동"]).agg(단지수=("단지명", "count"), 세대수합=("세대수", lambda s: pd.to_numeric(s, errors="coerce").sum())).reset_index()
E2 = E2.merge(cnt.rename(columns={"법정동": "읍면동"}), on=["도시", "읍면동"], how="left")
E2["주거지역1㎢당단지수"] = (E2["단지수"] / E2["주거지역㎢"]).round(2)
E2.to_csv(f"{OUT}/청주충주_읍면동별분석.csv", index=False, encoding="utf-8-sig")
zs = Jo.groupby(["도시", "용도지역(현행)"]).agg(단지수=("단지명", "count"), 세대수합=("세대수", lambda s: pd.to_numeric(s, errors="coerce").sum())).reset_index()
zs.to_csv(f"{OUT}/청주충주_용도지역별아파트.csv", index=False, encoding="utf-8-sig")
log("용도지역별 아파트", zs.to_dict("records"))

# ---------------- 8. 도로 하나 사이 사례 후보 ----------------
def road_cases():
    roads = None
    if "LT_C_UPISUQ151" in layers:
        r = to_gdf(layers["LT_C_UPISUQ151"], "LT_C_UPISUQ151")
        if r is not None:
            roads = unary_union(list(r.to_crs(5186).geometry.buffer(0)))
    rows = []
    for c in ("청주", "충주"):
        F = flat[c]
        Ag = unary_union(list(F[F.apt == "A"].geometry))
        Cg = unary_union(list(F[F.zone.isin(["자연녹지지역", "생산녹지지역", "보전녹지지역", "계획관리지역", "생산관리지역", "보전관리지역", "농림지역"])].geometry))
        # A와 C가 맞닿거나 40m 안쪽으로 마주 보는 경계
        edge = Ag.buffer(20).intersection(Cg.buffer(20))
        if edge.is_empty: continue
        geoms = list(edge.geoms) if hasattr(edge, "geoms") else [edge]
        pc = J[(J.city == c) & (J.apt == "A")]
        for g in geoms:
            if g.area < 2000: continue
            length = g.area / 40
            road_share = (g.intersection(roads).area / g.area) if roads is not None else None
            cen = g.centroid
            near = pc[pc.geometry.distance(cen) < 300]
            # C쪽 용도
            cside = F[F.geometry.intersects(g) & F.zone.isin(["자연녹지지역", "생산녹지지역", "보전녹지지역", "계획관리지역", "생산관리지역", "보전관리지역", "농림지역"])]
            aside = F[F.geometry.intersects(g) & (F.apt == "A")]
            p4 = gpd.GeoSeries([cen], crs=5186).to_crs(4326).iloc[0]
            dong = U5[(U5.city == c) & U5.intersects(cen)]
            rows.append({"도시": c, "법정동": ",".join(dong["name"]), "위도": round(p4.y, 6), "경도": round(p4.x, 6),
                         "경계길이추정m": round(length), "경계 중 도시계획도로 비율": (round(road_share, 2) if road_share is not None else "도로자료없음"),
                         "허용쪽": ",".join(sorted(set(aside.zone))), "불허쪽": ",".join(sorted(set(cside.zone))),
                         "300m안 아파트": ",".join(near["name"].astype(str).head(5)), "300m안 단지수": len(near)})
    R = pd.DataFrame(rows)
    if len(R):
        R["점수"] = R["300m안 단지수"] * 2 + (R["경계길이추정m"] / 200).clip(upper=5) + R["경계 중 도시계획도로 비율"].map(lambda v: v * 5 if isinstance(v, float) else 0)
        R = R.sort_values("점수", ascending=False)
    R.to_csv(f"{OUT}/도로하나사이_후보.csv", index=False, encoding="utf-8-sig")
    log("도로 사이 후보", len(R))
safe(road_cases, "도로사이후보")

# ---------------- 9. 기타 규제 중첩 (있는 레이어만) ----------------
def extras():
    rows = []
    for lay in fetch_list:
        if lay in CORE: continue
        g = to_gdf(layers[lay], lay)
        if g is None: continue
        gg = unary_union(list(g.to_crs(5186).geometry.buffer(0)))
        for c in ("청주", "충주"):
            F = flat[c]; Ag = unary_union(list(F[F.apt == "A"].geometry)); tot = CITY5[c].area
            inter = gg.intersection(CITY5[c])
            rows.append({"도시": c, "레이어": lay, "이름": probe[lay]["name"], "행정구역 안 면적㎢": round(inter.area / 1e6, 4),
                         "행정구역대비%": round(inter.area / tot * 100, 3),
                         "A(아파트 가능) 안에 겹치는 면적㎢": round(inter.intersection(Ag).area / 1e6, 4),
                         "A 대비%": round(inter.intersection(Ag).area / Ag.area * 100, 2) if Ag.area else ""})
            # 영상용 경량
            if inter.area > 0:
                gpd.GeoDataFrame([{"layer": lay, "name": probe[lay]["name"], "geometry": inter.simplify(10)}], crs=5186).to_crs(4326).to_file(
                    f"{RAW}/{c}_{lay}.geojson", driver="GeoJSON")
    pd.DataFrame(rows).to_csv(f"{OUT}/기타규제_중첩.csv", index=False, encoding="utf-8-sig")
safe(extras, "기타규제")

# ---------------- 10. 의외 사실 재료 ----------------
def facts():
    out = {}
    for c in ("청주", "충주"):
        F5 = flat[c + "_raw"]
        com = F5[F5.zone.map(lambda z: "상업" in z)].copy()
        # 이어진 상업지역 덩어리
        cu = unary_union(list(com.geometry)) if len(com) else None
        blobs = sorted((list(cu.geoms) if hasattr(cu, "geoms") else [cu]) if cu is not None else [], key=lambda g: -g.area)[:5]
        bl = []
        for g in blobs:
            p = gpd.GeoSeries([g.representative_point()], crs=5186).to_crs(4326).iloc[0]
            d = U5[(U5.city == c) & U5.intersects(g)]
            bl.append({"면적㎢": round(g.area / 1e6, 4), "위도": round(p.y, 6), "경도": round(p.x, 6), "걸친 법정동": list(d["name"])})
        out[c + "_상업지역 덩어리 TOP5"] = bl
        big = F5.copy(); big["a"] = big.geometry.area
        out[c + "_가장 큰 단일 도형(용도지역별)"] = {z: round(g["a"].max() / 1e6, 4) for z, g in big.groupby("zone")}
        if c in WATER:
            w = WATER[c]
            F = flat[c]
            wz = {z: round(g.intersection(w).area / 1e6, 4) for z, g in zip(F.zone, F.geometry)}
            out[c + "_수면 위 용도지역㎢"] = {k: v for k, v in sorted(wz.items(), key=lambda x: -x[1]) if v > 0}
            # 충주호 주변 1km
            lake = max((list(w.geoms) if hasattr(w, "geoms") else [w]), key=lambda g: g.area)
            ring = lake.buffer(1000).difference(w).intersection(CITY5[c])
            rz = {z: round(g.intersection(ring).area / 1e6, 4) for z, g in zip(F.zone, F.geometry)}
            out[c + "_가장 큰 수면 면적㎢"] = round(lake.area / 1e6, 3)
            out[c + "_가장 큰 수면 주변 1km 용도지역㎢"] = {k: v for k, v in sorted(rz.items(), key=lambda x: -x[1]) if v > 0}
    json.dump(out, open(f"{OUT}/의외사실_재료.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
safe(facts, "의외사실")

# ---------------- 11. 영상용 GeoJSON ----------------
def export():
    for c in ("청주", "충주"):
        # 행정구역 (도시 외곽 + 구 + 법정동)
        uu = U[U.city == c][["code", "name", "gu", "geometry"]]
        uu.to_file(f"{OUT}/{c}_행정구역_원본.geojson", driver="GeoJSON")
        u5 = U5[U5.city == c][["code", "name", "gu", "geometry"]].copy(); u5["geometry"] = u5.geometry.simplify(15)
        u5.to_crs(4326).to_file(f"{OUT}/{c}_행정구역_경량.geojson", driver="GeoJSON")
        raw = flat[c + "_raw"].copy()
        raw["면적㎡"] = raw.geometry.area.round()
        raw.to_crs(4326).to_file(f"{OUT}/{c}_용도지역_원본.geojson", driver="GeoJSON")
        F = flat[c].copy(); F["면적㎡"] = F.geometry.area.round()
        lt = F.copy(); lt["geometry"] = lt.geometry.simplify(10).buffer(0)
        err = abs(lt.geometry.area.sum() - F.geometry.area.sum()) / F.geometry.area.sum() * 100
        log(c, "용도지역 경량화 면적오차 %.4f%%" % err)
        lt.to_crs(4326).to_file(f"{OUT}/{c}_용도지역_경량.geojson", driver="GeoJSON")
        ag = F.dissolve(by="apt").reset_index()[["apt", "geometry"]]
        ag["설명"] = ag.apt.map({"A": "용도지역상 아파트 가능", "B": "조건부(주상복합·조례)", "C": "원칙적 불가", "D": "미확인·미지정"})
        ag["면적㎡"] = ag.geometry.area.round()
        ag.to_crs(4326).to_file(f"{OUT}/{c}_아파트허용분류_원본.geojson", driver="GeoJSON")
        ag2 = ag.copy(); ag2["geometry"] = ag2.geometry.simplify(15).buffer(0)
        err2 = abs(ag2.geometry.area.sum() - ag.geometry.area.sum()) / ag.geometry.area.sum() * 100
        log(c, "아파트분류 경량화 면적오차 %.4f%%" % err2)
        ag2.to_crs(4326).to_file(f"{OUT}/{c}_아파트허용분류_경량.geojson", driver="GeoJSON")
safe(export, "내보내기")

# ---------------- 12. 단계 지도 PNG ----------------
def pngs():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in font_manager.findSystemFonts():
        if "Nanum" in f and "Gothic" in f:
            font_manager.fontManager.addfont(f); plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name(); break
    col = {"A": "#d6453d", "B": "#f0a43a", "C": "#c9cfc4", "D": "#ffffff"}
    os.makedirs(f"{OUT}/png", exist_ok=True)
    for c in ("청주", "충주"):
        F = flat[c]
        fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
        for k in ("C", "D", "B", "A"):
            s = F[F.apt == k]
            if len(s): s.plot(ax=ax, color=col[k], linewidth=0)
        gpd.GeoSeries([CITY5[c]], crs=5186).boundary.plot(ax=ax, color="#333", linewidth=0.6)
        ax.set_axis_off(); ax.set_title(f"{c} 용도지역상 아파트 허용 분류 (빨강 A·주황 B·회색 C)")
        fig.savefig(f"{OUT}/png/{c}_아파트허용분류.png", bbox_inches="tight"); plt.close(fig)
        remain = F.copy()
        for i, (nm, fn) in enumerate(STEPS):
            if fn is not None: remain = remain[~remain.zone.map(fn)]
            fig, ax = plt.subplots(figsize=(8, 8), dpi=120)
            gpd.GeoSeries([CITY5[c]], crs=5186).plot(ax=ax, color="#eeeeee", edgecolor="#555", linewidth=0.5)
            if len(remain): remain.plot(ax=ax, color="#d6453d", linewidth=0)
            ax.set_axis_off(); ax.set_title(f"{c} {nm}  남은 {remain.geometry.area.sum()/CITY5[c].area*100:.2f}%")
            fig.savefig(f"{OUT}/png/{c}_STEP{i}.png", bbox_inches="tight"); plt.close(fig)
safe(pngs, "PNG")

json.dump({"수집시각": TODAY, "호출수": dict(CALLS), "합계": sum(CALLS.values()), "용도지역명칸": namecol,
           "검증": {c: {k: v for k, v in check[c].items()} for c in check}}, open(f"{OUT}/meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
log("완료")
