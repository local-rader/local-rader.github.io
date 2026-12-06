"""홈 화면 동네 지도용 가벼운 경계 파일을 만든다.

bjdong-bounds.json(약 1.5MB)을 도시별로 화면 좌표(SVG path)로 바꾸고 단순화해서
home-map.json(수십 KB)으로 저장한다. 점수는 넣지 않는다 — 화면에서 livable-score-bj.json으로 칠한다.

사용: python make_home_map.py [bjdong-bounds.json] [life-all-bj.json] [home-map.json]
경계 파일이나 법정동 묶음이 바뀌면 다시 실행한다.
"""
import json
import math
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "bjdong-bounds.json"
LIFE = sys.argv[2] if len(sys.argv) > 2 else "life-all-bj.json"
OUT = sys.argv[3] if len(sys.argv) > 3 else "home-map.json"
WIDTH = 300.0   # 화면 좌표 가로 폭
TOL = 0.55      # 단순화 허용 오차(화면 좌표 단위)


def dp(pts, tol):
    """Douglas-Peucker 단순화 (반복형)."""
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            # 닫힌 고리처럼 양 끝이 같은 점이면 그 점에서의 거리로 잰다
            d = abs(dy * px - dx * py + bx * ay - by * ax) / L if L > 1e-9 else math.hypot(px - ax, py - ay)
            if d > best:
                best, bi = d, i
        if best > tol and bi > 0:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [p for p, k in zip(pts, keep) if k]


def main():
    units = json.load(open(SRC, encoding="utf-8"))["units"]
    places = json.load(open(LIFE, encoding="utf-8"))["places"]
    out = {"source": "bjdong-bounds.json 단순화 (make_home_map.py)", "cities": {}}
    for city in sorted({u["city"] for u in units}):
        cu = [u for u in units if u["city"] == city]
        lons = [p[0] for u in cu for poly in u["polys"] for ring in poly for p in ring]
        lats = [p[1] for u in cu for poly in u["polys"] for ring in poly for p in ring]
        k = math.cos(math.radians((min(lats) + max(lats)) / 2))
        x0, x1, y1 = min(lons), max(lons), max(lats)
        s = WIDTH / ((x1 - x0) * k)
        h = (y1 - min(lats)) * s

        def xy(p):
            return ((p[0] - x0) * k * s, (y1 - p[1]) * s)

        items = []
        for u in cu:
            name = u["name"]
            key = name + "(충주)" if city == "충주" and name + "(충주)" in places else name
            unit = places.get(key, name)
            parts = []
            for poly in u["polys"]:
                ring = dp([xy(p) for p in poly[0]], TOL)  # 바깥 고리만 (구멍은 홈 지도에서 생략)
                if len(ring) < 3:
                    continue
                xs = [r[0] for r in ring]
                ys = [r[1] for r in ring]
                if max(xs) - min(xs) < 0.8 and max(ys) - min(ys) < 0.8:
                    continue
                parts.append("M" + "L".join("%.1f %.1f" % (x, y) for x, y in ring) + "Z")
            if parts:
                items.append({"n": name, "u": unit, "gu": u["gu"], "d": "".join(parts)})
        out["cities"][city] = {"w": round(WIDTH), "h": round(h), "units": items}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(OUT, sum(len(c["units"]) for c in out["cities"].values()), "units")


if __name__ == "__main__":
    main()
