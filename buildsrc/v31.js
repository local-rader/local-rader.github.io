/*@@ NEW */
  // ---------- 그림·동네 모양·작은 그래프 (2026-12 다듬기)
  function art(n, c) { return '<svg class="art' + (c ? " " + c : "") + '" viewBox="0 0 48 48" aria-hidden="true"><use href="#a-' + n + '"/></svg>'; }
  var AX_ART = { "교통": "bus", "교육": "school", "환경": "park", "주거": "newapt", "생활 편의": "shops", "활력": "vital" };
  // 동네 경계 모양. 가운데가 그 동네, 옅은 면은 이웃 동네. 색은 종합점수 구간
  function townShape(unit) { return '<span class="tshape" data-ts="' + esc(unit) + '" aria-hidden="true">' + shapeSvg(unit) + "</span>"; }
  function shapeSvg(unit) {
    if (!HM.geo || !HM.by) return "";
    var C = HM.geo.cities[cityOf(unit)], M1 = C.units.filter(function (u) { return u.u === unit; }), b = [1e9, 1e9, -1e9, -1e9]; if (!M1.length) return "";
    M1.forEach(function (u) { var o = boxOf(u); b = [Math.min(b[0], o[0]), Math.min(b[1], o[1]), Math.max(b[2], o[2]), Math.max(b[3], o[3])]; });
    var s = Math.max(b[2] - b[0], b[3] - b[1]) * 1.3, cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2, v = [cx - s / 2, cy - s / 2, s, s], u0 = HM.by[unit];
    var near = C.units.filter(function (u) { var o = boxOf(u); return u.u !== unit && !(o[0] > v[0] + s || o[2] < v[0] || o[1] > v[1] + s || o[3] < v[1]); });
    return '<svg viewBox="' + v.map(function (x) { return x.toFixed(1); }).join(" ") + '">' + near.map(function (u) { return '<path class="n" d="' + u.d + '"/>'; }).join("") + M1.map(function (u) { return '<path d="' + u.d + '" style="fill:var(--m' + (u0 ? Math.max(2, binOf(u0.score, "score") + 1) : 2) + ')"/>'; }).join("") + "</svg>";
  }
  function fillShapes(box) {
    var L = [].filter.call(box.querySelectorAll("[data-ts]"), function (e) { return !e.firstChild; }); if (!L.length) return;
    var go = function () { L.forEach(function (e) { e.innerHTML = shapeSvg(e.getAttribute("data-ts")); }); };
    if (HM.geo) go(); else loadHomeMap(go);
  }
  // 여섯 분야를 한눈에: 아이콘 아래 세로 막대
  function axMini(u) { return '<div class="axmini" role="img" aria-label="' + esc(AX.map(function (a) { return a + " " + (u.axes[a] == null ? "없음" : u.axes[a] + "점"); }).join(", ")) + '">' + AX.map(function (a) { var v = u.axes[a]; return '<span class="b' + (v == null ? 0 : binOf(v, a) + 1) + '"><i><b style="height:' + (v || 0) + '%"></b></i>' + ic(AX_IC[a]) + "<small>" + (a === "생활 편의" ? "편의" : a) + "</small></span>"; }).join("") + "</div>"; }
  function vBars(L, max, unit) { max = max || Math.max.apply(null, L.map(function (x) { return x.v; })) || 1; return '<ul class="vbars">' + L.map(function (x) { return "<li" + (x.on ? ' class="on"' : "") + "><span>" + (x.i ? ic(x.i) : "") + esc(x.l) + '</span><i><b style="width:' + Math.max(2, Math.round(100 * x.v / max)) + "%" + (x.c ? ";background:" + x.c : "") + '"></b></i><strong>' + nf(x.v) + (unit || "") + "</strong></li>"; }).join("") + "</ul>"; }
  function vTiles(L) { return '<div class="vtiles">' + L.map(function (x) { return "<div" + (x.c ? ' style="--k:' + x.c + '"' : "") + "><small>" + esc(x.l) + "</small><b>" + x.v + "</b>" + (x.d ? "<em>" + x.d + "</em>" : "") + "</div>"; }).join("") + "</div>"; }
  function vNote(t) { return '<details class="vnote"><summary>기준 보기</summary><p>' + t + "</p></details>"; }
  function vGo(h, t) { return '<a class="go" href="' + h + '">' + t + ic("right") + "</a>"; }
  // 추천 이유 글에 맞는 그림
  function whyArt(t) {
    var R = [[/직장|IC/, /IC/.test(t) ? "ic" : "car"], [/학원/, "teen"], [/초등|학교/, "school"], [/대형마트/, "big"], [/병원·약국/, "hospital"], [/마트|생활시설/, "infra"], [/공원/, "park"], [/한적/, "calm"], [/번화/, "busy"], [/도서관/, "lib"], [/문화/, "culture"], [/체육/, "sports"], [/시장/, "market"], [/어린이/, "child"], [/오송/, "ktx"], [/버스/, "bus"], [/멈춘/, "stall"], [/오래된/, "old"], [/지은 집/, "newapt"], [/공사|허가|들어서는/, "change"], [/가게|상가/, "shops"], [/아이/, "baby"], [/젊은|44세/, "young"], [/인구/, "vital"], [/주차/, "parking"]];
    for (var i = 0; i < R.length; i++) if (R[i][0].test(t)) return R[i][1]; return "score";
  }
  function aptArt(y) { var a = y ? +END.slice(0, 4) - y : null; return a == null ? "size1" : a <= 10 ? "age0" : a <= 25 ? "age1" : "age2"; }
  // AI 답 아래: 물은 내용에 맞는 화면 바로가기와 점수 그림 (사이트 자료로 이 기기에서 그린다)
  var REL = [[/실거래|가격|매매|전세|월세|시세|거래|얼마/, "실거래", "trade", "price"], [/재개발|재건축|정비/, "재개발·재건축 단계", "redev", "rebuild"], [/아파트|단지|세대|주차/, "아파트 단지", "apts", "newapt"], [/완공|입주|끝나|준공/, "완공 예상", "supply", "done"], [/허가|착공|짓|지어|들어오|들어와|개발|공사/, "개발지도", "map", "change"], [/인구|사람|늘어|줄어|전입|전출/, "인구 변화", "popu", "people"], [/노후|오래된|낡/, "건물 나이", "aging", "old"], [/학교|병원|마트|공원|도서관|편의|걸어/, "생활권", "near", "infra"]];
  function askRel(q, L) {
    var hit = REL.filter(function (r) { return r[0].test(q); }).slice(0, 2), p = L && L.length && validPlace(L[0]) ? L[0] : "all";
    return hit.map(function (r) { return '<button type="button" class="relbtn" data-rel="' + r[2] + '" data-p="' + esc(p) + '">' + art(r[3]) + "<span><small>" + esc(p === "all" ? CITY.name + " 전체" : p) + "</small><b>" + r[1] + "</b></span></button>"; });
  }
  function askViz(q, L) {
    var U = (L || []).map(function (p) { return HM.by && scUnit(p); }).filter(function (u, i, a) { return u && a.indexOf(u) === i; }).slice(0, 3); if (!U.length) return "";
    var one = AX.filter(function (a) { return q.indexOf(a) >= 0 || (a === "생활 편의" && /편의/.test(q)); });
    if (!one.length && !/점수|살기|살 만|좋|장단점|비교|달라|차이|어때|어떤/.test(q)) return "";
    return '<div class="aviz"><p class="aviz-h">사이트 점수로 보면</p>' + (U.length === 1 ? '<div class="aviz-1">' + townShape(U[0].name) + "<div><b>" + esc(U[0].name) + "</b><strong>" + U[0].score + "점</strong><small>" + rankTxt(U[0]) + "</small></div></div>" + axMini(U[0]) : vCmp(U, one.length ? one : AX)) + "</div>";
  }
  function vCmp(U, axs) {
    return '<div class="vcmp" style="--n:' + U.length + '"><div class="vc-h"><span></span>' + U.map(function (u, i) { return '<b class="c' + i + '">' + esc(u.name) + "<small>" + u.score + "점</small></b>"; }).join("") + "</div>" + axs.map(function (a) { var m = Math.max.apply(null, U.map(function (u) { return u.axes[a] || 0; })); return '<div class="vc-r"><span>' + ic(AX_IC[a]) + a + "</span>" + U.map(function (u, i) { var v = u.axes[a]; return '<div class="c' + i + (v === m ? " top" : "") + '"><i><b style="width:' + (v || 0) + '%"></b></i><em>' + (v == null ? "–" : v) + "</em></div>"; }).join("") + "</div>"; }).join("") + "</div>";
  }
