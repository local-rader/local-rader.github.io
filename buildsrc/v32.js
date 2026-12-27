/*@@ NEW */
  // ---------- 청주·충주 함께 보기: 점수·비교·관심은 두 도시를 한 번에, 다른 도시 동네를 누르면 그 도시로 알아서 넘어간다
  var CK = { "청주": "cheongju", "충주": "chungju" }, CN = { cheongju: "청주", chungju: "충주" }, OCK = CJ ? "cheongju" : "chungju";
  function unitsOf(sc) { return HM.sc ? HM.sc.units.filter(function (u) { return sc === "all" || u.city === sc; }) : []; }
  function cityOf(unit) { var u = HM.by && HM.by[unit]; return u ? u.city : CITY.name; }
  function guTxt(u) { return u.city === "충주" ? "충주" : u.city + " " + u.gu; }
  // 두 도시를 실제 위치·크기 비율대로 한 장에 놓는다 (home-map.json의 도시별 좌표 → 공통 좌표. 경계 파일의 위경도 범위로 계산)
  var GEO_ALL = { w: 300, h: 352, c: { "청주": [0.57725, 0, 189.734], "충주": [0.56151, 131.117, 0] } };
  function geoC(sc) {
    if (sc !== "all") return HM.geo.cities[sc];
    if (!HM.geoAll) HM.geoAll = { w: GEO_ALL.w, h: GEO_ALL.h, units: [].concat.apply([], Object.keys(GEO_ALL.c).map(function (c) { var t = GEO_ALL.c[c]; return HM.geo.cities[c].units.map(function (u) { var i = 0; return { n: u.n, u: u.u, gu: u.gu, c: c, d: u.d.replace(/-?\d+(?:\.\d+)?/g, function (x) { return (x * t[0] + t[1 + (i++ % 2)]).toFixed(2); }) }; }); })) };
    return HM.geoAll;
  }
  // 동네 이름을 그 도시에서 고를 수 있는 이름으로 바꾼다
  function placeOf(unit, as) {
    var u = HM.by && HM.by[unit], ck = u ? CK[u.city] : CITY.key; if (ck === CITY.key) return { p: hmPlaceFor(unit, as), ck: ck };
    var G = (PIDX || {})[ck] || {}, L = [].concat.apply([], Object.keys(G).map(function (g) { return G[g]; })), p = as && L.indexOf(as) >= 0 ? as : L.indexOf(unit) >= 0 ? unit : "";
    if (!p) Object.keys(HM.places || {}).some(function (k) { var n = k.replace("(충주)", ""); if (HM.places[k] === unit && L.indexOf(n) >= 0) { p = n; return true; } return false; });
    return { p: p, ck: ck };
  }
  function unitAt(p, ck) { if (ck === CITY.key) return scUnit(p); var P1 = HM.places || {}, n = (ck === "chungju" && P1[p + "(충주)"]) || P1[p] || p; return HM.by ? HM.by[n] || null : null; }
  // 다른 도시의 관심 동네 (저장 위치는 예전 그대로 도시마다 따로)
  var FKEY = { cheongju: "dr:favp", chungju: "dr:favp:chungju" }, FAVO = [];
  try { FAVO = JSON.parse(localStorage.getItem(FKEY[OCK]) || "[]").filter(function (x) { return typeof x === "string"; }).slice(0, 5); } catch (e) { FAVO = []; }
  function favArr(ck) { return !ck || ck === CITY.key ? FAVP : FAVO; }
  function favAll() { return FAVP.map(function (p) { return { p: p, ck: CITY.key }; }).concat(FAVO.map(function (p) { return { p: p, ck: OCK }; })); }
  // 다른 도시의 건축 기록·실거래: 필요할 때 한 번만 받는다
  var OW = [];
  function needOther(cb) {
    if (OTHER.all || OTHER.failed) return cb(); OW.push(cb); if (OW.length > 1) return;
    var n = 0, go = function () { if (OTHER.all || OTHER.failed || n++ > 300) { if (!OTHER.all) OTHER.failed = true; var w = OW; OW = []; w.forEach(function (f) { f(); }); } else setTimeout(go, 200); };
    loadOther(function () {}); go();
  }
  var OT = { d: null, loading: false, failed: false };
  function needOtherTrades(cb) {
    if (OT.d || OT.failed) return cb(); if (OT.loading) return; OT.loading = true;
    fetch(window.TN_CITIES[OCK].dir + "trades.js", { cache: "no-cache" }).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (t) { OT.d = JSON.parse(t.slice(t.indexOf("{"), t.lastIndexOf("}") + 1)); OT.loading = false; cb(); }).catch(function () { OT.loading = false; OT.failed = true; cb(); });
  }
  // 맞춤추천 후보: 전체(기본) / 청주만 / 충주만. 계산식은 그대로 두고 후보 동네만 넓힌다
  // 동네 백분위(p)는 처음부터 84곳을 함께 매긴 값이고, 새 허가·멈춘 곳·상가·대형마트 순위는 고른 후보 안에서 매긴다
  FIT.od = null; FIT.odWait = []; FIT.odFail = false;
  function loadOD(cb) {
    if (FIT.od) return cb(); FIT.odWait.push(cb); if (FIT.odWait.length > 1) return; FIT.odFail = false;
    var end = function () { var w = FIT.odWait; FIT.odWait = []; w.forEach(function (f) { f(); }); };
    fetch(window.TN_CITIES[OCK].dir + "fit.json").then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) { FIT.od = d; end(); }).catch(function () { FIT.odFail = true; end(); });
  }
  function fitScope() { return fitPick("city") || "all"; }
  function fitPool() {
    var sc = fitScope(), a = FIT.data, b = FIT.od; if (!a) return null; if (sc === CITY.name) return a; if (!b) return null; if (sc !== "all") return b;
    var x = CJ ? b : a, y = CJ ? a : b; return { meta: a.meta, apts: x.apts.concat(y.apts), units: x.units.concat(y.units) };   // 어느 도시로 들어와도 순서가 같게 청주 먼저
  }
  function fitWait(msg) {
    fitSay(msg, "자료를 불러오는 중이에요…");
    fitLoad(function () { if (fitScope() === CITY.name) return fitRun(); loadOD(function () { if (fitPool()) { fitSay(msg, ""); fitRun(); } else fitSay(msg, CN[OCK] + " 자료를 불러오지 못했어요. 잠시 뒤 다시 누르거나 첫 단계에서 '" + CITY.name + "만'을 골라 주세요.", "err"); }); });
  }
  // 단지 번호: 지금 도시 단지가 앞, 다른 도시 단지가 뒤
  function aptAt(i) { var n = FIT.data ? FIT.data.apts.length : 0; return i < n ? FIT.data && FIT.data.apts[i] : FIT.od ? FIT.od.apts[i - n] : null; }
  function aptCk(i) { return FIT.data && i < FIT.data.apts.length ? CITY.key : OCK; }
  function aptIdx(a) { var k = FIT.data.apts.indexOf(a); return k >= 0 ? k : FIT.od ? FIT.data.apts.length + FIT.od.apts.indexOf(a) : -1; }
  function aptCity(a) { return CN[aptCk(aptIdx(a))]; }
  var FAKEY = { cheongju: "dr:favapt", chungju: "dr:favapt:chungju" }, FAVAO = [];
  try { FAVAO = JSON.parse(localStorage.getItem(FAKEY[OCK]) || "[]").filter(function (x) { return typeof x === "string"; }).slice(0, 20); } catch (e) { FAVAO = []; }
  function favAptArr(ck) { return ck === CITY.key ? FAVA : FAVAO; }
  function favAptAll() {
    var f = function (L, D, base) { return L.map(function (k) { var i = D ? D.apts.findIndex(function (a) { return aptKey(a) === k; }) : -1; return { k: k, i: i < 0 ? -1 : base + i }; }); };
    return f(FAVA, FIT.data, 0).concat(f(FAVAO, FIT.od, FIT.data ? FIT.data.apts.length : 0));
  }
