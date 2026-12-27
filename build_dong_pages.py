"""동네별 고유 페이지 (법정동 분석권역 84곳) → 동네/<시>-<구>-<동네>/index.html, 동네/index.html, 동네/산정-방법/index.html, sitemap.xml
  python build_dong_pages.py

- 점수는 사이트가 지금 쓰는 파일(livable-score-bj.json, life-all-bj.json)을 그대로 읽는다 → 운영 중인 지수와 늘 같다.
- 인구는 growth.json(pop_growth.py), 아파트는 fit.json, 상가는 stores-points.json(집에서 직선 1㎞, 세대 가중).
- 문장은 규칙으로 만든다(AI 아님). '유망·오를·투자' 같은 말은 쓰지 않는다. 지번은 쓰지 않는다.
- 청주·충주 같은 이름(문화동 등)은 주소에 시·구를 넣어 구분한다.
"""
import html
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SITE = "https://turnoko.kr"
ROOT = "동네"
KST = timezone(timedelta(hours=9))
E = html.escape
EDITION = 4
AX_ORDER = ["생활 편의", "주거", "환경", "활력", "교통", "교육"]
AX_DESC = {"생활 편의": "마트·병원·약국·도서관 같은 생활시설을 가까이 쓸 수 있는 정도", "주거": "집의 연식과 주거 여건",
           "환경": "공원 면적과 큰 공원까지 거리", "활력": "최근 인구 증감과 아이·청년 비율", "교통": "버스 노선과 KTX·고속도로 접근",
           "교육": "학원·교습소와 학교까지 거리(통학 접근성, 배정 가능성 아님)"}
GROUP = {"음식": "음식점·카페", "소매": "소매·마트", "수리·개인": "미용·세탁·수리", "교육": "학원·교육", "보건의료": "병원·약국",
         "과학·기술": "전문 서비스", "부동산": "부동산", "숙박": "숙박", "예술·스포츠": "운동·여가", "시설관리·임대": "시설관리·임대"}


def load(p, d=None):
    try:
        return json.load(open(os.path.join(HERE, p), encoding="utf-8"))
    except (OSError, ValueError):
        return d


def slug(city, gu, name):
    name = re.sub(r"\(충주\)$", "", name)   # 충주 동네 이름에 붙인 구분 표시는 주소 앞 '충주'로 충분
    n = re.sub(r"\((.*?)\)", r"-\1", name).replace("·", "-").replace(" ", "-").strip("-")
    parts = [city] + ([gu] if gu and gu != "충주시" else []) + [n]
    return "-".join(parts)


def pct_txt(g):
    return f"{g * 100:+.1f}%" if g is not None else "자료 없음"


def won(v):
    return f"{v / 10000:.1f}억 원" if v >= 10000 else f"{v:,}만 원"


def homes_bj():
    """법정동 모드 주민 위치(세대 가중) — 생활권 계산과 같은 위치. 사이트 파일은 건드리지 않음"""
    import life
    os.environ["LIFE_UNIT"] = "bj"
    keep = {f: open(os.path.join(HERE, f), "rb").read() for f in ("life-all-bj.json",) if os.path.exists(os.path.join(HERE, f))}
    try:
        ctx = life.build(("청주", "충주"), "/tmp/_life_pages.json")
    finally:
        for f, b in keep.items():
            open(os.path.join(HERE, f), "wb").write(b)
    out = {}
    for nm, la, lo, w in ctx["homes"]:
        out.setdefault(nm, []).append((la, lo, w))
    return out


def shop_stats(homes):
    import shop_score
    SP = load("stores-points.json", {"points": []})["points"]
    cats = load("stores-count.json", {"cats": []})["cats"]
    if not SP:
        return {}
    ci = {c: i for i, c in enumerate(cats)}
    ess = {name: {ci[c] for c in cs if c in ci} for name, cs in shop_score.ESSENTIAL.items()}
    big = [c.split("|")[0] for c in cats]
    KX, KY = 111.32 * math.cos(math.radians(36.75)), 110.57
    grid = {}
    for c, la, lo in SP:
        grid.setdefault((int(lo * KX), int(la * KY)), []).append((lo * KX, la * KY, c))
    out = {}
    for nm, hs in homes.items():
        tot_w = sum(h[2] for h in hs) or 1
        n_w, grp, ess_w = 0.0, {}, {k: 0.0 for k in ess}
        for la, lo, w in hs:
            x0, y0 = lo * KX, la * KY
            near = [c for dx in (-1, 0, 1) for dy in (-1, 0, 1) for x, y, c in grid.get((int(x0) + dx, int(y0) + dy), ())
                    if (x - x0) ** 2 + (y - y0) ** 2 <= 1.0]
            n_w += w * len(near)
            have = set(near)
            for c in near:
                g = GROUP.get(big[c], "기타")
                grp[g] = grp.get(g, 0) + w
            for k, s in ess.items():
                if s & have:
                    ess_w[k] += w
        out[nm] = {"n": round(n_w / tot_w), "groups": sorted(((g, round(v / tot_w)) for g, v in grp.items()), key=lambda x: -x[1])[:6],
                   "ess": {k: round(v / tot_w * 100) for k, v in ess_w.items()}}
    return out


