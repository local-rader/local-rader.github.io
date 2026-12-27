  // ---------- 재개발·재건축 단계 (redev.json: 청주시 공개 표를 옮긴 자료). 개발지도 위에 켜고 끈다. 끝나는 때는 예측하지 않는다
  var RB = { d: null, on: false, f: 0, ov: [], wired: false };
  var RB_C = ["", "var(--rb1)", "var(--rb2)", "var(--rb3)", "var(--rb4)", "var(--rb5)", "var(--rb6)"];
  function rbList() { return RB.d ? RB.d[CITY.name] || [] : []; }
  function rbLoad(cb) { if (RB.d) return cb(); fetch("redev.json", { cache: "no-cache" }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) { RB.d = d; cb(); }).catch(function () { document.getElementById("rb-btn").hidden = true; }); }
  function rbInit() { rbLoad(function () { var b = document.getElementById("rb-btn"); b.hidden = !rbList().length; document.getElementById("rb-n").textContent = rbList().length + "곳"; if (RB.on) rbPaint(true); }); }
  function rbSet(on) { RB.on = on; RB.f = 0; if (on) trackEv("rbopen"); try { history.replaceState(null, "", location.pathname + location.search + (on ? "#redev" : "#map")); } catch (e) {} rbPaint(on); }
  function rbPaint(fit) {
    var on = RB.on && screen === "map", b = document.getElementById("rb-btn");
    document.body.classList.toggle("rb-on", RB.on); b.setAttribute("aria-pressed", String(RB.on));
    document.getElementById("vt-list").textContent = RB.on ? "목록 " + rbList().length + "곳" : "목록" + (RB.vt ? " " + RB.vt : "");
    if (!RB.on) { rbPins(); if (screen === "map") { M.dirty = true; if (isWide() || mapView === "map") drawMap(); } return; }
    rbLoad(function () {
      var L = rbList(), S = RB.d.meta.stages, cnt = {}; L.forEach(function (x) { cnt[x.s] = (cnt[x.s] || 0) + 1; });
      document.getElementById("rb-steps").innerHTML = '<button type="button" data-rs="0" aria-pressed="' + !RB.f + '"><b>' + L.length + "</b>전체</button>" + [1, 2, 3, 4, 5].map(function (s) { return '<button type="button" data-rs="' + s + '" aria-pressed="' + (RB.f === s) + '" style="--k:' + RB_C[s] + '"' + (cnt[s] ? "" : " disabled") + "><b>" + (cnt[s] || 0) + "</b>" + S[s].replace(" 인가", "") + "</button>"; }).join("");
      document.querySelectorAll("#rb-steps [data-rs]").forEach(function (x) { x.onclick = function () { RB.f = +x.getAttribute("data-rs"); rbPaint(true); }; });
      var show = L.filter(function (x) { return !RB.f || x.s === RB.f; }), src = RB.d.meta.src[CITY.name], done = RB.d[CITY.name + "_done"] || [];
      document.getElementById("rb-list").innerHTML = '<ul class="rbl">' + show.map(function (x) { return '<li><button type="button" data-rb="' + L.indexOf(x) + '"><span class="rbs" style="--k:' + RB_C[x.s] + '">' + x.s + "</span><span><b>" + esc(x.n) + "</b><small>" + x.t + " · " + esc(x.a) + (x.hh ? " · 계획 " + nf(x.hh) + "세대" : "") + "</small>" + rbBar(x) + "</span><em>" + S[x.s].replace(" 인가", "") + "</em></button></li>"; }).join("") + "</ul>" +
        (done.length && !RB.f ? '<details class="fold in"><summary>준공된 구역 ' + done.length + '곳</summary><ul class="rbd">' + done.slice().sort(function (a, b) { return a.d < b.d ? 1 : -1; }).map(function (x) { return "<li><b>" + esc(x.n) + "</b><small>" + x.t + (x.hh ? " · " + nf(x.hh) + "세대" : "") + "</small><em>" + x.d.slice(0, 7).replace("-", ".") + "</em></li>"; }).join("") + "</ul></details>" : "") +
        '<p class="hint">' + (src[1] ? '<a href="' + src[1] + '" target="_blank" rel="noopener">' + src[0] + "</a>" : src[0]) + "를 " + dot(RB.d.meta.checked) + "에 옮겼어요. 점은 대표 지번 위치이고 구역 경계가 아니에요. 단계가 언제 끝날지는 예측하지 않아요.</p>";
      document.querySelectorAll("#rb-list [data-rb]").forEach(function (e) { e.onclick = function () { rbOpen(+e.getAttribute("data-rb"), true); }; });
      document.getElementById("rb-stat").textContent = CITY.name + " 정비구역 " + show.length + "곳 · " + dot(RB.d.meta.checked) + " 확인 · 점은 대표 지번";
      if (on) rbWait(function () { if (fit) rbFit(show); rbPins(); });
    });
  }
  function rbBar(x) { return '<i class="rbb" aria-hidden="true">' + [1, 2, 3, 4, 5, 6].map(function (s) { return '<i class="' + (s < x.s ? "p" : s === x.s ? "c" : "") + '" style="--k:' + RB_C[x.s] + '"></i>'; }).join("") + "</i>"; }
  function rbWait(cb, n) { if (M.map && M.sdk === "ready") { if (!RB.wired) { RB.wired = true; kakao.maps.event.addListener(M.map, "idle", rbPins); kakao.maps.event.addListener(M.map, "zoom_changed", rbPins); } return cb(); } if ((n || 0) < 60 && M.sdk !== "error" && screen === "map") setTimeout(function () { rbWait(cb, (n || 0) + 1); }, 250); }
  function rbFit(L) {
    if (!L.length) return; var B = new kakao.maps.LatLngBounds(); L.forEach(function (x) { B.extend(new kakao.maps.LatLng(x.ll[0], x.ll[1])); });
    M.map.relayout(); if (L.length === 1) { M.map.setLevel(5); M.map.setCenter(new kakao.maps.LatLng(L[0].ll[0], L[0].ll[1])); } else M.map.setBounds(B, 56, 40, 40, 40);
  }
  // 가까운 구역은 하나로 묶고, 누르면 그 자리로 확대한다
  function rbPins() {
    RB.ov.forEach(function (o) { o.setMap(null); }); RB.ov = []; if (!RB.on || !RB.d || !M.map || screen !== "map") return;
    var pr = M.map.getProjection(), G = [], lv = M.map.getLevel();
    rbList().forEach(function (x, i) { if (RB.f && x.s !== RB.f) return; var p = pr.containerPointFromCoords(new kakao.maps.LatLng(x.ll[0], x.ll[1])), g = lv > 3 ? G.filter(function (q) { return Math.abs(q.x - p.x) < 34 && Math.abs(q.y - p.y) < 34; })[0] : null; if (g) g.L.push(i); else G.push({ x: p.x, y: p.y, L: [i] }); });
    G.forEach(function (g) {
      var R = g.L.map(function (i) { return rbList()[i]; }), one = R.length === 1, x = R[0], el = document.createElement("button"); el.type = "button";
      var la = R.reduce(function (t, q) { return t + q.ll[0]; }, 0) / R.length, lo = R.reduce(function (t, q) { return t + q.ll[1]; }, 0) / R.length;
      el.className = "rbpin" + (one ? "" : " grp"); if (one) el.style.setProperty("--k", RB_C[x.s]);
      el.innerHTML = one ? "<i>" + x.s + "</i>" + (G.some(function (q) { var dx = q.x - g.x; return q !== g && dx > -24 && dx < x.n.length * 13 + 44 && Math.abs(q.y - g.y) < 28; }) ? "" : "<span>" + esc(x.n) + "</span>") : "<i>" + R.length + "곳</i>"; el.setAttribute("aria-label", one ? x.n + ", " + RB.d.meta.stages[x.s] : R.length + "곳 묶음, 확대");
      var T = 0, act = function (e) { e.stopPropagation(); e.preventDefault(); if (Date.now() - T < 400) return; T = Date.now(); if (one) rbOpen(g.L[0]); else { M.map.setLevel(Math.max(2, lv - 2)); M.map.setCenter(new kakao.maps.LatLng(la, lo)); } };
      el.addEventListener("click", act); el.addEventListener("touchend", act);
      RB.ov.push(new kakao.maps.CustomOverlay({ map: M.map, position: new kakao.maps.LatLng(la, lo), content: el, yAnchor: .5, xAnchor: .5, zIndex: one ? 5 : 6, clickable: true }));
    });
  }
  function rbOpen(i, move) {
    var x = rbList()[i], Mt = RB.d.meta; if (!x) return;
    if (move && !isWide() && mapView !== "map") setView("map");
    if (move && M.map) { M.map.setLevel(4); M.map.setCenter(new kakao.maps.LatLng(x.ll[0], x.ll[1])); rbPins(); }
    var idx = x.t === "가로주택" ? [2, 3, 5, 6] : [0, 1, 2, 3, 4, 5, 6], last = -1; idx.forEach(function (k, j) { if (x.d[k]) last = j; });
    var url = x.k ? "https://www.cheongju.go.kr/www/contents.do?key=" + x.k : x.src;
    openSheet("rb", x.n, '<div class="rbh">' + art("rebuild") + "<div><b>" + (x.s === 5 ? "공사 중" : Mt.stages[x.s] + " 단계") + "</b><p>" + (x.t === "가로주택" ? "가로주택정비사업" : x.t + "사업") + " · " + esc(CITY.name + " " + (x.g === "충주시" ? "" : x.g + " ") + x.a) + " 일원" + (x.lm ? " (" + esc(x.lm) + ")" : "") + "</p></div></div>" +
      '<div class="ap-st two"><div><small>구역 면적</small><b>' + nf(Math.round(x.ar)) + "㎡</b></div><div><small>계획 세대수</small><b>" + (x.hh ? nf(x.hh) + "세대" : '<span class="na">자료 없음</span>') + "</b></div></div>" +
      '<ol class="rbt" style="--k:' + RB_C[x.s] + '">' + idx.map(function (k, j) { return '<li class="' + (x.d[k] ? "on" : j < last ? "nodate" : "") + '"><b>' + Mt.steps[k] + "</b><span>" + (x.d[k] ? x.d[k].replace(/-/g, ".") : j < last ? "표에 날짜 없음" : "아직") + "</span></li>"; }).join("") + "</ol>" +
      (x.note ? '<p class="na-note">' + esc(x.note) + "</p>" : "") + '<p class="na-note">' + (CITY.name === "청주" ? "청주시 표의 날짜예요. 구역별 페이지에는 며칠 다르게 적힌 곳이 있어요. " : "") + "다음 단계 시기는 알 수 없고, 가격이나 투자 판단의 근거로 쓰지 마세요.</p>" +
      '<div class="acts"><button type="button" class="btn solid" id="rb-near">이 동네 분석</button>' + (url ? '<a class="btn" href="' + url + '" target="_blank" rel="noopener">출처 열기</a>' : "") + "</div>");
    document.getElementById("rb-near").onclick = function () { var p = x.a.split(" ")[0]; closeSheet(); if (validPlace(p)) goPlace(p, "report"); else location.hash = "#score"; };
  }
  document.getElementById("rb-btn").onclick = function () { rbSet(!RB.on); };
  document.getElementById("rb-x").onclick = function () { rbSet(false); };