/*@@ toggleFavA */
  function toggleFavA(i) {
    var ck = aptCk(i), A = favAptArr(ck), k = aptKey(aptAt(i)), n = A.indexOf(k);
    if (n >= 0) { A.splice(n, 1); toast("관심 아파트에서 뺐어요"); } else if (A.length >= 20) return toast("관심 아파트는 도시마다 20곳까지 저장할 수 있어요"); else { A.push(k); toast("관심 아파트에 저장했어요"); trackEv("fav"); }
    try { localStorage.setItem(FAKEY[ck], JSON.stringify(A)); } catch (e) {}
    if (screen === "fav") drawFav();
  }
/*@@ rankOf */
  function rankOf(u, a, sc) {
    var v = axVal(u, a || "score"), L = unitsOf(sc || u.city);
    return { r: 1 + L.filter(function (x) { return axVal(x, a || "score") > v; }).length, n: L.length, tie: L.filter(function (x) { return axVal(x, a || "score") === v; }).length > 1 };
  }
/*@@ rankTxt */
  function rankTxt(u, a, sc) { var k = rankOf(u, a, sc); return (sc === "all" ? k.n + "곳 중 " : u.city + " ") + (k.tie ? "공동 " : "") + k.r + "위"; }
/*@@ axRows */
  function axRows(L, a, sel, sc) {
    var mx = a === "pop" ? Math.max.apply(null, L.map(function (x) { return x.pop; })) : 100;
    return L.map(function (u) {
      var v = axVal(u, a), k = rankOf(u, a, sc);
      return '<li><button type="button" data-u="' + esc(u.name) + '"' + (sel === u.name ? ' aria-current="true"' : "") + '><i class="rk">' + k.r + '</i><span class="nm"><b>' + esc(u.name.replace("(충주)", "")) + "</b><small>" + esc(guTxt(u)) + (smallPop(u) ? " · 주민 적음" : "") + "</small></span>" +
        '<span class="mbar"><i style="width:' + Math.round(100 * v / mx) + '%"></i></span><strong>' + (v == null ? "–" : nf(v)) + "</strong></button></li>";
    }).join("");
  }
