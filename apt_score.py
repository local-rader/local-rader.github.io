"""아파트 단지 점수 (기준: claude/아파트-단지-점수-기준.md, 계산 전 고정) → apt-score.json
  python apt_score.py
청주·충주 fit.json을 함께 읽어 단지 안 백분위로 계산. 가격은 넣지 않는다.
순위는 '공개 조건'(세대수·사용승인·주차·필지 좌표)을 통과한 단지만, 기능 전체는 두 도시 모두 80% 이상 통과할 때만 켠다.
"""
import json
import os
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
KST = timezone(timedelta(hours=9))
AXES = {
    "단지 여건": {"age": 1, "parkHH": 1},
    "생활 편의": {"ess": 1, "near3": 1, "shops": 1},
    "교통": {"bus500": 1, "busM": 1},
    "환경": {"parkM": 1, "bigParkM": 1},
    "교육": {"elemM": 1, "middleM": 1, "acad": 1},
    "지역 활력": {"vital": 1},
}
LOW = {"age", "near3", "busM", "parkM", "bigParkM", "elemM", "middleM"}
AGE_CAP = 30
GATE_SHARE = 0.8


def pct(vals, low):
    have = [v for v in vals if v is not None]
    n = len(have)
    out = []
    for v in vals:
        if v is None:
            out.append(None)
            continue
        below = sum(1 for w in have if (w > v if low else w < v))
        eq = sum(1 for w in have if w == v)
        out.append((below + (eq - 1) / 2) / (n - 1) * 100 if n > 1 else 50)
    return out


def main():
    rows = []
    year = datetime.now(KST).year
    for city, d in (("청주", ""), ("충주", "chungju/")):
        F = json.load(open(os.path.join(HERE, d, "fit.json"), encoding="utf-8"))
        ix = {f: i for i, f in enumerate(F["meta"]["aptFields"])}
        vit = {u["n"]: (u.get("ax") or {}).get("활력") for u in F["units"]}
        for a in F["apts"]:
            g = lambda f: a[ix[f]] if f in ix and ix[f] < len(a) else None
            near = [x for x in (g("bigStoreM"), g("hospitalM"), g("pharmacyM")) if x is not None]
            rows.append({"key": f"{city}|{a[0]}|{a[1]}", "city": city, "unit": a[0], "name": a[1],
                         "v": {"age": min(AGE_CAP, max(0, year - g("year"))) if g("year") else None, "parkHH": g("parkPerHH"),
                               "ess": g("shopEss15"), "near3": sum(near) / len(near) if len(near) == 3 else None, "shops": g("shop1km"),
                               "bus500": g("bus500"), "busM": g("busM"), "parkM": g("parkM"), "bigParkM": g("bigParkM"),
                               "elemM": g("schoolM"), "middleM": g("middleM"), "acad": g("academy1km"), "vital": vit.get(a[0])},
                         "gate": bool(g("households")) and bool(g("year")) and g("parkTotal") is not None})
    keys = sorted({k for ax in AXES.values() for k in ax})
    P = {r["key"]: {} for r in rows}
    for k in keys:
        for r, p in zip(rows, pct([r["v"].get(k) for r in rows], k in LOW)):
            P[r["key"]][k] = None if p is None else round(p)
    out_apts = {}
    for r in rows:
        ax = {a: round(sum(w * (50 if P[r["key"]][k] is None else P[r["key"]][k]) for k, w in it.items()) / sum(it.values())) for a, it in AXES.items()}
        out_apts[r["key"]] = {"score": round(sum(ax.values()) / len(ax)), "axes": ax, "rankOk": r["gate"],
                              "missing": [k for k in keys if r["v"].get(k) is None]}
    share = {}
    for city in ("청주", "충주"):
        cr = [r for r in rows if r["city"] == city]
        share[city] = round(sum(1 for r in cr if r["gate"]) / len(cr), 3) if cr else 0
        ok = [r for r in cr if r["gate"]]
        for r in ok:
            s = out_apts[r["key"]]["score"]
            out_apts[r["key"]]["rank"] = 1 + sum(1 for q in ok if out_apts[q["key"]]["score"] > s)
            out_apts[r["key"]]["of"] = len(ok)
    enabled = all(v >= GATE_SHARE for v in share.values())
    out = {"meta": {"axes": AXES, "low_is_good": sorted(LOW), "gate": "세대수·사용승인·주차 대수 확보 + 필지 좌표", "gate_share": share,
                    "rank_enabled": enabled, "rule": f"두 도시 모두 {GATE_SHARE:.0%} 이상 통과해야 순위 기능을 켠다",
                    "made": datetime.now(KST).strftime("%Y-%m-%d"), "note": "가격은 넣지 않음. 지역 활력은 동네 값(지역 기반)."},
           "apts": out_apts}
    json.dump(out, open(os.path.join(HERE, "apt-score.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("공개 조건 통과율", share, "→ 순위 기능", "켬" if enabled else "끔(상세·비교만)")


if __name__ == "__main__":
    main()
