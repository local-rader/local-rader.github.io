"""지수 판 전환 (운영자 승인 2026-12-17: C4를 5판으로, 2026-12-20부터(12-20 승인으로 앞당김), 사전 검증 통과 시에만)
매월 6일 생활시설 갱신 작업(busstops.yml)이 4판을 계산한 뒤 부른다.
  python index_switch.py
- 오늘이 index-switch.json의 from 날짜 전이면 아무것도 안 함(4판 유지).
- 그 뒤면 5판 후보를 최신 자료로 계산하고, 미리 정한 검증을 모두 통과할 때만 livable-score(-bj).json을 5판으로 바꾼다.
- 하나라도 실패하면 4판 파일을 그대로 두고 index-switch-report.json에 이유를 남긴다(작업 단계에서 이슈로 알림).
검증 기준(claude/지수-5판-주거후보.md 2-3, 결과를 보고 바꾸지 않음):
  1) 두 모드 모두 계산 성공, 동네 수가 4판과 같음(61·84)
  2) 항목 하나 빼기 순위 상관 ≥ 0.95 (모든 항목)
  3) 주거–활력 분야 상관 ≤ 4판 기준값(행정동 0.44, 법정동 0.53) + 0.10
  4) 3년 인구 증감률 결측 동네 ≤ 5%, 기간 끝 달이 두 모드 같음
  5) 4판과의 순위 상관 ≥ 0.95 (계산 오류 방지용 안전장치)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
KST = timezone(timedelta(hours=9))
CFG = json.load(open(os.path.join(HERE, "index-switch.json"), encoding="utf-8"))
V4_HV = {"hj": 0.44, "bj": 0.53}
FILES = {"hj": ("livable-score.json", "life-all.json", {}), "bj": ("livable-score-bj.json", "life-all-bj.json", {"LIFE_UNIT": "bj"})}


def spearman(a, b):
    def rk(x):
        o = sorted(range(len(x)), key=lambda i: x[i])
        r = [0.0] * len(x)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    ra, rb = rk(a), rk(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return cov / (va * vb) if va and vb else 0.0


def rescore(units, axes, low, drop=None):
    """분야 점수 = 분야 안 항목 백분위 가중평균, 총점 = 분야 평균 (livable_score 규칙: 단위 안 백분위 p 사용)"""
    out = {}
    for u in units:
        ax = {}
        for a, items in axes.items():
            it = {k: w for k, w in items.items() if (a, k) != drop}
            if not it:
                continue
            ax[a] = sum((u["p"].get(k) if u["p"].get(k) is not None else 50) * w for k, w in it.items()) / sum(it.values())
        out[u["name"]] = sum(ax.values()) / len(ax)
    return out


def check(mode, path4, path5):
    v4, v5 = json.load(open(path4, encoding="utf-8")), json.load(open(path5, encoding="utf-8"))
    U4, U5 = {u["name"]: u for u in v4["units"]}, {u["name"]: u for u in v5["units"]}
    r = {"동네 수": [len(U4), len(U5)]}
    fails = []
    if set(U4) != set(U5):
        fails.append("동네 목록이 4판과 다름")
    axes = v5["meta"]["axes"]
    base = rescore(v5["units"], axes, set())
    names = list(base)
    loo = {}
    for a, items in axes.items():
        for k in items:
            alt = rescore(v5["units"], axes, set(), drop=(a, k))
            loo[f"{a}/{k}"] = round(spearman([base[n] for n in names], [alt[n] for n in names]), 3)
    r["항목 하나 빼기 최솟값"] = min(loo.values())
    if min(loo.values()) < 0.95:
        fails.append(f"항목 하나 빼기 {min(loo, key=loo.get)} = {min(loo.values())} < 0.95")
    hv = spearman([U5[n]["axes"]["주거"] for n in names], [U5[n]["axes"]["활력"] for n in names])
    r["주거–활력"] = round(hv, 3)
    if hv > V4_HV[mode] + 0.10:
        fails.append(f"주거–활력 {hv:.3f} > {V4_HV[mode]} + 0.10")
    gk = [k for k in axes["활력"] if k.startswith("g3_")]
    miss = sum(1 for u in v5["units"] if not gk or u["v"].get(gk[0]) is None)
    r["증감률 결측"] = miss
    if miss > 0.05 * len(U5):
        fails.append(f"3년 인구 증감률 결측 {miss}곳")
    rc = spearman([U4[n]["score"] for n in names], [U5[n]["score"] for n in names])
    r["4판과 순위 상관"] = round(rc, 3)
    if rc < 0.95:
        fails.append(f"4판과 순위 상관 {rc:.3f} < 0.95")
    r["증감 기간"] = v5["meta"].get("growth")
    return r, fails


def main():
    today = os.environ.get("INDEX_SWITCH_TODAY") or datetime.now(KST).date().isoformat()   # 시험용으로만 날짜를 바꿈
    rep = {"ran": datetime.now(KST).isoformat(timespec="seconds"), "from": CFG["from"], "candidate": CFG["candidate"]}
    if today < CFG["from"]:
        rep["결과"] = "전환일 전 — 4판 유지"
        print(rep["결과"])
        return
    tmp = tempfile.mkdtemp()
    out5, results, fails = {}, {}, []
    for mode, (score_f, life_f, env_add) in FILES.items():
        env = {k: v for k, v in os.environ.items() if k not in ("LIFE_UNIT", "LIFE_ALL", "LIVABLE_CANDIDATE")}
        lp = os.path.join(tmp, life_f)
        shutil.copy(os.path.join(HERE, life_f), lp)   # 생활권 파일(17개 시설)은 건드리지 않게 복사본에 씀
        env.update(env_add, LIFE_ALL=lp, LIVABLE_CANDIDATE=CFG["candidate"])
        o = os.path.join(tmp, score_f)
        p = subprocess.run([sys.executable, "livable_score.py", o], cwd=HERE, env=env, capture_output=True, text=True, timeout=1800)
        if p.returncode or not os.path.exists(o):
            fails.append(f"{mode} 계산 실패: {p.stderr[-300:]}")
            continue
        out5[mode] = o
        r, f = check(mode, os.path.join(HERE, score_f), o)
        results[mode] = r
        fails += [f"{mode}: {x}" for x in f]
    ends = {m: (results.get(m, {}).get("증감 기간") or {}).get("to") for m in FILES}
    if len(set(ends.values())) != 1 or None in ends.values():
        fails.append(f"두 모드 증감 기간 끝 달이 다름: {ends}")
    rep["검증"] = results
    if fails:
        rep["결과"] = "검증 실패 — 4판 유지"
        rep["실패 이유"] = fails
    else:
        for mode, (score_f, _, _) in FILES.items():
            shutil.copy(out5[mode], os.path.join(HERE, score_f))
        rep["결과"] = "5판으로 전환"
    shutil.rmtree(tmp, ignore_errors=True)
    json.dump(rep, open(os.path.join(HERE, "index-switch-report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