/*@@ geoSvg */
  function geoSvg(a, id, sc) {
    sc = sc || CITY.name; var C = geoC(sc);
    return '<svg id="' + id + '" data-sc="' + sc + '" viewBox="0 0 ' + C.w + " " + C.h + '" role="img" aria-label="' + (sc === "all" ? "청주·충주" : esc(sc)) + " 동네별 " + axName(a) + ' 점수 지도"><defs><pattern id="hatch' + id + '" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--nd-bg)"/><path d="M0 0v5" stroke="var(--nd-ln)" stroke-width="1.6"/></pattern></defs><g class="units">' +
      C.units.map(function (u, i) {
        var s = HM.by[u.u], v = axVal(s, a);
        return '<path data-i="' + i + '" d="' + u.d + '" style="fill:' + (v == null ? "url(#hatch" + id + ")" : "var(--m" + (binOf(v, a) + 1) + ")") + '"><title>' + esc(u.n + (u.u !== u.n ? " (" + u.u + ")" : "") + (v == null ? " · 점수 없음" : " · " + v + "점")) + "</title></path>";
      }).join("") + '</g><g class="outl"></g><g class="lbls"></g>' + (sc === "all" ? '<g class="cityl"><text x="104" y="60">충주</text><text x="196" y="306">청주</text></g>' : "") + "</svg>";
  }
/*@@ geoOutline */
  function geoOutline(svg, unit) {
    var C = geoC(svg.getAttribute("data-sc") || CITY.name), g = svg.querySelector(".outl");
    g.innerHTML = C.units.filter(function (u) { return u.u === unit; }).map(function (u) { return '<path d="' + u.d + '"/>'; }).join("");
  }
/*@@ boxOf */
  function boxOf(u) { return u._b || (u._b = hmBox(u.d)); }
/*@@ neighborsOf */
  function neighborsOf(unit) {
    var C = HM.geo.cities[cityOf(unit)], mine = C.units.filter(function (u) { return u.u === unit; }), seen = {}, out = [];
    seen[unit] = 1;
    mine.forEach(function (m) {
      var b = boxOf(m), pad = 2;
      C.units.forEach(function (u) { if (seen[u.u]) return; var o = boxOf(u); if (o[0] > b[2] + pad || o[2] < b[0] - pad || o[1] > b[3] + pad || o[3] < b[1] - pad) return; seen[u.u] = 1; out.push(u.u); });
    });
    return out;
  }
/*@@ starBtn */
  function starBtn(p, cls, ck) {
    var on = favArr(ck).indexOf(p) >= 0;
    return '<button type="button" class="star' + (cls ? " " + cls : "") + '" data-star="' + esc(p) + '" data-ck="' + (ck || CITY.key) + '" aria-pressed="' + on + '" aria-label="' + esc(p) + (on ? " 관심에서 빼기" : " 관심에 저장") + '">' + ic("bookmark") + "<span>" + (on ? "저장됨" : "저장") + "</span></button>";
  }
/*@@ toggleFavP */
  function toggleFavP(p, ck) {
    if (!p || p === "all") return; ck = ck || CITY.key;
    var A = favArr(ck), i = A.indexOf(p);
    if (i >= 0) { A.splice(i, 1); toast(jo(p, "을", "를") + " 관심에서 뺐어요"); }
    else if (A.length >= 5) { toast("관심 동네는 도시마다 5곳까지 넣을 수 있어요"); return; }
    else { A.push(p); toast(jo(p, "을", "를") + " 관심에 저장했어요"); trackEv("fav"); }
    if (ck === CITY.key) saveFavP(); else try { localStorage.setItem(FKEY[ck], JSON.stringify(A)); } catch (e) {}
    drawFavUI();
    if (screen === "home") drawHomeFav();
    if (screen === "fav") drawFav();
  }
/*@@ drawFavUI */
  function drawFavUI() {   // 화면에 있는 저장 단추를 모두 지금 상태로 맞춘다
    document.querySelectorAll("[data-star]").forEach(function (b) {
      var p = b.getAttribute("data-star"), on = favArr(b.getAttribute("data-ck")).indexOf(p) >= 0;
      b.setAttribute("aria-pressed", String(on)); b.setAttribute("aria-label", p + (on ? " 관심에서 빼기" : " 관심에 저장")); b.querySelector("span").textContent = on ? "저장됨" : "저장";
    });
  }
/*@@ hmOpenUnit */
  function hmOpenUnit(unit, bound) {
    trackEv("homemap");
    if (cityOf(unit) !== CITY.name) { var o = placeOf(unit, bound); return goCity(o.ck, o.p, o.p ? "#report" : "#score"); }
    var p = hmPlaceFor(unit, bound);
    if (p) goPlace(p, "report");
    else { LV.pick = unit; LV.pickFor = state.place; location.hash = "#livable"; }
  }
