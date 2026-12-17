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

import life
import livable_score as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lab", "out")
SITE_FILES = ["livable-score.json", "livable-score-bj.json", "life-all.json", "life-all-bj.json"]
MODES = {"hj": {"LIFE_UNIT": "", "LIFE_ALL": "life-all.json"},
         "bj": {"LIFE_UNIT": "bj", "LIFE_ALL": "life-all-bj.json"}}


# ---- 후보 산식 등록 -------------------------------------------------------
# 기준: claude/지수-개편-후보.md (2026-12-17, 결과 보기 전 고정)
KS = (0, 1000, 3000, 5000)          # 작은 동네 보정 후보 (4-1 규칙으로 선택)
AGE_CAP = 30                         # 주택 나이 상한(년)
DROP13 = {"bus", "park", "school", "academy"}   # 지수용 생활 편의에서 뺄 시설 (교통·환경·교육과 중복)
GROWTH = {}                          # 모드별 증감률 원자료 (분석용으로 lab/out/growth-*.json 에 저장)


def life_from(u, drop=()):
    """생활권과 같은 식으로 분야 점수 → 종합. drop 시설은 빼고 분야 안에서 다시 나눔 (life.py 211~219줄과 같은 계산)"""
    cats = []
    for cat, members in life.CATEGORIES.items():
        mm = {k: w for k, w in members.items() if k in u["pa"] and k not in drop}
        cats.append(round(sum(w * (life.W_AREA * u["pa"][k] + life.W_POP * u["pp"][k]) for k, w in mm.items()) / sum(mm.values())))
    return round(sum(cats) / len(cats))


def ym_shift(ym, months):
    y, m = int(ym[:4]), int(ym[-2:])
    t = y * 12 + (m - 1) + months
    return f"{t // 12}{t % 12 + 1:02d}"


def pop_series(c, mode):
    """동네별 {YYYYMM: 인구}. 행정동 = population-history(월별), 법정동 = bjdong-population hist"""
    U = c["U"]
    out = {u["name"]: {} for u in U}
    if mode == "hj":
        for city, H in L.loadc("population-history.json"):
            ms = [m.replace("-", "") for m in H.get("months", [])]
            for nm, d in (H.get("units") or {}).items():
                nm2 = life.MERGE_CJ.get(nm, nm) if city == "충주" else nm
                if nm2 in out:
                    for m, p in zip(ms, d["pop"]):
                        if p is not None:
                            out[nm2][m] = out[nm2].get(m, 0) + p
    else:
        BP = json.load(open(os.path.join(HERE, "bjdong-population.json"), encoding="utf-8"))
        months = sorted({k for v in BP["units"].values() for k in (v.get("hist") or {})})
        for u in U:
            city = "충주" if u["gu"] == "충주시" else "청주"
            for m in months:
                tot, ok = 0, True
                for mem in (u.get("members") or [u["name"]]):
                    rec = BP["units"].get(f"{city}:{mem}") or {}
                    h = rec.get("hist") or {}
                    if m not in h:
                        if rec.get("pop", 0) > 0:
                            ok = False      # 구성 법정동 중 하나가 그 달에 없음 → 그 달 값 없음 (행정구역 변경 의심)
                        continue
                    tot += h[m]
                if ok and tot:
                    out[u["name"]][m] = tot
    return out


def common_last_month():
    """행정동(population-history)과 법정동(bjdong-population) 자료가 함께 있는 가장 최근 달 YYYYMM"""
    hj = []
    for city, H in L.loadc("population-history.json"):
        ms = [m.replace("-", "") for m in H.get("months", [])]
        if ms:
            hj.append(max(ms))
    BP = json.load(open(os.path.join(HERE, "bjdong-population.json"), encoding="utf-8"))
    units = [v for v in BP["units"].values() if v.get("pop", 0) > 0]
    cnt = {}
    for v in units:
        for m in (v.get("hist") or {}):
            cnt[m] = cnt.get(m, 0) + 1
    bj = [m for m, n in cnt.items() if n >= 0.9 * len(units)]
    cands = [min(hj)] if hj else []
    if bj:
        cands.append(max(bj))
    return min(cands) if cands else "202611"