/*@@ fitDress */
  var FIT_ART = { mode: { sale: "sale", jeon: "jeon", wol: "wol" }, band: { "": "any", "0": "band0", "1": "band1", "2": "band2", "3": "band3" }, fam: { solo: "solo", couple: "couple", baby: "baby", elem: "elem", teen: "teen", senior: "senior" }, move: { car: "car", bus: "bus" },
    pri: { school: "school", transit: "bus", infra: "infra", quiet: "quiet", newapt: "newapt", park: "park", parking: "parking", change: "change", shops: "shops", vital: "vital" },
    age: { "": "any", "5": "age0", "10": "age1", "20": "age2" }, size: { "": "any", "500": "size1", "1000": "size2" }, must: { park1: "parking", elev: "elev", trust: "trust" }, vibe: { "": "any", busy: "busy", calm: "calm", young: "young" }, avoid: { build: "change", stall: "stall", old: "old" },
    near: { big: "big", hospital: "hospital", lib: "lib", culture: "culture", sports: "sports", market: "market", child: "child", ktx: "ktx", ic: "ic" } };
  function fitDress() {
    Object.keys(FIT_ART).forEach(function (n) {
      var g = document.querySelector('#fit-form .fchips[data-name="' + n + '"]'); if (!g) return;
      g.classList.remove("small"); g.classList.add("tiles");
      g.querySelectorAll("button").forEach(function (b) { var k = FIT_ART[n][b.getAttribute("data-v")]; if (k) b.innerHTML = art(k) + "<span>" + b.innerHTML.replace(/\s*(\([^)]*\))$/, " <small>$1</small>") + "</span>"; });
    });
    document.getElementById("fit-more").addEventListener("click", function () { setTimeout(fitMoreTxt, 0); });
  }