/*@@ drawHomeMap */
  function drawHomeMap() {
    var box = document.getElementById("hmap");
    if (!HM.geo || !HM.sc) {
      if (HM.failed) { box.innerHTML = '<p class="empty">지도를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>'; return; }
      loadHomeMap(function () { if (screen === "home") { drawHomeMap(); drawAxRank(); drawHomeFav(); } });
      return;
    }
    if (HM.drawn !== "all") {
      box.innerHTML = geoSvg("score", "hmsvg", "all"); HM.drawn = "all";
      box.querySelector("svg").addEventListener("click", function (e) {
        var t = e.target.closest("path[data-i]"); if (!t) return;
        var u = geoC("all").units[+t.getAttribute("data-i")]; HM.sel = u.n; HM.selU = u.u; trackEv("homemap"); hmPick();
      });
      var L = sortedUnits(unitsOf("all"), "score");
      document.getElementById("hm-top").innerHTML = L.slice(0, 5).map(function (u) { return '<li><button type="button" data-u="' + esc(u.name) + '"><i>' + rankOf(u, "score", "all").r + "</i><span><b>" + esc(u.name.replace("(충주)", "")) + "</b><small>" + u.city + "</small></span><strong>" + u.score + "</strong></button></li>"; }).join("");
      document.querySelectorAll("#hm-top [data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); hmOpenUnit(b.getAttribute("data-u"), ""); }; });
      document.getElementById("hm-n").textContent = "청주·충주 " + L.length + "곳";
      if (L.length > 1) document.getElementById("home-ai-ex").textContent = jo(L[0].name, "이랑", "랑") + " " + jo(L[1].name, "은", "는") + " 뭐가 달라?";
    }
    hmPick();
  }
/*@@ hmPick */
  function hmPick() {
    var el = document.getElementById("hmap-pick"), svg = document.getElementById("hmsvg"), s = HM.by[HM.selU];
    if (!svg) return; geoOutline(svg, HM.selU || "");
    if (!HM.selU) { el.innerHTML = ""; return; }
    el.innerHTML = "<span><b>" + esc(HM.sel) + "</b><small>" + esc(s ? guTxt(s) : "") + (s && HM.sel !== s.name.replace("(충주)", "") ? " · " + esc(s.name) + " 점수" : "") + "</small></span>" + (s ? "<strong>" + s.score + "점</strong><small>" + rankTxt(s, "score", "all") + "</small>" : "<small>점수 없음</small>") + (s ? '<button type="button" class="btn solid" id="hp-go">자세히</button>' : "");
    if (s) document.getElementById("hp-go").onclick = function () { hmOpenUnit(HM.selU, HM.sel); };
  }
/*@@ drawAxRank */
  function drawAxRank() {
    axChips(document.getElementById("ax-chips"), HM.ax, function (a) { HM.ax = a; trackEv("ranksort"); drawAxRank(); });
    var ol = document.getElementById("ax-rank");
    if (!HM.sc) { ol.innerHTML = '<li class="skel skel-rows"></li>'; return; }
    ol.innerHTML = axRows(sortedUnits(unitsOf("all"), HM.ax).slice(0, 5), HM.ax, "", "all");
    ol.querySelectorAll("[data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); hmOpenUnit(b.getAttribute("data-u"), ""); }; });
  }
/*@@ growRows */
  function growRows() {
    var t = GR.d && GR.d.bj; if (!t) return [];
    return Object.keys(t.units).map(function (n) { var r = t.units[n]; return { n: n, gu: r.city === "충주" ? "충주" : r.city + " " + r.gu, city: r.city, g3: r.g3, g1: r.g1, p0: r.p0, p1: r.p1, small: r.small }; })
      .filter(function (r) { return r.g3 != null; }).sort(function (a, b) { return b.g3 - a.g3; });
  }
/*@@ drawHomeNews */
  function drawHomeNews() {
    var inBM = function (d) { return d.slice(0, 7) === BM; }, all = rows.concat(OTHER.all || []), dn2 = function (r) { return (r.other || CITY.key) + "|" + dongOf(r); };
    var cand = all.filter(function (r) { return r.known && NEW[r.gb] && r.area > 0 && evIn(r, inBM); })
      .map(function (r) { return { r: r, st: evIn(r, inBM), sc: r.area + (+r.hhld || 0) * 85 }; })
      .sort(function (a, b) { return b.sc - a.sc; });
    var seen = {}, per = {}, top = [], lim = OTHER.all ? 2 : 3;   // 두 도시를 함께 볼 때는 도시마다 큰 것 두 건씩
    for (var i = 0; i < cand.length; i++) { var k = dn2(cand[i].r), c = k.split("|")[0]; if (seen[k] || (per[c] || 0) >= lim) continue; seen[k] = 1; per[c] = (per[c] || 0) + 1; top.push(cand[i]); }
    var ul = document.getElementById("news-l");
    ul.innerHTML = top.length ? top.map(function (x) { return newsLi(x.r, x.st, dongOf(x.r), false).replace("<button ", '<button data-ck="' + (x.r.other || CITY.key) + '" ').replace('<span class="nd">', '<span class="nd"><em>' + CN[x.r.other || CITY.key] + "</em>"); }).join("") : '<li class="empty">' + monthName(BM) + " 기록이 아직 없어요.</li>";
    ul.querySelectorAll("button").forEach(function (b) {
      b.onclick = function () { var dn = b.getAttribute("data-p"), ck = b.getAttribute("data-ck"); trackEv("homenewsitem"); if (ck !== CITY.key) goCity(ck, dn, "#report"); else if (validPlace(dn)) goPlace(dn, "report"); else location.hash = "#outlook"; };
    });
    var cnt = function (R) { var a = 0, k = 0; R.forEach(function (r) { if (r.pms && inBM(r.pms)) { a++; if (r.known) k++; } }); return [a, k]; }, x = cnt(rows), y = OTHER.all ? cnt(OTHER.all) : null;
    document.getElementById("news-meta").textContent = monthName(BM) + " 새 허가는 " + CITY.name + " 전체 " + nf(x[0]) + "건(용도 확인 " + nf(x[1]) + ")" + (y ? ", " + CN[OCK] + " 전체 " + nf(y[0]) + "건(용도 확인 " + nf(y[1]) + ")" : OTHER.failed ? " (" + CN[OCK] + " 자료는 불러오지 못했어요)" : "") + "이에요. 자료가 다 들어온 가장 최근 달이에요.";
    // 다른 도시 기록은 이 카드가 보일 때 받는다
    if (!OTHER.all && !OTHER.failed && !HM.nw) { HM.nw = 1; var card = document.getElementById("home-news"), get = function () { needOther(function () { if (screen === "home") drawHomeNews(); }); }; if (window.IntersectionObserver) { var io = new IntersectionObserver(function (e) { if (e.some(function (z) { return z.isIntersecting; })) { io.disconnect(); get(); } }, { rootMargin: "200px" }); io.observe(card); } else get(); }
  }
/*@@ drawHomeFav */
  function drawHomeFav() {
    var box = document.getElementById("home-fav"), A = favAll();
    if (!A.length) { box.innerHTML = ""; return; }
    box.innerHTML = '<div class="card"><div class="card-head"><h2>관심 동네 소식</h2><a class="linkbtn" href="#fav">모두 보기' + ic("right") + '</a></div><ul class="hf">' + A.map(function (f) {
      var p = f.p, here = f.ck === CITY.key, u = unitAt(p, f.ck), nn = here ? favNewCount(p) : 0, o3 = fromN(3), n = { p: 0, w: 0 }, R = here ? rows : OTHER.all;
      if (R) R.forEach(function (r) { if (!r.known || !inPlace(r, p)) return; if (since(r.pms, o3)) n.p++; if (NEW[r.gb] && r.stcns && !r.apr && !r.stall) n.w++; });
      return '<li><button type="button" class="fname' + (nn ? " hasnew" : "") + '" data-fgo="' + esc(p) + '" data-ck="' + f.ck + '"><b>' + esc(p) + (nn ? '<span class="favnew">새 소식 ' + nf(nn) + "</span>" : "") + "</b><small>" + CN[f.ck] + (R ? " · 최근 3달 새 허가 " + nf(n.p) + "건, 공사 중 " + nf(n.w) + "곳" : "") + "</small>" + (u ? "<strong>" + u.score + "점</strong>" : "") + "</button></li>";
    }).join("") + "</ul></div>";
    box.querySelectorAll("[data-fgo]").forEach(function (b) { b.onclick = function () { if (b.classList.contains("hasnew")) trackEv("favbadge"); goAny(b.getAttribute("data-fgo"), b.getAttribute("data-ck"), "report"); }; });
    if (FAVO.length && !OTHER.all && !OTHER.failed) needOther(function () { if (screen === "home") drawHomeFav(); });
  }
  function goAny(p, ck, view) { if (ck && ck !== CITY.key) goCity(ck, p, "#" + view); else goPlace(p, view); }
/*@@ drawScore */
  function drawScore() {
    document.getElementById("sc-body").setAttribute("data-view", SC.view);
    document.querySelectorAll("[data-scv]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-scv") === SC.view)); });
    document.querySelectorAll("[data-scc]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-scc") === SC.city)); });
    axChips(document.getElementById("sc-axes"), SC.ax, function (a) { SC.ax = a; trackEv("ranksort"); drawScore(); });
    if (!HM.sc || !HM.geo) {
      if (HM.failed) { document.getElementById("sc-svg").innerHTML = '<p class="empty">지도를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>'; return; }
      return loadHomeMap(function () { if (screen === "score") drawScore(); });
    }
    if (!SC.sel && state.place !== "all") { var u0 = scUnit(state.place); if (u0) { SC.sel = u0.name; SC.as = state.place; } }
    if (SC.sel && SC.city !== "all" && cityOf(SC.sel) !== SC.city) { SC.sel = ""; SC.as = ""; }
    var key = SC.city + SC.ax, box = document.getElementById("sc-svg"), U = unitsOf(SC.city), nm = SC.city === "all" ? "청주·충주" : SC.city;
    if (SC.drawn !== key) { box.innerHTML = geoSvg(SC.ax, "scsvg", SC.city); SC.drawn = key; scWire(box.querySelector("svg")); }
    geoOutline(document.getElementById("scsvg"), SC.sel); scView();
    document.getElementById("sc-legend").innerHTML = rampHtml(SC.ax);
    var gus = [], gs = document.getElementById("sc-gu"); U.forEach(function (u) { if (gus.indexOf(u.gu) < 0) gus.push(u.gu); }); gus.sort();
    if (SC.city === "all") gus = []; if (gus.indexOf(SC.gu) < 0) SC.gu = "";
    gs.hidden = gus.length < 2; gs.innerHTML = '<option value="">' + nm + " 전체</option>" + gus.map(function (g) { return "<option>" + esc(g) + "</option>"; }).join(""); gs.value = SC.gu;
    document.getElementById("sc-sort").value = SC.sort;
    var a = SC.sort === "pop" ? "pop" : SC.ax, L = sortedUnits(U.filter(function (u) { return !SC.gu || u.gu === SC.gu; }), a), ol = document.getElementById("sc-list");
    ol.innerHTML = axRows(L, a, SC.sel, SC.city);
    ol.querySelectorAll("[data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); scPick(b.getAttribute("data-u"), ""); }; });
    scSide();
    document.getElementById("sc-note").textContent = "순위는 " + nm + " " + U.length + "곳 안에서 매기고, 점수가 같으면 공동 순위예요. 점수 자체는 청주·충주 84곳을 함께 비교한 상대 점수라 도시를 바꿔도 같아요. ‘주민 적음’은 3천 명 미만이라 점수가 크게 흔들릴 수 있는 곳이에요.";
  }