CSS = """:root{--bg:#F5F8FC;--panel:#fff;--navy:#142C49;--ink:#142C49;--ink2:#4A617B;--ink3:#566C84;--rule:#E3EAF2;--accent:#155CDB;--soft:#E7F0FE;--sky:#4C8DF0}
@media (prefers-color-scheme:dark){:root{--bg:#0D1724;--panel:#152233;--navy:#EAF1F9;--ink:#EAF1F9;--ink2:#B4C3D4;--ink3:#93A5B9;--rule:#24374D;--accent:#83B1FF;--soft:#1B3354}.cta:not(.ghost){color:#07172C!important}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "IBM Plex Sans KR",system-ui,-apple-system,"Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
a{color:var(--accent)}a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
header{display:flex;align-items:center;gap:8px;padding:6px 20px;position:sticky;top:0;background:var(--bg);z-index:2}
header a.brand{display:flex;align-items:center;gap:8px;min-height:44px;color:var(--navy);font-size:19px;font-weight:700;letter-spacing:-.02em;text-decoration:none}header img{width:30px;height:30px}
main{max-width:760px;margin:0 auto;padding:12px 20px 48px}nav.crumb{font-size:13px;color:var(--ink3);margin-bottom:6px}nav.crumb a{color:var(--ink3)}
h1{font-size:25px;margin:0 0 4px;color:var(--navy);line-height:1.35;letter-spacing:-.02em}.sub{color:var(--ink2);margin:0 0 16px}
h2{font-size:18px;margin:28px 0 10px;color:var(--navy);letter-spacing:-.02em}section.card{background:var(--panel);border-radius:16px;padding:18px 16px;margin:12px 0}
.big{display:flex;gap:16px;flex-wrap:wrap}.big div{flex:1 1 140px}.big b{display:block;font-size:30px;color:var(--accent);line-height:1.25;letter-spacing:-.02em}.big span{font-size:13px;color:var(--ink3)}
.bars{display:grid;gap:12px}.bar{display:grid;grid-template-columns:72px 1fr 36px;gap:10px;align-items:center;font-size:15px}
.bar i{display:block;height:8px;border-radius:4px;background:var(--rule);overflow:hidden}.bar i s{display:block;height:100%;border-radius:4px;background:var(--accent);text-decoration:none}
.bar em{font-style:normal;text-align:right;font-weight:700;font-size:16px}.note{font-size:13px;color:var(--ink3)}
ul.tags{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:6px}ul.tags li{background:var(--soft);color:var(--accent);border-radius:8px;padding:4px 10px;font-size:14px;font-weight:500}
ul.tags li.off{background:transparent;color:var(--ink3);border:1px solid var(--rule)}
table{width:100%;border-collapse:collapse;font-size:14.5px}th,td{text-align:left;padding:9px 6px;border-bottom:1px solid var(--rule)}th{color:var(--ink3);font-weight:500;font-size:13px}td.r,th.r{text-align:right}
ul.plain{margin:0;padding-left:18px}.cta{display:inline-flex;align-items:center;min-height:48px;margin:6px 8px 0 0;padding:8px 18px;border-radius:12px;background:var(--accent);color:#fff;text-decoration:none;font-weight:700}
.cta.ghost{background:var(--panel);color:var(--accent)!important;border:1px solid var(--rule)}footer{max-width:760px;margin:0 auto;padding:16px 20px;font-size:13px;color:var(--ink3);border-top:1px solid var(--rule)}
.grid2{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}.grid2 a{display:flex;align-items:center;min-height:48px;padding:8px 12px;border-radius:12px;background:var(--panel);text-decoration:none;color:var(--ink);font-weight:500}"""