def growth_table(c, mode, y0, y1):
    """y0→y1 증감률 + 도시 증감률 + K별 보정값"""
    S = pop_series(c, mode)
    city = {u["name"]: ("충주" if u["gu"] == "충주시" else "청주") for u in c["U"]}
    row = {}
    for nm, s in S.items():
        if y0 in s and y1 in s and s[y0]:
            row[nm] = (s[y0], s[y1])
    gc = {}
    for ct in ("청주", "충주"):
        a0 = sum(v[0] for n, v in row.items() if city[n] == ct)
        a1 = sum(v[1] for n, v in row.items() if city[n] == ct)
        gc[ct] = a1 / a0 - 1 if a0 else None
    res = {}
    for nm in S:
        if nm not in row:
            res[nm] = None
            continue
        p0, p1 = row[nm]
        g = p1 / p0 - 1
        res[nm] = {"p0": p0, "p1": p1, "g": g, "gcity": gc[city[nm]],
                   "K": {k: (p0 * g + k * gc[city[nm]]) / (p0 + k) for k in KS}}
    return {"from": y0, "to": y1, "city": gc, "units": res}


def add_c1_items(c):
    """C1·변형에 필요한 새 항목 값을 c['val']에 넣는다 (4판 항목은 그대로 둠)"""
    U, val, mode = c["U"], c["val"], c["mode"]
    # 생활 편의 13개 / 17개(재구성 확인용)
    for u in U:
        val[u["name"]]["life13"] = life_from(u, DROP13)
        val[u["name"]]["life17chk"] = life_from(u)
    # 주거: 세대 가중 평균 주택 나이 (30년 상한)
    AG, places = c["ctx"]["aging"], c["ctx"]["places"]
    base = int((AG.get("meta", {}).get("checked") or "2026")[:4])
    s, w = {}, {}
    for p in AG["places"]:
        nm = places.get(p["place"])
        if not nm:
            continue
        for y, n in (p.get("y", {}).get("house") or {}).items():
            s[nm] = s.get(nm, 0) + n * min(AGE_CAP, max(0, base - int(y)))
            w[nm] = w.get(nm, 0) + n
    for cx in AG["complexes"]:
        nm = places.get(cx.get("place"))
        if not nm or not cx.get("hh") or not cx.get("y"):
            continue
        s[nm] = s.get(nm, 0) + cx["hh"] * min(AGE_CAP, max(0, base - cx["y"]))
        w[nm] = w.get(nm, 0) + cx["hh"]
    for nm in val:
        val[nm]["age"] = s[nm] / w[nm] if w.get(nm) else None
    # 교육: 중학교까지 거리 (주민 위치 세대 가중)
    mid = [(x[1], x[2]) for _, F in L.loadc("facilities.json") for x in (F or {}).get("school", []) if "중학교" in x[0]]
    for nm in val:
        val[nm]["mid"] = c["hmean"](nm, lambda h: min(L.km(h, q) for q in mid)) if mid else None
    # 활력: 3년(현재 창·1년 전 창), 4년·5년(비교), 1년(참고)
    last = common_last_month()   # 두 모드가 모두 가진 가장 최근 달 (같은 기간을 쓰기 위해)
    c["growth_last"] = last
    t3 = growth_table(c, mode, ym_shift(last, -36), last)
    t3prev = growth_table(c, mode, ym_shift(last, -48), ym_shift(last, -12))
    t4 = growth_table(c, mode, ym_shift(last, -48), last)
    t5 = growth_table(c, mode, ym_shift(last, -60), last)
    t1 = growth_table(c, mode, ym_shift(last, -12), last)
    GROWTH[mode] = {"g3": t3, "g3prev": t3prev, "g4": t4, "g5": t5, "g1": t1}
    for nm in val:
        for k in KS:
            r = t3["units"].get(nm)
            val[nm][f"g3_K{k}"] = r["K"][k] if r else None
        r = t3["units"].get(nm)
        val[nm]["_g3_p0"] = r["p0"] if r else None   # 증감률의 기준 시점(3년 전) 인구 — 3천 명 미만이면 '인구 적음' 표시
        val[nm]["_g3_p1"] = r["p1"] if r else None
        for tag, t in (("g4", t4), ("g5", t5)):
            r = t["units"].get(nm)
            val[nm][f"{tag}_K3000"] = r["K"][3000] if r else None
        r = t1["units"].get(nm)
        val[nm]["g1ref"] = r["g"] if r else None


