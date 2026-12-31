"""공개 건물 외곽을 시 경계로 자르고 법정동(8자리)을 붙임"""
import collections, json, sys
from shapely.geometry import shape
from shapely.strtree import STRtree
from shapely import make_valid
B = json.load(open("bjdong-bounds.json", encoding="utf-8"))["units"]
P = [make_valid(shape({"type": "MultiPolygon", "coordinates": u["polys"]})) for u in B]; T = STRtree(P)
for en, ko in (("cheongju", "청주"), ("chungju", "충주")):
    D = json.load(open(f"out/ov_{en}.geojson", encoding="utf-8")); F = []; src = collections.Counter(); h = fl = 0; ar = 0
    for f in D["features"]:
        g = shape(f["geometry"]); c = g.representative_point(); hit = [int(i) for i in T.query(c, predicate="within")]
        if not hit or B[hit[0]]["city"] != ko: continue
        u, p = B[hit[0]], f["properties"]
        f["properties"] = {"overture_id": p.get("id"), "법정동코드8": u["code"], "구": u["gu"], "법정동읍면": u["name"], "높이_m": p.get("height"), "지상층수": p.get("num_floors"), "용도": p.get("subtype"), "세부": p.get("class"), "이름": p.get("name"), "원자료": p.get("source"), "원자료_id": p.get("source_id")}
        F.append(f); src[p.get("source")] += 1; h += p.get("height") is not None; fl += p.get("num_floors") is not None
    json.dump({"type": "FeatureCollection", "name": f"{ko}_건물외곽_공개자료", "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}}, "features": F}, open(f"final/{ko}_건물외곽_공개지도.geojson", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("외곽", ko, len(F), "원자료", dict(src), "높이 있음", h, "층수 있음", fl, "동네별", collections.Counter(f["properties"]["법정동읍면"] for f in F).most_common(6), "가경동", sum(f["properties"]["법정동읍면"] == "가경동" for f in F), flush=True)
