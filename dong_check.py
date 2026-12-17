"""동네 정적 페이지의 점수가 사이트가 쓰는 지수 파일(livable-score-bj.json)·생활권 파일(life-all-bj.json)과 같은지 확인
  python dong_check.py   → 다르면 종료 코드 1
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    LV = json.load(open(os.path.join(HERE, "livable-score-bj.json"), encoding="utf-8"))
    LF = json.load(open(os.path.join(HERE, "life-all-bj.json"), encoding="utf-8"))
    S = json.load(open(os.path.join(HERE, "동네", "summary.json"), encoding="utf-8"))
    ed = (LV["meta"].get("version") or {}).get("edition") or 4
    lf = {}
    for u in LF.get("units", []):
        lf[u.get("name")] = u.get("score")
    by = {u["name"]: u for u in LV["units"]}
    bad, n = [], 0
    for slug, s in S["units"].items():
        u = by.get(s["동네"])
        if not u:
            bad.append(f"{slug}: 지수 파일에 없음")
            continue
        n += 1
        if s["살기좋은동네지수"] != u["score"] or s["분야"] != u["axes"] or s.get("지수판") != ed:
            bad.append(f"{slug}: 요약 {s['살기좋은동네지수']} / 파일 {u['score']}")
        html = open(os.path.join(HERE, "동네", slug, "index.html"), encoding="utf-8").read()
        m = re.search(r'<div class="big"><div><b>(\d+)점</b>', html)
        if not m or int(m.group(1)) != u["score"]:
            bad.append(f"{slug}: 페이지 {m.group(1) if m else '없음'} / 파일 {u['score']}")
    if len(S["units"]) != len(LV["units"]):
        bad.append(f"페이지 {len(S['units'])}곳 / 지수 {len(LV['units'])}곳")
    print(f"동네 페이지 {n}곳 점수 확인({ed}판): " + ("모두 같음" if not bad else f"{len(bad)}곳 다름 — " + "; ".join(bad[:5])))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