/*@@ aptCard */
  function aptCard(a) {
    var o = aptF(a), BL = FIT.data.meta.bands, NA = '<span class="na">자료 없음</span>', yr = +END.slice(0, 4);
    var row = function (k, v) { return "<tr><th>" + k + "</th><td>" + (v == null || v === "" ? NA : v) + "</td></tr>"; };
    var mp = o["mparea[60이하,60~85,85~135,135초과]"], mpTxt = null;
    if (mp && mp.some(function (x) { return +x > 0; })) {
      var lab = ["60㎡ 이하", "60~85㎡", "85~135㎡", "135㎡ 초과"];
      // 원자료(K-apt)의 면적별 세대수 합이 총세대수를 넘으면 믿을 수 없어 숫자를 보여 주지 않는다
      if (o.households && mp.reduce(function (t, x) { return t + (+x || 0); }, 0) > o.households * 1.05) mpTxt = '<span class="na">원자료 확인 중</span>';
      else mpTxt = mp.map(function (x, i) { return +x > 0 ? lab[i] + " " + nf(+x) + "세대" : ""; }).filter(Boolean).join(" · ");
    }
    var kinds = [["매매", "sale[band,median만원,n]"], ["전세", "jeonse[band,median,n]"], ["월세", "wolse[band,deposit,rent,n]"]];
    var pr = kinds.map(function (k) {
      var L = o[k[1]] || []; if (!L.length) return '<div class="ap-pr none"><h5>' + k[0] + "</h5><p>최근 12달 거래 없음</p></div>";
      var mx = Math.max.apply(null, L.map(function (x) { return x[1]; }));
      return '<div class="ap-pr"><h5>' + k[0] + " <small>중앙값</small></h5><ul>" + L.map(function (x) {
        return "<li>" + art("band" + x[0]) + "<span>" + esc(BL[x[0]].replace(/\(.*\)/, "").trim()) + "<small>" + nf(x[x.length - 1]) + "건" + (x[x.length - 1] < 3 ? " · 적음" : "") + "</small></span><b>" + (k[0] === "월세" ? won(x[1]) + "<small> / 월 " + nf(x[2]) + "만</small>" : won(x[1])) + "</b>" + (L.length > 1 ? '<i><em style="width:' + Math.max(4, Math.round(100 * x[1] / mx)) + '%"></em></i>' : "") + "</li>";
      }).join("") + "</ul></div>";
    }).join("");
    var tile = function (n, l, v, s) { return "<li>" + art(n) + "<span><small>" + l + "</small><b>" + (v == null ? NA : v) + "</b>" + (s ? "<em>" + s + "</em>" : "") + "</span></li>"; };
    var near = [["school", "초등학교", o.schoolM, o.school], ["teen", "중학교", o.middleM, o.academy1km != null ? "1㎞ 안 학원 " + nf(o.academy1km) + "곳" : ""], ["bus", "버스 정류소", o.busM, o.bus500 != null ? "500m 안 " + o.bus500 + "곳" : ""], ["big", "대형마트·백화점", o.bigStoreM, ""], ["hospital", "병원·의원", o.hospitalM, "약국 " + dmTxt(o.pharmacyM)], ["park", "공원", o.parkM, o.bigParkM != null ? "큰 공원 " + dmTxt(o.bigParkM) : ""]];
    var sc = FIT.score && FIT.score.apts ? FIT.score.apts[aptCity(a) + "|" + o.unit + "|" + o.name] : null, scOn = FIT.score && FIT.score.meta && FIT.score.meta.rank_enabled;
    return '<div class="ap-hero">' + art(aptArt(o.year)) + '<div><p>' + esc(aptCity(a) + " " + o.place) + "</p><b>" + (o.year ? yr - o.year > 0 ? "지은 지 " + (yr - o.year) + "년" : "올해 지은 단지" : "지은 해 자료 없음") + "</b></div></div>" +
      '<div class="ap-st"><div><small>사용승인</small><b>' + (o.year ? o.year + "년" : NA) + "</b></div><div><small>세대수</small><b>" + (o.households ? nf(o.households) : NA) + "</b></div><div><small>세대당 주차</small><b>" + (o.parkPerHH != null ? o.parkPerHH + "대" : NA) + "</b></div></div>" +
      (scOn && sc && sc.rankOk ? '<p class="apt-sc"><b>' + sc.score + "점</b> 단지 점수 · " + esc(aptCity(a)) + " " + sc.of + "곳 중 " + sc.rank + '위 <small>(가격 제외, 단지 여건·생활 편의·교통·환경·교육·지역 활력)</small></p>' : "") +
      '<h4 class="apt-h">최근 12달 실거래 <small>' + esc(FIT.data.meta.months[0].replace("-", ".")) + "~" + esc(FIT.data.meta.months[1].replace("-", ".")) + "</small></h4>" + '<div class="ap-prs">' + pr + "</div>" +
      '<h4 class="apt-h">가까운 시설 <small>직선거리</small></h4><ul class="ap-near">' + near.map(function (x) { return tile(x[0], x[1], x[2] == null ? null : dmTxt(x[2]), esc(x[3] || "")); }).join("") + "</ul>" +
      '<div class="ap-shop">' + art("shops") + "<span>1㎞ 안 상가 <b>" + (o.shop1km != null ? nf(o.shop1km) + "곳" : "자료 없음") + "</b>" + (o.shopEss15 != null ? "<small>생활 필수 업종 15가지 중 " + o.shopEss15 + "가지</small>" : "") + "</span></div>" +
      '<details class="fold in ap-more"><summary>단지 정보 자세히</summary><table class="apt-t"><tbody>' +
      row("사용승인", o.year ? o.year + "년" + (o.useYmd && o.useYmd.length >= 8 ? " (" + o.useYmd.slice(0, 4) + "." + o.useYmd.slice(4, 6) + ")" : "") : null) +
      row("세대수", o.households ? nf(o.households) + "세대 <small>(" + esc(o.hhSrc || "") + ")</small>" : null) +
      row("주차", o.parkTotal != null ? nf(o.parkTotal) + "대" + (o.parkPerHH ? " · 세대당 " + o.parkPerHH + "대" : "") + " <small>(" + esc(o.parkSrc || "") + ")</small>" : null) +
      row("승강기", o.elev != null ? nf(o.elev) + "대" : null) + row("난방", o.heat ? esc(o.heat) : null) + row("전용면적 구성", mpTxt) + row("세대당 평균 전용", o.privPerHH ? o.privPerHH + "㎡" : null) +
      row("가격 신뢰도", o.priceTrust ? esc(o.priceTrust) + " (매매 " + (o.sale12n || 0) + "건)" : null) + row("공원", (o.parkName ? esc(o.parkName) + " " : "") + dmTxt(o.parkM)) + row("500m 안 최근 12달 건축 허가", o.permits500m12 != null ? o.permits500m12 + "건" : null) +
      (o.linkNote && o.linkNote !== "연결" ? row("단지 정보 연결", esc(o.linkNote)) : "") + "</tbody></table>" +
      '<p class="na-note">직거래·지분거래와 같은 단지·면적 구간 중앙값의 절반 미만·두 배 초과 거래는 뺐어요. 거래가 적으면 참고만 해 주세요. 가격을 예측하지 않아요. 학교까지 거리는 통학 접근성이고 배정과는 달라요. 1㎞는 직선거리이며 동 경계 밖도 포함해요.' + (scOn ? "" : " 단지 점수·순위는 검증이 끝난 뒤 보여 드려요.") + "</p></details>";
  }
