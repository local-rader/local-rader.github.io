"""상가 월별 스냅샷 검증·비교 (자료 전용 브랜치 data-stores 안에서 실행)
  python stores_validate.py <새 스냅샷.json.gz> <data-stores 폴더> <YYYY-MM>
- 직전 달 스냅샷과 건수를 비교: 전체 5% 넘게 줄거나, 시군구 하나가 10% 넘게 줄면 '의심'으로 보고
  stores/YYYY-MM.suspect.json.gz 로 따로 저장(정상 스냅샷을 덮어쓰지 않음). 종료 코드 0.
- 정상이면 stores/YYYY-MM.json.gz 로 저장하고, 직전 달과 비교한 결과를 stores/diff-YYYY-MM.json 에 남김(stores_diff.py 규칙).
- API에서 점포가 생기거나 사라진 것만으로 실제 개업·폐업을 확정하지 않는다(후보로만 기록).
"""
import glob, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stores_diff as D  # noqa: E402


def main():
    new, root, ym = sys.argv[1], sys.argv[2], sys.argv[3]
    sd = os.path.join(root, "stores")
    os.makedirs(sd, exist_ok=True)
    prev = sorted(p for p in glob.glob(os.path.join(sd, "*.json.gz")) if re.fullmatch(r"\d{4}-\d{2}\.json\.gz", os.path.basename(p)) and not os.path.basename(p).startswith(ym))
    mn, N = D.load(new)
    verdict, why = "ok", []
    notes = []
    # 수집 실패: 비었거나 너무 적음
    if len(N) < 1000:
        verdict = "suspect"; why.append(f"건수 {len(N)} — 수집 실패로 보임")
    # 중복 수집: 같은 점포 번호가 두 번 이상
    import gzip
    raw_n = len(json.load(gzip.open(new, "rt", encoding="utf-8"))["rows"])
    if raw_n != len(N):
        notes.append(f"같은 점포 번호 {raw_n - len(N)}건 중복 — 하나로 셈")
    # 같은 달을 이미 정상 저장했으면 덮어쓰지 않고 다시 받은 것으로만 기록
    if os.path.exists(os.path.join(sd, f"{ym}.json.gz")):
        notes.append(f"{ym} 정상 스냅샷이 이미 있음 — 새 파일은 {ym}.rerun.json.gz 로 보관")
    if prev:
        mo, O = D.load(prev[-1])
        if len(N) < 0.95 * len(O):
            verdict = "suspect"; why.append(f"전체 {len(O)} → {len(N)} (5% 넘게 줄어듦)")
        for sg, n in (mn.get("by_sgg") or {}).items():
            o = (mo.get("by_sgg") or {}).get(sg)
            if o and n < 0.9 * o:
                verdict = "suspect"; why.append(f"{sg} {o} → {n} (10% 넘게 줄어듦)")
    if prev:
        # 업종 분류 변경: 직전 달에 없던 업종 코드가 많이 생기거나 있던 코드가 많이 사라짐(분류 체계 개편 의심)
        oc = {v[1] for v in D.load(prev[-1])[1].values()}
        nc = {v[1] for v in N.values()}
        if oc and nc:
            gone, new_ = oc - nc, nc - oc
            if len(gone) + len(new_) > 0.1 * len(oc):
                verdict = "suspect"; why.append(f"업종 코드 변화 큼(사라짐 {len(gone)}, 새로 생김 {len(new_)}) — 분류 체계 변경 의심")
            elif gone or new_:
                notes.append(f"업종 코드 변화: 사라짐 {sorted(gone)[:5]}, 새로 {sorted(new_)[:5]}")
    name = f"{ym}.json.gz" if verdict == "ok" else f"{ym}.suspect.json.gz"
    if verdict == "ok" and os.path.exists(os.path.join(sd, name)):
        name = f"{ym}.rerun.json.gz"
    shutil.copy(new, os.path.join(sd, name))
    rep = {"ym": ym, "verdict": verdict, "why": why, "notes": notes, "saved_as": name, "count": len(N)}
    if prev and verdict == "ok" and not name.endswith(".rerun.json.gz"):
        hist = []
        for p in sorted(glob.glob(os.path.join(sd, "diff-*.json")))[-6:]:
            try:
                hist.append(json.load(open(p)))
            except ValueError:
                pass
        rep["diff"] = D.compare(D.load(prev[-1]), (mn, N), hist)
        json.dump(rep["diff"], open(os.path.join(sd, f"diff-{ym}.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False))


if __name__ == "__main__":
    main()