def page(title, desc, url, body, crumbs, ld_extra=None):
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc, "inLanguage": "ko",
         "isPartOf": {"@id": SITE + "/#website"}},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]}]}
    if ld_extra:
        ld["@graph"].append(ld_extra)
    crumb_html = " › ".join(f'<a href="{E(u.replace(SITE, ""))}">{E(n)}</a>' for n, u in crumbs[:-1]) + f" › {E(crumbs[-1][0])}"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{E(url)}">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="apple-touch-icon" href="/brand/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="우리동네 터놓고"><meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{E(url)}">
<meta property="og:image" content="{SITE}/brand/og.png"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#F5F8FC">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style></head>
<body><header><a class="brand" href="/"><img src="/brand/logo-icon.svg" alt="" width="28" height="28">우리동네 터놓고</a></header>
<main><nav class="crumb" aria-label="위치">{crumb_html}</nav>
{body}
</main>
<footer>공공데이터로 계산한 참고 정보이며, 가격을 예측하거나 투자를 권하지 않습니다. 개인의 생활 조건에 따라 맞는 동네는 다릅니다. · <a href="/{ROOT}/산정-방법/">산정 방법</a> · <a href="/privacy.html">개인정보 처리방침</a></footer>
</body></html>
"""


def LIFE_NOTE(u, lf):
    """생활권 점수(원점수)와 지수 분야 '생활 편의'(백분위 변환값)가 다른 이유"""
    gs, ax = lf.get("score"), u["axes"].get("생활 편의")
    if EDITION >= 5:
        return (f"위 생활권 점수 {gs}점은 17개 시설 접근성 점수이고, 분야별 점수의 '생활 편의' {ax}점은 다른 분야와 겹치는 4개 시설(버스정류소·공원·학교·학원)을 뺀 "
                "13개 시설로 따로 계산해 84곳 안 백분위로 바꾼 값이라 숫자가 달라요.")
    return (f"위 생활권 점수 {gs}점은 17개 시설 접근성의 원점수이고, 분야별 점수의 '생활 편의' {ax}점은 그 생활권 점수를 다른 항목과 같은 방식으로 "
            "84곳 안 백분위(0~100)로 바꾼 값이에요. 같은 결과를 두 방식으로 보여 줘서 숫자가 달라요.")


def permit_counts(LF, LV):
    """동네(법정동 묶음)별 최근 12달 건축 허가 수 두 가지 — 기준을 분명히 나누어 센다.
    all  = 허가일이 있고 용도나 공사 종류가 기록된 모든 기록(용도변경·대수선 등 포함) — AI 질문 자료(ai-context)와 같은 기준
    bld  = 그중 건물을 새로 짓거나 늘리는 허가(신축·증축·개축·재축·이전) — 맞춤·변화 화면의 '새 허가'와 같은 기준
    기간은 자료 기준일부터 1년 전 같은 날까지. 동네 묶음은 생활권 점수의 법정동 묶음과 같다."""
    m2u = {}
    for u in LV["units"]:
        for mem in (LF.get(u["name"], {}).get("members") or [u["name"]]):
            m2u[(u["gu"], mem)] = u["name"]
        m2u[(u["gu"], u["name"])] = u["name"]
    gus = {"43111": "상당구", "43112": "서원구", "43113": "흥덕구", "43114": "청원구", "43130": "충주시"}
    out = {}
    for f in ("data.js", "chungju/data.js"):
        try:
            s = open(os.path.join(HERE, f), encoding="utf-8").read()
            J = json.loads(s[s.index("{"):s.rstrip().rstrip(";").rindex("}") + 1])
        except (OSError, ValueError):
            continue
        asof = J["meta"].get("asof") or ""
        if not asof:
            continue
        y0 = f"{int(asof[:4]) - 1}{asof[4:]}"
        F = J["fields"]
        for row in J["rows"]:
            r = dict(zip(F, row))
            pl = (r.get("place") or "").split(" ")[0]
            u = m2u.get((gus.get(str(r.get("sg")), ""), pl)) or m2u.get((gus.get(str(r.get("sg")), ""), re.sub(r"\(.*\)", "", pl)))
            if not u or (r.get("pms") or "") < y0 or (r.get("pms") or "") > asof:
                continue
            c = out.setdefault(u, {"all": 0, "bld": 0})
            if r.get("purp") or r.get("gb"):
                c["all"] += 1
            if r.get("gb") in ("신축", "증축", "개축", "재축", "이전"):
                c["bld"] += 1
    return out


def main():
    LV = load("livable-score-bj.json")
    LF = {u["name"]: u for u in load("life-all-bj.json")["units"]}
    G = (load("growth.json", {}) or {}).get("bj", {"units": {}})
    FIT = {c: load(d + "fit.json", {"units": [], "apts": [], "meta": {}}) for c, d in (("청주", ""), ("충주", "chungju/"))}
    units = LV["units"]
    meta = LV["meta"]
    global EDITION
    EDITION = ((meta.get("version") or {}).get("edition")) or 4
    homes = homes_bj()
    SH = shop_stats(homes)
    today = datetime.now(KST).strftime("%Y-%m-%d")
    PC = permit_counts(LF, LV)
    bymeta = {"pop_month": load("life-all-bj.json")["meta"].get("pop_month", "")}
    # 도시 안 순위
    rank_city = {}
    for city in ("청주", "충주"):
        cu = [u for u in units if u["city"] == city]
        for u in cu:
            rank_city[u["name"]] = (1 + sum(1 for w in cu if w["score"] > u["score"]), len(cu))
    # 분야별 84곳 안 순위 (강점·약점)
    ax_rank = {a: sorted(units, key=lambda u: -u["axes"][a]) for a in AX_ORDER}
    pages, slugs, summ = [], {}, {}
    for u in units:
        s = slug(u["city"], u["gu"], u["name"])
        assert s not in slugs.values(), s
        slugs[u["name"]] = s
    for u in units:
        nm, city, gu = u["name"], u["city"], u["gu"]
        s = slugs[nm]
        url = f"{SITE}/{ROOT}/{s}/"
        lf = LF.get(nm, {})
        g = G["units"].get(nm, {})
        fit = FIT[city]
        F = fit["meta"].get("aptFields") or []
        ix = {f: i for i, f in enumerate(F)}
        fu = next((x for x in fit["units"] if x["n"] == nm), {})
        apts = [a for a in fit["apts"] if a[0] == nm]
        rc, nc = rank_city[nm]
        members = lf.get("members") or [nm]
        place_full = f"{'청주시 ' + gu if city == '청주' else '충주시'} {nm}"
        strong = [a for a in AX_ORDER if ax_rank[a].index(u) < len(units) * 0.25]
        weak = [a for a in AX_ORDER if ax_rank[a].index(u) >= len(units) * 0.75]
        sh = SH.get(nm)
        desc = (f"{place_full} 살기 좋은 동네 지수 {u['score']}점({city} {nc}곳 중 {rc}위), 생활권 점수 {lf.get('score', '-')}점, "
                f"최근 3년 인구 {pct_txt(g.get('g3'))}" + (f", 집에서 1㎞ 안 상가 약 {sh['n']:,}곳" if sh else "") + ". 공공데이터 기준 동네 정보.")
        title = f"{nm}({city}{' ' + gu if city == '청주' else ''}) 살기 좋은 동네 지수·인구·상권·아파트 | 우리동네 터놓고"
        b = [f"<h1>{E(nm)}</h1><p class=\"sub\">{E(place_full)}"
             + (f" · 함께 묶은 법정동: {E(', '.join(members))}" if len(members) > 1 else "") + "</p>"]
        if "(일부)" in nm:
            b.append('<p class="note">이 동네는 한 법정동 안에서 행정동이 나뉘어 일부만 묶은 분석 단위예요.</p>')
        b.append(f"""<section class="card"><div class="big"><div><b>{u['score']}점</b><span>살기 좋은 동네 지수 · {E(city)} {nc}곳 중 {rc}위</span></div>
