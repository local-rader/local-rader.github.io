"""주거 면적 지표 구조 점검 (claude/지수-5판-주거후보.md 2-2) — 결과로 C2·C3 채택 가능 여부만 판단
  python lab/housing_check.py
1) 자료 확보율(도시별, 주거 건물 기준 — 제외 건물의 세대수는 저장하지 않아 건물 수로 셈)
2) 공용면적과 연식: K-apt 전용면적 합계가 있는 단지에서 r = 표제부 용적률 연면적 ÷ K-apt 전용 합계, r과 사용승인 연도의 순위 상관
3) 유형별 세대당 면적(도시 전체 합 ÷ 세대·가구)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import apt_match  # noqa: E402
from lab.compare import spearman  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPES = ("아파트", "연립주택", "다세대주택", "다가구주택", "단독주택", "다중주택")


def load(p, d=None):
    try:
        return json.load(open(os.path.join(HERE, p), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def main():
    res = {}
    for city, d in (("청주", ""), ("충주", "chungju/")):
        AG = load(d + "aging.json", {"places": [], "complexes": []})
        tot = {t: [0, 0, 0.0, 0, 0] for t in TYPES}
        with_hs = 0
        for p in AG["places"]:
            if "hs" not in p:
                continue
            with_hs += 1
            for t, v in p["hs"].items():
                for i in range(5):
                    tot[t][i] += v[i]
        inc = sum(v[0] - v[4] for t, v in tot.items() if t != "다중주택")
        exc = sum(v[4] for t, v in tot.items() if t != "다중주택")
        cover = inc / (inc + exc) if inc + exc else 0
        per_type = {t: {"건물": v[0], "세대·가구": v[1], "세대당㎡": round(v[2] / v[1], 1) if v[1] else None, "제외 건물": v[4]} for t, v in tot.items()}
        # 2) r vs 연도
        K = load(d + "kapt.json", {"apts": {}})["apts"]
        KB = load(d + "kapt-basis.json", {"apts": {}})["apts"]
        byp = {}
        for code, (nm, bjd, addr, hh, ud) in K.items():
            pnu = apt_match.kapt_pnu(bjd, addr)
            if pnu:
                byp.setdefault(pnu, []).append(code)
        pairs = []
        for c in AG["complexes"]:
            codes = byp.get(c.get("pnu") or "") or []
            if len(codes) != 1 or not c.get("varea") or not c.get("y"):
                continue   # 한 필지 한 단지만 (합계 섞임 방지)
            kb = KB.get(codes[0]) or {}
            try:
                priv = float(kb.get("priv") or 0)
            except (TypeError, ValueError):
                priv = 0
            if priv > 0:
                pairs.append((c["varea"] / priv, c["y"], c["hh"]))
        rho = spearman([p[0] for p in pairs], [p[1] for p in pairs]) if len(pairs) > 10 else None
        res[city] = {"places_with_hs": with_hs, "places": len(AG["places"]), "cover": round(cover, 3), "per_type": per_type,
                     "ratio_pairs": len(pairs), "ratio_median": sorted(p[0] for p in pairs)[len(pairs) // 2] if pairs else None,
                     "ratio_vs_year_rho": None if rho is None else round(rho, 3)}
    ok_cover = all(r["cover"] >= 0.8 for r in res.values())
    rhos = [r["ratio_vs_year_rho"] for r in res.values() if r["ratio_vs_year_rho"] is not None]
    ok_ratio = bool(rhos) and all(abs(x) < 0.4 for x in rhos)
    res["판정"] = {"확보율 80% 이상": ok_cover, "공용면적–연식 |ρ|<0.4": ok_ratio if rhos else "확인 불가(짝 자료 부족)",
                 "C2·C3 구조 점검 통과": ok_cover and ok_ratio}
    json.dump(res, open(os.path.join(HERE, "lab", "out", "housing-check.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