/*@@ unitCard */
  function unitCard(u, as) {
    var X = axSorted(u), hi = X[0], lo = X[X.length - 1], o = placeOf(u.name, as), nb = neighborsOf(u.name).slice(0, 8), nm = u.name.replace("(충주)", "");
    return '<div class="uc"><div class="uc-h"><div><h2>' + esc(as || nm) + "</h2><p>" + esc(guTxt(u)) + (as && as !== nm ? " · " + esc(u.name) + "으로 묶어 계산" : "") + "</p></div>" + (o.p ? starBtn(o.p, "", o.ck) : "") + "</div>" +
      '<div class="uc-s"><strong>' + u.score + "<small>점</small></strong><span>종합 " + rankTxt(u, "score", SC.city) + (SC.ax !== "score" ? "<br><b>" + SC.ax + " " + axVal(u, SC.ax) + "점</b> · " + rankTxt(u, SC.ax, SC.city) : "") + (SC.city === "all" ? "<br>" + rankTxt(u) : "") + "</span></div>" +
      '<dl class="uc-x"><div><dt>가장 높은 분야</dt><dd>' + ic(AX_IC[hi.a]) + hi.a + " <b>" + hi.v + "</b></dd></div><div><dt>상대적으로 낮은 분야</dt><dd>" + ic(AX_IC[lo.a]) + lo.a + " <b>" + lo.v + "</b></dd></div></dl>" +
      (smallPop(u) ? '<p class="hint">주민이 ' + nf(u.pop) + "명으로 적어서 점수가 크게 흔들릴 수 있어요.</p>" : "") +
      '<div class="uc-a"><button type="button" class="btn solid" data-uopen>상세 분석</button><button type="button" class="btn" data-cmpwith="' + esc(u.name) + '">' + ic("scale") + "비교하기</button></div>" +
      (nb.length ? '<div class="uc-n"><p>이웃 동네</p><div>' + nb.map(function (n) { var s = HM.by[n]; return '<button type="button" class="chip" data-nb="' + esc(n) + '">' + esc(n) + (s ? " <b>" + axVal(s, SC.ax) + "</b>" : "") + "</button>"; }).join("") + "</div></div>" : "") + "</div>";
  }
