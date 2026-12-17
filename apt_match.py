"""아파트 단지 ↔ K-apt·건축물대장 연결 규칙 (fit_build.py와 실험 코드가 같이 씀, 2026-12-17)

원칙: 이름이 비슷하다는 것만으로 붙이지 않는다.
  1) 필지(좌표)가 같아야 하고
  2) 그 필지의 후보가 하나뿐이거나, 단지 번호(1단지·2단지·1차·2차)가 하나씩 맞거나, 이름 핵심이 하나씩 맞을 때만 붙인다.
  3) 건축물대장 단지 기록은 '같은 지번의 공동주택을 묶은 합계'라서, 그 필지에 실거래 단지가 하나이고
     K-apt 단지도 하나 이하일 때만 쓴다 (합계를 여러 단지에 반복해서 주지 않음).
  못 정하면 비워 둔다(추정하지 않음).
"""
import re
from collections import defaultdict


def xy(v):
    return (round(v[0], 6), round(v[1], 6))


def digits(name):
    return frozenset(re.findall(r"\d+", re.sub(r"\(.*?\)", "", name or "")))


def core(name):
    n = re.sub(r"\(.*?\)|아파트|단지|\s|[^\w]", "", name or "")
    return re.sub(r"\d+|차$", "", n)


def kapt_pnu(bjd, addr):
    mm = re.search(r"\s(산\s?)?(\d+)(?:-(\d+))?(?:\s|$)", addr or "")
    if re.fullmatch(r"\d{10}", bjd or "") and mm:
        return f"{bjd}{'2' if mm.group(1) else '1'}{int(mm.group(2)):04d}{int(mm.group(3) or 0):04d}"
    return None


def match_group(names, cands):
    """같은 필지의 단지 이름들과 후보(dict, 'name' 필수)를 하나씩 맞춤 → {이름: 후보}"""
    if len(names) == 1 and len(cands) == 1:
        return {names[0]: cands[0]}
    res, left_a, left_c = {}, list(names), list(cands)
    for a in list(left_a):
        hit = [c for c in left_c if digits(a) and digits(c["name"]) == digits(a)]
        if len(hit) == 1:
            res[a] = hit[0]; left_a.remove(a); left_c.remove(hit[0])
    for a in list(left_a):
        hit = [c for c in left_c if core(a) and (core(a) in core(c["name"]) or core(c["name"]) in core(a))
               and not digits(c["name"]) - digits(a)]
        if len(hit) == 1:
            res[a] = hit[0]; left_a.remove(a); left_c.remove(hit[0])
    if len(left_a) == 1 and len(left_c) == 1 and res:
        res[left_a[0]] = left_c[0]
    return res


def link(groups, kxy, axy):
    """groups: {좌표: [단지 이름]}, kxy/axy: {좌표: [K-apt 후보]}/{좌표: [건축물대장 후보]}
    → {(좌표, 이름): {"k": K-apt 후보 또는 None, "a": 건축물대장 후보 또는 None, "note": 상태}}"""
    out = {}
    for g, names in groups.items():
        kc, ac = kxy.get(g, []), axy.get(g, [])
        km = match_group(names, kc) if kc else {}
        am = match_group(names, ac) if (len(names) == 1 and len(kc) <= 1 and ac) else {}
        for n in names:
            k, a = km.get(n), am.get(n)
            if k or a:
                note = "연결"
            elif len(names) > 1:
                note = "같은 필지 여러 단지 — 짝 미확정"
            elif len(kc) > 1:
                note = "필지에 K-apt 단지 여럿 — 짝 미확정"
            else:
                note = "연결 자료 없음"
            out[(g, n)] = {"k": k, "a": a, "note": note}
    return out