<div><b>{lf.get('score', '-')}점</b><span>생활권 점수(17개 시설 접근성)</span></div>
<div><b>{(g.get('p1') or u.get('pop') or 0):,}명</b><span>주민등록 인구{(' · ' + E(bymeta['pop_month'])) if bymeta['pop_month'] else ''}</span></div></div>
<p class="note">지수는 6개 분야 점수의 평균이에요. 개별 평가 항목을 청주·충주 {len(units)}개 분석권역 안 백분위(0~100)로 바꾼 뒤 가중평균한 상대평가 점수라서, 다른 동네가 바뀌면 같이 움직일 수 있고 취향과 생활 조건에 따라 맞는 동네는 달라요.</p>
<p class="note">{LIFE_NOTE(u, lf)}</p></section>""")
        b.append("<h2>분야별 점수</h2><section class=\"card\"><div class=\"bars\">" + "".join(
            f'<div class="bar"><span title="{E(AX_DESC[a])}">{E(a)}</span><i><s style="width:{u["axes"][a]}%"></s></i><em>{u["axes"][a]}</em></div>'
            for a in AX_ORDER) + "</div><p class=\"note\">" + " · ".join(f"{E(a)}: {E(AX_DESC[a])}" for a in AX_ORDER) + "</p></section>")
        facts = []
        if strong:
            facts.append(f"<li>상대적으로 높은 분야: {E(', '.join(strong))} (84곳 중 상위 25%)</li>")
        if weak:
            facts.append(f"<li>상대적으로 낮은 분야: {E(', '.join(weak))} (84곳 중 하위 25%)</li>")
        if g.get("g3") is not None:
            facts.append(f"<li>최근 3년({E(G.get('from3', '')[:4])}.{E(G.get('from3', '')[4:])} → {E(G.get('to', '')[:4])}.{E(G.get('to', '')[4:])}) 인구 {pct_txt(g['g3'])}"
                         + (" — 인구가 적어 몇십 명의 전입·전출로도 크게 달라질 수 있어요" if g.get("small") else "") + "</li>")
        pc = PC.get(nm)
        if pc is not None:
            facts.append(f"<li>최근 12달 건축 허가 기록 {pc['all']}건(용도변경·대수선 등 모든 종류) 중 건물을 새로 짓거나 늘리는 허가(신축·증축·개축·재축·이전)는 {pc['bld']}건</li>")
        if fu.get("st") is not None:
            facts.append(f"<li>허가 후 착공 기한(공장 3년, 그 밖 2년)이 지나도 착공 기록이 없는 곳 {fu.get('st', 0)}건</li>")
        b.append("<h2>이 동네의 특징</h2><section class=\"card\"><ul class=\"plain\">" + ("".join(facts) or "<li>특징을 정리할 자료가 부족해요.</li>") + "</ul></section>")
        # 인구
        b.append(f"""<h2>인구 변화</h2><section class="card"><table><tr><th>기간</th><th class="r">시작</th><th class="r">끝</th><th class="r">증감</th></tr>