/*@@ scFull */
  function scFull() { var C = geoC(SC.city); return [0, 0, C.w, C.h]; }
/*@@ cpFix */
  function cpFix() {
    if (!HM.by) return; var L = sortedUnits(cityUnits(), "score"), ok = function (n) { return !!HM.by[n]; };
    if (!ok(CP.a)) { var u = scUnit(state.place); CP.a = u ? u.name : L[0].name; }
    if (!ok(CP.b) || CP.b === CP.a) CP.b = (L.filter(function (x) { return x.name !== CP.a; })[0] || {}).name;
  }
/*@@ unitStats */
  function unitStats(n) {
    var S = unitPlaces(n), a3 = fromN(3), o = { pms: 0, st: 0, apr: 0, work: 0, stall: 0, deals: null, med: null }, here = cityOf(n) === CITY.name, R = here ? rows : OTHER.all, T = here ? window.TRADES : OT.d;
    o.wait = !R; o.waitT = !T;
    (R || []).forEach(function (r) {
      if (!S[r.place.split(" ")[0]]) return; if (r.stall) o.stall++; if (!r.known) return;
      if (since(r.pms, a3)) o.pms++; if (since(r.stcns, a3)) o.st++; if (since(r.apr, a3)) o.apr++; if (NEW[r.gb] && r.stcns && !r.apr && !r.stall) o.work++;
    });
    if (T) { var okp = T.places.map(function (k) { return !!S[k.split("|")[1].split(" ")[0]]; }), v = T.rows.filter(function (r) { return r[0] === 0 && okp[r[1]]; }).map(function (r) { return r[3]; }); o.deals = v.length; o.med = tMedian(v); }
    return o;
  }
/*@@ pickUnit */
  function pickUnit(title, cur, cb, all) {
    var L = unitsOf("all").slice().sort(function (a, b) { return (a.city === CITY.name ? 0 : 1) - (b.city === CITY.name ? 0 : 1) || a.name.localeCompare(b.name, "ko"); });
    openSheet("pick", title, '<div class="rk-ctl"><input type="search" id="pu-q" placeholder="동네 이름 (청주·충주)" aria-label="동네 이름으로 찾기"></div>' + (all ? '<div class="pick-all"><button type="button" class="chip" data-all="cheongju">청주 전체</button><button type="button" class="chip" data-all="chungju">충주 전체</button></div>' : "") + '<div class="pick-list" id="pu-l">' + L.map(function (u) { return '<button type="button" data-u="' + esc(u.name) + '" aria-pressed="' + (u.name === cur) + '"><span><b>' + esc(u.name.replace("(충주)", "")) + "</b><small>" + esc(guTxt(u)) + "</small></span><strong>" + u.score + "</strong></button>"; }).join("") + "</div>");
    var B = document.querySelectorAll("#pu-l [data-u]");
    B.forEach(function (b) { b.onclick = function () { closeSheet(); cb(b.getAttribute("data-u")); }; });
    document.querySelectorAll("#sheet-body [data-all]").forEach(function (b) { b.onclick = function () { closeSheet(); all(b.getAttribute("data-all")); }; });
    document.getElementById("pu-q").oninput = function () { var q = this.value.trim(); B.forEach(function (b) { var n = b.getAttribute("data-u"); b.hidden = !!q && n.indexOf(q) < 0 && !Object.keys(unitPlaces(n)).some(function (k) { return k.indexOf(q) >= 0; }); }); };
  }