HOUSE_TYPES = ("아파트", "연립주택", "다세대주택", "다가구주택", "단독주택")   # 다중주택은 세대 단위가 아니라 뺌
COVER_MIN = 0.70   # 동네 자료 확보율이 이보다 낮으면 값 없음(50점)
HAREA_INFO = {}


def add_c2_items(c):
    """C1 항목 + 세대당 주거 건물 면적(harea, claude/지수-5판-주거후보.md 2-1)"""
    add_c1_items(c)
    AG, places, val = c["ctx"]["aging"], c["ctx"]["places"], c["val"]
    acc = {}
    for p in AG["places"]:
        nm = places.get(p["place"])
        if not nm or "hs" not in p:
            continue
        a = acc.setdefault(nm, [0, 0.0, 0, 0])   # 세대·가구, 면적, 포함 건물, 제외 건물
        for t in HOUSE_TYPES:
            v = p["hs"].get(t)
            if v:
                a[0] += v[1]; a[1] += v[2]; a[2] += v[0] - v[4]; a[3] += v[4]
    info = {}
    for nm in val:
        a = acc.get(nm)
        cov = a[2] / (a[2] + a[3]) if a and (a[2] + a[3]) else 0
        val[nm]["harea"] = a[1] / a[0] if a and a[0] and cov >= COVER_MIN else None
        info[nm] = {"units": a[0] if a else 0, "cover": round(cov, 3)}
    HAREA_INFO[c["mode"]] = info


def axes_c1(k=3000, house=None, life_key="life13", growth_key=None):
    a = {"생활 편의": {life_key: 1},
         "주거": house or {"age": 1},
         "환경": dict(L.AXES["환경"]),
         "활력": {growth_key or f"g3_K{k}": 2, "kids": 1, "young": 1},
         "교통": dict(L.AXES["교통"]),
         "교육": {"acad": 1, "elem": 1, "mid": 1}}
    return a


def only(axis):
    a = {k: dict(v) for k, v in L.AXES.items()}
    a[axis] = axes_c1()[axis]
    return a


LOW = set(L.LOW_IS_GOOD) | {"age", "mid"}
LAB = dict(L.LABEL, life13="지수용 생활 편의(13개 시설)", life17chk="생활권 점수 재구성(확인용)", age="주택 평균 나이(세대 가중, 30년 상한)",
           mid="중학교까지 거리", g1ref="1년 인구 증감률(참고)",
           **{f"g3_K{k}": f"3년 인구 증감률(보정 K={k})" for k in KS}, g4_K3000="4년 인구 증감률(K=3000)", g5_K3000="5년 인구 증감률(K=3000)")


def cand(desc, axes):
    return {"desc": desc, "axes": axes, "low": LOW, "label": LAB, "add": add_c1_items, "ready": True}


LOW.add("age")
LAB.update(harea="세대당 주거 건물 면적(추정, 공용 일부 포함, 전용면적 아님)")


def axes_5(house):
    a = axes_c1(0)
    a["주거"] = house
    return a


def cand5(desc, house, add=None):
    return {"desc": desc, "axes": axes_5(house), "low": LOW, "label": LAB, "add": add or add_c2_items, "ready": True}


