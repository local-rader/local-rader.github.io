"""아파트 단지 좌표와 가까운 초등학교 → apts.json, 그리고 좌표를 받을 단지 필지 목록 → apt-pnus.json
  python apt_points.py          # 청주 (TURNOKO_CITY=충주 면 chungju/)

- 단지 = 실거래(trades.json)·전월세(rents.json) 아파트 기록의 (구, 동네, 지번, 단지명).
- 필지번호(PNU) = 법정동코드 10자리 + 대지/산(1/2) + 본번 4자리 + 부번 4자리. 법정동코드는 codes.json에서 찾는다.
- 좌표는 parcels.json(필지 무게중심)에서 가져온다. 브이월드가 해외 서버 접속을 막아서,
  새 단지 필지는 apt-pnus.json에 적어 두고 한국에서 parcels-tool.html을 열어 받는다.
- 가까운 초등학교 = schools.json(전국초중등학교위치표준데이터)에서 직선거리로 가장 가까운 운영 중 초등학교.
"""
import json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
GU = {"청주": {"43111": "상당구", "43112": "서원구", "43113": "흥덕구", "43114": "청원구"}, "충주": {"43130": "충주시"}}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)


def load(n, d):
    try:
        return json.load(open(P(n), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def pnu(sg, umd, jibun):
    m = re.fullmatch(r"(산)?\s*(\d+)(?:-(\d+))?", (jibun or "").strip())
    if not (umd and m):
        return None
    return f"{sg}{umd}{'2' if m.group(1) else '1'}{int(m.group(2)):04d}{int(m.group(3) or 0):04d}"


def km(a, b, c, d):
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, math.radians(c - a))


def main():
    codes = load("codes.json", {"areas": {}})
    rev = {sg: {v: k for k, v in a.get("codes", {}).items()} for sg, a in codes.get("areas", {}).items()}
    cx = {}   # PNU → {구, 동네, 지번, 이름들}
    for fname, ni in (("trades.json", 4), ("rents.json", 5)):
        for k, rows in load(fname, {"data": {}}).get("data", {}).items():
            kind, sg, _ = k.split("|")
            if kind != "apt" or sg not in GU:
                continue
            for r in rows:
                p = pnu(sg, rev.get(sg, {}).get(r[1]), r[8] if fname == "trades.json" else r[9])
                if not p:
                    continue
                c = cx.setdefault(p, {"gu": GU[sg], "place": r[1], "names": {}})
                c["names"][r[ni]] = c["names"].get(r[ni], 0) + 1
    parcels = load("parcels.json", {"parcels": {}}).get("parcels", {})
    S = [s for s in load("schools.json", {"schools": []}).get("schools", []) if s[1] == "초등학교"]
    out, todo = {}, []
    for p, c in cx.items():
        name = max(c["names"], key=c["names"].get)
        v = parcels.get(p)
        if not v:
            todo.append(p)
            continue
        lat, lng = v[0], v[1]
        best = min(((km(lat, lng, s[2], s[3]), s[0]) for s in S), default=None)
        rec = [round(lat, 6), round(lng, 6)] + ([best[1], int(round(best[0] * 1000))] if best else ["", 0])
        for nm in c["names"]:
            out[f"{c['gu']}|{c['place']}|{nm}"] = rec
    json.dump(sorted(todo), open(P("apt-pnus.json"), "w", encoding="utf-8"), separators=(",", ":"))
    json.dump({"meta": {"fields": ["lat", "lng", "school", "meters"], "note": "단지 필지 무게중심에서 가장 가까운 초등학교까지 직선거리",
                        "sources": ["국토교통부 실거래·전월세 자료의 지번", "브이월드 연속지적도(필지 좌표)", "전국초중등학교위치표준데이터"]},
               "apts": out}, open(P("apts.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"아파트 단지 필지 {len(cx)}곳: 좌표 있음 {len(cx) - len(todo)}, 좌표 받을 것 {len(todo)} (apt-pnus.json), 초등학교 {len(S)}곳")


if __name__ == "__main__":
    main()