/*@@ openPlacePicker */
  function openPlacePicker() {
    var btn = function (v, t, ck) { return '<button type="button" data-pp="' + esc(v) + '" data-ck="' + ck + '" aria-pressed="' + (ck === CITY.key && state.place === v) + '">' + esc(t) + "</button>"; };
    var G = (PIDX || {})[OCK] || {}, F = favAll();
    var sec = function (ck, gus, areas) { return '<div class="pp-sec"><h3 class="pp-city">' + CN[ck] + '</h3><div class="favbar inline">' + btn("all", CN[ck] + " 전체", ck) + (gus.length > 1 ? gus.map(function (g) { return btn(g, g + " 전체", ck); }).join("") : "") + "</div>" + gus.map(function (g) { return (gus.length > 1 ? '<p class="lfh4">' + esc(g) + "</p>" : "") + '<div class="favbar inline">' + (areas[g] || []).map(function (a) { return btn(a, a, ck); }).join("") + "</div>"; }).join("") + "</div>"; };
    openSheet("place", "어느 동네를 볼까요?", '<div class="rk-ctl"><input type="search" id="pp-q" placeholder="동네 이름 (예: 오송읍, 호암동)" aria-label="동네 이름으로 찾기"></div><div class="pp-list" id="pp-list">' +
      (F.length ? '<div class="pp-fav"><p class="lfh4">관심 동네</p><div class="favbar inline">' + F.map(function (f) { return btn(f.p, f.p, f.ck); }).join("") + "</div></div>" : "") + sec(CITY.key, GU_LIST, areasOf) + (Object.keys(G).length ? sec(OCK, Object.keys(G), G) : "") + '<p class="empty" id="pp-no" hidden>그 이름의 동네가 없어요. 다른 이름으로 찾아보세요.</p></div>');
    var list = document.getElementById("pp-list");
    list.querySelectorAll("[data-pp]").forEach(function (b) {
      b.onclick = function () { var v = b.getAttribute("data-pp"), ck = b.getAttribute("data-ck"); if (ck !== CITY.key) return goCity(ck, v === "all" ? "" : v); closeSheet(); if (state.place !== v) { state.place = v; changed(); } };
    });
    document.getElementById("pp-q").oninput = function () {
      var q = this.value.trim();
      list.querySelectorAll("[data-pp]").forEach(function (b) { b.hidden = !!q && b.textContent.indexOf(q) < 0; });
      list.querySelectorAll(".lfh4").forEach(function (h) { h.hidden = !!q; }); var fv = list.querySelector(".pp-fav"); if (fv) fv.hidden = !!q;
      list.querySelectorAll(".pp-sec").forEach(function (s) { s.hidden = !s.querySelector("[data-pp]:not([hidden])"); s.querySelectorAll(".favbar").forEach(function (f) { f.hidden = !f.querySelector("[data-pp]:not([hidden])"); }); });
      var no = document.getElementById("pp-no"); no.hidden = !!list.querySelector(".pp-sec:not([hidden])");
    };
  }
/*@@ favCard */
  function favCard(p, ck) {
    var here = !ck || ck === CITY.key; ck = ck || CITY.key;
    var u = unitAt(p, ck), nn = here ? favNewCount(p) : 0, hi = u ? axSorted(u)[0] : null, o, line, S;
    var T1 = { "교통": "교통이 편한 동네", "교육": "교육 여건이 강한 동네", "환경": "녹지·환경이 강한 동네", "주거": "주거 여건이 강한 동네", "생활 편의": "생활시설이 가까운 동네", "활력": "젊고 활기 있는 동네" };
    if (here) o = townSummary(p);
    else if (OTHER.all) { o = { pms: 0, st: 0, done: 0, building: 0 }; var a3 = fromN(3); OTHER.all.forEach(function (r) { if (!r.known || !placeOkP(r, p)) return; if (since(r.pms, a3)) o.pms++; if (since(r.stcns, a3)) o.st++; if (since(r.apr, a3)) o.done++; if (NEW[r.gb] && r.stcns && !r.apr && !r.stall) o.building++; }); }
    var act = o ? o.pms + o.st + o.done : 0;
    line = !o ? (OTHER.failed ? "건축 기록을 불러오지 못했어요" : "소식을 불러오는 중이에요") : o.building ? "지금 " + nf(o.building) + "곳이 공사 중이에요" : act ? "최근 3달 동안 건축 기록이 " + nf(act) + "건 있어요" : "최근 3달 동안 새 건축 기록이 없어요";
    S = function (v, t, b) { return '<a href="#' + v + '" data-fgo="' + v + '" data-p="' + esc(p) + '" data-ck="' + ck + '"><small>' + t + "</small><b>" + b + "</b></a>"; };
    return '<article class="card fvc"><div class="fvc-h">' + townShape(u ? u.name : p) + '<button type="button" class="fvc-n" data-fgo="report" data-p="' + esc(p) + '" data-ck="' + ck + '"><b>' + esc(p) + "</b>" + (nn ? '<span class="favnew">새 소식 ' + nf(nn) + "</span>" : "") + "<small>" + esc(u ? guTxt(u) : CN[ck]) + "</small>" + (u ? "<strong>" + u.score + "<small>점</small></strong>" : "") + "</button>" + starBtn(p, "ico", ck) + "</div>" +
      (hi ? '<p class="fvc-t">' + art(AX_ART[hi.a]) + "<span><b>" + T1[hi.a] + "</b><small>여섯 분야 중 " + hi.a + " 점수가 가장 높아요</small></span></p>" : "") + (u ? axMini(u) : "") +
      '<details class="fold in"><summary>' + line + '</summary><div class="fvc-k">' + (o ? S("map", "허가·착공·완공 (최근 3달)", nf(o.pms) + " · " + nf(o.st) + " · " + nf(o.done)) + S("supply", "공사 중", nf(o.building) + "곳") : "") + S("aging", "30년 넘은 건물", here ? (o.ag && o.ag.n ? pct(o.ag.a30, o.ag.n) + "%" : "–") : "보기") + S("trade", "아파트 거래 " + (here ? o.trRange || "" : ""), here ? (o.tr3 != null ? nf(o.tr3) + "건" : "–") : "보기") + "</div></details></article>";
  }
