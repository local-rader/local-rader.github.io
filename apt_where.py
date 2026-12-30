"""아파트 단지·동네 대표점의 위치를 정하는 공통 규칙 (2026-12-31)
생활권(life.py), 살기 좋은 동네 지수(livable_score.py), 동네 페이지, 자동 검증(location_check.py)이 모두 이 파일만 쓴다.

왜 만들었나: 전에는 오픈스트리트맵 이름이 '일부만 같아도' 같은 단지로 보고 위치를 잡아(예: 수곡동 삼일아파트 → 석교동),
지명 점 '문화동'까지 단지 이름과 맞춰지는 바람에 많은 세대가 다른 동네에 놓였다.

단지 위치 (위에서부터 먼저 되는 것 하나. 어느 방법이든 '자기 법정동·읍면 경계 안'이 아니면 버린다)
  필지    건축물대장 지번(pnu)의 필지 중심 (parcels.json)
  실거래  같은 법정동·리에서 이름이 똑같은 실거래·K-apt 단지의 필지 중심 (apts.json). 그 이름이 그 동네에 하나뿐일 때만
  지도    오픈스트리트맵 아파트 중 이름이 똑같은 것. 그 이름이 그 동네에 하나뿐이고, 점들이 300m 안에 모여 있고,
          동네 대표점에서 1.5㎞ 안일 때만 (지명 점은 쓰지 않음)
  본번    같은 본번(예: 248-1과 248-10) 필지들의 가운데. 300m 안에 모여 있을 때만
  대표점  위 방법이 다 안 되면 법정동·리 대표점 (단지 이름만으로 위치를 확정하지 않는다)

동네 대표점: 그 법정동·리에 있는 필지들의 평균. 경계 밖 좌표의 필지는 빼고, 평균이 경계 밖이면 평균에서 가장 가까운 필지로 한다.
  필지가 하나도 없으면 같은 법정동·읍면 경계 안의 같은 이름 마을 점 → 그것도 없으면 그 법정동·읍면 필지의 평균.
"""
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CITY_DIRS = {"청주": "", "충주": "chungju"}
KX, KY = 111.32 * math.cos(math.radians(36.75)), 110.57
SPREAD, REP_MAX = 0.3, 1.5          # ㎞
METHODS = ("필지", "실거래", "지도", "본번", "대표점")
VILLAGE = ("village", "hamlet", "quarter", "neighbourhood", "suburb", "town")


