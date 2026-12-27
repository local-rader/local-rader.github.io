  // ---------- 동네 분석 첫 화면: 종합점수·순위 → 분야별 막대(누르면 근거) → AI·비교 → 세부 기능
  var RP = { open: "" };
  var FEATS = [["near", "생활권", "store"], ["popu", "인구 변화", "users"], ["apts", "아파트 단지", "building"], ["trade", "실거래가", "chart"], ["shop", "상권", "food"], ["aging", "건물 노후도", "history"], ["map", "개발지도", "pin"], ["supply", "공급 전망", "wait"]];
  function axItems(u, a) {
    var M5 = HM.sc.meta, I = (M5.axes || {})[a] || {}, ks = Object.keys(I), sum = ks.reduce(function (t, k) { return t + I[k]; }, 0) || 1;
    return ks.map(function (k) {
      var v = u.p[k];
      return '<li><span><b>' + esc((M5.labels || {})[k] || k) + "</b><small>" + esc(lvFmt(k, u.v[k], u)) + " · 비중 " + Math.round(100 * I[k] / sum) + '%</small></span><span class="mbar"><i style="width:' + (v == null ? 50 : v) + '%"></i></span><strong>' + (v == null ? "50" : v) + (v == null ? "<small>자료 없음</small>" : "") + "</strong></li>";
    }).join("");
  }
  function scoreTop(p) {
    if (!HM.sc) { loadHomeMap(function () { if (screen === "analysis" && sub === "report") drawReport(); }); return '<div class="card"><div class="skel skel-rows"></div></div>'; }
    var isGu = GU_LIST.indexOf(p) >= 0, u = isGu ? null : scUnit(p);
    if (isGu) {
      var L = sortedUnits(cityUnits().filter(function (x) { return x.gu === p; }), "score");
      return L.length ? '<section class="card"><div class="card-head"><h2>' + esc(p) + ' 동네 점수</h2><span class="meta">' + L.length + '곳 · 순위는 ' + CITY.name + ' 안에서</span></div><ol class="axrank">' + axRows(L, "score") + '</ol><p class="hint">구 전체 점수는 따로 계산하지 않아요. 동네를 누르면 자세히 볼 수 있어요.</p></section>' : "";
    }
    if (!u) return '<section class="card"><p class="empty">이 동네는 지수 점수가 없어요.</p></section>';
    var X = axSorted(u), hi = X.filter(function (x) { return x.v === X[0].v; }).map(function (x) { return x.a; }), lo = X.filter(function (x) { return x.v === X[X.length - 1].v; }).map(function (x) { return x.a; });
    var h1 = hi.join("·"), l1 = lo.join("·");
    return '<section class="card tscore" aria-label="살기 좋은 동네 지수"><div class="ts-h"><span>살기 좋은 동네 지수</span><span>' + rankTxt(u) + " <small>/ " + rankOf(u).n + '곳</small></span></div><div class="ts-b"><strong>' + u.score + '<small>점</small></strong><a class="linkbtn" href="#livable">산정 기준' + ic("right") + "</a></div>" +
      "<p>" + (h1 === l1 ? "여섯 분야 점수가 같아요." : esc(jo(h1, "이", "가")) + " 가장 높고 " + esc(jo(l1, "이", "가")) + " 가장 낮아요.") + "</p>" +
      (u.name !== p ? '<p class="hint">' + esc(jo(p, "은", "는")) + " 이웃 동네와 묶은 " + esc(u.name) + " 점수예요.</p>" : "") + (smallPop(u) ? '<p class="hint">주민이 ' + nf(u.pop) + "명으로 적어 점수가 크게 흔들릴 수 있어요.</p>" : "") + "</section>" +
      '<section class="card" aria-labelledby="axb-h"><div class="card-head"><h2 id="axb-h">분야별 점수</h2><span class="meta">100점 기준</span></div><div class="axbars">' +
      X.map(function (x) { var on = RP.open === x.a; return '<div class="axb"><button type="button" data-axb="' + x.a + '" aria-expanded="' + on + '">' + ic(AX_IC[x.a]) + "<b>" + x.a + '</b><span class="mbar"><i style="width:' + x.v + '%"></i></span><strong>' + x.v + "</strong>" + ic("down", "ch") + '</button><div class="axb-d"' + (on ? "" : " hidden") + "><p>" + CITY.name + " " + (rankOf(u, x.a).tie ? "공동 " : "") + rankOf(u, x.a).r + "위 · 항목마다 청주·충주 84곳 안에서 비교한 점수예요.</p><ul>" + axItems(u, x.a) + "</ul></div></div>"; }).join("") +
      "</div></section>";
  }
  function aiBan(src, t, s) { return '<button type="button" class="aiban" data-aigo="' + src + '">' + ic("ai") + "<span><b>" + esc(t) + "</b><span>" + esc(s) + "</span></span>" + ic("right", "go") + "</button>"; }
  function reportTop(p) {
    var isGu = GU_LIST.indexOf(p) >= 0, u = isGu ? null : scUnit(p);
    return '<div class="rp-top"><div class="rp-a">' + scoreTop(p) + '</div><div class="rp-b">' + aiBan("town", p + " 점수에 대해 묻기", "이 동네는 어떤 점이 좋고 어떤 점이 아쉬워?") +
      (u ? '<button type="button" class="btn solid xl" data-cmpwith="' + esc(u.name) + '">' + ic("scale") + "다른 동네와 비교하기</button>" : "") +
      '<nav class="feats" aria-label="' + esc(p) + ' 상세 분석">' + FEATS.map(function (f) { return '<a href="#' + f[0] + '" data-feat="' + f[0] + '">' + ic(f[2]) + "<span>" + f[1] + "</span></a>"; }).join("") + "</nav></div></div>";
  }
  function wireReportTop(box, p) {
    box.querySelectorAll("[data-axb]").forEach(function (b) { b.onclick = function () { var a = b.getAttribute("data-axb"), on = b.getAttribute("aria-expanded") !== "true"; RP.open = on ? a : ""; box.querySelectorAll("[data-axb]").forEach(function (x) { var y = x === b && on; x.setAttribute("aria-expanded", String(y)); x.nextElementSibling.hidden = !y; }); }; });
    box.querySelectorAll(".rp-a .axrank [data-u]").forEach(function (b) { b.onclick = function () { hmOpenUnit(b.getAttribute("data-u"), ""); }; });
    box.querySelectorAll("[data-feat]").forEach(function (a) { a.onclick = function (e) { e.preventDefault(); var f = a.getAttribute("data-feat"); if (f === "shop") { var t = document.getElementById("rp-page"); if (t) t.scrollIntoView({ behavior: smooth(), block: "start" }); return; } goPlace(p, f); }; });
  }
  function smooth() { return window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"; }
  function shareLink(title, text, url, okMsg) {
    trackEv("share");
    if (navigator.share) { navigator.share({ title: title, text: text, url: url }).catch(function () {}); return; }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(function () { toast(okMsg || "링크를 복사했어요"); }, function () { prompt("이 링크를 복사하세요", url); });
    else prompt("이 링크를 복사하세요", url);
  }
  function shareTown() { var p = state.place; shareLink(p + " 동네 분석 · 우리동네 터놓고", p + "의 점수·인구·실거래·개발을 한 화면에", location.origin + location.pathname + "?city=" + CITY.key + "#report/" + encodeURIComponent(p), "링크를 복사했어요. 받은 사람도 " + p + " 화면이 바로 열려요"); }

  // ---------- 아파트 찾기: 최근 12달 거래가 있었던 단지 목록 (점수 순위가 아님)
  var AP = { q: "", sort: "hh", n: 20 };
  function aptDeals(a) { return (a[11] || []).reduce(function (t, x) { return t + x[x.length - 1]; }, 0); }
  function aptPrice(a) { var L = (a[11] || []).slice().sort(function (x, y) { return y[y.length - 1] - x[x.length - 1]; })[0]; return L ? { t: won(L[1]), b: ["60㎡ 미만 소형", "59㎡", "84㎡", "대형"][L[0]] || "", n: L[L.length - 1] } : null; }
  function aptLi(i) {
    var a = FIT.data.apts[i], pr = aptPrice(a);
    return '<li><button type="button" data-ti="' + i + '">' + ic("building") + "<span><b>" + esc(a[1]) + "</b><small>" + esc(a[2]) + " · " + (a[3] ? a[3] + "년" : "연도 자료 없음") + " · " + (a[8] ? nf(a[8]) + "세대" : "세대수 자료 없음") + "</small></span><em>" + (pr ? esc(pr.t) + "<small>" + esc(pr.b) + " · " + nf(pr.n) + "건</small>" : "<small>매매 거래 없음</small>") + "</em></button></li>";
  }
  function drawApts() {
    var box = document.getElementById("ap-list");
    if (!FIT.data) { fitLoad(function () { if (sub === "apts" && screen === "analysis") drawApts(); }); return; }
    var A = FIT.data.apts, p = state.place, gu = GU_LIST.indexOf(p) >= 0 ? {} : null, k = AP.q.replace(/\s+/g, "").toLowerCase(), L = [];
    if (gu) (areasOf[p] || []).forEach(function (x) { gu[x] = 1; });
    A.forEach(function (a, i) { var t = String(a[2]).split(" ")[0]; if (p !== "all" && !(gu ? gu[t] : (t === p || a[0] === p || a[2] === p))) return; if (k && String(a[1]).replace(/\s+/g, "").toLowerCase().indexOf(k) < 0) return; L.push(i); });
    var S = { hh: function (a) { return a[8] || 0; }, "new": function (a) { return a[3] || 0; }, old: function (a) { return a[3] ? -a[3] : -9999; }, deal: aptDeals }[AP.sort];
    L.sort(function (x, y) { return S(A[y]) - S(A[x]) || (A[y][8] || 0) - (A[x][8] || 0); });
    document.getElementById("ap-n").textContent = placeLabel() + " 단지 " + nf(L.length) + "곳";
    box.innerHTML = L.length ? '<ul class="apl">' + L.slice(0, AP.n).map(aptLi).join("") + "</ul>" + (L.length > AP.n ? '<button type="button" class="more" id="ap-more">' + nf(L.length - AP.n) + "곳 더 보기</button>" : "") : '<p class="empty">' + (k ? "‘" + esc(AP.q) + "’ 이름의 단지가 없어요." : "최근 12달 거래가 있었던 단지가 없어요.") + (p !== "all" ? ' <button type="button" class="linkbtn" id="ap-all">' + CITY.name + " 전체에서 찾기</button>" : "") + "</p>";
    box.querySelectorAll("[data-ti]").forEach(function (b) { b.onclick = function () { openApt(+b.getAttribute("data-ti")); }; });
    var m = document.getElementById("ap-more"); if (m) m.onclick = function () { AP.n += 40; drawApts(); };
    var al = document.getElementById("ap-all"); if (al) al.onclick = function () { state.place = "all"; changed(); };
  }
  (function () {
    var q = document.getElementById("ap-q"), t;
    q.oninput = function () { clearTimeout(t); t = setTimeout(function () { AP.q = q.value.trim(); AP.n = 20; drawApts(); }, 150); };
    document.getElementById("ap-form").onsubmit = function (e) { e.preventDefault(); q.blur(); };
    document.getElementById("ap-sort").onchange = function () { AP.sort = this.value; AP.n = 20; drawApts(); };
  })();

  // ---------- 동네 비교: 두 동네를 같은 기준으로. 점수·시설·인구·거래·개발
  var CP = { a: "", b: "" };
  function goCompare(a, b) { if (a) CP.a = a; if (b) CP.b = b; if (CP.a === CP.b) CP.b = ""; if (location.hash.indexOf("#compare") === 0 && screen === "analysis") { cpFix(); drawCompare2(); syncHash(); } else location.hash = "#compare"; }
  function cpFix() {
    if (!HM.by) return; var L = sortedUnits(cityUnits(), "score"), ok = function (n) { return HM.by[n] && HM.by[n].city === CITY.name; };
    if (!ok(CP.a)) { var u = scUnit(state.place); CP.a = u ? u.name : L[0].name; }
    if (!ok(CP.b) || CP.b === CP.a) CP.b = (L.filter(function (x) { return x.name !== CP.a; })[0] || {}).name;
  }
  function unitPlaces(n) { var s = {}, P1 = HM.places || {}; Object.keys(P1).forEach(function (k) { if (P1[k] === n) s[k.replace("(충주)", "").split(" ")[0]] = 1; }); if (!Object.keys(s).length) s[n] = 1; return s; }
  function unitStats(n) {
    var S = unitPlaces(n), a3 = fromN(3), o = { pms: 0, st: 0, apr: 0, work: 0, stall: 0, deals: null, med: null };
    rows.forEach(function (r) {
      if (!S[r.place.split(" ")[0]]) return; if (r.stall) o.stall++; if (!r.known) return;
      if (since(r.pms, a3)) o.pms++; if (since(r.stcns, a3)) o.st++; if (since(r.apr, a3)) o.apr++; if (NEW[r.gb] && r.stcns && !r.apr && !r.stall) o.work++;
    });
    if (window.TRADES) { var T = window.TRADES, okp = T.places.map(function (k) { return !!S[k.split("|")[1].split(" ")[0]]; }), v = T.rows.filter(function (r) { return r[0] === 0 && okp[r[1]]; }).map(function (r) { return r[3]; }); o.deals = v.length; o.med = tMedian(v); }
    return o;
  }
  function pickUnit(title, cur, cb) {
    var L = cityUnits().slice().sort(function (a, b) { return a.name.localeCompare(b.name, "ko"); });
    openSheet("pick", title, '<div class="rk-ctl"><input type="search" id="pu-q" placeholder="동네 이름" aria-label="동네 이름으로 찾기"></div><div class="pick-list" id="pu-l">' + L.map(function (u) { return '<button type="button" data-u="' + esc(u.name) + '" aria-pressed="' + (u.name === cur) + '"><span><b>' + esc(u.name) + "</b><small>" + esc(u.gu) + "</small></span><strong>" + u.score + "</strong></button>"; }).join("") + "</div>");
    var B = document.querySelectorAll("#pu-l [data-u]");
    B.forEach(function (b) { b.onclick = function () { closeSheet(); cb(b.getAttribute("data-u")); }; });
    document.getElementById("pu-q").oninput = function () { var q = this.value.trim(); B.forEach(function (b) { var n = b.getAttribute("data-u"); b.hidden = !!q && n.indexOf(q) < 0 && !Object.keys(unitPlaces(n)).some(function (k) { return k.indexOf(q) >= 0; }); }); };
  }
  function drawCompare2() {
    var box = document.getElementById("cp2");
    if (!HM.sc) { box.innerHTML = '<div class="card"><div class="skel skel-rows"></div></div>'; return loadHomeMap(function () { if (screen === "analysis" && sub === "compare") { drawCompare2(); syncHash(); } }); }
    cpFix(); loadGrowth(function () { if (!CP.g && GR.d) { CP.g = 1; if (sub === "compare" && screen === "analysis") drawCompare2(); } });
    if (!window.TRADES && !TR.failed && !TR.loading) loadTrades(function () { if (sub === "compare" && screen === "analysis") drawCompare2(); });
    var A = HM.by[CP.a], B = HM.by[CP.b], X = AX.map(function (a) { return { a: a, x: A.axes[a], y: B.axes[a], d: A.axes[a] - B.axes[a] }; });
    var up = X.filter(function (x) { return x.d >= 5; }).sort(function (p, q) { return q.d - p.d; })[0], dn = X.filter(function (x) { return x.d <= -5; }).sort(function (p, q) { return p.d - q.d; })[0];
    var say = up && dn ? jo(A.name, "은", "는") + " " + jo(up.a, "이", "가") + " " + up.d + "점, " + jo(B.name, "은", "는") + " " + jo(dn.a, "이", "가") + " " + (-dn.d) + "점 더 높아요." : up ? jo(A.name, "이", "가") + " " + up.a + "에서 " + up.d + "점 더 높아요." : dn ? jo(B.name, "이", "가") + " " + dn.a + "에서 " + (-dn.d) + "점 더 높아요." : "모든 분야에서 5점 넘게 차이 나지 않아요.";
    var row = function (x, h, y, sx, sy) { return "<tr><td>" + x + (sx ? "<small>" + sx + "</small>" : "") + "</td><th>" + h + "</th><td>" + y + (sy ? "<small>" + sy + "</small>" : "") + "</td></tr>"; };
    var la = HM.life && HM.life[A.name], lb = HM.life && HM.life[B.name], FK = [["bus", "버스정류소", "bus"], ["hospital", "병원·의원", "health"], ["pharmacy", "약국", "plus"], ["mart", "슈퍼·편의점", "store"], ["school", "학교", "bag"], ["academy", "학원", "edu"], ["park", "공원", "tree"], ["bigstore", "대형마트·백화점", "building"]];
    var xo = [A, B].some(function (u) { return u.city !== CITY.name; }), redo = function () { if (sub === "compare" && screen === "analysis") drawCompare2(); }; if (xo && !OTHER.all && !OTHER.failed) needOther(redo); if (xo && !OT.d && !OT.failed) needOtherTrades(redo);
    var g = function (n) { return GR.d && GR.d.bj && GR.d.bj.units[n]; }, ga = g(A.name), gb = g(B.name), sa = unitStats(A.name), sb = unitStats(B.name), T = window.TRADES;
    var hd = function (t, m) { return '<div class="card-head"><h2>' + t + '</h2><span class="meta">' + m + "</span></div>"; }, NA = '<span class="na">자료 없음</span>';
    box.innerHTML = '<div class="cp-h"><button type="button" class="ca" id="cp-a"><b>' + esc(A.name) + "</b>" + ic("down") + '</button><button type="button" class="swap" id="cp-s" aria-label="좌우 바꾸기">' + ic("swap") + '</button><button type="button" class="cb" id="cp-b"><b>' + esc(B.name) + "</b>" + ic("down") + "</button></div>" +
      '<div class="cp-g"><section class="card cp-main" aria-label="점수 비교"><div class="cp-t"><div class="ca"><strong>' + A.score + "</strong><small>" + rankTxt(A) + '</small></div><span>종합점수</span><div class="cb"><strong>' + B.score + "</strong><small>" + rankTxt(B) + "</small></div></div>" +
      '<div class="cp-x">' + X.map(function (x) { return '<div><span class="n' + (x.d > 0 ? " w" : "") + '">' + x.x + '</span><span class="bl"><i style="width:' + x.x + '%"></i></span><b>' + x.a + '</b><span class="br"><i style="width:' + x.y + '%"></i></span><span class="n' + (x.d < 0 ? " w" : "") + '">' + x.y + "</span></div>"; }).join("") + "</div>" +
      '<p class="cp-say">' + esc(say) + '</p><p class="hint">점수는 청주·충주 84곳을 같은 기준으로 비교한 값이고, 순위는 각 도시 안에서 매겼어요.' + " <a href=\"#livable\">산정 기준</a></p></section>" +
      '<div class="cp-side">' + aiBan("compare", "두 동네에 대해 질문하기", "교육이랑 생활 편의를 비교해 줘.") + '<button type="button" class="btn solid xl" id="cp-fav">' + ic("bookmark") + "두 동네 관심에 저장</button>" +
      '<div class="two"><button type="button" class="btn" id="cp-ga">' + esc(A.name) + ' 분석</button><button type="button" class="btn" id="cp-gb">' + esc(B.name) + " 분석</button></div></div>" +
      '<section class="card">' + hd("생활 시설", "동네 안 개수") + (la && lb ? '<table class="cp-tb"><tbody>' + FK.map(function (k) { return row(nf(la.n[k[0]] || 0) + "곳", ic(k[2]) + k[1], nf(lb.n[k[0]] || 0) + "곳"); }).join("") + row(la.area.toFixed(1) + "㎢", ic("map") + "동네 면적", lb.area.toFixed(1) + "㎢") + '</tbody></table><p class="hint">면적이 넓으면 개수가 많아질 수 있어요. 학원은 상가정보 기준이에요.</p>' : NA) + "</section>" +
      '<section class="card">' + hd("인구", GR.d ? "주민등록 " + ymTxt(GR.d.bj.to) : "") + '<table class="cp-tb"><tbody>' + row(nf(A.pop) + "명", "지금 인구", nf(B.pop) + "명") + row(ga ? pctTxt(ga.g3) : NA, "3년 증감률", gb ? pctTxt(gb.g3) : NA, ga && ga.small ? "인구 적음" : "", gb && gb.small ? "인구 적음" : "") + row(ga ? pctTxt(ga.g1) : NA, "1년 증감률", gb ? pctTxt(gb.g1) : NA) + "</tbody></table></section>" +
      '<section class="card">' + hd("아파트 매매", "최근 12달 실거래") + '<table class="cp-tb"><tbody>' + (!sa.waitT && !sb.waitT ? row(sa.med != null ? won(sa.med) : "거래 없음", "거래 금액 중앙값", sb.med != null ? won(sb.med) : "거래 없음") + row(nf(sa.deals) + "건", "거래 건수", nf(sb.deals) + "건") : row("…", xo && OT.failed ? "거래 자료를 불러오지 못했어요" : "불러오는 중", "…")) + '</tbody></table><p class="hint">면적과 연식을 나누지 않은 전체 중앙값이에요. 지금 매물 가격이 아니에요.</p></section>' +
      '<section class="card">' + hd("개발 현황", "최근 3달 · " + dot(END) + " 기준") + '<table class="cp-tb"><tbody>' + (sa.wait || sb.wait ? row("…", OTHER.failed ? "건축 기록을 불러오지 못했어요" : "불러오는 중", "…") : row(nf(sa.pms) + "건", "신규 허가", nf(sb.pms) + "건") + row(nf(sa.st) + "건", "착공", nf(sb.st) + "건") + row(nf(sa.apr) + "건", "사용승인", nf(sb.apr) + "건") + row(nf(sa.work) + "곳", "공사 중인 새 건물", nf(sb.work) + "곳") + row(nf(sa.stall) + "건", "장기 미진행", nf(sb.stall) + "건")) + "</tbody></table></section></div>";
    var on = function (id, f) { document.getElementById(id).onclick = f; };
    on("cp-a", function () { pickUnit("비교할 첫 번째 동네", CP.a, function (n) { if (n === CP.b) CP.b = CP.a; goCompare(n, ""); }); });
    on("cp-b", function () { pickUnit("비교할 두 번째 동네", CP.b, function (n) { if (n === CP.a) { CP.a = CP.b; CP.b = n; goCompare("", ""); } else goCompare("", n); }); });
    on("cp-s", function () { var t = CP.a; CP.a = CP.b; CP.b = t; drawCompare2(); syncHash(); });
    on("cp-fav", function () { var Q = [CP.a, CP.b].map(function (n) { return placeOf(n, ""); }), has = function (o) { return favArr(o.ck).indexOf(o.p) >= 0; }; Q.forEach(function (o) { if (o.p && !has(o)) toggleFavP(o.p, o.ck); }); if (Q.every(has)) toast("두 동네를 관심에 저장했어요"); });
    on("cp-ga", function () { hmOpenUnit(CP.a, ""); }); on("cp-gb", function () { hmOpenUnit(CP.b, ""); });
  }

  // ---------- 관심: 동네(기존 목록 그대로) · 아파트(새 기능) · 개발 필지(기존 관심 필지). 모두 이 기기에만 저장
  var FAVA = []; try { FAVA = JSON.parse(localStorage.getItem(SK("dr:favapt")) || "[]").filter(function (x) { return typeof x === "string"; }); } catch (e) { FAVA = []; }
  function aptKey(a) { return a[0] + "|" + a[1] + "|" + a[2]; }
  function toggleFavA(i) {
    var k = aptKey(FIT.data.apts[i]), n = FAVA.indexOf(k);
    if (n >= 0) { FAVA.splice(n, 1); toast("관심 아파트에서 뺐어요"); } else if (FAVA.length >= 20) return toast("관심 아파트는 20곳까지 저장할 수 있어요"); else { FAVA.push(k); toast("관심 아파트에 저장했어요"); trackEv("fav"); }
    try { localStorage.setItem(SK("dr:favapt"), JSON.stringify(FAVA)); } catch (e) {}
    if (screen === "fav") drawFav();
  }
  var FV = { tab: "town" };
  document.querySelectorAll("[data-fvt]").forEach(function (b) { b.onclick = function () { FV.tab = b.getAttribute("data-fvt"); drawFav(); }; });
  function emptyFav(icn, t, s, btns) { return '<div class="card fv-empty">' + art({ bookmark: "calm", building: "newapt", hammer: "change" }[icn]) + "<h2>" + t + "</h2><p>" + s + "</p><div>" + btns + "</div></div>"; }
  function drawFav() {
    document.querySelectorAll("[data-fvt]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-fvt") === FV.tab)); });
    var box = document.getElementById("fv-body"), h = "";
    if (FV.tab === "town") {
      if (!favAll().length) h = emptyFav("bookmark", "저장한 동네가 없어요", "동네를 저장하면 점수와 새 개발 소식을 여기서 바로 볼 수 있어요.", '<a class="btn solid" href="#score">동네 점수 보기</a><a class="btn" href="#fit">맞춤추천 받기</a>');
      else {
        if (!HM.sc) loadHomeMap(function () { if (screen === "fav") drawFav(); });
        needExtra(function () { if (screen === "fav" && FV.tab === "town") drawFav(); });
        if (FAVO.length && !OTHER.all && !OTHER.failed) needOther(function () { if (screen === "fav" && FV.tab === "town") drawFav(); });
        h = favAll().map(function (f) { return favCard(f.p, f.ck); }).join("") + (favAll().length > 1 ? '<button type="button" class="btn solid xl" id="fv-cmp">' + ic("scale") + "저장한 동네 비교하기</button>" : "") +
          aiBan("fav", "관심 동네에 대해 묻기", favAll().length > 1 ? "이 중에 교통 점수가 높은 곳은?" : "이 동네에 새로 들어오는 건물이 있어?") +
          '<button type="button" class="rowbtn" id="fv-add">' + ic("plus") + "<span>동네 추가하기</span><small>" + favAll().length + "곳 저장</small></button>";
      }
    } else if (FV.tab === "apt") {
      if (!FAVA.length && !FAVAO.length) h = emptyFav("building", "저장한 아파트가 없어요", "단지 상세에서 저장을 누르면 여기에 모여요.", '<a class="btn solid" href="#apts">아파트 찾기</a><a class="btn" href="#fit">맞춤추천 받기</a>');
      else if (!FIT.data || (FAVAO.length && !FIT.od && !FIT.odFail)) { h = '<div class="card"><div class="skel skel-rows"></div></div>'; fitLoad(function () { var go = function () { if (screen === "fav") drawFav(); }; if (FAVAO.length) loadOD(go); else go(); }); }
      else {
        var FA = favAptAll(), I = FA.map(function (x) { return x.i; }), live = I.filter(function (i) { return i >= 0; });
        h = '<div class="card ap-list"><ul class="apl">' + I.map(function (i, n) { return i >= 0 ? aptLi(i) : "<li><p class=\"empty\">" + esc(FA[n].k.split("|")[1]) + (n >= FAVA.length && !FIT.od ? " — " + CN[OCK] + " 자료를 불러오지 못했어요." : " — 최근 12달 거래 자료에서 빠진 단지예요.") + "</p></li>"; }).join("") + "</ul></div>" + (live.length > 1 ? '<button type="button" class="btn solid xl" id="fv-acmp">' + ic("scale") + "저장한 아파트 비교하기" + (live.length > 3 ? " (앞 3곳)" : "") + "</button>" : "");
      }
    } else {
      var S = Object.keys(state.fav).map(function (k) { return byPk[k]; }).filter(Boolean);
      h = S.length ? '<div class="card"><div class="group">' + S.map(function (r) { return itemHtml(r, ym2(evDate(r, r.stage))); }).join("") + '</div></div><button type="button" class="btn xl" id="fv-map">' + ic("pin") + "개발지도에서 모아 보기</button>" : emptyFav("hammer", "저장한 개발 필지가 없어요", "개발지도에서 건물을 누르고 ‘관심 필지로 등록’을 누르면 진행 단계를 여기서 볼 수 있어요.", '<a class="btn solid" href="#map">개발지도 열기</a>');
    }
    box.innerHTML = h; bindItems(box); bindGo(box); fillShapes(box);
    box.querySelectorAll("[data-ti]").forEach(function (b) { b.onclick = function () { openApt(+b.getAttribute("data-ti")); }; });
    var on = function (id, f) { var e = document.getElementById(id); if (e) e.onclick = f; };
    on("fv-cmp", function () { var U2 = favAll().map(function (f) { return unitAt(f.p, f.ck); }).filter(Boolean); if (U2.length > 1 && U2[0] !== U2[1]) goCompare(U2[0].name, U2[1].name); else location.hash = "#compare"; });
    on("fv-add", function () { pickUnit("관심에 넣을 동네", "", function (n) { var o = placeOf(n, ""); if (o.p && favArr(o.ck).indexOf(o.p) < 0) toggleFavP(o.p, o.ck); }); });
    box.querySelectorAll("[data-fgo]").forEach(function (e) { e.onclick = function (ev) { ev.preventDefault(); goAny(e.getAttribute("data-p"), e.getAttribute("data-ck"), e.getAttribute("data-fgo")); }; });
    on("fv-acmp", function () { FIT.cmp = favAptAll().map(function (x) { return x.i; }).filter(function (i) { return i >= 0; }).slice(0, 3); openCompare(); });
    on("fv-map", function () { state.favOnly = true; state.period = "all"; state.place = "all"; state.blank = true; changed(); location.hash = "#map"; });
  }
  function favCard(p) {
    var u = scUnit(p), o = townSummary(p), nn = favNewCount(p), X = u ? axSorted(u).slice(0, 2) : [];
    return '<article class="card fvc"><div class="fvc-h"><button type="button" class="fvc-n" data-go="report" data-p="' + esc(p) + '"><b>' + esc(p) + "</b>" + (nn ? '<span class="favnew">새 소식 ' + nf(nn) + "</span>" : "") + "<small>" + esc(u ? CITY.name + " " + u.gu : CITY.full) + (X.length ? " · " + X.map(function (x) { return x.a + " " + x.v; }).join(", ") : "") + "</small></button>" + (u ? "<strong>" + u.score + "<small>점</small></strong>" : "") + starBtn(p, "ico") + "</div>" +
      '<div class="fvc-k"><a href="#map" data-go="map" data-p="' + esc(p) + '"><small>허가·착공·완공</small><b>' + nf(o.pms) + " · " + nf(o.st) + " · " + nf(o.done) + '</b></a><a href="#supply" data-go="supply" data-p="' + esc(p) + '"><small>공사 중</small><b>' + nf(o.building) + '곳</b></a><a href="#aging" data-go="aging" data-p="' + esc(p) + '"><small>30년 넘은 건물</small><b>' + (o.ag && o.ag.n ? pct(o.ag.a30, o.ag.n) + "%" : "–") + '</b></a><a href="#trade" data-go="trade" data-p="' + esc(p) + '"><small>아파트 거래 ' + (o.trRange || "") + "</small><b>" + (o.tr3 != null ? nf(o.tr3) + "건" : "–") + "</b></a></div></article>";
  }

  // ---------- 터놓고 AI: 보고 있던 화면의 대상(동네·비교·추천·단지)을 이어받는다.
  // 무료 버튼은 사이트 자료로 바로 계산하고, 직접 쓴 질문만 서버로 간다. 예산·소득·직장·가족 정보는 넘기지 않는다
  var AIC = { src: "", places: [], pre: "", label: "" };
  function openAsk(o) {
    var s = o.src, P1 = [], c = { src: s, places: [], pre: "", label: "" };
    if (s === "compare") { P1 = [CP.a, CP.b]; c.label = "비교 중"; }
    else if (s === "fit" && FIT.top) { P1 = FIT.top.slice(0, 3); c.label = "추천 결과"; c.pre = "맞춤추천 결과 " + P1.map(function (n, i) { return (i + 1) + "위 " + n; }).join(", ") + ". "; }
    else if (s === "fav") { P1 = (FAVP.length ? FAVP : FAVO).slice(0, 3); c.label = "관심 동네"; }
    else if (s === "apt") { P1 = [o.town]; c.label = o.apt; c.pre = o.town + " " + o.apt + " 아파트: "; }
    else if (s === "map") { P1 = state.place === "all" ? [] : [state.place]; c.label = "개발지도"; }
    else if (s !== "home" && s !== "score" && state.place !== "all") P1 = [state.place];
    else if (s === "score" && SC.sel) P1 = [SC.as || SC.sel];
    P1 = P1.filter(Boolean); trackEv("askai");
    // AI는 한 번에 한 도시 자료만 본다 → 지금 도시 동네만 넘기고, 모두 다른 도시면 그 도시로 옮겨 묻는다
    var far = P1.filter(function (n) { return s === "fav" ? !FAVP.length : HM.by && HM.by[n] && HM.by[n].city !== CITY.name; });
    if (far.length && far.length === P1.length) { if (s === "fav") return goCity(OCK, far[0], "#ask"); var po = placeOf(far[0], ""); return goCity(po.ck, po.p, "#ask"); }
    if (far.length) { P1 = P1.filter(function (n) { return far.indexOf(n) < 0; }); if (s === "fit") c.pre = "맞춤추천 결과 " + P1.map(function (n) { return (FIT.top.indexOf(n) + 1) + "위 " + n; }).join(", ") + ". "; }
    if (s === "fav" && FAVP.length && FAVO.length) far = FAVO;
    if (far.length) c.note = "AI는 한 번에 한 도시 자료만 봐요. " + CN[OCK] + " " + far.map(function (n) { return n.replace("(충주)", ""); }).slice(0, -1).concat(jo(far[far.length - 1].replace("(충주)", ""), "은", "는")).join(", ") + " 빼고 물어요.";
    c.np = state.place; c.places = P1; AIC = c;
    if (o.q) AIPRE = o.q;
    if (isWide() && screen !== "ask") { dockAsk(true); drawAsk(); document.getElementById("chat-q").focus(); } else if (screen === "ask") drawAsk(); else location.hash = "#ask";
  }
  function dockAsk(on) {
    var b = document.getElementById("askbox"), d = document.getElementById("aidock");
    if (on) { document.getElementById("aid-body").appendChild(b); } else document.getElementById("ask-home").appendChild(b);
    d.hidden = !on; document.body.classList.toggle("ai-dock", on); if (screen === "map" && M.map) setTimeout(function () { M.map.relayout(); dotsLater(); }, 30);
  }
  document.getElementById("aid-x").onclick = function () { dockAsk(false); };
  document.getElementById("aid-new").onclick = function () { newChat(); };
  function newChat() { document.getElementById("chat-log").innerHTML = ""; AI.hist = []; AI.started = false; AIC = { src: "", places: [], pre: "", label: "" }; if (state.place !== "all") { state.place = "all"; changed(); } else drawAsk(); }
  function askCompose(t) {
    if (AIC.pre) return (AIC.pre + t).slice(0, 200);
    var miss = AIC.places.filter(function (p) { var s = p.replace(/\(.*?\)/g, ""); return t.indexOf(s) < 0 && t.indexOf(s.replace(/(동|읍|면)$/, "")) < 0; });
    if (!miss.length) return t.slice(0, 200);
    return (AIC.places.map(function (p) { return p.replace(/\(.*?\)/g, ""); }).join(", ") + (AIC.places.length > 1 ? " 비교 질문: " : "에 대한 질문: ") + t).slice(0, 200);
  }
  function drawAskCtx() {
    var el = document.getElementById("ask-ctx");
    el.innerHTML = '<span class="ac-l">질문 대상</span>' + AIC.places.map(function (p, i) { return '<button type="button" class="ctxchip" data-cx="' + i + '" aria-label="' + esc(p) + ' 대상에서 빼기">' + esc(p) + ic("x") + "</button>"; }).join("") + (AIC.places.length ? (AIC.label ? "<small>" + esc(AIC.label) + "</small>" : "") : "<b>" + esc(CITY.name) + ' 전체</b><button type="button" class="linkbtn" id="ac-add">동네 고르기</button>');
    el.querySelectorAll("[data-cx]").forEach(function (b) { b.onclick = function () { AIC.places.splice(+b.getAttribute("data-cx"), 1); AIC.pre = ""; if (AIC.places.length < 2) AIC.label = ""; if (AIC.src !== "compare" && state.place !== "all") { state.place = "all"; changed(); } else drawAsk(); }; });
    var a = document.getElementById("ac-add"); if (a) a.onclick = function () { pickUnit("어느 동네에 대해 물어볼까요?", "", function (n) { AIC = { src: "town", places: [n], pre: "", label: "" }; var p = hmPlaceFor(n, ""); if (p && p !== state.place) { state.place = p; changed(); } else drawAsk(); }); };
  }
  function chipUnits() { return AIC.places.map(function (p) { return HM.by && (HM.by[p] || scUnit(p)); }).filter(Boolean); }
  function chipScore() {
    var L = chipUnits(); if (!HM.sc) return "<p>점수 자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.</p>";
    if (!L.length) { var T = sortedUnits(cityUnits(), "score").slice(0, 5); return "<p><b>" + CITY.name + " 종합점수 상위 5곳이에요.</b></p><p>" + T.map(function (u) { return rankOf(u).r + "위 " + esc(u.name) + " " + u.score + "점"; }).join("<br>") + '</p><a class="go" href="#score">점수지도에서 보기</a>'; }
    if (L.length === 1) { var u = L[0], X = axSorted(u); return "<p><b>" + esc(u.name) + " 종합 " + u.score + "점, " + rankTxt(u) + "예요.</b></p><p>" + X.map(function (x) { return x.a + " " + x.v + "점"; }).join("<br>") + '</p><a class="go" href="#livable">산정 기준 보기</a>'; }
    return "<p><b>" + L.map(function (u) { return esc(u.name) + " " + u.score + "점"; }).join(", ") + "이에요.</b></p>" + '<div class="mtable-wrap"><table class="mtable"><thead><tr><th>분야</th>' + L.map(function (u) { return "<th>" + esc(u.name) + "</th>"; }).join("") + "</tr></thead><tbody>" + AX.map(function (a) { var m = Math.max.apply(null, L.map(function (u) { return u.axes[a]; })); return "<tr><td>" + a + "</td>" + L.map(function (u) { return "<td>" + (u.axes[a] === m ? "<b>" + u.axes[a] + "</b>" : u.axes[a]) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></div>" + '<a class="go" href="#compare">비교 화면 열기</a>';
  }
  function chipTops() { if (!HM.sc) return "<p>점수 자료를 불러오는 중이에요.</p>"; return "<p><b>" + CITY.name + " 분야별 1위예요.</b></p><p>" + AX.map(function (a) { var L = sortedUnits(cityUnits(), a), v = axVal(L[0], a); return a + ": " + L.filter(function (u) { return axVal(u, a) === v; }).map(function (u) { return esc(u.name); }).join(", ") + " " + v + "점"; }).join("<br>") + '</p><a class="go" href="#score">점수지도에서 보기</a>'; }
  function askSugs() {
    var P1 = AIC.places, a = (P1[0] || "").replace(/\(.*?\)/g, ""), b = (P1[1] || "").replace(/\(.*?\)/g, "");
    if (AIC.src === "fit") return AIC.note ? AIC.places.length > 1 ? ["이 동네들은 무엇이 달라?", "아쉬운 점이 가장 적은 곳은?"] : ["이 동네의 장점과 아쉬운 점은?", "최근에 새로 짓는 건물이 있어?"] : ["1위와 2위는 무엇이 달라?", "아쉬운 점이 가장 적은 곳은?"];
    if (AIC.src === "apt") return ["이 단지 거래는 많은 편이야?", "이 동네 다른 단지와 비교하면 어때?"];
    if (P1.length > 1) return ["교육이랑 생활 편의는 어디가 더 좋아?", a + "의 장단점을 알려 줘"];
    if (AIC.src === "map") return [(a || CITY.name) + "에 최근 뭐가 들어와?", "큰 개발사업이 근처에 있어?"];
    if (P1.length) return ["이 동네는 살기 좋은 편이야?", "이 동네 실거래 가격대는 어때?"];
    return ["교육 점수가 높은 동네는 어디야?", "요즘 사람이 늘어나는 동네는?"];
  }

  // ---------- 화면 제목 줄
  var STACK = [];
  function placeBtn(big) { return '<button type="button" class="' + (big ? "pgb-place" : "regionbtn") + '" data-placepick aria-haspopup="dialog" aria-label="보는 동네 바꾸기, 지금 ' + esc(placeLabel()) + '">' + esc(big || state.place !== "all" ? placeLabel() : CITY.name + " 전체") + ic("down") + "</button>"; }
  function drawPagebar() {
    var bar = document.getElementById("pagebar"), t = "", a = "", back = true, reg = '<button type="button" class="regionbtn" data-region aria-haspopup="dialog" aria-label="지역 바꾸기">' + CITY.name + ic("down") + "</button>";
    bar.hidden = screen === "home" || screen === "";
    if (bar.hidden) return;
    if (screen === "score") { t = "점수지도"; back = false; }
    else if (screen === "fit") { var res = FIT.view === "result"; t = res ? "추천 결과" : "맞춤추천"; back = res; a = res ? '<button type="button" class="btn" id="fit-edit">' + ic("sliders") + "조건 수정</button>" : ""; }
    else if (screen === "ask") { t = "터놓고 AI"; back = false; a = '<button type="button" class="btn ghost" id="ask-new">새 질문' + ic("plus") + "</button>"; }
    else if (screen === "fav") { t = "관심"; back = false; }
    else if (screen === "map") { t = "개발지도"; a = placeBtn(); }
    else if (screen === "aptrank") t = "단지 점수 순위";
    else if (grp === "town") { t = placeBtn(true); if (state.place !== "all" && GU_LIST.indexOf(state.place) < 0) a = starBtn(state.place); if (state.place !== "all") a += '<button type="button" class="star" id="pgb-share" aria-label="' + esc(state.place) + ' 링크 공유">' + ic("share") + "<span>공유</span></button>"; }
    else if (grp === "cmp") { t = "동네 비교"; a = '<button type="button" class="star" id="pgb-share" aria-label="비교 링크 공유">' + ic("share") + "<span>공유</span></button>"; }
    else if (grp === "index") { t = "지수 산정 기준"; a = placeBtn(); }
    else if (grp === "quality") { t = "자료 상태"; a = placeBtn(); }
    else { t = "개발 현황"; a = placeBtn(); }
    document.getElementById("pgb-back").hidden = !back;
    document.getElementById("pgb-title").innerHTML = t; document.getElementById("pgb-acts").innerHTML = a;
    var on = function (id, f) { var e = document.getElementById(id); if (e) e.onclick = f; };
    on("pgb-share", function () { if (grp === "cmp") shareLink(CP.a + "·" + CP.b + " 비교 · 우리동네 터놓고", CP.a + "와(과) " + CP.b + " 점수 비교", location.origin + location.pathname + "?city=" + CITY.key + "#compare/" + encodeURIComponent(CP.a + "," + CP.b)); else shareTown(); });
    on("fit-edit", function () { location.hash = "#fit"; }); on("ask-new", newChat);
  }
  document.getElementById("pgb-back").onclick = function () {
    if (!document.getElementById("sheet").hidden) return closeSheet();
    if (STACK.length > 1) return history.back();
    location.hash = screen === "fit" ? "#fit" : screen === "analysis" && grp === "town" && sub !== "report" && state.place !== "all" ? "#report" : screen === "analysis" && (grp === "town" || grp === "cmp" || grp === "index") ? "#score" : "#home";
  };
  // 휴대폰 키보드가 올라오면 아래 메뉴를 잠시 숨겨 입력칸을 가리지 않게 한다
  document.addEventListener("focusin", function (e) { if (/^(INPUT|TEXTAREA)$/.test(e.target.tagName) && !/checkbox|radio/.test(e.target.type)) document.body.classList.add("kb"); });
  document.addEventListener("focusout", function () { setTimeout(function () { var a = document.activeElement; if (!a || !/^(INPUT|TEXTAREA)$/.test(a.tagName)) document.body.classList.remove("kb"); }, 80); });
