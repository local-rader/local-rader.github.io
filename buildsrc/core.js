  // ---------- 새 화면 공통 (2026-12 리디자인)
  function ic(n, c) { return '<svg class="i' + (c ? " " + c : "") + '" aria-hidden="true"><use href="#i-' + n + '"/></svg>'; }
  var AX = ["교통", "교육", "환경", "주거", "생활 편의", "활력"];
  var AX_IC = { "교통": "bus", "교육": "edu", "환경": "tree", "주거": "house", "생활 편의": "store", "활력": "users" };
  function axName(a) { return a === "score" ? "종합" : a; }
  function axVal(u, a) { return !u ? null : a === "score" ? u.score : a === "pop" ? u.pop : (u.axes || {})[a]; }
  function cityUnits() { return HM.sc ? HM.sc.units.filter(function (u) { return u.city === CITY.name; }) : []; }
  // 도시 안 순위. 같은 점수는 같은 순위(공동)로 본다
  function rankOf(u, a) {
    var v = axVal(u, a || "score"), L = cityUnits();
    return { r: 1 + L.filter(function (x) { return axVal(x, a || "score") > v; }).length, n: L.length, tie: L.filter(function (x) { return axVal(x, a || "score") === v; }).length > 1 };
  }
  function rankTxt(u, a) { var k = rankOf(u, a); return CITY.name + " " + (k.tie ? "공동 " : "") + k.r + "위"; }
  function sortedUnits(L, a) { return L.slice().sort(function (x, y) { return axVal(y, a) - axVal(x, a) || x.name.localeCompare(y.name, "ko"); }); }
  function scUnit(p) { return HM.sc ? unitOfIn({ places: HM.places || {} }, HM.by, p) : null; }
  function smallPop(u) { return u.pop && u.pop < 3000; }
  function axSorted(u) { return AX.map(function (a) { return { a: a, v: u.axes[a] }; }).filter(function (x) { return x.v != null; }).sort(function (x, y) { return y.v - x.v; }); }
  // 색 구간: 종합은 45·55·65·75점, 분야는 20점 간격 (분야 점수는 0~100에 고르게 퍼진 백분위라 간격이 다르다)
  function binsOf(a) { return a === "score" ? [45, 55, 65, 75] : [20, 40, 60, 80]; }
  function binOf(v, a) { var b = binsOf(a), i = 0; while (i < b.length && v >= b[i]) i++; return i; }
  function rampHtml(a) {
    var b = binsOf(a), t = ["~" + (b[0] - 1), b[0] + "~", b[1] + "~", b[2] + "~", b[3] + "~"];
    return '<div class="ramp big"><i class="ramp5">' + t.map(function (x) { return "<b><em>" + x + "</em></b>"; }).join("") + '</i></div><span class="nd-key"><i></i>점수 없음</span>';
  }
  function axChips(box, cur, pick) {
    box.innerHTML = ["score"].concat(AX).map(function (a) { return '<button type="button" class="chip" data-ax="' + a + '" aria-pressed="' + (a === cur) + '">' + axName(a) + "</button>"; }).join("");
    box.querySelectorAll("[data-ax]").forEach(function (b) { b.onclick = function () { var a = b.getAttribute("data-ax"); pick(a); var n = box.querySelector('[data-ax="' + a + '"]'); if (n) n.focus({ preventScroll: true }); }; });
  }
  // 순위 줄: 순위 · 이름 · 막대 · 점수. sel이 있으면 그 동네를 강조한다
  function axRows(L, a, sel) {
    return L.map(function (u) {
      var v = axVal(u, a), k = rankOf(u, a), pop = a === "pop";
      return '<li><button type="button" data-u="' + esc(u.name) + '"' + (sel === u.name ? ' aria-current="true"' : "") + '><i class="rk">' + k.r + '</i><span class="nm"><b>' + esc(u.name) + "</b><small>" + esc(u.gu) + (smallPop(u) ? " · 주민 적음" : "") + "</small></span>" +
        '<span class="mbar"><i style="width:' + (pop ? Math.round(100 * v / Math.max.apply(null, L.map(function (x) { return x.pop; }))) : v) + '%"></i></span><strong>' + (v == null ? "–" : nf(v)) + "</strong></button></li>";
    }).join("");
  }
  // 동네 경계 지도(SVG). 값이 없는 곳은 빗금으로 따로 표시한다
  function geoSvg(a, id) {
    var C = HM.geo.cities[CITY.name];
    return '<svg id="' + id + '" viewBox="0 0 ' + C.w + " " + C.h + '" role="img" aria-label="' + esc(CITY.name) + " 동네별 " + axName(a) + ' 점수 지도"><defs><pattern id="hatch' + id + '" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="var(--nd-bg)"/><path d="M0 0v5" stroke="var(--nd-ln)" stroke-width="1.6"/></pattern></defs><g class="units">' +
      C.units.map(function (u, i) {
        var s = HM.by[u.u], v = axVal(s, a);
        return '<path data-i="' + i + '" d="' + u.d + '" style="fill:' + (v == null ? "url(#hatch" + id + ")" : "var(--m" + (binOf(v, a) + 1) + ")") + '"><title>' + esc(u.n + (u.u !== u.n ? " (" + u.u + ")" : "") + (v == null ? " · 점수 없음" : " · " + v + "점")) + "</title></path>";
      }).join("") + '</g><g class="outl"></g><g class="lbls"></g></svg>';
  }
  function geoOutline(svg, unit) {
    var C = HM.geo.cities[CITY.name], g = svg.querySelector(".outl");
    g.innerHTML = C.units.filter(function (u) { return u.u === unit; }).map(function (u) { return '<path d="' + u.d + '"/>'; }).join("");
  }
  function hmBox(d) {
    var n = d.match(/-?\d+(\.\d+)?/g).map(Number), x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (var i = 0; i + 1 < n.length; i += 2) { x0 = Math.min(x0, n[i]); x1 = Math.max(x1, n[i]); y0 = Math.min(y0, n[i + 1]); y1 = Math.max(y1, n[i + 1]); }
    return [x0, y0, x1, y1];
  }
  function boxOf(u) { if (!HM.box) HM.box = {}; var k = CITY.name + u.n; return HM.box[k] || (HM.box[k] = hmBox(u.d)); }
  function neighborsOf(unit) {
    var C = HM.geo.cities[CITY.name], mine = C.units.filter(function (u) { return u.u === unit; }), seen = {}, out = [];
    seen[unit] = 1;
    mine.forEach(function (m) {
      var b = boxOf(m), pad = 2;
      C.units.forEach(function (u) { if (seen[u.u]) return; var o = boxOf(u); if (o[0] > b[2] + pad || o[2] < b[0] - pad || o[1] > b[3] + pad || o[3] < b[1] - pad) return; seen[u.u] = 1; out.push(u.u); });
    });
    return out;
  }
  function starBtn(p, cls) {
    var on = FAVP.indexOf(p) >= 0;
    return '<button type="button" class="star' + (cls ? " " + cls : "") + '" data-star="' + esc(p) + '" aria-pressed="' + on + '" aria-label="' + esc(p) + (on ? " 관심에서 빼기" : " 관심에 저장") + '">' + ic("bookmark") + "<span>" + (on ? "저장됨" : "저장") + "</span></button>";
  }
  document.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target : null; if (!t) return;
    var s = t.closest("[data-star]"); if (s) { e.preventDefault(); toggleFavP(s.getAttribute("data-star"), s.getAttribute("data-ck")); return; }
    var r = t.closest("[data-region]"); if (r) { openRegion(); return; }
    var p = t.closest("[data-placepick]"); if (p) { openPlacePicker(); return; }
    var c = t.closest("[data-cmpwith]"); if (c) { closeSheet(); goCompare(c.getAttribute("data-cmpwith"), ""); return; }
    var a = t.closest("[data-aigo]"); if (a) { openAsk({ src: a.getAttribute("data-aigo") }); return; }
    var v = t.closest("[data-ev]"); if (v) trackEv(v.getAttribute("data-ev"));
  });
  // 지역 고르기: 도시 목록(TN_CITIES)을 그대로 읽어, 도시가 늘어도 같은 창을 쓴다
  function openRegion() {
    var K = Object.keys(window.TN_CITIES || {});
    openSheet("region", "어느 지역을 볼까요?", '<div class="reg-list">' + K.map(function (k) { var c = window.TN_CITIES[k]; return '<button type="button" data-city="' + k + '" aria-pressed="' + (k === CITY.key) + '">' + ic("pin") + "<b>" + esc(c.name) + "</b><small>충청북도 " + esc(c.full) + "</small>" + (k === CITY.key ? ic("check") : "") + "</button>"; }).join("") + "</div>");
    document.querySelectorAll("#sheet-body [data-city]").forEach(function (b) { b.onclick = function () { goCity(b.getAttribute("data-city")); }; });
  }
  function goCity(k, place, hash) {
    if (k === CITY.key) return closeSheet();
    try { localStorage.setItem("tn:city", k); } catch (e) {}
    location.href = location.pathname + "?city=" + k + (place ? "&place=" + encodeURIComponent(place) : "") + (hash || location.hash.split("/")[0]);
  }

  // ---------- 통합 검색: 동네·아파트를 바로 제안하고, 지번·건물은 개발지도, 주소는 생활권으로 보낸다
  var RECENT = [];
  try { RECENT = JSON.parse(localStorage.getItem(SK("tn:recent")) || "[]").filter(function (x) { return x && x.l; }).slice(0, 6); } catch (e) { RECENT = []; }
  function saveRecent() { try { localStorage.setItem(SK("tn:recent"), JSON.stringify(RECENT)); } catch (e) {} }
  function addRecent(o) { RECENT = [o].concat(RECENT.filter(function (x) { return !(x.l === o.l && x.k === o.k); })).slice(0, 6); saveRecent(); }
  function findTowns(q) {
    var k = q.replace(/\s+/g, ""), out = [], oc = CJ ? "cheongju" : "chungju", G = (PIDX || {})[oc] || {};
    var hit = function (a) { var b = a.replace(/\s+/g, ""); return b.indexOf(k) === 0 ? 0 : b.indexOf(k) > 0 ? 1 : k.indexOf(CITY.name) === 0 && b.indexOf(k.replace(/^(청주|충주)시?/, "")) === 0 && k.length > 2 ? 0 : -1; };
    GU_LIST.concat(areas).forEach(function (a) { var h = hit(a); if (h >= 0) out.push({ n: a, o: h, city: CITY.key }); });
    Object.keys(G).forEach(function (g) { G[g].forEach(function (a) { var h = hit(a); if (h >= 0) out.push({ n: a, o: h + 2, city: oc }); }); });
    return out.sort(function (a, b) { return a.o - b.o || a.n.length - b.n.length || a.n.localeCompare(b.n, "ko"); });
  }
  function findApts(q) {
    if (!FIT.data) return [];
    var k = q.replace(/\s+/g, "").toLowerCase(), A = FIT.data.apts, out = [];
    for (var i = 0; i < A.length; i++) { var n = String(A[i][1]).replace(/\s+/g, "").toLowerCase(), p = n.indexOf(k); if (p >= 0 || (A[i][0] + n).indexOf(k) >= 0) out.push({ i: i, o: p < 0 ? 9 : p, hh: A[i][8] || 0 }); }
    return out.sort(function (a, b) { return a.o - b.o || b.hh - a.hh; });
  }
  function goTown(n, city) {
    if (city && city !== CITY.key) return goCity(city, n, "#report");
    addRecent({ k: "town", l: n }); goPlace(n, "report");
  }
  function goSite(q) { addRecent({ k: "site", l: q }); state.q = q; state.ev = "all"; state.period = "all"; state.place = "all"; document.getElementById("q").value = q; changed(); location.hash = "#map"; }
  function goNear(q) { addRecent({ k: "near", l: q }); location.hash = "#near"; setTimeout(function () { document.getElementById("nr-q").value = q; document.getElementById("nr-form").requestSubmit(); }, 60); }
  function goApt(i) { var a = FIT.data.apts[i]; addRecent({ k: "apt", l: a[1], u: a[0] }); openApt(i); }
  function sugBind(inp, box, opt) {
    var tm, items = [], act = -1;
    function close() { box.hidden = true; inp.setAttribute("aria-expanded", "false"); act = -1; inp.removeAttribute("aria-activedescendant"); }
    function mark(n) { var L = box.querySelectorAll("[role=option]"); if (!L.length) return; act = (n + L.length) % L.length; L.forEach(function (x, i) { x.setAttribute("aria-selected", String(i === act)); }); inp.setAttribute("aria-activedescendant", L[act].id); L[act].scrollIntoView({ block: "nearest" }); }
    function row(o, i) { return '<button type="button" role="option" aria-selected="false" tabindex="-1" id="' + box.id + "-" + i + '" data-n="' + i + '">' + ic(o.ic) + "<span><b>" + esc(o.l) + "</b>" + (o.s ? "<small>" + esc(o.s) + "</small>" : "") + "</span>" + (o.r ? "<em>" + esc(o.r) + "</em>" : "") + "</button>"; }
    function paint() {
      var q = inp.value.trim(), html = "", sec = function (t, L, x) { if (!L.length) return; html += '<p class="sg-h">' + t + (x || "") + "</p>" + L.map(function (o) { items.push(o); return row(o, items.length - 1); }).join(""); };
      items = []; act = -1;
      if (!q) {
        if (opt.townOnly || !RECENT.length) return close();
        sec("최근 검색", RECENT.map(function (x) {
          return { ic: "history", l: x.l, s: { town: "동네", apt: "아파트", site: "개발지도 검색", near: "생활권" }[x.k], go: function () {
            if (x.k === "town") return goTown(x.l); if (x.k === "site") return goSite(x.l); if (x.k === "near") return goNear(x.l);
            fitLoad(function () { var h = FIT.data.apts.findIndex(function (a) { return a[1] === x.l && a[0] === x.u; }); if (h >= 0) goApt(h); });
          } };
        }), '<button type="button" class="linkbtn" data-clr>전체 지우기</button>');
      } else {
        var T = findTowns(q).slice(0, opt.townOnly ? 8 : 5), A = opt.townOnly ? [] : findApts(q).slice(0, 5);
        sec("동네", T.map(function (t) { var u = t.city === CITY.key ? scUnit(t.n) : null; return { ic: "pin", l: t.n, s: t.city === CITY.key ? (u ? u.gu : CITY.full) : (CJ ? "청주시" : "충주시"), r: u ? u.score + "점" : "", go: function () { opt.pick ? opt.pick(t) : goTown(t.n, t.city); } }; }));
        sec("아파트", A.map(function (a) { var x = FIT.data.apts[a.i]; return { ic: "building", l: x[1], s: x[2] + (x[3] ? " · " + x[3] + "년" : "") + (x[8] ? " · " + nf(x[8]) + "세대" : ""), go: function () { goApt(a.i); } }; }));
        if (!T.length && !A.length) html += '<p class="sg-none">' + (opt.townOnly ? "‘" + esc(q) + "’ 동네를 찾지 못했어요." : "‘" + esc(q) + "’ 이름의 동네나 아파트가 없어요. 지번·건물·주소로 찾아볼까요?") + "</p>";
        if (!opt.townOnly) sec("다른 방법으로 찾기", [
          { ic: "hammer", l: "개발지도에서 ‘" + q + "’ 찾기", s: "지번, 건물 이름, 용도", go: function () { goSite(q); } },
          { ic: "store", l: "‘" + q + "’ 주변 생활 시설 보기", s: "주소나 건물 이름", go: function () { goNear(q); } }]);
      }
      if (!html) return close();
      box.innerHTML = html; box.hidden = false; inp.setAttribute("aria-expanded", "true");
      box.querySelectorAll("[data-n]").forEach(function (b) { b.onmousedown = function (e) { e.preventDefault(); }; b.onclick = function () { run(+b.getAttribute("data-n")); }; });
      var c = box.querySelector("[data-clr]"); if (c) { c.onmousedown = function (e) { e.preventDefault(); }; c.onclick = function () { RECENT = []; saveRecent(); close(); }; }
    }
    function run(i) { var o = items[i]; if (!o) return; close(); inp.value = ""; inp.blur(); trackEv("search"); o.go(); }
    inp.addEventListener("focus", function () { if (!opt.townOnly) fitLoad(function () { if (document.activeElement === inp && inp.value.trim()) paint(); }); loadHomeMap(function () {}); paint(); });
    inp.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(paint, 120); });
    inp.addEventListener("blur", function () { setTimeout(close, 120); });
    inp.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); if (box.hidden) paint(); mark(act + 1); } else if (e.key === "ArrowUp") { e.preventDefault(); mark(act - 1); }
      else if (e.key === "Escape" && !box.hidden) { e.stopPropagation(); close(); }
    });
    return { submit: function () { clearTimeout(tm); paint(); if (act >= 0) return run(act); if (items.length && inp.value.trim()) run(0); } };
  }
  (function () {
    var h = sugBind(document.getElementById("home-q"), document.getElementById("home-sug"), {});
    document.getElementById("home-search").addEventListener("submit", function (e) { e.preventDefault(); h.submit(); });
    var s = sugBind(document.getElementById("sc-q"), document.getElementById("sc-sug"), { townOnly: true, pick: function (t) { var u = unitAt(t.n, t.city); if (!u) return goTown(t.n, t.city); if (SC.city !== "all" && SC.city !== u.city) { SC.city = "all"; SC.vb = null; } scPick(u.name, t.n, true); } });
    document.getElementById("sc-search").addEventListener("submit", function (e) { e.preventDefault(); s.submit(); });
  })();

  // ---------- 홈
  function drawHome() {
    drawHomeMap(); drawAxRank(); drawHomeFav(); drawHomeNews();
    document.getElementById("hl-brief").textContent = monthName(BM) + " 부동산 브리핑";
    loadGrowth(function () {
      var L = growRows(), t = GR.d && GR.d.bj, big = L.filter(function (r) { return !r.small; });
      if (big.length) document.getElementById("hl-grow-s").textContent = "최근 3년 " + big.slice(0, 2).map(function (r) { return r.n + " " + pctTxt(r.g3); }).join(", ") + " (" + ymTxt(t.from3) + "→" + ymTxt(t.to) + ")";
    });
  }
  document.getElementById("hl-grow").onclick = function () { openGrow(); };
  document.getElementById("rank-open").onclick = function () { trackEv("rankopen"); SC.view = "list"; SC.ax = "score"; location.hash = "#score"; };
  document.getElementById("ax-all").onclick = function () { trackEv("rankopen"); SC.view = "list"; SC.ax = HM.ax; location.hash = "#score"; };
  document.getElementById("home-ai").onclick = function () { openAsk({ src: "home" }); };
  HM.ax = "score";
  function drawHomeMap() {
    var box = document.getElementById("hmap");
    if (!HM.geo || !HM.sc) {
      if (HM.failed) { box.innerHTML = '<p class="empty">지도를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>'; return; }
      loadHomeMap(function () { if (screen === "home") { drawHomeMap(); drawAxRank(); drawHomeFav(); } });
      return;
    }
    if (HM.drawn !== CITY.name) {
      box.innerHTML = geoSvg("score", "hmsvg"); HM.drawn = CITY.name;
      box.querySelector("svg").addEventListener("click", function (e) {
        var t = e.target.closest("path[data-i]"); if (!t) return;
        var u = HM.geo.cities[CITY.name].units[+t.getAttribute("data-i")]; HM.sel = u.n; HM.selU = u.u; trackEv("homemap"); hmPick();
      });
      var L = sortedUnits(cityUnits(), "score");
      document.getElementById("hm-top").innerHTML = L.slice(0, 4).map(function (u) { return '<li><button type="button" data-u="' + esc(u.name) + '"><i>' + rankOf(u).r + "</i><b>" + esc(u.name) + "</b><strong>" + u.score + "</strong></button></li>"; }).join("");
      document.querySelectorAll("#hm-top [data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); hmOpenUnit(b.getAttribute("data-u"), ""); }; });
      document.getElementById("hm-n").textContent = CITY.name + " " + L.length + "곳";
      if (L.length > 1) document.getElementById("home-ai-ex").textContent = jo(L[0].name, "이랑", "랑") + " " + jo(L[1].name, "은", "는") + " 뭐가 달라?";
    }
    hmPick();
  }
  function hmPick() {
    var el = document.getElementById("hmap-pick"), svg = document.getElementById("hmsvg"), s = HM.by[HM.selU];
    if (!svg) return; geoOutline(svg, HM.selU || "");
    if (!HM.selU) { el.innerHTML = ""; return; }
    el.innerHTML = "<span><b>" + esc(HM.sel) + "</b><small>" + esc(s ? s.gu : "") + (s && HM.sel !== s.name ? " · " + esc(s.name) + " 점수" : "") + "</small></span>" + (s ? "<strong>" + s.score + "점</strong><small>" + rankTxt(s) + "</small>" : "<small>점수 없음</small>") + '<button type="button" class="btn solid" id="hp-go">자세히</button>';
    document.getElementById("hp-go").onclick = function () { hmOpenUnit(HM.selU, HM.sel); };
  }
  function drawAxRank() {
    axChips(document.getElementById("ax-chips"), HM.ax, function (a) { HM.ax = a; trackEv("ranksort"); drawAxRank(); });
    var ol = document.getElementById("ax-rank");
    if (!HM.sc) { ol.innerHTML = '<li class="skel skel-rows"></li>'; return; }
    ol.innerHTML = axRows(sortedUnits(cityUnits(), HM.ax).slice(0, 5), HM.ax);
    ol.querySelectorAll("[data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); hmOpenUnit(b.getAttribute("data-u"), ""); }; });
  }

  // ---------- 점수지도
  var SC = { ax: "score", view: "map", sel: "", as: "", gu: "", sort: "score", vb: null, drawn: "", city: "all" };   // city: all(기본) / 청주 / 충주
  document.querySelectorAll("[data-scc]").forEach(function (b) { b.onclick = function () { SC.city = b.getAttribute("data-scc"); SC.vb = null; SC.gu = ""; drawScore(); }; });
  document.querySelectorAll("[data-scv]").forEach(function (b) { b.onclick = function () { SC.view = b.getAttribute("data-scv"); drawScore(); }; });
  document.getElementById("sc-gu").onchange = function () { SC.gu = this.value; drawScore(); };
  document.getElementById("sc-sort").onchange = function () { SC.sort = this.value; trackEv("ranksort"); drawScore(); };
  function drawScore() {
    document.getElementById("sc-body").setAttribute("data-view", SC.view);
    document.querySelectorAll("[data-scv]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-scv") === SC.view)); });
    axChips(document.getElementById("sc-axes"), SC.ax, function (a) { SC.ax = a; trackEv("ranksort"); drawScore(); });
    if (!HM.sc || !HM.geo) {
      if (HM.failed) { document.getElementById("sc-svg").innerHTML = '<p class="empty">지도를 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>'; return; }
      return loadHomeMap(function () { if (screen === "score") drawScore(); });
    }
    if (!SC.sel && state.place !== "all") { var u0 = scUnit(state.place); if (u0) { SC.sel = u0.name; SC.as = state.place; } }
    var key = CITY.name + SC.ax, box = document.getElementById("sc-svg");
    if (SC.drawn !== key) { box.innerHTML = geoSvg(SC.ax, "scsvg"); SC.drawn = key; scWire(box.querySelector("svg")); }
    geoOutline(document.getElementById("scsvg"), SC.sel); scView();
    document.getElementById("sc-legend").innerHTML = rampHtml(SC.ax);
    var gus = [], gs = document.getElementById("sc-gu"); cityUnits().forEach(function (u) { if (gus.indexOf(u.gu) < 0) gus.push(u.gu); }); gus.sort();
    gs.hidden = gus.length < 2; gs.innerHTML = '<option value="">' + CITY.name + " 전체</option>" + gus.map(function (g) { return "<option>" + esc(g) + "</option>"; }).join(""); gs.value = SC.gu;
    document.getElementById("sc-sort").value = SC.sort;
    var a = SC.sort === "pop" ? "pop" : SC.ax, L = sortedUnits(cityUnits().filter(function (u) { return !SC.gu || u.gu === SC.gu; }), a), ol = document.getElementById("sc-list");
    ol.innerHTML = axRows(L, a, SC.sel);
    ol.querySelectorAll("[data-u]").forEach(function (b) { b.onclick = function () { trackEv("rankpick"); scPick(b.getAttribute("data-u"), ""); }; });
    scSide();
    document.getElementById("sc-note").textContent = "순위는 " + CITY.name + " " + cityUnits().length + "곳 안에서 매기고, 점수가 같으면 공동 순위예요. 점수 자체는 청주·충주 84곳을 함께 비교한 상대 점수예요. ‘주민 적음’은 3천 명 미만이라 점수가 크게 흔들릴 수 있는 곳이에요.";
  }
  function scPick(unit, as, zoom) {
    SC.sel = unit; SC.as = as || ""; trackEv("homemap");
    if (zoom) { SC.view = "map"; scFocus(unit); }
    drawScore();
    if (!isWide()) openSheet("unit", "", unitCard(HM.by[unit], SC.as)), document.getElementById("sheet").classList.add("unit"), wireUnit(document.getElementById("sheet-body"));
  }
  function scSide() {
    var el = document.getElementById("sc-side"), u = HM.by[SC.sel];
    el.innerHTML = u ? unitCard(u, SC.as) : '<div class="side-empty">' + ic("map") + "<p><b>지도에서 동네를 눌러 보세요</b>점수와 순위, 가장 높은 분야가 여기에 나와요.</p></div>";
    if (u) wireUnit(el);
  }
  function unitCard(u, as) {
    var X = axSorted(u), hi = X[0], lo = X[X.length - 1], p = hmPlaceFor(u.name, as), nb = neighborsOf(u.name).slice(0, 8);
    return '<div class="uc"><div class="uc-h"><div><h2>' + esc(as || u.name) + "</h2><p>" + esc(CITY.name + " " + u.gu) + (as && as !== u.name ? " · " + esc(u.name) + "으로 묶어 계산" : "") + "</p></div>" + (p ? starBtn(p) : "") + "</div>" +
      '<div class="uc-s"><strong>' + u.score + "<small>점</small></strong><span>종합 " + rankTxt(u) + (SC.ax !== "score" ? "<br><b>" + SC.ax + " " + axVal(u, SC.ax) + "점</b> · " + rankTxt(u, SC.ax) : "") + "</span></div>" +
      '<dl class="uc-x"><div><dt>가장 높은 분야</dt><dd>' + ic(AX_IC[hi.a]) + hi.a + " <b>" + hi.v + "</b></dd></div><div><dt>상대적으로 낮은 분야</dt><dd>" + ic(AX_IC[lo.a]) + lo.a + " <b>" + lo.v + "</b></dd></div></dl>" +
      (smallPop(u) ? '<p class="hint">주민이 ' + nf(u.pop) + "명으로 적어서 점수가 크게 흔들릴 수 있어요.</p>" : "") +
      '<div class="uc-a"><button type="button" class="btn solid" data-uopen>상세 분석</button><button type="button" class="btn" data-cmpwith="' + esc(u.name) + '">' + ic("scale") + "비교하기</button></div>" +
      (nb.length ? '<div class="uc-n"><p>이웃 동네</p><div>' + nb.map(function (n) { var s = HM.by[n]; return '<button type="button" class="chip" data-nb="' + esc(n) + '">' + esc(n) + (s ? " <b>" + axVal(s, SC.ax) + "</b>" : "") + "</button>"; }).join("") + "</div></div>" : "") + "</div>";
  }
  function wireUnit(el) {
    el.querySelector("[data-uopen]").onclick = function () { closeSheet(); hmOpenUnit(SC.sel, SC.as); };
    el.querySelectorAll("[data-nb]").forEach(function (b) { b.onclick = function () { scPick(b.getAttribute("data-nb"), ""); }; });
  }
  // 확대·축소·끌기: 확대했을 때만 지도가 손가락을 잡고, 전체 보기에서는 화면이 그대로 스크롤된다
  function scFull() { var C = HM.geo.cities[CITY.name]; return [0, 0, C.w, C.h]; }
  function scCore() {
    var c = [1e9, 1e9, -1e9, -1e9];
    HM.geo.cities[CITY.name].units.forEach(function (u) { if (/[읍면]$/.test(u.n)) return; var o = boxOf(u); c = [Math.min(c[0], o[0]), Math.min(c[1], o[1]), Math.max(c[2], o[2]), Math.max(c[3], o[3])]; });
    return [c[0] - 5, c[1] - 5, c[2] - c[0] + 10, c[3] - c[1] + 10];
  }
  function scFocus(unit) {
    var b = [1e9, 1e9, -1e9, -1e9]; geoC(SC.city).units.forEach(function (u) { if (u.u !== unit) return; var o = boxOf(u); b = [Math.min(b[0], o[0]), Math.min(b[1], o[1]), Math.max(b[2], o[2]), Math.max(b[3], o[3])]; });
    var w = Math.max(70, (b[2] - b[0]) * 3), F = scFull(), h = w * F[3] / F[2]; SC.vb = scClamp([(b[0] + b[2]) / 2 - w / 2, (b[1] + b[3]) / 2 - h / 2, w, h]);
  }
  function scClamp(v) { var F = scFull(), w = Math.min(F[2], Math.max(28, v[2])), h = w * v[3] / v[2]; return w >= F[2] * 0.99 ? F : [Math.max(-10, Math.min(F[2] - w + 10, v[0])), Math.max(-10, Math.min(F[3] - h + 10, v[1])), w, h]; }
  function scZoom(f, cx, cy) { var v = SC.vb || scFull(); if (cx == null) { cx = v[0] + v[2] / 2; cy = v[1] + v[3] / 2; } SC.vb = scClamp([cx - (cx - v[0]) * f, cy - (cy - v[1]) * f, v[2] * f, v[3] * f]); scView(); }
  function scView() {
    var svg = document.getElementById("scsvg"); if (!svg) return;
    var v = SC.vb || scFull(), F = scFull(), z = v[2] < F[2] * 0.985; svg.setAttribute("viewBox", v.map(function (x) { return x.toFixed(2); }).join(" ")); svg.classList.toggle("zoomed", z);
    document.getElementById("sc-out").disabled = !z; document.getElementById("sc-core").textContent = z ? "전체" : "도심";
    var r = svg.getBoundingClientRect(); if (!r.width) return;
    var k = Math.max(v[2] / r.width, v[3] / r.height), seen = {}, C = HM.geo.cities[CITY.name];   // 화면 1px = k 단위
    C.units.forEach(function (u) { var o = boxOf(u), A = (o[2] - o[0]) * (o[3] - o[1]); if (!seen[u.u] || seen[u.u].A < A) seen[u.u] = { A: A, o: o }; });
    // 넓은 동네부터 이름을 적고, 이미 적은 이름과 겹치면 뺀다
    var put = [];
    svg.querySelector(".lbls").innerHTML = Object.keys(seen).sort(function (p, q) { return (q === SC.sel) - (p === SC.sel) || seen[q].A - seen[p].A; }).map(function (n) {
      var o = seen[n].o, t = n.replace(/\(일부\)/, ""), s = HM.by[n], val = s ? axVal(s, SC.ax) : null, w = (o[2] - o[0]) / k, h = (o[3] - o[1]) / k, tw = t.length * 11 + 4; if (n !== SC.sel && (w < tw * 0.82 || h < 24)) return "";
      var cx = (o[0] + o[2]) / 2, cy = (o[1] + o[3]) / 2, bx = [cx / k - tw / 2, cy / k - 12, cx / k + tw / 2, cy / k + 16];
      if (put.some(function (p) { return bx[0] < p[2] && bx[2] > p[0] && bx[1] < p[3] && bx[3] > p[1]; })) return ""; put.push(bx);
      return '<text x="' + cx.toFixed(1) + '" y="' + cy.toFixed(1) + '" style="font-size:' + (11.5 * k).toFixed(2) + 'px"' + (val != null && binOf(val, SC.ax) >= 3 ? ' class="w"' : "") + ">" + esc(t) + (val != null ? '<tspan x="' + cx.toFixed(1) + '" dy="1.15em">' + val + "</tspan>" : "") + "</text>";
    }).join("");
  }
  function scWire(svg) {
    var P = {}, last = null, moved = 0, pt = function (e) { var r = svg.getBoundingClientRect(), v = SC.vb || scFull(), k = Math.max(v[2] / r.width, v[3] / r.height); return [v[0] + v[2] / 2 + (e.x - r.left - r.width / 2) * k, v[1] + v[3] / 2 + (e.y - r.top - r.height / 2) * k, k]; };
    svg.addEventListener("pointerdown", function (e) { P[e.pointerId] = { x: e.clientX, y: e.clientY }; last = null; if (Object.keys(P).length === 1) moved = 0; });
    svg.addEventListener("pointermove", function (e) {
      if (!P[e.pointerId]) return; var old = P[e.pointerId], ids = Object.keys(P); P[e.pointerId] = { x: e.clientX, y: e.clientY }; moved += Math.abs(e.clientX - old.x) + Math.abs(e.clientY - old.y);
      if (ids.length === 2) { var a = P[ids[0]], b = P[ids[1]], d = Math.hypot(a.x - b.x, a.y - b.y), c = pt({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }); if (last) scZoom(last / d, c[0], c[1]); last = d; moved = 99; }
      else if (svg.classList.contains("zoomed") && moved > 6) { var k = pt({ x: 0, y: 0 })[2], v = SC.vb || scFull(); SC.vb = scClamp([v[0] - (e.clientX - old.x) * k, v[1] - (e.clientY - old.y) * k, v[2], v[3]]); scView(); }
    });
    ["pointerup", "pointercancel", "pointerleave"].forEach(function (n) { svg.addEventListener(n, function (e) { delete P[e.pointerId]; last = null; }); });
    svg.addEventListener("wheel", function (e) { if (!e.ctrlKey && !svg.classList.contains("zoomed")) return; e.preventDefault(); var c = pt({ x: e.clientX, y: e.clientY }); scZoom(e.deltaY > 0 ? 1.18 : 0.85, c[0], c[1]); }, { passive: false });
    svg.addEventListener("click", function (e) { if (moved > 8) return; var t = e.target.closest("path[data-i]"); if (!t) return; var u = geoC(SC.city).units[+t.getAttribute("data-i")]; if (HM.by[u.u]) scPick(u.u, u.n !== u.u ? u.n : ""); });
  }
  document.getElementById("sc-in").onclick = function () { scZoom(0.6); };
  document.getElementById("sc-out").onclick = function () { scZoom(1.67); };
  document.getElementById("sc-core").onclick = function () { SC.vb = document.getElementById("scsvg") && document.getElementById("scsvg").classList.contains("zoomed") ? null : scCore(); scView(); };