/*@@ aptLi */
  function aptLi(i) {
    var a = aptAt(i), pr = aptPrice(a);
    return '<li><button type="button" data-ti="' + i + '">' + art(aptArt(a[3])) + "<span><b>" + esc(a[1]) + "</b><small>" + (screen === "fav" ? CN[aptCk(i)] + " " : "") + esc(a[2]) + " · " + (a[3] ? a[3] + "년" : "연도 자료 없음") + " · " + (a[8] ? nf(a[8]) + "세대" : "세대수 자료 없음") + "</small></span><em>" + (pr ? esc(pr.t) + "<small>" + esc(pr.b) + " · " + nf(pr.n) + "건</small>" : "<small>매매 거래 없음</small>") + "</em></button></li>";
  }
/*@@ chipScore */
  function chipScore() {
    var L = chipUnits(); if (!HM.sc) return "<p>점수 자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.</p>";
    if (!L.length) { var T = sortedUnits(cityUnits(), "score").slice(0, 5); return '<p class="lead">' + CITY.name + " 종합점수 상위 5곳</p>" + vBars(T.map(function (u) { return { l: u.name, v: u.score }; }), 100, "점") + vGo("#score", "점수지도에서 보기"); }
    if (L.length === 1) { var u = L[0], X = axSorted(u); return '<div class="aviz-1">' + townShape(u.name) + "<div><b>" + esc(u.name) + "</b><strong>" + u.score + "점</strong><small>" + rankTxt(u) + "</small></div></div>" + vBars(X.map(function (x) { return { l: x.a, v: x.v, i: AX_IC[x.a] }; }), 100, "점") + vGo("#report/" + encodeURIComponent(u.name), "동네 분석") + vGo("#livable", "산정 기준"); }
    return vCmp(L.slice(0, 3), AX) + vGo("#compare", "비교 화면 열기");
  }
/*@@ chipTops */
  function chipTops() {
    if (!HM.sc) return "<p>점수 자료를 불러오는 중이에요.</p>";
    return '<p class="lead">' + CITY.name + ' 분야별 1위</p><ul class="vtop">' + AX.map(function (a) { var L = sortedUnits(cityUnits(), a), v = axVal(L[0], a); return "<li>" + art(AX_ART[a]) + "<span><small>" + a + "</small><b>" + L.filter(function (u) { return axVal(u, a) === v; }).map(function (u) { return esc(u.name); }).join(", ") + "</b></span><strong>" + v + "점</strong></li>"; }).join("") + "</ul>" + vGo("#score", "점수지도에서 보기");
  }
