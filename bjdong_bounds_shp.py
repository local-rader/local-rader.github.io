"""AL_D001 EMD(읍면동 법정구역) SHP → 청주·충주 법정동 경계 JSON (EPSG:5186 → WGS84)
  브이월드 법정구역정보(dsId=21) 전체데이터 AL_D001_00_*(EMD).zip을 풀고:
  python bjdong_bounds_shp.py "폴더/AL_D001_00_YYYYMMDD(EMD)" bjdong-bounds.json
(브이월드 행정구역 경계 API는 응답이 없어 파일로 받는다)"""
import json, math, struct, sys, glob
SRC = sys.argv[1]; OUT = sys.argv[2]
SGG = {"43111": ("청주", "상당구"), "43112": ("청주", "서원구"), "43113": ("청주", "흥덕구"),
       "43114": ("청주", "청원구"), "43130": ("충주", "충주시")}
# GRS80 + TM(중부원점 2010) 역변환 (Snyder)
a = 6378137.0; f = 1 / 298.257222101; e2 = f * (2 - f); ep2 = e2 / (1 - e2)
lat0, lon0, k0, FE, FN = math.radians(38.0), math.radians(127.0), 1.0, 200000.0, 600000.0
def M(phi):
    return a * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * phi - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * math.sin(2*phi)
                + (15*e2**2/256 + 45*e2**3/1024) * math.sin(4*phi) - (35*e2**3/3072) * math.sin(6*phi))
M0 = M(lat0); e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
def inv(x, y):
    m = M0 + (y - FN) / k0
    mu = m / (a * (1 - e2/4 - 3*e2**2/64 - 5*e2**3/256))
    p1 = mu + (3*e1/2 - 27*e1**3/32) * math.sin(2*mu) + (21*e1**2/16 - 55*e1**4/32) * math.sin(4*mu) \
         + (151*e1**3/96) * math.sin(6*mu) + (1097*e1**4/512) * math.sin(8*mu)
    C1 = ep2 * math.cos(p1)**2; T1 = math.tan(p1)**2
    N1 = a / math.sqrt(1 - e2 * math.sin(p1)**2); R1 = a * (1 - e2) / (1 - e2 * math.sin(p1)**2)**1.5
    D = (x - FE) / (N1 * k0)
    lat = p1 - (N1 * math.tan(p1) / R1) * (D**2/2 - (5 + 3*T1 + 10*C1 - 4*C1**2 - 9*ep2) * D**4/24
          + (61 + 90*T1 + 298*C1 + 45*T1**2 - 252*ep2 - 3*C1**2) * D**6/720)
    lon = lon0 + (D - (1 + 2*T1 + C1) * D**3/6 + (5 - 2*C1 + 28*T1 - 3*C1**2 + 8*ep2 + 24*T1**2) * D**5/120) / math.cos(p1)
    return round(math.degrees(lon), 5), round(math.degrees(lat), 5)
# DBF
b = open(glob.glob(SRC + "*.dbf")[0], "rb").read()
n, hl, rl = struct.unpack("<IHH", b[4:12]); fields = []; i = 32
while b[i] != 0x0D:
    fields.append((b[i:i+11].split(b"\0")[0].decode(), b[i+16])); i += 32
recs = []; off = hl
for r in range(n):
    rec = b[off+1:off+rl]; off += rl; p = 0; d = {}
    for nm, ln in fields: d[nm] = rec[p:p+ln].decode("cp949", "replace").strip("\x00 "); p += ln
    recs.append(d)
print("dbf fields", fields, "records", n, "sample", recs[0])
# SHP: 레코드 순서대로 (폴리곤만), 고리 → 외곽/구멍 구분 없이 고리 목록
s = open(glob.glob(SRC + "*.shp")[0], "rb").read(); pos = 100; shapes = []
while pos < len(s):
    num, clen = struct.unpack(">ii", s[pos:pos+8]); body = s[pos+8:pos+8+clen*2]; pos += 8 + clen*2
    st = struct.unpack("<i", body[:4])[0]
    if st in (5, 15, 25):
        npart, npt = struct.unpack("<ii", body[36:44])
        parts = list(struct.unpack(f"<{npart}i", body[44:44+4*npart])); po = 44 + 4*npart
        pts = [struct.unpack("<2d", body[po+16*k:po+16*k+16]) for k in range(npt)]
        parts.append(npt); shapes.append([pts[parts[j]:parts[j+1]] for j in range(npart)])
    else:
        shapes.append(None)
print("shapes", len(shapes))
def area(r): return sum(r[k][0]*r[k+1][1] - r[k+1][0]*r[k][1] for k in range(len(r)-1)) / 2
out = []
code_f = [f for f, _ in fields if f == "A1"][0]; name_f = "A2"
for d, sh in zip(recs, shapes):
    cd = d[code_f]; key = cd[:5]
    if key not in SGG or not sh: continue
    city, gu = SGG[key]
    # ESRI: 외곽 고리는 시계방향(면적<0). 외곽마다 다각형, 구멍은 바로 앞 외곽에 붙임
    polys = []
    for ring in sh:
        rr = [list(inv(x, y)) for x, y in ring]
        if area(ring) < 0 or not polys: polys.append([rr])
        else: polys[-1].append(rr)
    nm = d[name_f]; nm = nm[:-1] if nm.endswith("가동") else nm
    out.append({"code": cd, "name": nm, "gu": gu, "city": city, "polys": polys})
json.dump({"source": "브이월드 법정구역정보 AL_D001 읍면동(EMD) 2026-11-09, EPSG:5186→WGS84", "units": out},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("kept", len(out))