CANDIDATES = {
    "v4": {"desc": "4판 그대로 (B: 같은 자료로 다시 계산한 공개 산식)", "axes": L.AXES, "low": L.LOW_IS_GOOD, "label": L.LABEL, "add": None, "ready": True},
    "c1": cand("C1: 생활 편의 13개 · 주거 연식 · 활력 3년(K=3000) · 교육 중학교 추가", axes_c1(3000)),
    "c1_K0": cand("C1, 보정 없음", axes_c1(0)),
    "c1_K1000": cand("C1, K=1000", axes_c1(1000)),
    "c1_K5000": cand("C1, K=5000", axes_c1(5000)),
    "c1_j2": cand("C1, 주거 = 연식 ½ + 전세 ½", axes_c1(3000, house={"age": 1, "jeonse": 1})),
    "c1_j3": cand("C1, 주거 = 연식 ⅔ + 전세 ⅓", axes_c1(3000, house={"age": 2, "jeonse": 1})),
    "c1_4y": cand("C1, 활력 4년(K=3000)", axes_c1(growth_key="g4_K3000")),
    "c1_5y": cand("C1, 활력 5년(K=3000, 행정동만 의미 있음)", axes_c1(growth_key="g5_K3000")),
    "c1_life17": cand("C1, 생활 편의는 기존 생활권(17개)", axes_c1(3000, life_key="life")),
    "p5_C1": cand5("5판 후보 C1: 주거 = 연식 100%", {"age": 1}),
    "p5_C2": cand5("5판 후보 C2: 주거 = 연식 ½ + 세대당 주거 건물 면적 ½", {"age": 1, "harea": 1}),
    "p5_C3": cand5("5판 후보 C3: 주거 = 연식 ⅓ + 세대당 주거 건물 면적 ⅔", {"age": 1, "harea": 2}),
    "p5_C4": cand5("5판 후보 C4: 주거 = 4판 그대로(신축 비율·매매가 추이·전세)", {"new": 1, "trend": 1, "jeonse": 1}),
    "p5_C5": cand5("5판 후보 C5(참고): 주거 = 연식 ⅔ + 전세 ⅓", {"age": 2, "jeonse": 1}),
    "only_life": cand("4판 + 생활 편의만 C1", only("생활 편의")),
    "only_house": cand("4판 + 주거만 C1", only("주거")),
    "only_vital": cand("4판 + 활력만 C1", only("활력")),
    "only_edu": cand("4판 + 교육만 C1", only("교육")),
}


# ---- 실행 ----------------------------------------------------------------
def run(names):
    os.makedirs(OUT, exist_ok=True)
    keep = {f: open(os.path.join(HERE, f), "rb").read() for f in SITE_FILES if os.path.exists(os.path.join(HERE, f))}
    stamp = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    try:
        for mode, env in MODES.items():
            if os.environ.get("LAB_MODES") and mode not in os.environ["LAB_MODES"].split(","):
                continue
            os.environ.update(env)
            c = L.collect()
            c["mode"] = mode
            for nm in names:
                cand = CANDIDATES[nm]
                if not cand["ready"]:
                    print(f"{nm}: 아직 승인 전 후보라 계산하지 않음")
                    continue
                val = json.loads(json.dumps(c["val"]))   # 후보끼리 섞이지 않게 복사
                if cand["add"]:
                    cand["add"](dict(c, val=val))
                out = L.score(c["U"], val, c["note"], cand["axes"], cand["low"], cand["label"])
                out["meta"]["lab"] = {"candidate": nm, "desc": cand["desc"], "mode": mode, "ran": stamp}
                path = os.path.join(OUT, f"{nm}-{mode}.json")
                json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                print(f"{nm}-{mode}: {len(out['units'])}곳 → {os.path.relpath(path, HERE)}")
            if mode in HAREA_INFO:
                json.dump(HAREA_INFO[mode], open(os.path.join(OUT, f"harea-{mode}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            if mode in GROWTH:
                json.dump(GROWTH[mode], open(os.path.join(OUT, f"growth-{mode}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    finally:
        for f, b in keep.items():   # 사이트 파일은 실행 전 내용으로
            open(os.path.join(HERE, f), "wb").write(b)


if __name__ == "__main__":
    pick = sys.argv[1:] or list(CANDIDATES)
    for p in pick:
        if p not in CANDIDATES:
            sys.exit(f"모르는 후보: {p} (있는 것: {', '.join(CANDIDATES)})")
    run(pick)
