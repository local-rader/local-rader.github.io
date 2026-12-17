"""상가 월별 스냅샷 비교 → 개업·폐업 후보와 '개·폐업이 아닌 변화' 구분 (사이트에 아직 쓰이지 않음)

  python stores_diff.py 지난달.json.gz 이번달.json.gz [이전 비교결과.json ...]

스냅샷 형식(stores_count.py): rows = [상가업소번호, 업종 소분류 코드, 위도, 경도, 상호 해시]
판정 (claude/개편-2단계-작업보고.md 6장):
  이번 달에만 있는 번호       → 개업 후보
  지난달에만 있는 번호        → 폐업 후보
  같은 번호, 업종 코드만 바뀜 → 업종 변경 (개·폐업 아님)
  같은 번호, 50m 넘게 이동    → 이전·좌표 정비 (개·폐업 아님)
  번호가 다른데 상호 해시가 같고 50m 안 → 번호 재발급 (개·폐업 아님, 후보에서 뺌)
  한 달 개업 또는 폐업이 직전 6개월 중앙값의 3배 초과, 또는 업종 코드가 통째로 생기거나 사라짐 → 자료 정비 의심
  업종 코드 목록이 바뀜        → 분류 체계 변경 경고
"""
import gzip
import json
import math
import statistics
import sys

MOVE_M = 50


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        d = json.load(f)
    return d["meta"], {r[0]: r for r in d["rows"]}


def dist_m(a, b):
    if None in (a[2], a[3], b[2], b[3]):
        return None
    x = math.radians(b[3] - a[3]) * math.cos(math.radians((a[2] + b[2]) / 2))
    return 6371000 * math.hypot(x, math.radians(b[2] - a[2]))


def compare(old, new, history=()):
    (mo, O), (mn, N) = old, new
    opened = [N[k] for k in N.keys() - O.keys()]
    closed = [O[k] for k in O.keys() - N.keys()]
    both = O.keys() & N.keys()
    recode = [k for k in both if O[k][1] != N[k][1]]
    moved = [k for k in both if (d := dist_m(O[k], N[k])) is not None and d > MOVE_M]
    # 번호 재발급: 상호 해시가 같고 50m 안인 폐업·개업 짝
    reissued = []
    by_hash = {}
    for r in closed:
        by_hash.setdefault(r[4], []).append(r)
    left_open = []
    for r in opened:
        hit = next((c for c in by_hash.get(r[4], []) if (d := dist_m(c, r)) is not None and d <= MOVE_M), None)
        if hit:
            reissued.append((hit[0], r[0]))
            by_hash[r[4]].remove(hit)
        else:
            left_open.append(r)
    left_closed = [c for v in by_hash.values() for c in v]
    co, cn = {r[1] for r in O.values()}, {r[1] for r in N.values()}
    warn = []
    if mo.get("codes_hash") != mn.get("codes_hash"):
        warn.append(f"업종 코드 목록이 바뀜: 새 코드 {len(cn - co)}개, 사라진 코드 {len(co - cn)}개 (분류 체계 변경 의심)")
    gone = [c for c in co - cn if sum(1 for r in O.values() if r[1] == c) >= 20]
    born = [c for c in cn - co if sum(1 for r in N.values() if r[1] == c) >= 20]
    if gone or born:
        warn.append(f"업종 코드가 통째로 생기거나 사라짐 (20곳 이상): 생김 {born}, 사라짐 {gone} → 자료 정비 의심")
    hist_o = [h["opened"] for h in history][-6:]
    hist_c = [h["closed"] for h in history][-6:]
    if len(hist_o) >= 6:
        mo_, mc_ = statistics.median(hist_o), statistics.median(hist_c)
        if mo_ and len(left_open) > 3 * mo_:
            warn.append(f"개업 후보 {len(left_open)}건이 직전 6개월 중앙값({mo_})의 3배 초과 → 자료 정비 의심, 이번 달 통계 제외")
        if mc_ and len(left_closed) > 3 * mc_:
            warn.append(f"폐업 후보 {len(left_closed)}건이 직전 6개월 중앙값({mc_})의 3배 초과 → 자료 정비 의심, 이번 달 통계 제외")
    else:
        warn.append(f"비교 이력 {len(hist_o)}개월 (6개월 미만): 급증 판정 못 함")
    return {"from": mo.get("got"), "to": mn.get("got"), "old": len(O), "new": len(N),
            "opened": len(left_open), "closed": len(left_closed), "recode": len(recode), "moved": len(moved),
            "reissued": len(reissued), "warnings": warn, "usable": not any("정비 의심" in w or "체계 변경" in w for w in warn)}


if __name__ == "__main__":
    a, b = sys.argv[1], sys.argv[2]
    hist = [json.load(open(p)) for p in sys.argv[3:]]
    print(json.dumps(compare(load(a), load(b), hist), ensure_ascii=False, indent=1))
