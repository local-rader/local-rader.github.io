"""위치 자동 검증 (2026-12-31) — 아파트·동네 대표점이 엉뚱한 동네에 놓이면 새 점수를 올리지 않게 막는다
  python location_check.py         # 점수 전체 (매월 6일 생활시설 갱신 작업)
  python location_check.py fit     # 맞춤 추천 단지 위치만 (매일)
하나라도 어긋나면 이유를 적고 종료 코드 1. 작업 파일이 이전 점수 파일로 되돌리고 이슈로 알린다.

  1 단지    위치를 정한 아파트 단지가 모두 자기 법정동·읍면 경계 안
  2 확보율  아파트 세대의 90% 이상을 필지 좌표로 찾음, 대표점에 남은 세대 10% 이하 (필지 자료가 빠지거나 규칙이 되돌아가면 걸림)
  3 대표점  법정동·리 대표점이 경계 안, 집이 있는데 대표점이 없는 곳 없음 (aging.json도 같이)
  4 거주지  생활권 계산이 실제로 쓴 주민 위치가 모두 자기 동네 안, 동네마다 세대 합계가 건축물대장과 같음 (다른 동네 단지가 섞이거나 빠지지 않음)
  5 점수    점수 파일의 버스 노선 수를 여기서 따로 다시 재서 비교 (점수 파일이 다른 위치로 계산됐으면 걸림)
  6 추천    맞춤 추천·단지 좌표 파일의 단지가 모두 자기 법정동·읍면 안
"""
import contextlib
import io
import json
import os
import re
import sys

import apt_where

HERE = os.path.dirname(os.path.abspath(__file__))
CITIES = {"청주": "", "충주": "chungju"}
MIN_PARCEL, MAX_REP = 0.90, 0.10
FAIL, INFO = [], []