/*@@ chipNow */
  function chipNow() {
    var a = fromN(3), base = rows.filter(function (r) { return (state.blank || r.known) && placeOk(r); }), n = { p: 0, s: 0, d: 0 };
    base.forEach(function (r) { if (since(r.pms, a)) n.p++; if (since(r.stcns, a)) n.s++; if (since(r.apr, a)) n.d++; });
    var seen = {}, big = base.filter(function (r) { return NEW[r.gb] && r.area > 0 && since(r.pms, a); })
      .sort(function (x, y) { return y.area - x.area; })
      .filter(function (r) { if (seen[r.addr]) return false; seen[r.addr] = 1; return true; }).slice(0, 3);
    return '<p class="lead">' + esc(placeLabel()) + " 최근 3달</p>" + vTiles([{ l: "신규 허가", v: nf(n.p) + "건", c: "var(--s-permit)" }, { l: "착공", v: nf(n.s) + "건", c: "var(--s-work)" }, { l: "사용승인", v: nf(n.d) + "건", c: "var(--s-done)" }]) +
      (big.length ? '<p class="vsub">새로 허가된 큰 건물</p><div class="group">' + big.map(function (r) { return itemHtml(r, md(r.pms)); }).join("") + "</div>" : "<p>이 기간에 규모가 기록된 새 건물 허가는 없어요.</p>") +
      vGo("#map", "개발지도에서 보기") + vNote("기간은 " + dot(a) + " ~ " + dot(END) + "이에요. 용도나 공사 종류가 기록된 것만 셌어요.");
  }
/*@@ chipSupply */
  function chipSupply() {
    var list = rows.filter(function (r) { return NEW[r.gb] && r.known && r.stcns && !r.apr && !r.stall && placeOk(r); });
    if (!list.length) return "<p>" + esc(placeLabel()) + "에는 착공한 뒤 아직 사용승인 전인 새 건물이 없어요.</p>";
    var bq = {}, soon = 0, late = 0;
    list.forEach(function (r) { var b = forecast(r).bucket; if (b === "soon") soon++; else if (b === "late") late++; else bq[b] = (bq[b] || 0) + 1; });
    var parts = (soon ? [{ l: "곧 끝날 곳", v: soon, c: "var(--s-done)" }] : []).concat(Object.keys(bq).sort().slice(0, 4).map(function (q) { return { l: qLabel(q), v: bq[q] }; }), late ? [{ l: "늦어지는 곳", v: late, c: "var(--s-stall)" }] : []);
    return '<p class="lead">' + esc(placeLabel()) + " 공사 중 " + nf(list.length) + "곳, 완공 예상</p>" + vBars(parts, 0, "곳") + vGo("#supply", "완공 예상 자세히") +
      vNote(CITY.name + "에서 비슷한 규모의 건물이 걸린 기간으로 낸 추정이에요. 건축주의 공식 일정이 아니에요. ‘곧 끝날 곳’은 예상 시점이 이미 지난 곳, ‘늦어지는 곳’은 비슷한 건물보다 오래 걸리는 곳이에요.");
  }
/*@@ chipFlow */
  function chipFlow() {
    var cut2 = shift(END, -2);
    var t = tally(rows.filter(function (r) { return BUILD[r.gb] && r.known && r.pms && r.pms <= cut2 && placeOk(r); }));
    if (!t.n) return "<p>" + esc(placeLabel()) + "에는 허가 후 2년이 지난 기록이 아직 없어요.</p>";
    return '<p class="lead">' + esc(placeLabel()) + " 허가 " + nf(t.n) + "곳 가운데</p>" + vBars([{ l: "허가", v: 100, c: "var(--s-permit)" }, { l: "착공", v: pct(t.s, t.n), c: "var(--s-work)" }, { l: "사용승인", v: pct(t.a, t.n), c: "var(--s-done)" }], 100, "%") +
      "<p>" + nf(t.n - t.s) + "곳은 2년이 넘도록 착공 기록이 없어요." + (t.n < 30 ? " 건수가 적어서 비율이 크게 흔들릴 수 있어요." : "") + "</p>" + vGo("#flow", "진행 흐름 자세히") + vNote(dot(cut2) + " 이전에 허가된 곳(허가 후 2년이 지난 곳)만 셌어요. 허가가 취소된 곳과 아직 준비 중인 곳이 섞여 있어요.");
  }
/*@@ chipStall */
  function chipStall() {
    var list = rows.filter(function (r) { return r.stall && placeOk(r); });
    if (!list.length) return "<p>" + esc(placeLabel()) + "에는 장기 미진행으로 분류된 곳이 없어요.</p>";
    var c = { due: 0, year: 0, finish: 0 }; list.forEach(function (r) { c[r.stall.kind]++; });
    var big = list.slice().sort(function (a, b) { return b.area - a.area; }).slice(0, 3);
    return '<p class="lead">' + esc(placeLabel()) + " 장기 미진행 " + nf(list.length) + "건</p>" + vBars([{ l: "착공 기한 지남", v: c.due, c: "var(--s-stall)" }, { l: "1년 넘게 착공 없음", v: c.year, c: "var(--s-work)" }, { l: "공사 후 승인 없음", v: c.finish, c: "var(--m3)" }], 0, "건") +
      '<p class="vsub">규모가 큰 곳</p><div class="group">' + big.map(function (r) { return itemHtml(r, ym2(r.stall.since), r.stall.note); }).join("") + "</div>" + vGo("#stall", "장기 미진행 자세히") + vNote("기록이 늦게 입력됐거나 빠진 경우도 섞여 있어요.");
  }
