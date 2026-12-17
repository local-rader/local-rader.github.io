"""동네별 인구 증감 → growth.json (홈 '사람이 늘어나는 동네', 동네 페이지가 읽음)
  python pop_growth.py
행정동 61곳: population-history.json(월별), 법정동 84곳: bjdong-population.json(hist).
3년 증감(살기 좋은 동네 지수 5판 활력과 같은 기간), 1년 증감, 시작·끝 인구. 보정 없음(K=0).
작은 동네(시작 인구 3,000명 미만)는 small=true 로 표시해 화면에서 '인구가 적어 변동이 클 수 있음'을 알린다.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import life  # noqa: E402


def load(p, d=None):
    try:
        return json.load(open(os.path.join(HERE, p), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def shift(ym, months):
    y, m = int(ym[:4]), int(ym[-2:])
    t = y * 12 + (m - 1) + months
    return f"{t // 12}{t % 12 + 1:02d}"


def series_hj():
    out, last = {}, None
    for city, d in (("청주", ""), ("충주", "chungju/")):
        H = load(d + "population-history.json", {})
        ms = [m.replace("-", "") for m in H.get("months", [])]
        last = max(last or "0", ms[-1]) if ms else last
        for nm, u in (H.get("units") or {}).items():
            nm2 = life.MERGE_CJ.get(nm, nm) if city == "충주" else nm
            s = out.setdefault(nm2, {"city": city, "gu": u.get("gu", ""), "s": {}})["s"]
            for m, p in zip(ms, u["pop"]):
                if p is not None:
                    s[m] = s.get(m, 0) + p
    return out, last


def series_bj():
    BP = load("bjdong-population.json", {"units": {}})
    LA = load("life-all-bj.json", {"units": []})["units"]
    months = sorted({k for v in BP["units"].values() for k in (v.get("hist") or {})})
    out = {}
    for u in LA:
        city = "충주" if u["gu"] == "충주시" else "청주"
        s = {}
        for m in months:
            tot, ok = 0, True
            for mem in (u.get("members") or [u["name"]]):
                rec = BP["units"].get(f"{city}:{mem}") or {}
                h = rec.get("hist") or {}
                if m not in h:
                    if rec.get("pop", 0) > 0:
                        ok = False
                    continue
                tot += h[m]
            if ok and tot:
                s[m] = tot
        out[u["name"]] = {"city": city, "gu": u["gu"], "s": s}
    return out, BP.get("ym")


def table(S, last):
    y3, y1 = shift(last, -36), shift(last, -12)
    rows = {}
    for nm, d in S.items():
        s = d["s"]
        r = {"city": d["city"], "gu": d["gu"], "p1": s.get(last)}
        if s.get(y3) and s.get(last):
            r.update(p0=s[y3], g3=round(s[last] / s[y3] - 1, 4), small=s[y3] < 3000)
        if s.get(y1) and s.get(last):
            r["q0"] = s[y1]   # 1년 전 인구(표에 시작 인구로 보임)
            r["g1"] = round(s[last] / s[y1] - 1, 4)
        rows[nm] = r
    return {"from3": y3, "from1": y1, "to": last, "units": rows}


def main():
    hj, lh = series_hj()
    bj, lb = series_bj()
    out = {"meta": {"note": "인구 증감률(주민등록, 매월 말). 3년 = 살기 좋은 동네 지수 5판 활력과 같은 기간. 보정 없음. small = 시작 인구 3,000명 미만",
                    "source": ["행정안전부 행정동별 주민등록 인구", "행정안전부 법정동별 주민등록 인구"]},
           "hj": table(hj, lh), "bj": table(bj, lb)}
    json.dump(out, open(os.path.join(HERE, "growth.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for k in ("hj", "bj"):
        t = out[k]
        print(k, t["from3"], "→", t["to"], "3년 값 있음", sum(1 for r in t["units"].values() if "g3" in r), "/", len(t["units"]))


if __name__ == "__main__":
    main()