def load(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f:
        return json.load(f)


def bad(what, rows):
    if rows:
        FAIL.append(f"{what}: {len(rows)}건 — {rows[:5]}")


def check_fit(B):
    for city, d in CITIES.items():
        F = load(d, "fit.json")
        gu = {u["n"]: u["g"] for u in F["units"]}
        bad(f"{city} 맞춤 추천 단지가 자기 동네 밖", [f"{a[2]} {a[1]}" for a in F["apts"] if not B.ok(gu.get(a[0]), a[2], (a[4], a[5]))])
        ap = load(d, "apts.json")["apts"]
        bad(f"{city} 단지 좌표(apts.json)가 자기 동네 밖", [k for k, v in ap.items() if not B.ok(k.split("|")[0], k.split("|")[1], v)])
        INFO.append(f"{city} 맞춤 추천 단지 {len(F['apts'])}곳, 단지 좌표 {len(ap)}곳 확인")


def check_all(B):
    LOC = apt_where.Locator()
    for city, d in CITIES.items():
        A = load(d, "aging.json")
        rows = LOC.locate_all(A["complexes"])
        hh = {m: sum(c["hh"] for c, _, h in rows if h == m) for m in apt_where.METHODS}
        tot = sum(hh.values()) or 1
        INFO.append(f"{city} 단지 {len(rows)}곳 {tot:,}세대: " + ", ".join(f"{m} {v / tot:.1%}" for m, v in hh.items()))
        bad(f"{city} 단지 위치가 자기 법정동·읍면 밖", [f"{c['place']} {c['name']}" for c, pt, _ in rows if pt and not B.ok(c["gu"], c["place"], pt)])
        if hh["필지"] / tot < MIN_PARCEL:
            FAIL.append(f"{city} 필지 좌표로 찾은 세대 {hh['필지'] / tot:.1%} < {MIN_PARCEL:.0%}")
        if hh["대표점"] / tot > MAX_REP:
            FAIL.append(f"{city} 대표점에 남은 세대 {hh['대표점'] / tot:.1%} > {MAX_REP:.0%}")
        reps = [(p, LOC.rep(p.get("code"), p["gu"], p["place"])[0]) for p in A["places"]]
        bad(f"{city} 대표점이 경계 밖", [p["place"] for p, at in reps if at and not B.ok(p["gu"], p["place"], at)])
        bad(f"{city} 집이 있는데 대표점이 없음", [p["place"] for p, at in reps if not at and sum((p["y"].get("house") or {}).values())])
        bad(f"{city} aging.json 대표점이 경계 밖", [p["place"] for p in A["places"] if p.get("at") and not B.ok(p["gu"], p["place"], p["at"])])
    if LOC.bad:
        INFO.append(f"경계 밖 좌표라 쓰지 않은 필지 {len(LOC.bad)}곳: {LOC.bad[:5]}")

    # 생활권 계산이 실제로 쓴 주민 위치
    import life
    keep = os.environ.get("LIFE_UNIT")
    os.environ["LIFE_UNIT"] = "bj"
    tmp = os.path.join("/tmp", "_location_check_life.json")
    with contextlib.redirect_stdout(io.StringIO()):
        ctx = life.build(tuple(CITIES), tmp)
    if keep is None:
        os.environ.pop("LIFE_UNIT")
    else:
        os.environ["LIFE_UNIT"] = keep
    U = {u["name"]: u for u in ctx["units"]}
    poly = {n: [B.by_name.get((u["gu"], m)) for m in (u.get("members") or [n])] for n, u in U.items()}
    H = {}
    out = []
    for nm, la, lo, w in ctx["homes"]:
        H.setdefault(nm, []).append((la, lo, w))
        if not any(B.inside(p, (la, lo)) for p in poly[nm]):
            out.append(f"{nm} ({la:.5f},{lo:.5f}) {w}세대")
    bad("계산에 쓴 주민 위치가 자기 동네 밖", out)
    # 동네별 세대 합계 = 그 동네 법정동·읍면의 건축물대장 세대 합계 (다른 동네 단지가 섞이거나 빠지면 걸림)
    owner = {(u["gu"], m): n for n, u in U.items() for m in (u.get("members") or [n])}
    exp, npl = {}, {}
    for d in CITIES.values():
        A = load(d, "aging.json")
        for p in A["places"]:
            n = owner.get((p["gu"], B.base(p["place"])))
            exp[n] = exp.get(n, 0) + sum((p["y"].get("house") or {}).values())
            npl[n] = npl.get(n, 0) + 1
        for c in A["complexes"]:
            n = owner.get((c["gu"], B.base(c["place"])))
            exp[n] = exp.get(n, 0) + (c.get("hh") or 0)
    want = sum(exp.values())
    bad("동네별 세대 합계가 건축물대장과 다름(다른 동네 단지가 섞였거나 빠짐)",
        [f"{n} 계산 {sum(w for *_, w in H.get(n, [])):,} / 대장 {e:,}" for n, e in exp.items() if not e <= sum(w for *_, w in H.get(n, [])) <= e + npl.get(n, 0)])
    got, slack = sum(w for hs in H.values() for *_, w in hs), sum(len(load(d, "aging.json")["places"]) for d in CITIES.values())
    INFO.append(f"주민 위치 {sum(map(len, H.values())):,}점, 세대 {got:,} (원자료 {want:,}, 빈 대표점은 1세대로 셈)")
    if not want <= got <= want + slack:
        FAIL.append(f"세대 합계가 원자료와 다름: 계산 {got:,} / 원자료 {want:,}")

    # 점수 파일이 이 위치로 계산됐는지: 버스 노선 수를 따로 잼
    S = {u["name"]: u for u in load("livable-score-bj.json")["units"]}
    if set(S) != set(U):
        FAIL.append("점수 파일의 동네 목록이 다름")
    R = {}
    for city, d in CITIES.items():
        r = load(d, "livable.json").get("routes") or {}
        nm = [re.sub(r"\(.*?\)$", "", x).strip() for x in r.get("routes", [])]
        R[city] = [(la, lo, {nm[i] for i in ix}) for _, la, lo, ix in r.get("rows", []) if isinstance(ix, list)]
    diff = []
    for n, hs in H.items():
        stops = R["충주" if U[n]["gu"] == "충주시" else "청주"]
        if not stops or n not in S:
            continue
        s = 0
        for la, lo, w in hs:
            seen = set()
            for a, b, ix in stops:
                if abs(a - la) < 0.006 and abs(b - lo) < 0.007 and apt_where.km((la, lo), (a, b)) <= 0.5:
                    seen |= ix
            s += w * len(seen)
        v = s / sum(w for *_, w in hs)
        if abs(v - (S[n]["v"].get("bus") or 0)) > 0.02:
            diff.append(f"{n} 점수 파일 {S[n]['v'].get('bus')} / 다시 잼 {v:.4f}")
    bad("점수 파일의 버스 노선 수가 다시 잰 값과 다름", diff)
    INFO.append(f"버스 노선 수 {len(H)}곳 다시 재서 비교")


def main():
    B = apt_where.Bounds()
    if sys.argv[1:] != ["fit"]:
        check_all(B)
    check_fit(B)
    print("\n".join(INFO))
    print("위치 검증 " + ("실패\n- " + "\n- ".join(FAIL) if FAIL else "통과"))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