/*@@ chipAging */
  function chipAging() {
    if (!AG.data) { loadAging(function () {}); return "<p>노후도 자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.</p>"; }
    var p = state.place, o = townSummary(p), pl = placeLabel();
    if (!o.ag || !o.ag.n) return "<p>" + esc(pl) + "의 건축물대장 자료가 없어요.</p>";
    var h = '<p class="lead">' + esc(pl) + " 건물 " + nf(o.ag.n) + "동 중</p>" + vBars([{ l: "30년 넘음", v: pct(o.ag.a30, o.ag.n), c: "#F0A04B" }, { l: "40년 넘음", v: pct(o.ag.a40, o.ag.n), c: "#DE6B3F" }, { l: "50년 넘음", v: pct(o.ag.a50, o.ag.n), c: "#A8323A" }].concat(p !== "all" ? [{ l: CITY.name + " 30년 넘음", v: pct(o.agCity.a30, o.agCity.n), c: "var(--c-none)" }] : []), 100, "%");
    if (p === "all" || GU_LIST.indexOf(p) >= 0) {
      var g = {};
      AG.data.places.forEach(function (x) { if (!agPlaceOkP(x, p)) return; var k = x.place.split(" ")[0]; var t = g[k] || (g[k] = { n: 0, a: 0 }); ["house", "apt", "etc"].forEach(function (kk) { var ys = (x.y || {})[kk] || {}; Object.keys(ys).forEach(function (y) { t.n += ys[y]; if (AG_Y - +y >= 30) t.a += ys[y]; }); }); });
      var top = Object.keys(g).filter(function (k) { return g[k].n >= 30; }).sort(function (a, b) { return g[b].a / g[b].n - g[a].a / g[a].n; }).slice(0, 3);
      if (top.length) h += '<p class="vsub">30년 넘은 건물 비율이 높은 동네</p>' + vBars(top.map(function (k) { return { l: k, v: pct(g[k].a, g[k].n), c: "#F0A04B" }; }), 100, "%");
    }
    return h + "<p>30년 지난 공동주택 단지는 " + nf(o.cx) + "곳" + (o.cxOld ? ", 가장 오래된 곳은 " + esc(o.cxOld.name || "이름 없는 단지") + "(" + o.cxOld.y + "년)이에요." : "이에요.") + "</p>" + vGo("#aging", "건물 나이 자세히") +
      vNote("사용승인 연도가 기록된 건물만 셌고, 단지는 20세대 이상이에요. 30년은 재건축 연한으로 자주 쓰는 기준일 뿐, 재건축이 되는지와는 별개예요.");
  }
/*@@ chipRank */
  function chipRank() {
    var a = fromN(3), lv = placeLevel(), c = {};
    rows.forEach(function (r) { if (r.known && placeOk(r) && since(r.pms, a)) { var k = lv === 0 ? r.place.split(" ")[0] : groupKey(r, lv); c[k] = (c[k] || 0) + 1; } });
    var ks = Object.keys(c).sort(function (x, y) { return c[y] - c[x] || x.localeCompare(y, "ko"); }).slice(0, 5);
    if (!ks.length) return "<p>최근 3달 동안 " + esc(placeLabel()) + "에는 신규 허가가 없어요.</p>";
    return '<p class="lead">' + esc(placeLabel()) + " 허가가 많은 " + (lv === 2 ? "마을" : "동네") + "</p>" + vBars(ks.map(function (k) { return { l: k, v: c[k] }; }), 0, "건") + vGo("#compare", "지역 비교에서 보기") + vNote("최근 3달(" + dot(a) + " ~ " + dot(END) + ") 신규 허가 기준이에요.");
  }
/*@@ chipBrief */
  function chipBrief() {
    var base = rows.filter(function (r) { return (state.blank || r.known) && placeOk(r); }), prev = addMonths(BM, -1);
    function cnt(ev, ym) { var n = 0; base.forEach(function (r) { if (r[ev] && r[ev].slice(0, 7) === ym) n++; }); return n; }
    return '<p class="lead">' + ymLabel(BM) + " · " + esc(placeLabel()) + "</p>" + vTiles([["신규 허가", "pms", "permit"], ["착공", "stcns", "work"], ["사용승인", "apr", "done"]].map(function (k) {
      var n = cnt(k[1], BM), d = n - cnt(k[1], prev); return { l: k[0], v: nf(n) + "건", c: "var(--s-" + k[2] + ")", d: monthName(prev) + "보다 " + (d > 0 ? "+" + nf(d) : d < 0 ? "−" + nf(-d) : "같음") };
    })) + vGo("#brief", "월간 브리핑 보기") + vNote("자료가 한 달가량 늦게 채워져서 숫자가 조금 늘 수 있어요. 용도가 기록된 것만 셌어요.");
  }
