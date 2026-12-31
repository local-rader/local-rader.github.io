"""건물 외곽: 브이월드가 이 서버에서 열리는지 1번만 확인, 공개 대체자료(Overture Maps) 받기"""
import json, os, sys, time, urllib.parse, urllib.request
K = os.environ.get("VWORLD_KEY", "").strip()
def t(name, u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r: b = r.read(600).decode("utf-8", "replace"); print(name, r.status, b[:300].replace(K or "\0", "***"), flush=True)
    except Exception as e: print(name, "실패", type(e).__name__, str(e).replace(K or "\0", "***")[:120], flush=True)
os.makedirs("out", exist_ok=True)
if sys.argv[1] == "vworld":
    t("브이월드 데이터API", "https://api.vworld.kr/req/data?" + urllib.parse.urlencode({"service": "data", "request": "GetFeature", "data": "LT_C_SPBD", "key": K, "domain": os.environ.get("VWORLD_DOMAIN", ""), "geomFilter": "POINT(127.4290 36.6240)", "size": 1}))
    t("브이월드 홈페이지", "https://www.vworld.kr/dtmk/dtmk_ntads_s002.do?svcCde=NA&dsId=18")
else:
    import duckdb
    c = duckdb.connect(); c.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET geometry_always_xy=true")
    import re
    x = urllib.request.urlopen("https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/?list-type=2&prefix=release/&delimiter=/", timeout=30).read().decode()
    rel = sorted(re.findall(r"<Prefix>release/(\d{4}-\d\d-\d\d\.\d+)/</Prefix>", x))[-1]; print("Overture 판", rel, flush=True)
    for nm, b in (("cheongju", (127.22, 36.38, 127.78, 36.86)), ("chungju", (127.63, 36.78, 128.15, 37.23))):
        s = time.time()
        c.execute(f"""COPY (SELECT id, height, num_floors, subtype, class, names.primary AS name, sources[1].dataset AS source, sources[1].record_id AS source_id, geometry
          FROM read_parquet('s3://overturemaps-us-west-2/release/{rel}/theme=buildings/type=building/*', hive_partitioning=1)
          WHERE bbox.xmin BETWEEN {b[0]} AND {b[2]} AND bbox.ymin BETWEEN {b[1]} AND {b[3]}) TO 'out/ov_{nm}.geojson' WITH (FORMAT GDAL, DRIVER 'GeoJSON', LAYER_CREATION_OPTIONS 'COORDINATE_PRECISION=7')""")
        print(nm, os.path.getsize(f"out/ov_{nm}.geojson"), round(time.time() - s), "초", flush=True)
