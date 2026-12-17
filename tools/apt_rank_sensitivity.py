"""아파트 단지 점수 순위 민감도 (공개 전 검증용) → audit/apt-rank-sensitivity.json
분야 하나 빼기, 분야 가중치 0.5배·1.5배일 때 도시별 순위가 얼마나 바뀌는지(스피어만 상관, 상위 20 겹침)."""
import json, os
A = json.load(open("apt-score.json", encoding="utf-8"))
AX = list(A["meta"]["axes"].keys())


def rank(xs):
    o = sorted(range(len(xs)), key=lambda i: -xs[i]); r = [0] * len(xs)
    for k, i in enumerate(o): r[i] = k
    return r


def spear(a, b):
    ra, rb, n = rank(a), rank(b), len(a)
    return 1 - 6 * sum((x - y) ** 2 for x, y in zip(ra, rb)) / (n * (n * n - 1)) if n > 2 else None


def top(xs, k=20): return set(sorted(range(len(xs)), key=lambda i: -xs[i])[:k])


out = {"설명": "공개 전 점검. 순위는 rankOk(필수 자료가 있는 단지)만. 가중치를 바꾸자는 뜻이 아니라 순위가 한 분야에 얼마나 기대는지 보는 것.", "도시": {}}
for city in ("청주", "충주"):
    U = [v for k, v in A["apts"].items() if k.startswith(city + "|") and v.get("rankOk")]
    base = [sum(v["axes"][a] for a in AX) / len(AX) for v in U]
    R = {"단지수": len(U), "분야하나빼기": {}, "가중치바꾸기": {}}
    for a in AX:
        s = [sum(v["axes"][b] for b in AX if b != a) / (len(AX) - 1) for v in U]
        R["분야하나빼기"][a] = {"순위상관": round(spear(base, s), 3), "상위20겹침": len(top(base) & top(s))}
        for w in (0.5, 1.5):
            s2 = [(sum(v["axes"][b] for b in AX) + (w - 1) * v["axes"][a]) / (len(AX) - 1 + w) for v in U]
            R["가중치바꾸기"][f"{a}×{w}"] = {"순위상관": round(spear(base, s2), 3), "상위20겹침": len(top(base) & top(s2))}
    R["최소순위상관"] = min(x["순위상관"] for x in list(R["분야하나빼기"].values()) + list(R["가중치바꾸기"].values()))
    out["도시"][city] = R
os.makedirs("audit", exist_ok=True)
json.dump(out, open("audit/apt-rank-sensitivity.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for c, R in out["도시"].items():
    print(c, R["단지수"], "최소 순위상관", R["최소순위상관"], {k: v["순위상관"] for k, v in R["분야하나빼기"].items()})