/*@@ drawAskCtx */
  function drawAskCtx() {
    var el = document.getElementById("ask-ctx"), one = AIC.places.length === 1 && HM.by ? scUnit(AIC.places[0]) : null;
    el.innerHTML = (one ? townShape(one.name) : art(AIC.places.length ? "score" : "any", "ctx-a")) + '<div class="ac-m"><small>' + (AIC.places.length ? "질문 대상" + (AIC.label ? " · " + esc(AIC.label) : "") : "질문 대상") + "</small>" + (AIC.places.length ? '<span class="ac-c">' + AIC.places.map(function (p, i) { return '<button type="button" class="ctxchip" data-cx="' + i + '" aria-label="' + esc(p) + ' 대상에서 빼기">' + esc(p) + ic("x") + "</button>"; }).join("") + "</span>" : "<b>" + esc(CITY.name) + " 전체</b>") + (AIC.note && AIC.places.length ? '<p class="ac-note">' + esc(AIC.note) + "</p>" : "") + "</div>" + (AIC.places.length < 2 ? '<button type="button" class="btn" id="ac-add">' + (AIC.places.length ? "바꾸기" : "동네 고르기") + "</button>" : "");
    fillShapes(el);
    el.querySelectorAll("[data-cx]").forEach(function (b) { b.onclick = function () { AIC.places.splice(+b.getAttribute("data-cx"), 1); AIC.pre = ""; if (AIC.places.length < 2) AIC.label = ""; if (AIC.src !== "compare" && state.place !== "all") { state.place = "all"; changed(); } else drawAsk(); }; });
    var a = document.getElementById("ac-add"); if (a) a.onclick = function () { pickUnit("어느 동네에 대해 물어볼까요?", "", function (n) { var po = placeOf(n, ""); if (po.ck !== CITY.key) return goCity(po.ck, po.p, "#ask"); AIC = { src: "town", places: [n], pre: "", label: "" }; var p = po.p; if (p && p !== state.place) { state.place = p; changed(); } else drawAsk(); }, function (ck) { if (ck !== CITY.key) return goCity(ck, "", "#ask"); AIC.places = []; if (state.place !== "all") { state.place = "all"; changed(); } else drawAsk(); }); };
  }
/*@@ askLinks */
  function askLinks(L, q) {
    L = (L || []).filter(validPlace).slice(0, 3);
    var un = L.map(scUnit).filter(Boolean), R = askRel(q || "", L);
    if (L.length && R.length < 3) R.push('<button type="button" class="relbtn" data-lk="' + esc(L[0]) + '">' + art("score") + "<span><small>" + esc(L[0]) + "</small><b>동네 분석</b></span></button>");
    if (un.length > 1 && un[0] !== un[1]) R.push('<button type="button" class="relbtn" data-lkc="' + esc(un[0].name + "|" + un[1].name) + '">' + art("trust") + "<span><small>" + esc(un[0].name + "·" + un[1].name) + "</small><b>동네 비교</b></span></button>");
    return R.length ? '<div class="rels">' + R.join("") + "</div>" : "";
  }
/*@@ wireLinks */
  function wireLinks(el) {
    fillShapes(el);
    el.querySelectorAll("[data-lk]").forEach(function (b) { b.onclick = function () { goPlace(b.getAttribute("data-lk"), "report"); }; });
    el.querySelectorAll("[data-lkc]").forEach(function (b) { b.onclick = function () { var x = b.getAttribute("data-lkc").split("|"); goCompare(x[0], x[1]); }; });
    el.querySelectorAll("[data-rel]").forEach(function (b) { b.onclick = function () { var v = b.getAttribute("data-rel"); if (v === "redev") location.hash = "#redev"; else goPlace(b.getAttribute("data-p"), v); }; });
  }
