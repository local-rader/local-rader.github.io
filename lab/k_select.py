"""보정 강도 선택 (claude/지수-개편-후보.md 4-1 규칙 그대로)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lab.compare import spearman
from livable_lab import KS
from livable_score import pct

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = {}
for mode in ("hj", "bj"):
    G = json.load(open(os.path.join(HERE, "lab", "out", f"growth-{mode}.json")))
    cur, prev = G["g3"]["units"], G["g3prev"]["units"]
    ns = [n for n in cur if cur[n] and prev.get(n)]
    small = [n for n in ns if cur[n]["p0"] < 3000]
    # 일시적이지 않은 성장: 두 창 모두 도시 증감률보다 높게
    grow = [n for n in small if cur[n]["g"] > cur[n]["gcity"] and prev[n]["g"] > prev[n]["gcity"]]
    r = {"n": len(ns), "small": len(small), "grow_small": grow, "K": {}}
    base_p = dict(zip(ns, pct([cur[n]["K"]["0"] for n in ns])))
    for k in KS:
        a = [cur[n]["K"][str(k)] for n in ns]; b = [prev[n]["K"][str(k)] for n in ns]
        sa = [cur[n]["K"][str(k)] for n in small]; sb = [prev[n]["K"][str(k)] for n in small]
        p = dict(zip(ns, pct(a)))
        srt = sorted(a)
        q1, q3 = srt[len(srt) // 4], srt[(3 * len(srt)) // 4]
        r["K"][k] = {"stab_all": spearman(a, b), "stab_small": spearman(sa, sb) if len(small) > 2 else None,
                     "max": max(a), "min": min(a), "iqr": q3 - q1,
                     "penalty": (sum(base_p[n] - p[n] for n in grow) / len(grow)) if grow else 0.0}
    # 규칙
    chosen = 0
    st = {k: r["K"][k]["stab_small"] for k in KS}
    seq = list(KS)
    for i in range(len(seq) - 1):
        if st[seq[i + 1]] - st[seq[i]] < 0.03:
            chosen = seq[i]; break
    else:
        chosen = seq[-1]
    if max(st[k] for k in KS[1:]) - st[0] < 0.05:
        chosen = 0
    while chosen and r["K"][chosen]["penalty"] > 15:
        chosen = seq[seq.index(chosen) - 1]
    r["chosen"] = chosen
    res[mode] = r
    print(f"== {mode}: 동네 {len(ns)}곳, 3천명 미만 {len(small)}곳, 그중 꾸준히 성장 {len(grow)}곳 {grow}")
    for k in KS:
        x = r["K"][k]
        print(f"  K={k:>4}: 안정성 전체 {x['stab_all']:.3f} · 3천명 미만 {x['stab_small']:.3f} · 최대 {x['max']*100:+.1f}% · 최소 {x['min']*100:+.1f}% · 사분위범위 {x['iqr']*100:.2f}%p · 소규모 성장지역 불이익 {x['penalty']:.1f}점")
    print(f"  → 규칙상 선택: K={chosen}")
final = min(res["hj"]["chosen"], res["bj"]["chosen"])
print(f"\n두 모드 공통 최종 K = {final} (작은 쪽)")
json.dump({m: {"chosen": r["chosen"], "K": r["K"], "grow_small": r["grow_small"]} for m, r in res.items()} | {"final": final},
          open(os.path.join(HERE, "lab", "out", "k-select.json"), "w"), ensure_ascii=False, indent=1)
