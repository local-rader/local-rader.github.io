"""5판 최종 비교·선정 (claude/지수-5판-주거후보.md 기준을 그대로 적용, 사이트에 쓰이지 않음)
  python livable_lab.py v4 p5_C1 p5_C2 p5_C3 p5_C4 p5_C5   # 먼저
  python lab/housing_check.py                              # 구조 점검
  python lab/final_compare.py  → lab/out/final-compare.json, lab/out/final-rank-{hj,bj}.csv
보고서 구분(운영자 지시 13장): A = 지금 사이트에 공개된 4판 파일, B = 같은 최신 자료로 다시 계산한 4판, C = 최종 추천 신규 산식.
A→B = 자료 갱신 효과, B→C = 산식 변경 효과.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livable_score as L  # noqa: E402
from lab.analyze import axcorr, city_rank, load, moves, rescore  # noqa: E402
from lab.compare import public, spearman, units  # noqa: E402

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
    # 순위표·비교 (A 공개 4판, B 4판 재계산, C 추천안)
    for mode in ("hj", "bj"):
        A, B, C = units(public(mode)), load("v4", mode), load(pick, mode)
        ns = [n for n in C if n in A and n in B]
        cr = {k: {ct: city_rank(X, ct) for ct in ("청주", "충주")} for k, X in (("A", A), ("B", B), ("C", C))}
        rows = []
        for n in sorted(C, key=lambda n: (C[n]["rank"], n)):
            u = C[n]
            row = {"동네": n, "도시": u["city"], "구": u["gu"], "인구": u["pop"]}
            for k, X in (("A", A), ("B", B), ("C", C)):
                row[f"{k} 순위"] = X[n]["rank"] if n in X else None
                row[f"{k} 점수"] = X[n]["score"] if n in X else None
                row[f"{k} 도시안 순위"] = cr[k][u["city"]].get(n) if n in X else None
            row["A→B 순위 변화(자료 갱신)"] = (A[n]["rank"] - B[n]["rank"]) if n in A else None
            row["B→C 순위 변화(산식 변경)"] = B[n]["rank"] - C[n]["rank"]
            for a, v in C[n]["axes"].items():
                row[f"C {a}"] = v
                row[f"B→C {a}"] = v - B[n]["axes"][a]
            rows.append(row)
        with open(os.path.join(OUT, f"final-rank-{mode}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        res[f"순위표_{mode}"] = rows
        r = {"A→B 자료 갱신 효과": moves(A, B), "B→C 산식 변경 효과": moves(B, C), "A→C 합계": moves(A, C)}
        top = lambda X: [n for n in sorted(X, key=lambda n: (X[n]["rank"], n))][:10]
        r["상위 10"] = {"A": top(A), "B": top(B), "C": top(C), "B 상위10 중 C에서 빠진 곳": [n for n in top(B) if n not in top(C)],
                       "C 상위10에 새로 든 곳": [n for n in top(C) if n not in top(B)]}
        r["분야 점수 평균 변화(B→C)"] = {a: round(sum(C[n]["axes"][a] - B[n]["axes"][a] for n in ns) / len(ns), 2) for a in C[ns[0]]["axes"]}
        r["분야 점수 평균 절대 변화(B→C)"] = {a: round(sum(abs(C[n]["axes"][a] - B[n]["axes"][a]) for n in ns) / len(ns), 2) for a in C[ns[0]]["axes"]}
        mv = sorted(ns, key=lambda n: -abs(B[n]["rank"] - C[n]["rank"]))[:12]
        r["큰 폭 변동(B→C)과 분야별 원인"] = [{"동네": n, "B": B[n]["rank"], "C": C[n]["rank"],
                                     "분야 차": {a: C[n]["axes"][a] - B[n]["axes"][a] for a in C[n]["axes"] if C[n]["axes"][a] != B[n]["axes"][a]}} for n in mv]
        r["분야 상관 B"] = axcorr(B)
        r["분야 상관 C"] = axcorr(C)
        # 항목 하나 빼기(C 전체 항목)
        raw = json.load(open(os.path.join(OUT, f"{pick}-{mode}.json")))
        axes, label = raw["meta"]["axes"], raw["meta"]["labels"]
        low = set(L.LOW_IS_GOOD) | {"age", "mid"}
        loo = {}
        for a, items in axes.items():
            for k in items:
                ax2 = {x: dict(v) for x, v in axes.items()}
                del ax2[a][k]
                if not ax2[a]:
                    del ax2[a]
                Y = rescore(raw, ax2, low, label)
                loo[f"{a}/{k}"] = round(spearman([C[n]["score"] for n in C], [Y[n]["score"] for n in C]), 3)
        r["항목 하나 빼기(C)"] = loo
        # 민감도: 분야 하나의 무게를 1.5배·0.5배로 (분야 안 항목 무게를 같은 비율로)
        sens = {}
        for a in axes:
            for f in (1.5, 0.5):
                ax2 = {x: dict(v) for x, v in axes.items()}
                Y = rescore(raw, ax2, low, label)
                # 분야 평균에 무게를 주려면 분야 점수를 다시 평균: score = Σ w_a·axis / Σ w_a
                ws = {x: (f if x == a else 1.0) for x in axes}
                sc = {n: round(sum(ws[x] * Y[n]["axes"][x] for x in axes) / sum(ws.values())) for n in Y}
                sens[f"{a}×{f}"] = round(spearman([C[n]["score"] for n in C], [sc[n] for n in C]), 3)
        r["민감도(분야 무게 ±50%)"] = sens
        # 결측: 값 없는(50점 처리) 항목 수
        miss = {}
        used = {k for items in axes.values() for k in items}
        for u in raw["units"]:
            for k, v in u["v"].items():
                if k in used and v is None:
                    miss[k] = miss.get(k, 0) + 1
        r["결측(50점 처리) 항목별 동네 수"] = miss
        res[f"비교_{mode}"] = r
    json.dump(res, open(os.path.join(OUT, "final-compare.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("순위표")}, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