<tr><td>최근 3년 ({G.get('from3','')[:4]}.{G.get('from3','')[4:]} → {G.get('to','')[:4]}.{G.get('to','')[4:]})</td><td class="r">{(g.get('p0') or 0):,}명</td><td class="r">{(g.get('p1') or 0):,}명</td><td class="r">{pct_txt(g.get('g3'))}</td></tr>
<tr><td>최근 1년 ({G.get('from1','')[:4]}.{G.get('from1','')[4:]} → {G.get('to','')[:4]}.{G.get('to','')[4:]})</td><td class="r">{(g.get('q0') or 0):,}명</td><td class="r">{(g.get('p1') or 0):,}명</td><td class="r">{pct_txt(g.get('g1'))}</td></tr></table>
<p class="note">행정안전부 법정동별 주민등록 인구(매월 말). 세대 변화는 행정동 기준 화면에서 볼 수 있어요.</p></section>""")
        # 상권
        if sh:
            ess_on = [k for k, v in sh["ess"].items() if v >= 50]
            ess_off = [k for k, v in sh["ess"].items() if v < 50]
            b.append(f"""<h2>상권 (집에서 직선 1㎞ 안)</h2><section class="card"><div class="big"><div><b>약 {sh['n']:,}곳</b><span>집에서 1㎞ 안 상가 수(세대 가중 평균)</span></div>