def _load(path, default):
    try:
        with open(os.path.join(HERE, path), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def km(a, b):
    return math.hypot((a[1] - b[1]) * KX, (a[0] - b[0]) * KY)


def norm(x):
    """단지 이름 비교용. 숫자(차수·단지 번호)는 남긴다"""
    x = re.sub(r"\(주\)", "", x or "")
    x = re.sub(r"\(\s*(\d+)\s*\)", r"\1", x)
    x = re.sub(r"\(.*?\)", "", x)
    x = re.sub(r"\d+\s*동$", "", x.strip())
    x = re.sub(r"(아파트|APT|apt|단지|[^\w])", "", x)
    return re.sub(r"(청주|충주|충북|흥덕|상당|서원|청원)", "", x).lower()


def _in_ring(x, y, ring):
    c, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


class Bounds:
    """법정동·읍면 경계 (bjdong-bounds.json)"""

    def __init__(self):
        self.by_name, self.by_code = {}, {}
        for u in _load("bjdong-bounds.json", {"units": []})["units"]:
            xs = [p[0] for q in u["polys"] for p in q[0]]
            ys = [p[1] for q in u["polys"] for p in q[0]]
            u["bb"] = (min(xs), min(ys), max(xs), max(ys))
            self.by_name[(u["gu"], u["name"])] = u
            self.by_code[u["code"]] = u
        if not self.by_name:
            raise SystemExit("bjdong-bounds.json이 없어 아파트 위치를 검증할 수 없습니다.")

    @staticmethod
    def base(place):
        return re.sub(r"\(충주\)$", "", (place or "").strip()).split(" ")[0]

    def unit(self, gu, place):
        return self.by_name.get((gu, self.base(place)))

    @staticmethod
    def inside(u, pt):
        if not u or not pt:
            return False
        la, lo = pt[0], pt[1]
        b = u["bb"]
        return b[0] <= lo <= b[2] and b[1] <= la <= b[3] and any(
            _in_ring(lo, la, p[0]) and not any(_in_ring(lo, la, h) for h in p[1:]) for p in u["polys"])

    def ok(self, gu, place, pt):
        return self.inside(self.unit(gu, place), pt)


def good_parcels(parcels, B):
    """(자기 법정동 경계 안의 필지, 버린 필지번호). 좌표가 엉뚱하게 받아진 필지가 드물게 있다"""
    good, bad = {}, []
    for k, v in (parcels or {}).items():
        if not v or not v[0] or not v[1]:
            continue
        if B.inside(B.by_code.get(k[:8]), v):
            good[k] = (v[0], v[1])
        elif k[:8] in B.by_code:
            bad.append(k)
    return good, bad


def _mean(q):
    return (sum(x[0] for x in q) / len(q), sum(x[1] for x in q) / len(q))


def rep_from_parcels(pts, unit, B):
    """필지 평균. 평균이 경계 밖이면 평균에서 가장 가까운 필지"""
    if not pts:
        return None
    m = _mean(pts)
    if unit is not None and not B.inside(unit, m):
        m = min(pts, key=lambda q: km(q, m))
    return (round(m[0], 5), round(m[1], 5))


class Locator:
    def __init__(self, cities=("청주", "충주")):
        self.B = Bounds()
        self.par, self.bad = {}, []
        self.osm, self.vil, self.deal = {}, {}, {}
        for c in cities:
            d = CITY_DIRS[c]
            g, bad = good_parcels(_load(os.path.join(d, "parcels.json"), {}).get("parcels"), self.B)
            self.par.update(g)
            self.bad += bad
            for nm, typ, la, lo in _load(os.path.join(d, "newdata.json"), {}).get("apts", []):
                if typ in ("apartments", "residential"):
                    k = norm(nm)
                    if len(k) >= 2:
                        self.osm.setdefault(k, []).append((la, lo))
                elif typ in VILLAGE:
                    self.vil.setdefault(nm, []).append((la, lo))
            for key, v in _load(os.path.join(d, "apts.json"), {}).get("apts", {}).items():
                gu, place, nm = key.split("|", 2)
                k = norm(nm)
                if len(k) >= 2:
                    self.deal.setdefault((gu, place, k), set()).add((v[0], v[1]))
        self.by10, self.by8, self.lot = {}, {}, {}
        for k, v in self.par.items():
            self.by10.setdefault(k[:10], []).append(v)
            self.by8.setdefault(k[:8], []).append(v)
            self.lot.setdefault(k[:15], []).append((k, v))
        self._rep = {}

    # ---- 동네 대표점
    def rep(self, code, gu, place):
        """(좌표, 방법) — 방법: 필지 / 마을점 / 읍면동 평균 / 없음"""
        key = (str(code or ""), gu, place)
        if key not in self._rep:
            u = self.B.unit(gu, place)
            r, how = rep_from_parcels(self.by10.get(key[0]), u, self.B), "필지"
            if not r:
                nm = place.replace("(충주)", "").split(" ")[-1]
                q = [x for x in self.vil.get(nm, []) if self.B.inside(u, x)]
                r, how = (q[0], "마을점") if q else (None, "없음")
            if not r and u:
                r, how = rep_from_parcels(self.by8.get(u["code"]), u, self.B), "읍면동 평균"
                how = how if r else "없음"
            self._rep[key] = (r, how)
        return self._rep[key]

    # ---- 단지
    def _spread_ok(self, q):
        return max(km(a, b) for a in q for b in q) <= SPREAD

    def locate(self, c, same_name=1, skip_own=False):
        """건축물대장 단지 c → (좌표 또는 None, 방법). same_name: 같은 동네에서 이름이 같은 단지 수.
        skip_own=True: 자기 필지를 모르는 척하고 찾는다(대체 방법의 오차 시험용)"""
        pnu, gu, place = str(c.get("pnu") or ""), c.get("gu"), (c.get("place") or "").replace("(충주)", "")
        u = self.B.unit(gu, place)
        own = self.par.get(pnu)
        if own and not skip_own and self.B.inside(u, own):
            return own, "필지"
        k = norm(c.get("name"))
        if len(k) >= 2 and same_name == 1:
            q = self.deal.get((gu, place, k)) or ()
            q = [x for x in q if self.B.inside(u, x) and not (skip_own and own and km(x, own) < 0.001)]
            if len(q) == 1:
                return q[0], "실거래"
            rep = self.rep(pnu[:10], gu, place)[0]
            q = [x for x in self.osm.get(k, []) if self.B.inside(u, x)]
            if q and self._spread_ok(q):
                m = _mean(q)
                if self.B.inside(u, m) and (not rep or km(m, rep) <= REP_MAX):
                    return m, "지도"
        q = [v for kk, v in self.lot.get(pnu[:15], []) if kk != pnu] if len(pnu) == 19 else []
        if q and self._spread_ok(q):
            m = _mean(q)
            if self.B.inside(u, m):
                return m, "본번"
        return None, "대표점"

    def locate_all(self, complexes):
        """[(단지, 좌표 또는 None, 방법)] — 세대수가 있는 단지만"""
        cnt = {}
        for c in complexes:
            k = (c.get("gu"), c.get("place"), norm(c.get("name")))
            cnt[k] = cnt.get(k, 0) + 1
        return [(c,) + self.locate(c, cnt[(c.get("gu"), c.get("place"), norm(c.get("name")))]) for c in complexes if c.get("hh")]

    def by_address(self, gu, place, name):
        """주소 속 아파트 이름(학원 주소 등) → 같은 법정동 안에서 이름이 똑같고 하나뿐인 단지의 필지 좌표"""
        k = norm(name)
        q = [x for x in (self.deal.get((gu, place, k)) or ()) if self.B.ok(gu, place, x)] if len(k) >= 2 else []
        if len(q) == 1:
            return q[0]
        q = [x for x in self.osm.get(k, []) if self.B.ok(gu, place, x)] if len(k) >= 2 else []
        return _mean(q) if q and self._spread_ok(q) and self.B.ok(gu, place, _mean(q)) else None
