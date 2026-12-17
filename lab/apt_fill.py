"""아파트 단지 세대수 보완 실험 (사이트에 쓰이지 않음, fit.json은 바꾸지 않음)
  python lab/apt_fill.py   → lab/out/apt-fill-청주.json, lab/out/apt-fill-충주.json

원칙: 이름이 비슷하다는 것만으로 붙이지 않는다. 필지(좌표)가 같고, 그 필지에 후보가 하나뿐이거나
      단지 번호(1단지·2단지·1차·2차)가 서로 하나씩 맞을 때만 붙인다. 못 정하면 비워 둔다(추정하지 않음).
자료: fit.json(현재 단지 목록), kapt.json(K-apt 단지 목록·세대수), aging.json complexes(건축물대장 20세대 이상 단지),
      parcels.json(필지 좌표)
"""
import json
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "lab", "out")


def xy(v):
    return (round(v[0], 6), round(v[1], 6))


def digits(name):
    n = re.sub(r"\(.*?\)", "", name or "")
    return frozenset(re.findall(r"\d+", n))


def core(name):
    n = re.sub(r"\(.*?\)|아파트|단지|\s|[^\w]", "", name or "")
    return re.sub(r"\d+|차$", "", n)


def kapt_points(K, par):
    out = defaultdict(list)
    for code, (nm, bjd, addr, hh, ud) in K.items():
        mm = re.search(r"\s(산\s?)?(\d+)(?:-(\d+))?(?:\s|$)", addr or "")
        if re.fullmatch(r"\d{10}", bjd or "") and mm:
            pnu = f"{bjd}{'2' if mm.group(1) else '1'}{int(mm.group(2)):04d}{int(mm.group(3) or 0):04d}"
            v = par.get(pnu)
            if v:
                out[xy(v)].append({"name": nm, "hh": hh, "src": "K-apt", "code": code})
    return out


def match_group(apts, cands):
    """같은 필지의 단지들(apts)과 후보(cands)를 하나씩 맞춤. 못 맞추면 None"""
    res = {}
    if len(apts) == 1 and len(cands) == 1:
        return {apts[0]: cands[0]}
    left_a, left_c = list(apts), list(cands)
    for a in list(left_a):   # 단지 번호가 같은 후보가 딱 하나면 짝
        hit = [c for c in left_c if digits(c["name"]) == digits(a) and digits(a)]
        if len(hit) == 1:
            res[a] = hit[0]
            left_a.remove(a)
            left_c.remove(hit[0])
    for a in list(left_a):   # 이름 핵심이 같은 후보가 딱 하나면 짝 (예: 대원 ↔ 분평대원)
        hit = [c for c in left_c if core(a) and (core(a) in core(c["name"]) or core(c["name"]) in core(a)) and not digits(c["name"]) - digits(a)]
        if len(hit) == 1:
            res[a] = hit[0]
            left_a.remove(a)
            left_c.remove(hit[0])
    if len(left_a) == 1 and len(left_c) == 1 and res:   # 남은 하나끼리 (다른 짝이 이미 정해졌을 때만)
        res[left_a[0]] = left_c[0]
    return res


def run(city, d):
    P = lambda n: os.path.join(HERE, d, n)
    fit = json.load(open(P("fit.json")))
    F = fit["meta"]["aptFields"]
    ih, iy = F.index("households"), F.index("year")
    A = fit["apts"]
    par = json.load(open(P("parcels.json")))["parcels"]
    K = json.load(open(P("kapt.json")))["apts"]
    AG = json.load(open(P("aging.json")))["complexes"]
    kxy = kapt_points(K, par)
    axy = defaultdict(list)
    for x in AG:
        v = par.get(x["pnu"])
        if v:
            axy[xy(v)].append({"name": x["name"], "hh": x["hh"], "src": "건축물대장", "y": x["y"], "lots": x.get("lots")})
    groups = defaultdict(list)
    for a in A:
        groups[(round(a[4], 6), round(a[5], 6))].append(a)
    rows, notes = [], []
    for g, aa in groups.items():
        names = [a[1] for a in aa]
        km = match_group(names, kxy.get(g, []))
        # 건축물대장 단지 기록은 '같은 지번의 공동주택을 묶은 것'이라 한 필지에 단지가 여럿이면 합계일 수 있음 → 단지가 하나인 필지에서만 씀
        #  그 필지에 K-apt 단지가 둘 이상인데 이름으로 못 맞췄으면, 건축물대장 합계를 한 단지에 붙이지 않음
        am = match_group(names, axy.get(g, [])) if len(aa) == 1 and len(kxy.get(g, [])) <= 1 else {}
        for a in aa:
            cur = a[ih]
            new, src = None, None
            if a[1] in km:
                new, src = km[a[1]]["hh"], "K-apt"
            elif a[1] in am:
                new, src = am[a[1]]["hh"], "건축물대장"
            status = ("그대로" if new == cur else "고침") if cur is not None and new is not None else \
                     ("보완" if new is not None else ("기존값 유지(짝 미확정)" if cur is not None else "빈칸 유지"))
            if cur is not None and new is None and len(kxy.get(g, [])) > 1 and len(aa) == 1:
                status = "기존값 의심(필지에 K-apt 단지 여럿, 짝 미확정)"
            if len(aa) > 1 and cur is not None and new is None:
                status = "기존값 의심(같은 필지 다른 단지와 같은 값)" if sum(1 for b in aa if b[ih] == cur) > 1 else status
            rows.append({"name": a[1], "place": a[2], "year": a[iy], "now": cur, "new": new if new is not None else (cur if status.startswith("기존값 유지") else None),
                         "src": src, "status": status, "group": len(aa)})
        if len(aa) > 1:
            notes.append({"names": names, "kapt": kxy.get(g, []), "aging": axy.get(g, []),
                          "result": {r["name"]: [r["now"], r["new"], r["status"]] for r in rows[-len(aa):]}})
    n = len(rows)
    before = sum(1 for r in rows if r["now"] is not None)
    after = sum(1 for r in rows if r["new"] is not None)
    st = defaultdict(int)
    for r in rows:
        st[r["status"]] += 1
    out = {"city": city, "n": n, "before": before, "after": after, "status": dict(st), "groups": notes, "rows": rows}
    json.dump(out, open(os.path.join(OUT, f"apt-fill-{city}.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{city}: 세대수 있음 {before}/{n} ({before / n:.1%}) → {after}/{n} ({after / n:.1%}) | {dict(st)}")
    for nt in notes:
        print("   같은 필지:", nt["result"])
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    run("청주", "")
    run("충주", "chungju")
