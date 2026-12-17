"""살기 좋은 동네 지수 실험 — 사이트에 쓰이지 않음 (2026-12-17)

  python livable_lab.py                 # 등록된 후보 전부, 행정동 61곳 + 법정동 84곳
  python livable_lab.py v4 c1           # 고른 후보만

- 결과는 lab/out/ 에만 쓴다 (.gitignore로 저장소에 올라가지 않음 → 사이트·공개 저장소에 안 나감).
- 사이트 파일(livable-score.json, livable-score-bj.json, life-all*.json)은 실행 뒤 원래 내용으로 되돌린다.
- 자동 작업(생활시설 갱신, 매월 6일)은 livable_score.py만 실행하고 이 파일은 실행하지 않는다.
- 모든 후보는 같은 자료(livable_score.collect)로 계산한다 → 4판 재계산(B)과 후보(C)의 차이는 산식 차이뿐.
- 후보 산식·결측 처리·보정·선정 기준은 결과를 보기 전에 claude/지수-개편-후보.md 에 고정한다.
"""
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

import livable_score as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lab", "out")
SITE_FILES = ["livable-score.json", "livable-score-bj.json", "life-all.json", "life-all-bj.json"]
MODES = {"hj": {"LIFE_UNIT": "", "LIFE_ALL": "life-all.json"},
         "bj": {"LIFE_UNIT": "bj", "LIFE_ALL": "life-all-bj.json"}}


# ---- 후보 산식 등록 -------------------------------------------------------
# 후보 = (분야·항목 비중, 거리처럼 낮을수록 좋은 항목, 추가 항목을 만드는 함수)
# add(c) 는 collect() 결과 c 를 받아 c["val"][동네][항목] 에 새 값을 넣는다. 원자료 계산은 여기서만.
def add_none(c):
    pass


CANDIDATES = {
    "v4": {"desc": "4판 그대로 (B: 같은 자료로 다시 계산한 공개 산식)",
           "axes": L.AXES, "low": L.LOW_IS_GOOD, "label": L.LABEL, "add": add_none, "ready": True},
    # c1 이후 후보는 claude/지수-개편-후보.md 승인 뒤 항목 함수를 채우고 ready=True 로 바꾼다.
}


# ---- 실행 ----------------------------------------------------------------
def run(names):
    os.makedirs(OUT, exist_ok=True)
    keep = {f: open(os.path.join(HERE, f), "rb").read() for f in SITE_FILES if os.path.exists(os.path.join(HERE, f))}
    stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    try:
        for mode, env in MODES.items():
            os.environ.update(env)
            c = L.collect()
            for nm in names:
                cand = CANDIDATES[nm]
                if not cand["ready"]:
                    print(f"{nm}: 아직 승인 전 후보라 계산하지 않음")
                    continue
                val = json.loads(json.dumps(c["val"]))   # 후보끼리 섞이지 않게 복사
                cand["add"](dict(c, val=val))
                out = L.score(c["U"], val, c["note"], cand["axes"], cand["low"], cand["label"])
                out["meta"]["lab"] = {"candidate": nm, "desc": cand["desc"], "mode": mode, "ran": stamp}
                path = os.path.join(OUT, f"{nm}-{mode}.json")
                json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                print(f"{nm}-{mode}: {len(out['units'])}곳 → {os.path.relpath(path, HERE)}")
    finally:
        for f, b in keep.items():   # 사이트 파일은 실행 전 내용으로
            open(os.path.join(HERE, f), "wb").write(b)


if __name__ == "__main__":
    pick = sys.argv[1:] or list(CANDIDATES)
    for p in pick:
        if p not in CANDIDATES:
            sys.exit(f"모르는 후보: {p} (있는 것: {', '.join(CANDIDATES)})")
    run(pick)
