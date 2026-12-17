"""지수 비교 — A(공개본) · B(4판 재계산) · C(후보)  (사이트에 쓰이지 않음)

  python lab/compare.py c1          # A vs B vs c1, 행정동·법정동
  python lab/compare.py c1 --full   # 동네별 전체 표까지

A = 저장소 main 의 livable-score*.json (사이트 공개본), B = lab/out/v4-*.json, C = lab/out/<후보>-*.json
순위 상관은 Spearman(같은 값은 평균 순위). 순위는 화면과 같은 '반올림한 점수' 기준.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = {"hj": "livable-score.json", "bj": "livable-score-bj.json"}


def rank(xs):
    o = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and xs[o[j + 1]] == xs[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def pear(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    c = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    d = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return c / d if d else float("nan")


def spearman(a, b):
    return pear(rank(a), rank(b))


def public(mode):
    """main 브랜치의 공개본 (작업 폴더 파일이 아니라 git에서 읽음)"""
    raw = subprocess.run(["git", "show", f"origin/main:{PUB[mode]}"], cwd=HERE, capture_output=True, check=True).stdout
    return json.loads(raw)


def units(d):
    return {u["name"]: u for u in d["units"]}


def diff(X, Y, tag):
    ns = [n for n in X if n in Y]
    mv = [abs(Y[n]["rank"] - X[n]["rank"]) for n in ns]
    rho = spearman([X[n]["score"] for n in ns], [Y[n]["score"] for n in ns])
    print(f"  {tag}: 순위 상관 {rho:.3f} · 평균 {sum(mv) / len(mv):.1f}계단 · 최대 {max(mv)} · 5계단 이상 {sum(1 for m in mv if m >= 5)}곳 · 점수가 바뀐 곳 {sum(1 for n in ns if X[n]['score'] != Y[n]['score'])}곳")
    axes = list(X[ns[0]]["axes"])
    for a in axes:
        if a in Y[ns[0]]["axes"]:
            ch = sum(1 for n in ns if X[n]["axes"][a] != Y[n]["axes"][a])
            if ch:
                print(f"     {a}: {ch}곳 점수 바뀜")
    return ns


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cand = args[0] if args else "v4"
    for mode in ("hj", "bj"):
        A = units(public(mode))
        B = units(json.load(open(os.path.join(HERE, "lab", "out", f"v4-{mode}.json"))))
        print(f"== {'행정동 61' if mode == 'hj' else '법정동 84'}")
        diff(A, B, "A→B (자료 갱신 효과)")
        if cand != "v4":
            C = units(json.load(open(os.path.join(HERE, "lab", "out", f"{cand}-{mode}.json"))))
            ns = diff(B, C, f"B→{cand} (산식 효과)")
            diff(A, C, f"A→{cand} (이용자가 보는 변화)")
            if "--full" in sys.argv:
                for n in sorted(ns, key=lambda n: C[n]["rank"]):
                    print(f"   {C[n]['rank']:>2} {n:<14} A {A[n]['rank']:>2} · B {B[n]['rank']:>2} · {C[n]['score']}점")


if __name__ == "__main__":
    main()
