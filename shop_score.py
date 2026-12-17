"""상권 점수 — 청주·충주 61곳 (기준: claude/상권점수-기준.md, 2026-12-11 확정, 필수 업종 15개 2026-12-17 확정)

  python shop_score.py [출력 파일]     (기본: shop-score.json)

3개 항목을 61곳 안 백분위(0~100)로 바꿔 같은 비중으로 평균.
  (가게 밀도 1㎢당 가게 수는 값만 남기고 점수에서 뺌: 생활권 점수와 순위 상관 0.95로 같은 걸 다시 셈, 2026-12-17)
  주민당 가게    주민 1천 명당 가게 수
  업종 다양성    서로 다른 업종(소분류) 수
  생활 업종 갖춤 필수 업종 15개 중 1곳 이상 있는 업종 수
자료: 소상공인시장진흥공단 상가(상권)정보 (stores-count.json). 면적·인구는 생활권 점수(life-all.json)와 같음.
"""
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# 생활권 점수에 이미 있는 슈퍼·편의점·약국·병원·학원은 넣지 않음
ESSENTIAL = {
    "정육점": ["소매|식료품 소매|정육점"],
    "채소·과일": ["소매|식료품 소매|채소/과일 소매업"],
    "반찬가게": ["소매|식료품 소매|반찬/식료품 소매업"],
    "빵집": ["음식|기타 간이|빵/도넛"],
    "카페": ["음식|비알코올 |카페"],
    "분식": ["음식|기타 간이|김밥/만두/분식"],
    "세탁소·빨래방": ["수리·개인|세탁|세탁소", "수리·개인|세탁|셀프 빨래방"],
    "미용실": ["수리·개인|이용·미용|미용실"],
    "안경점": ["소매|안경·정밀기기 소매|안경렌즈 소매업"],
    "철물점": ["소매|철물·건설자재 소매|철물/공구 소매업"],
    "휴대폰 매장": ["소매|가전·통신 소매|핸드폰 소매업"],
    "꽃집": ["소매|식물 소매|꽃집"],
    "문구점": ["소매|오락용품 소매|문구/회화용품 소매업"],
    "헬스장": ["예술·스포츠|스포츠 서비스|헬스장"],
    "동물병원": ["과학·기술|수의|동물병원"],
}
ITEMS = {"perpop": "주민 1천 명당 가게 수", "kinds": "업종 수(소분류)", "ess": "필수 업종 15개 중 있는 수"}


def pct(vals):
    """백분위 0~100 (같은 값은 가운데 순위)"""
    n = len(vals)
    out = []
    for v in vals:
        lo = sum(1 for w in vals if w < v)
        eq = sum(1 for w in vals if w == v)
        out.append(round((lo + (eq - 1) / 2) / (n - 1) * 100) if n > 1 else 50)
    return out


def _unit_of(U, P, c, dong):
    names = {u["name"]: u for u in U}
    city = lambda u: "충주" if u["codes"][0].startswith("43130") else "청주"
    key = dong.split()[0] if dong.split()[0][-1] in "읍면" else dong
    u = names.get(P.get(key) or P.get(dong) or "")
    if u and city(u) == c:
        return u["name"]
    for x in U:
        if city(x) == c and key.rstrip("동") in [re.sub(r"\(.*?\)", "", n).rstrip("동") for n in x["name"].split("·")]:
            return x["name"]


def compute(U, P):
    """U: 생활권 단위(name·codes·area·pop), P: 법정동·리 → 단위 이름"""
    names = {u["name"]: u for u in U}
    city = lambda u: "충주" if u["codes"][0].startswith("43130") else "청주"

    def unit_of(c, dong):
        key = dong.split()[0] if dong.split()[0][-1] in "읍면" else dong
        u = names.get(P.get(key) or P.get(dong) or "")
        if u and city(u) == c:
            return u["name"]
        for x in U:
            if city(x) == c and key.rstrip("동") in [re.sub(r"\(.*?\)", "", n).rstrip("동") for n in x["name"].split("·")]:
                return x["name"]

    sc = json.load(open(os.path.join(HERE, "stores-count.json")))
    ci = {c: i for i, c in enumerate(sc["cats"])}
    for v in ESSENTIAL.values():
        for c in v:
            assert c in ci, c
    total = {u["name"]: 0 for u in U}
    kinds = {u["name"]: set() for u in U}
    miss = []
    for key, v in sc["places"].items():
        sg, ad, ld = key.split("|")
        c = "충주" if sg == "43130" else "청주"
        n = unit_of(c, ld) or unit_of(c, ad)
        if not n:
            miss.append((key, sum(v.values())))
            continue
        for k, cnt in v.items():
            total[n] += cnt
            if cnt > 0:
                kinds[n].add(int(k))
    ess_idx = {name: {ci[c] for c in cs} for name, cs in ESSENTIAL.items()}
    rows = []
    for u in U:
        n = u["name"]
        rows.append({
            "name": n, "gu": u["gu"], "city": city(u), "pop": u["pop"], "area": u["area"], "stores": total[n],
            "v": {"dens": round(total[n] / u["area"], 1), "perpop": round(total[n] / u["pop"] * 1000, 2),
                  "kinds": len(kinds[n]), "ess": sum(1 for s in ess_idx.values() if s & kinds[n])},
            "lack": [name for name, s in ess_idx.items() if not s & kinds[n]],
        })
    for it in ITEMS:
        for r, p in zip(rows, pct([r["v"][it] for r in rows])):
            r.setdefault("p", {})[it] = p
    for r in rows:
        r["score"] = round(sum(r["p"].values()) / len(ITEMS))
    return rows, miss, sc