/*@@ findTowns */
  function findTowns(q) {   // 두 도시 동네를 같은 순서로. '충주 연수동'처럼 도시를 붙이면 그 도시만
    var m = /^(청주|충주)(?:시|\s)?\s*(.*)$/.exec(q.trim()), only = m && m[2].replace(/\s+/g, "") ? CK[m[1]] : "", k = (only ? m[2] : q).replace(/\s+/g, ""), out = [], G = (PIDX || {})[OCK] || {};
    var hit = function (a) { var b = a.replace(/\s+/g, ""); return b.indexOf(k) === 0 ? 0 : b.indexOf(k) > 0 ? 1 : -1; };
    var add = function (a, ck) { if (only && only !== ck) return; var h = hit(a); if (h >= 0) out.push({ n: a, o: h, city: ck }); };
    GU_LIST.concat(areas).forEach(function (a) { add(a, CITY.key); });
    Object.keys(G).forEach(function (g) { G[g].forEach(function (a) { add(a, OCK); }); });
    return out.sort(function (a, b) { return a.o - b.o || a.n.length - b.n.length || a.n.localeCompare(b.n, "ko") || (a.city < b.city ? -1 : 1); });
  }
/*@@ findApts */
  function findApts(q) {
    if (!FIT.data) return [];
    var k = q.replace(/\s+/g, "").toLowerCase(), N = FIT.data.apts.length + (FIT.od ? FIT.od.apts.length : 0), out = [];
    for (var i = 0; i < N; i++) { var a = aptAt(i), n = String(a[1]).replace(/\s+/g, "").toLowerCase(), p = n.indexOf(k); if (p >= 0 || (a[0] + n).indexOf(k) >= 0 || (CN[aptCk(i)] + n).indexOf(k) >= 0) out.push({ i: i, o: p < 0 ? 9 : p, hh: a[8] || 0 }); }
    return out.sort(function (a, b) { return a.o - b.o || b.hh - a.hh; });
  }
/*@@ goTown */
  function goTown(n, city) {
    city = city || CITY.key; addRecent({ k: "town", l: n, ck: city });
    if (city !== CITY.key) return goCity(city, n, "#report");
    goPlace(n, "report");
  }
/*@@ goSite */
  function siteHits(R, q) { var k = q.replace(/\s+/g, ""); return (R || []).filter(function (r) { return (r.addr + (r.name || "") + (r.purp || "") + r.use).replace(/\s+/g, "").indexOf(k) >= 0; }).length; }
  function handOff(k, q) { try { sessionStorage.setItem("tn:go", JSON.stringify({ k: k, q: q })); } catch (e) {} goCity(OCK, "", k === "near" ? "#near" : "#map"); }   // 다른 도시 화면으로 검색어를 한 번만 넘긴다
  function showSite(q) { state.q = q; state.ev = "all"; state.period = "all"; state.place = "all"; document.getElementById("q").value = q; changed(); location.hash = "#map"; }
  function goSite(q) {
    addRecent({ k: "site", l: q });
    var m = /^(청주|충주)(?:시|\s)\s*(.+)$/.exec(q.trim()), v = m ? m[2] : q;
    if (m) return CK[m[1]] === CITY.key ? showSite(v) : handOff("site", v);
    if (siteHits(rows, v)) return showSite(v);
    toast("찾는 중이에요…"); needOther(function () { if (siteHits(OTHER.all, v)) handOff("site", v); else showSite(v); });   // 지금 도시에 없으면 다른 도시에서 찾는다
  }
/*@@ goApt */
  function goApt(i) { var a = aptAt(i); addRecent({ k: "apt", l: a[1], u: a[0], ck: aptCk(i) }); openApt(i); }
/*@@ saveRecent */
  function saveRecent() { try { localStorage.setItem("tn:recent", JSON.stringify(RECENT)); localStorage.removeItem("tn:recent:chungju"); } catch (e) {} }