<div><b>{len(ess_on)} / 15</b><span>생활 필수 업종 갖춤(세대 절반 이상이 1㎞ 안에 이용 가능)</span></div></div>
<ul class="tags" aria-label="필수 업종">{''.join(f'<li>{E(k)}</li>' for k in ess_on)}{''.join(f'<li class="off">{E(k)} 없음</li>' for k in ess_off)}</ul>
<table style="margin-top:10px"><tr><th>업종 묶음</th><th class="r">1㎞ 안 평균</th></tr>{''.join(f'<tr><td>{E(gn)}</td><td class="r">{v:,}곳</td></tr>' for gn, v in sh['groups'])}</table>
<p class="note">반경은 도로가 아닌 직선거리이고, 동 경계 밖 상가도 포함해요. 이 동네 전체의 상가 수가 아니라 '주민 한 집에서 1㎞ 안'의 평균이에요. 상가 수로 매출이나 경기를 추정하지 않아요. 자료: 소상공인시장진흥공단 상가(상권)정보.</p></section>""")
        # 아파트
        if apts and ix:
            rows = []
            for a in sorted(apts, key=lambda a: -(a[ix["households"]] or 0))[:15]:
                sale = {x[0]: x for x in (a[ix["sale[band,median만원,n]"]] or [])}
                s84 = sale.get(2)
                rows.append(f"<tr><td>{E(a[1])}</td><td class=\"r\">{a[3] or '-'}</td><td class=\"r\">{(str(a[ix['households']]) + '세대') if a[ix['households']] else '자료 없음'}</td>"
                            f"<td class=\"r\">{(won(s84[1]) + f' ({s84[2]}건)') if s84 else '-'}</td></tr>")
            b.append(f"""<h2>아파트 ({len(apts)}곳)</h2><section class="card"><table><tr><th>단지</th><th class="r">사용승인</th><th class="r">세대수</th><th class="r">84㎡ 안팎 매매 중앙값(최근 12달)</th></tr>{''.join(rows)}</table>
<p class="note">세대수가 많은 순으로 최대 15곳. 실거래는 직거래·지분거래를 빼고 같은 면적 구간 중앙값이에요. 거래가 적으면 가격 참고 정도로만 봐 주세요.</p></section>""")
        # 링크
        q = f"?city={'cheongju' if city == '청주' else 'chungju'}&place={members[0]}"
        b.append(f"""<h2>더 보기</h2><a class="cta" href="/{E(q)}#map">개발지도에서 보기</a><a class="cta ghost" href="/{E(q)}#town">동네 분석 보기</a>