def inherit_hj(U, P):
    """법정동 단위 U에 행정동 61곳 상권 점수를 물려줌 (법정동 안 가게 수 가중 평균).
    법정동 경계가 작아 옆 상권을 못 세는 문제를 피하려고 상권은 행정동 단위로만 계산 (2026-12-17)"""
    hj = json.load(open(os.path.join(HERE, "life-all.json")))
    hrows = {r["name"]: r for r in compute(hj["units"], hj["places"])[0]}
    hnames = {u["name"]: u for u in hj["units"]}
    hcity = lambda u: "충주" if u["codes"][0].startswith("43130") else "청주"

    def hunit(c, ad):
        u = hnames.get(hj["places"].get(ad) or "")
        if u and hcity(u) == c:
            return u["name"]
        for x in hj["units"]:
            if hcity(x) == c and re.sub(r"[0-9]", "", ad).rstrip("동") in [n.rstrip("동") for n in x["name"].split("·")]:
                return x["name"]
            if hcity(x) == c and ad.replace(".", "·") == x["name"]:
                return x["name"]

    brows = {r["name"]: r for r in compute(U, P)[0]}
    sc = json.load(open(os.path.join(HERE, "stores-count.json")))
    w = {}
    for key, v in sc["places"].items():
        sg, ad, ld = key.split("|")
        c = "충주" if sg == "43130" else "청주"
        b = _unit_of(U, P, c, ld) or _unit_of(U, P, c, ad)
        h = hunit(c, ad) or hunit(c, ld)
        if b and h:
            w.setdefault(b, {}).setdefault(h, 0)
            w[b][h] += sum(v.values())
    out = {}
    for name, r in brows.items():
        ws = w.get(name)
        if ws:
            out[name] = round(sum(hrows[h]["score"] * n for h, n in ws.items()) / sum(ws.values()))
            r["from"] = ws
        r["own"] = r["score"]
        r["score"] = out.get(name, r["score"])
    return list(brows.values())


RADIUS_KM = 1.0   # 교육 분야 학원·교습소와 같은 1㎞ (2026-12-17 확정, 결과 보기 전)
R_ITEMS = {"n": "집에서 1㎞ 안 가게 수", "kinds": "1㎞ 안 업종 수(소분류)", "ess": "1㎞ 안 필수 업종 15개 중 있는 수"}


def radius_values(homes, R=RADIUS_KM):
    """homes: {단위 이름: [(위도, 경도, 세대 수)]} → {단위 이름: {항목: 세대 가중 평균}}
    stores-points.json(가게마다 업종 번호·위도·경도)에서 주민 위치마다 R㎞ 안 가게를 센다."""
    import math
    pts = json.load(open(os.path.join(HERE, "stores-points.json")))["points"]
    sc = json.load(open(os.path.join(HERE, "stores-count.json")))
    ci = {c: i for i, c in enumerate(sc["cats"])}
    ess_of = {}
    for j, cs in enumerate(ESSENTIAL.values()):
        for c in cs:
            ess_of[ci[c]] = j
    KX, KY = 111.32 * math.cos(math.radians(36.75)), 110.57
    grid = {}
    for c, la, lo in pts:
        x, y = lo * KX, la * KY
        grid.setdefault((int(x // R), int(y // R)), []).append((x, y, c))
    out = {}
    for name, hs in homes.items():
        acc = {k: 0.0 for k in R_ITEMS}
        tot = 0
        for la, lo, w in hs:
            x0, y0 = lo * KX, la * KY
            gx, gy = int(x0 // R), int(y0 // R)
            n, kinds, ess = 0, set(), set()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for x, y, c in grid.get((gx + dx, gy + dy), ()):
                        if (x - x0) ** 2 + (y - y0) ** 2 <= R * R:
                            n += 1
                            kinds.add(c)
                            if c in ess_of:
                                ess.add(ess_of[c])
            acc["n"] += w * n
            acc["kinds"] += w * len(kinds)
            acc["ess"] += w * len(ess)
            tot += w
        out[name] = {k: round(v / tot, 2) for k, v in acc.items()} if tot else None
    return out


def radius_score(U, homes, R=RADIUS_KM):
    vals = radius_values(homes, R)
    rows = [{"name": u["name"], "v": vals.get(u["name"])} for u in U]
    have = [r for r in rows if r["v"]]
    for it in R_ITEMS:
        for r, p in zip(have, pct([r["v"][it] for r in have])):
            r.setdefault("p", {})[it] = p
    for r in rows:
        r["score"] = round(sum(r["p"].values()) / len(R_ITEMS)) if r.get("p") else 50
    return rows


def main():
    life = json.load(open(os.path.join(HERE, os.environ.get("LIFE_ALL", "life-all.json"))))
    rows, miss, sc = compute(life["units"], life["places"])
    rows.sort(key=lambda r: -r["score"])
    for i, r in enumerate(rows):
        r["rank"] = 1 + sum(1 for x in rows if x["score"] > r["score"])
    out = {"meta": {"name": "상권 점수", "source": sc["meta"]["source"], "got": sc["meta"]["got"], "items": ITEMS,
                    "essential": ESSENTIAL, "unmatched": miss}, "units": rows}
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "shop-score.json")
    json.dump(out, open(path, "w"), ensure_ascii=False, indent=1)
    print("못 붙인 상가 묶음:", miss)
    print("상가 합계", sum(r["stores"] for r in rows), "/ 원자료", sum(sc["meta"]["total"].values()))


if __name__ == "__main__":
    main()
