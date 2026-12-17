"""3단계 분석: A·B·C1 비교, 분야 상관, 변경별 효과, 민감도, 항목 하나 빼기, 지역 유형 (사이트에 쓰이지 않음)
  python lab/analyze.py [주 후보=c1_K0]  → lab/out/analysis.json + 화면 출력
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import livable_score as L  # noqa: E402
from lab.compare import public, spearman, units  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "lab", "out")
MAIN = sys.argv[1] if len(sys.argv) > 1 else "c1_K0"
DENSE = ["생활 편의", "교통", "환경", "교육"]
WATCH = {"hj": ["성안동", "중앙동", "오송읍", "오창읍", "강서2동", "주덕읍", "탑·대성동", "가경동", "복대동", "율량·사천동", "산남동", "모충동"],
         "bj": ["성안동(일부)", "북문로3가", "중앙동(일부)", "오송읍", "오창읍", "강서동", "주덕읍", "탑동", "가경동", "복대동", "율량동", "산남동", "지북·월오·운동·평촌동"]}


def load(name, mode):
    return units(json.load(open(os.path.join(OUT, f"{name}-{mode}.json"))))


def moves(X, Y):
    ns = [n for n in X if n in Y]
    mv = [abs(Y[n]["rank"] - X[n]["rank"]) for n in ns]
    return {"rho": round(spearman([X[n]["score"] for n in ns], [Y[n]["score"] for n in ns]), 3),
            "mean": round(sum(mv) / len(mv), 2), "max": max(mv), "ge5": sum(1 for m in mv if m >= 5),
            "changed": sum(1 for n in ns if X[n]["score"] != Y[n]["score"])}


def axcorr(X):
    ns = list(X)
    axes = list(X[ns[0]]["axes"])
    m = {}
    for i, a in enumerate(axes):
        for b in axes[i + 1:]:
            m[f"{a}–{b}"] = round(spearman([X[n]["axes"][a] for n in ns], [X[n]["axes"][b] for n in ns]), 2)
    dense = [m.get(f"{a}–{b}") or m.get(f"{b}–{a}") for i, a in enumerate(DENSE) for b in DENSE[i + 1:]]
    m["밀도 4분야 평균"] = round(sum(dense) / len(dense), 3)
    m["전체 15쌍 평균 |ρ|"] = round(sum(abs(v) for k, v in m.items() if "–" in k) / 15, 3)
    return m


def axis_total(X):
    ns = list(X)
    return {a: round(spearman([X[n]["axes"][a] for n in ns], [X[n]["score"] for n in ns]), 2) for a in X[ns[0]]["axes"]}


def city_rank(X, city):
    ns = [n for n in X if X[n]["city"] == city]
    return {n: 1 + sum(1 for m in ns if X[m]["score"] > X[n]["score"]) for n in ns}


def rescore(Xraw, axes, low, label):
    U = [{"name": u["name"], "gu": u["gu"], "pop": u["pop"]} for u in Xraw["units"]]
    val = {u["name"]: dict(u["v"]) for u in Xraw["units"]}
    return units(L.score(U, val, {}, axes, low, label))


def item_corr(X, a, b):
    ns = [n for n in X if X[n]["v"].get(a) is not None and X[n]["v"].get(b) is not None]
    return round(spearman([X[n]["v"][a] for n in ns], [X[n]["v"][b] for n in ns]), 2)


def main():
    res = {}
    for mode in ("hj", "bj"):
        A, B, C = units(public(mode)), load("v4", mode), load(MAIN, mode)
        r = {"A→B": moves(A, B), "B→C": moves(B, C), "A→C": moves(A, C)}
        r["axcorr"] = {"A": axcorr(A), "B": axcorr(B), "C": axcorr(C)}
        r["axis_total"] = {"B": axis_total(B), "C": axis_total(C)}
        for v in ("only_life", "only_house", "only_vital", "only_edu", "c1", "c1_K1000", "c1_K5000", "c1_j2", "c1_j3", "c1_4y", "c1_5y", "c1_life17"):
            V = load(v, mode)
            r[f"B→{v}"] = moves(B, V)
            r[f"C→{v}"] = moves(C, V)
            if v.startswith("only_") or v == "c1_life17":
                r[f"axcorr_{v}"] = axcorr(V)
        # 항목 하나 빼기 (C)
        Craw = json.load(open(os.path.join(OUT, f"{MAIN}-{mode}.json")))
        axes, low, label = Craw["meta"]["axes"], set(L.LOW_IS_GOOD) | {"age", "mid"}, Craw["meta"]["labels"]
        loo = {}
        for a, items in axes.items():
            for k in items:
                ax2 = {x: dict(v) for x, v in axes.items()}
                del ax2[a][k]
                if not ax2[a]:
                    del ax2[a]
                Y = rescore(Craw, ax2, low, label)
                loo[k] = round(spearman([C[n]["score"] for n in C], [Y[n]["score"] for n in C]), 3)
        r["leave_one_out"] = loo
        # 중복: 주거(연식)–활력, 항목 연식–3년 증감, 신축비율–증감(B)
        r["overlap"] = {"주거–활력 B": r["axcorr"]["B"].get("주거–활력"), "주거–활력 C": r["axcorr"]["C"].get("주거–활력"),
                        "연식–3년 증감": item_corr(C, "age", "g3_K0"), "신축비율–증감(4판)": item_corr(B, "new", "growth"),
                        "연식–신축비율": item_corr(C, "age", "new"), "생활편의13–생활권17": item_corr(C, "life13", "life"),
                        "중학교–초등학교": item_corr(C, "mid", "elem"), "중학교–학원": item_corr(C, "mid", "acad")}
        # 순위표
        tbl = []
        for n in sorted(C, key=lambda n: (C[n]["rank"], n)):
            tbl.append({"name": n, "gu": C[n]["gu"], "city": C[n]["city"], "pop": C[n]["pop"],
                        "A": [A[n]["rank"], A[n]["score"]] if n in A else None, "B": [B[n]["rank"], B[n]["score"]],
                        "C": [C[n]["rank"], C[n]["score"]], "axB": B[n]["axes"], "axC": C[n]["axes"]})
        r["table"] = tbl
        r["city_rank"] = {ct: {"B": city_rank(B, ct), "C": city_rank(C, ct)} for ct in ("청주", "충주")}
        r["watch"] = {n: {"B": [B[n]["rank"], B[n]["score"], B[n]["axes"]], "C": [C[n]["rank"], C[n]["score"], C[n]["axes"]]} for n in WATCH[mode] if n in C}
        # 농촌 면 평균 순위
        rural = [n for n in C if n.endswith("면")]
        r["rural_mean_rank"] = {"B": round(sum(B[n]["rank"] for n in rural) / len(rural), 1), "C": round(sum(C[n]["rank"] for n in rural) / len(rural), 1), "n": len(rural)}
        # 큰 폭 변동과 원인 (B→C 분야 점수 차)
        big = sorted(C, key=lambda n: -abs(C[n]["rank"] - B[n]["rank"]))[:10]
        r["big"] = [{"name": n, "B": B[n]["rank"], "C": C[n]["rank"],
                     "d": {a: C[n]["axes"][a] - B[n]["axes"][a] for a in C[n]["axes"] if C[n]["axes"][a] != B[n]["axes"][a]}} for n in big]
        res[mode] = r
    json.dump(res, open(os.path.join(OUT, "analysis.json"), "w"), ensure_ascii=False, indent=1)
    for mode, r in res.items():
        print(f"\n######## {mode} (주 후보 {MAIN})")
        for k in ("A→B", "B→C", "A→C"):
            print(k, r[k])
        for v in ("only_life", "only_house", "only_vital", "only_edu", "c1", "c1_K1000", "c1_K5000", "c1_j2", "c1_j3", "c1_4y", "c1_5y", "c1_life17"):
            print(f"  B→{v}", r[f"B→{v}"], f"| C→{v}", r[f"C→{v}"])
        print("분야 상관 B:", r["axcorr"]["B"])
        print("분야 상관 C:", r["axcorr"]["C"])
        for v in ("only_life", "c1_life17"):
            print(f"분야 상관 {v}:", {k: x for k, x in r[f"axcorr_{v}"].items() if "생활" in k or "평균" in k})
        print("분야↔종합 B:", r["axis_total"]["B"], "\n분야↔종합 C:", r["axis_total"]["C"])
        print("항목 하나 빼기:", r["leave_one_out"])
        print("중복:", r["overlap"])
        print("농촌 면 평균 순위:", r["rural_mean_rank"])
        print("지켜볼 동네:")
        for n, w in r["watch"].items():
            print(f"   {n}: B {w['B'][0]}위 {w['B'][1]} → C {w['C'][0]}위 {w['C'][1]} | {', '.join(f'{a} {w['B'][2][a]}→{w['C'][2][a]}' for a in w['C'][2] if w['B'][2][a] != w['C'][2][a])}")
        print("큰 변동:")
        for b in r["big"]:
            print(f"   {b['name']} {b['B']}→{b['C']} {b['d']}")


if __name__ == "__main__":
    main()