/*@@ scView */
  function scView() {
    var svg = document.getElementById("scsvg"); if (!svg) return;
    var v = SC.vb || scFull(), F = scFull(), z = v[2] < F[2] * 0.985; svg.setAttribute("viewBox", v.map(function (x) { return x.toFixed(2); }).join(" ")); svg.classList.toggle("zoomed", z);
    document.getElementById("sc-out").disabled = !z; document.getElementById("sc-core").textContent = z ? "전체" : "도심"; document.getElementById("sc-core").hidden = !z && SC.city === "all";
    var r = svg.getBoundingClientRect(); if (!r.width) return;
    var k = Math.max(v[2] / r.width, v[3] / r.height), seen = {}, C = geoC(SC.city);   // 화면 1px = k 단위
    C.units.forEach(function (u) { var o = boxOf(u), A = (o[2] - o[0]) * (o[3] - o[1]); if (!seen[u.u] || seen[u.u].A < A) seen[u.u] = { A: A, o: o }; });
    var put = [], left = [], hit = function (b) { return put.some(function (p) { return b[0] < p[2] && b[2] > p[0] && b[1] < p[3] && b[3] > p[1]; }); };
    var X0 = v[0] + v[2] / 2 - r.width * k / 2, Y0 = v[1] + v[3] / 2 - r.height * k / 2;   // 보이는 왼쪽 위
    // 단추(오른쪽 위)와 겹치는 자리는 비워 둔다
    if (z) put.push([X0 / k + r.width - 60, Y0 / k, X0 / k + r.width, Y0 / k + 150]);
    var N = Object.keys(seen).sort(function (p, q) { var a = HM.by[p], b = HM.by[q]; return (q === SC.sel) - (p === SC.sel) || (z ? (b ? b.pop : 0) - (a ? a.pop : 0) : seen[q].A - seen[p].A); });
    svg.querySelector(".lbls").innerHTML = N.map(function (n) {
      var o = seen[n].o, t = n.replace(/\(일부\)/, ""), s = HM.by[n], val = s ? axVal(s, SC.ax) : null, w = (o[2] - o[0]) / k, h = (o[3] - o[1]) / k, cx = (o[0] + o[2]) / 2, cy = (o[1] + o[3]) / 2;
      if (!z) {
        var tw = t.length * 11 + 4; if (n !== SC.sel && (w < tw * 0.82 || h < 24)) return "";
        var bx = [cx / k - tw / 2, cy / k - 12, cx / k + tw / 2, cy / k + 16]; if (hit(bx)) return ""; put.push(bx);
        return '<text x="' + cx.toFixed(1) + '" y="' + cy.toFixed(1) + '" style="font-size:' + (11.5 * k).toFixed(2) + 'px"' + (val != null && binOf(val, SC.ax) >= 3 ? ' class="w"' : "") + ">" + esc(t) + (val != null ? '<tspan x="' + cx.toFixed(1) + '" dy="1.15em">' + val + "</tspan>" : "") + "</text>";
      }
      if (cx < X0 || cx > X0 + r.width * k || cy < Y0 || cy > Y0 + r.height * k) return "";
      // 확대했을 때: 흰 이름표에 이름과 점수를 함께. 자리가 없으면 옆으로 조금 옮기고, 그래도 없으면 점수만
      var W = t.length * 13 + (val != null ? String(val).length * 8.5 + 6 : 0) + 14, H = 24, pick = null, mx = w / 2 + 6, my = h / 2 + 6;
      [[0, 0], [0, -13], [0, 13], [-14, 0], [14, 0], [-14, -13], [14, -13], [-14, 13], [14, 13], [0, -25], [0, 25], [-28, 0], [28, 0]].some(function (d) {
        if (Math.abs(d[0]) > mx || Math.abs(d[1]) > my) return false;
        var x = Math.max(X0 / k + W / 2 + 3, Math.min(X0 / k + r.width - W / 2 - 3, cx / k + d[0])), y = cy / k + d[1], b = [x - W / 2 - 1, y - H / 2 - 1, x + W / 2 + 1, y + H / 2 + 1];
        if (hit(b)) return false; put.push(b); pick = [x, y]; return true;
      });
      var on = n === SC.sel ? " on" : "";
      if (pick) return '<g class="tag' + on + '" transform="translate(' + (pick[0] * k).toFixed(2) + " " + (pick[1] * k).toFixed(2) + ") scale(" + k.toFixed(4) + ')"><rect x="' + (-W / 2) + '" y="' + (-H / 2) + '" width="' + W + '" height="' + H + '" rx="8"/><text y="4.7">' + esc(t) + (val != null ? '<tspan dx="5">' + val + "</tspan>" : "") + "</text></g>";
      left.push({ n: n, v: val });
      if (val == null) return "";
      var bw = 26, b2 = [cx / k - bw / 2, cy / k - 10, cx / k + bw / 2, cy / k + 10]; if (hit(b2)) return ""; put.push(b2);
      return '<g class="tag num" transform="translate(' + cx.toFixed(2) + " " + cy.toFixed(2) + ") scale(" + k.toFixed(4) + ')"><rect x="-13" y="-10" width="26" height="20" rx="7"/><text y="4.500"><tspan>' + val + "</tspan></text></g>";
    }).join("");
    var sb = document.getElementById("sc-seen"); sb.hidden = !z || !left.length;
    if (z && left.length) { sb.innerHTML = "<small>자리가 좁아 이름을 못 적은 동네</small>" + left.sort(function (a, b) { return (b.v || 0) - (a.v || 0); }).slice(0, 12).map(function (x) { return '<button type="button" class="chip" data-u="' + esc(x.n) + '">' + esc(x.n) + (x.v != null ? " <b>" + x.v + "</b>" : "") + "</button>"; }).join(""); sb.querySelectorAll("[data-u]").forEach(function (b) { b.onclick = function () { scPick(b.getAttribute("data-u"), "", true); }; }); }
  }
/*@@ scCore */
  function scCore() {   // 도심: 동(洞)들의 가운데가 몰려 있는 곳
    var X = [], Y = []; geoC(SC.city).units.forEach(function (u) { if (/[읍면]$/.test(u.n)) return; var o = boxOf(u); X.push((o[0] + o[2]) / 2); Y.push((o[1] + o[3]) / 2); });
    var q = function (L, p) { L = L.slice().sort(function (a, b) { return a - b; }); return L[Math.round((L.length - 1) * p)]; }, a = q(X, .12), b = q(X, .88), c = q(Y, .12), d = q(Y, .88), F = scFull();
    var w = Math.max(b - a, (d - c) * F[2] / F[3]) + 8; return scClamp([(a + b) / 2 - w / 2, (c + d) / 2 - w * F[3] / F[2] / 2, w, w * F[3] / F[2]]);
  }