<a class="cta ghost" href="/{ROOT}/">다른 동네</a>""")
        nb = [w for w in units if w["city"] == city and w["gu"] == gu and w["name"] != nm][:8]
        if nb:
            b.append("<h2>같은 " + ("구" if city == "청주" else "시") + "의 다른 동네</h2><div class=\"grid2\">" +
                     "".join(f'<a href="/{ROOT}/{E(slugs[w["name"]])}/">{E(w["name"])} <span class="note">{w["score"]}점</span></a>' for w in nb) + "</div>")
        b.append(f"<p class=\"note\" style=\"margin-top:20px\">자료 기준: 지수·생활권 {E(bymeta['pop_month'] or '-')} 인구 기준 계산 · 페이지 생성 {today} · "
                 f"<a href=\"/{ROOT}/산정-방법/\">산정 방법</a></p>")
        crumbs = [("우리동네 터놓고", SITE + "/"), ("동네", f"{SITE}/{ROOT}/"), (f"{city}{' ' + gu if city == '청주' else ''}", f"{SITE}/{ROOT}/#{city}"), (nm, url)]
        place_ld = {"@type": "Place", "name": f"{city} {nm}", "address": {"@type": "PostalAddress", "addressRegion": "충청북도",
                                                                          "addressLocality": f"{city}시" + (f" {gu}" if city == "청주" else ""), "addressCountry": "KR"}}
        pages.append((s, page(title, desc, url, "\n".join(b), crumbs, place_ld)))
        summ[s] = {"동네": nm, "도시": city, "구": gu if city == "청주" else "", "주소": f"/{ROOT}/{s}/", "살기좋은동네지수": u["score"], "도시안순위": f"{nc}곳 중 {rc}위",
                   "분야": u["axes"], "생활권점수": lf.get("score"), "인구": g.get("p1"), "3년인구증감률": g.get("g3"), "1년인구증감률": g.get("g1"),
                   "인구적음": bool(g.get("small")), "집에서1km상가수": sh["n"] if sh else None,
                   "필수업종15중": (sum(1 for v in sh["ess"].values() if v >= 50) if sh else None), "아파트단지수": len(apts),
                   "최근12달건축허가기록_모든종류": (PC.get(nm) or {}).get("all"), "최근12달건축허가_신축증축개축재축이전만": (PC.get(nm) or {}).get("bld"),
                   "묶음에포함된법정동": members, "허가집계기준": "두 값 모두 같은 12달·같은 동네. 앞은 용도변경·대수선 등 포함한 모든 종류, 뒤는 건물을 새로 짓거나 늘리는 허가만", "착공기한지난곳": fu.get("st"),
                   "강점분야": strong, "약점분야": weak, "기준": "84곳 안 분야 점수 상위 25%는 강점, 하위 25%는 약점", "지수판": EDITION}
    # 목록 페이지
    lst = ['<h1>동네별 정보</h1><p class="sub">청주·충주 법정동 분석권역 84곳의 살기 좋은 동네 지수, 인구, 상권, 아파트를 한 장에 모았어요.</p>']
    for city in ("청주", "충주"):
        lst.append(f'<h2 id="{city}">{city}</h2>')
        gus = sorted({u["gu"] for u in units if u["city"] == city})
        for gu in gus:
            cu = sorted([u for u in units if u["city"] == city and u["gu"] == gu], key=lambda u: u["name"])
            if city == "청주":
                lst.append(f"<p class=\"note\" style=\"margin:12px 0 6px\">{E(gu)}</p>")
            lst.append('<div class="grid2">' + "".join(f'<a href="/{ROOT}/{E(slugs[u["name"]])}/">{E(u["name"])} <span class="note">{u["score"]}점</span></a>' for u in cu) + "</div>")
    idx = page("청주·충주 동네별 정보 84곳 | 우리동네 터놓고", "청주·충주 84개 동네의 살기 좋은 동네 지수, 인구 변화, 상권, 아파트를 공공데이터로 정리했어요.",
               f"{SITE}/{ROOT}/", "\n".join(lst), [("우리동네 터놓고", SITE + "/"), ("동네", f"{SITE}/{ROOT}/")])
    # 산정 방법
    labels, axes = meta["labels"], meta["axes"]
    _e = next((u for u in units if u["name"] == "가경동"), None)
    LIFE_EX = (f"예: {_e['name']}은 생활권 점수 {LF[_e['name']]['score']}점이고, 84곳 중 상위권이라 생활 편의는 {_e['axes']['생활 편의']}점이에요." if _e and _e['name'] in LF else "")
    m = ['<h1>살기 좋은 동네 지수 산정 방법</h1><p class="sub">지금 사이트에 쓰이는 산식을 그대로 옮겼어요. 산식이 바뀌면 이 페이지도 함께 바뀌어요.</p>',
         '<section class="card"><ul class="plain"><li>6개 분야를 같은 비중(각 ⅙)으로 평균해요.</li><li>항목마다 청주·충주 분석권역 안에서 백분위(0~100)로 바꾼 뒤, 분야 안에서 가중평균하고 6개 분야를 평균해요. 지수는 백분위 자체가 아니라 이렇게 만든 상대평가 점수예요. 거리는 짧을수록 높아요.</li>'
         + ('<li>생활 편의 분야는 생활권 점수를 같은 방식으로 백분위로 바꾼 값이라, 생활권 점수와 숫자가 달라요. ' + LIFE_EX + '</li>' if EDITION < 5
            else '<li>생활 편의 분야는 겹치는 4개 시설(버스정류소·공원·학교·학원)을 뺀 13개 시설로 따로 계산한 백분위라서 생활권 점수와 숫자가 달라요.</li>')
         + '<li>자료가 없는 항목은 중간(50점)으로 계산해요. 0점으로 채우지 않아요.</li><li>점수는 상대 위치라서, 다른 동네가 바뀌면 같이 움직일 수 있어요.</li></ul></section>',
         f"<p class=\"note\">지금 쓰는 산식: {EDITION}판</p>",
         "<h2>분야와 항목</h2><section class=\"card\"><table><tr><th>분야</th><th>항목 (분야 안 비중)</th></tr>"]
    for a in AX_ORDER:
        items = axes.get(a, {})
        tot = sum(items.values()) or 1
        m.append(f"<tr><td>{E(a)}</td><td>{E(' · '.join(f'{labels.get(k, k)} {w / tot:.0%}' for k, w in items.items()))}</td></tr>")
    m.append("</table></section>")
    if EDITION >= 5:
        gm = meta.get("growth") or {}
        m.append("<h2>활력과 인구 증감률</h2><section class=\"card\"><ul class=\"plain\">"
                 "<li>활력은 주민등록 인구로 본 점수예요. 일자리·소득·상권 같은 경제활동 전체의 성장을 재는 점수가 아니에요.</li>"
                 f"<li>인구 증감률은 {E(gm.get('from', '')[:4])}.{E(gm.get('from', '')[4:])} → {E(gm.get('to', '')[:4])}.{E(gm.get('to', '')[4:])} 3년 변화이고, 행정동·법정동 모두 같은 기간을 써요.</li>"
                 "<li>작은 동네의 증감률을 도시 평균 쪽으로 당기는 보정(K=1,000·3,000·5,000)을 시험했지만 순위 차이가 작았고(순위 상관 0.988 이상), 증감률이 큰 곳은 대부분 실제 대규모 입주가 있었던 동네였어요. 실제로 사람이 크게 늘어난 곳을 인위적으로 낮추지 않으려고 보정하지 않아요(K=0).</li>"
                 "<li>한계: 3년 전 인구가 3천 명이 안 되는 동네는 몇십 명의 전입·전출로도 증감률이 크게 흔들릴 수 있어요. 그래서 동네 화면에 기준 시점 인구와 '인구 적음' 표시를 함께 보여 드려요.</li></ul></section>")
    m.append("<h2>생활권 점수</h2><section class=\"card\"><p>생활시설 17가지(버스정류소, 슈퍼·편의점, 대형마트·백화점, 전통시장, 주차장, 병원·의원, 약국, 119안전센터, 공원, 도서관, 공공체육시설, 문화시설, 학교, 학원, 어린이복지시설, 경로당, 요양병원)의 접근성을 4개 분야로 묶어 평균해요. 흔한 시설은 면적당·인구당 개수, 드문 시설은 집에서 가장 가까운 곳까지 거리로 계산해요.</p></section>"
             "<h2>자료</h2><section class=\"card\"><p class=\"note\">국토교통부 실거래가·건축물대장·건축인허가, 행정안전부 주민등록 인구, 전국도시공원정보표준데이터, 국토교통부(TAGO) 버스노선정보, 전국초중등학교위치표준데이터, 나이스 학원·교습소정보, 소상공인시장진흥공단 상가(상권)정보, 오픈스트리트맵(© OpenStreetMap 기여자, ODbL).</p></section>")
    method = page("살기 좋은 동네 지수 산정 방법 | 우리동네 터놓고", "우리동네 터놓고 살기 좋은 동네 지수와 생활권 점수를 어떻게 계산하는지 설명해요. 청주·충주 84개 동네의 6개 분야 항목, 백분위 변환, 가중평균 방식과 자료 기준일을 담았어요.",
                  f"{SITE}/{ROOT}/산정-방법/", "\n".join(m), [("우리동네 터놓고", SITE + "/"), ("동네", f"{SITE}/{ROOT}/"), ("산정 방법", f"{SITE}/{ROOT}/산정-방법/")])
    # 쓰기
    base = os.path.join(HERE, ROOT)
    for s, h in pages + [("", idx), ("산정-방법", method)]:
        d = os.path.join(base, s) if s else base
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(h)
    # 사이트(이 동네 리포트)가 동네 페이지로 연결할 때 쓰는 이름표: "도시|법정동 또는 분석권역 이름" → 주소
    pidx = {}
    LFall = load("life-all-bj.json")
    for u in units:
        for m_ in (LF.get(u["name"], {}).get("members") or [u["name"]]):
            pidx[f"{u['city']}|{re.sub(r'[(]충주[)]$', '', m_)}"] = slugs[u["name"]]
        pidx[f"{u['city']}|{re.sub(r'[(]충주[)]$', '', u['name'])}"] = slugs[u["name"]]
    for k, v in (LFall.get("places") or {}).items():   # 리 단위 → 읍·면 분석권역
        nm_ = v
        if nm_ in slugs:
            u_ = next(x for x in units if x["name"] == nm_)
            pidx.setdefault(f"{u_['city']}|{re.sub(r'[(]충주[)]$', '', k)}", slugs[nm_])
    json.dump(pidx, open(os.path.join(base, "places.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"meta": {"설명": "동네 페이지 요약(AI 질문용). 지수는 지금 사이트에 쓰이는 산식, 인구 증감은 보정 없음, 상가는 집에서 직선 1㎞ 세대 가중 평균.", "생성": today},
               "units": summ}, open(os.path.join(base, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # sitemap (기존 두 주소 유지 + 동네 페이지)
    from urllib.parse import quote
    urls = [f"{SITE}/", f"{SITE}/privacy.html", f"{SITE}/{ROOT}/", f"{SITE}/{ROOT}/산정-방법/"] + [f"{SITE}/{ROOT}/{slugs[u['name']]}/" for u in units]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f"  <url><loc>{E(quote(u, safe=':/'))}</loc><lastmod>{today}</lastmod></url>")
    sm.append("</urlset>")
    open(os.path.join(HERE, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    print(f"동네 페이지 {len(pages)}곳 + 목록·산정 방법, sitemap {len(urls)}개 주소")


if __name__ == "__main__":
    main()
