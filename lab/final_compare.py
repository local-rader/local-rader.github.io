"""5판 최종 비교·선정 (claude/지수-5판-주거후보.md 기준을 그대로 적용, 사이트에 쓰이지 않음)
  python livable_lab.py v4 p5_C1 p5_C2 p5_C3 p5_C4 p5_C5   # 먼저
  python lab/housing_check.py                              # 구조 점검
  python lab/final_compare.py  → lab/out/final-compare.json, lab/out/final-rank-{hj,bj}.csv
A = 4판(지금 입력으로 재계산, 운영 산식), B = 선정안, C = 대안(선정안이 C4가 아니면 C4, C4면 4판 유지안과 동일하므로 C2)
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livable_score as L  # noqa: E402
from lab.analyze import axcorr, city_rank, load, moves, rescore  # noqa: E402
from lab.compare import spearman  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "lab", "out")
CANDS = ["p5_C1", "p5_C2", "p5_C3", "p5_C4", "p5_C5"]
V4_HV = {"hj": 0.44, "bj": 0.53}   # 4판 주거–활력 (사전 고정)


def hv(X):
    c = axcorr(X)
    return c.get("주거–활력", c.get("활력–주거"))


def loo_house(name, mode):
    raw = json.load(open(os.path.join(OUT, f"{name}-{mode}.json")))
    X = load(name, mode)
    axes, label = raw["meta"]["axes"], raw["meta"]["labels"]
    low = set(L.LOW_IS_GOOD) | {"age", "mid"}
    r = {}
    for k in axes["주거"]:
        if len(axes["주거"]) == 1:
            ax2 = {a: dict(v) for a, v in axes.items() if a != "주거"}
        else:
            ax2 = {a: dict(v) for a, v in axes.items()}
            del ax2["주거"][k]
        Y = rescore(raw, ax2, low, label)
        r[k] = round(spearman([X[n]["score"] for n in X], [Y[n]["score"] for n in X]), 3)
    return r


def main():
    chk = json.load(open(os.path.join(OUT, "housing-check.json")))
    struct_ok = chk["판정"]["C2·C3 구조 점검 통과"] is True
    res = {"구조 점검": chk["판정"], "후보": {}}
    for c in CANDS:
        res["후보"][c] = {}
        for mode in ("hj", "bj"):
            X, V = load(c, mode), load("v4", mode)
            lo = loo_house(c, mode)
            res["후보"][c][mode] = {"주거–활력": hv(X), "4판 주거–활력": V4_HV[mode], "주거 항목 하나 빼기": lo,
                                   "4판 대비": moves(V, X), "분야 상관": axcorr(X)}
    # 판정 (2-3)
    verdict = {}
    for c in ("p5_C2", "p5_C3"):
        why = []
        if not struct_ok:
            why.append("구조 점검 미통과")
        for mode in ("hj", "bj"):
            r = res["후보"][c][mode]
            if min(r["주거 항목 하나 빼기"].values()) < 0.95:
                why.append(f"{mode} 항목 하나 빼기 {min(r['주거 항목 하나 빼기'].values())} < 0.95")
            if r["주거–활력"] - V4_HV[mode] > 0.10:
                why.append(f"{mode} 주거–활력 {r['주거–활력']} (4판 {V4_HV[mode]} + 0.10 초과)")
        verdict[c] = {"통과": not why, "사유": why}
    passed = [c for c in ("p5_C2", "p5_C3") if verdict[c]["통과"]]
    if len(passed) == 2:
        m2 = sum(res["후보"]["p5_C2"][m]["주거–활력"] for m in ("hj", "bj")) / 2
        m3 = sum(res["후보"]["p5_C3"][m]["주거–활력"] for m in ("hj", "bj")) / 2
        pick = "p5_C2" if m2 <= m3 + 0.02 else "p5_C3"
    elif passed:
        pick = passed[0]
    else:
        pick = "p5_C4"
    alt = "p5_C4" if pick != "p5_C4" else "p5_C2"
    res["판정"] = verdict
    res["선정"] = {"B": pick, "C": alt, "설명": ("통과 후보 중 주거–활력 상관이 낮은 쪽(0.02 이내면 C2)" if passed else
                                              "C2·C3 모두 미통과 → 주거는 4판 산식 유지(C4) 또는 5판 보류, 두 안 함께 보고")}
    # 순위표
    for mode in ("hj", "bj"):
        A, B, C = load("v4", mode), load(pick, mode), load(alt, mode)
        rows = []
        cr = {k: {ct: city_rank(X, ct) for ct in ("청주", "충주")} for k, X in (("A", A), ("B", B), ("C", C))}
        for n in sorted(B, key=lambda n: (B[n]["rank"], n)):
            u = B[n]
            row = {"동네": n, "도시": u["city"], "구": u["gu"], "인구": u["pop"]}
            for k, X in (("A", A), ("B", B), ("C", C)):
                row[f"{k} 순위"] = X[n]["rank"]
                row[f"{k} 점수"] = X[n]["score"]
                row[f"{k} 도시안 순위"] = cr[k][u["city"]][n]
            row["A→B 순위 변화"] = A[n]["rank"] - B[n]["rank"]
            for a, v in B[n]["axes"].items():
                row[f"B {a}"] = v
            rows.append(row)
        with open(os.path.join(OUT, f"final-rank-{mode}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        res[f"순위표_{mode}"] = rows
        res[f"A→B_{mode}"] = moves(A, B)
        res[f"A→C_{mode}"] = moves(A, C)
    json.dump(res, open(os.path.join(OUT, "final-compare.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("순위표")}, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
