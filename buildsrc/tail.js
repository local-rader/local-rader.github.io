  // ---------- 맞춤추천 화면 꾸미기 (조건·계산은 그대로)
  var FIT_IC = { fam: { solo: "user", couple: "heart", baby: "baby", elem: "bag", teen: "edu", senior: "users" }, move: { car: "car", bus: "bus" },
    pri: { school: "edu", transit: "bus", infra: "store", quiet: "moon", newapt: "building", park: "tree", parking: "parking", change: "hammer", shops: "food", vital: "users" },
    near: { big: "store", hospital: "health", lib: "bag", culture: "ai", sports: "pulse", market: "food", child: "baby", ktx: "bus", ic: "car" } };
  function fitDress() {
    Object.keys(FIT_IC).forEach(function (n) {
      var g = document.querySelector('#fit-form .fchips[data-name="' + n + '"]'); if (!g) return;
      if (n === "fam" || n === "pri") g.classList.add("cards");
      g.querySelectorAll("button").forEach(function (b) { var k = FIT_IC[n][b.getAttribute("data-v")]; if (k) b.innerHTML = ic(k) + "<span>" + b.innerHTML + "</span>"; });
    });
    document.getElementById("fit-more").addEventListener("click", function () { setTimeout(fitMoreTxt, 0); });
  }
  function fitMoreTxt() {
    var t = ["band", "rooms"].map(function (n) { var b = document.querySelector('#fit-form .fchips[data-name="' + n + '"] button[aria-pressed="true"]'); return b && b.getAttribute("data-v") ? (n === "rooms" ? "방 " : "") + b.textContent.replace(/\(.*\)/, "").trim() : ""; }).filter(Boolean);
    document.getElementById("fit-more-s").textContent = t.length ? t.join(" · ") : "상관없음";
  }
  // 금액 빠른 입력: 칸에 숫자를 더해 준다 (직접 쓰는 것도 그대로 된다)
  function fitQuick(box, mode) {
    var set = { "fit-max": [[1000, "+1천만"], [5000, "+5천만"], [10000, "+1억"]], "fit-dep": [[500, "+500만"], [1000, "+1천만"], [5000, "+5천만"]], "fit-rent": [[5, "+5만"], [10, "+10만"], [30, "+30만"]] };
    Object.keys(set).forEach(function (id) {
      var el = document.getElementById(id); if (!el) return;
      var d = document.createElement("div"); d.className = "quickadd";
      d.innerHTML = set[id].map(function (x) { return '<button type="button" data-add="' + x[0] + '">' + x[1] + "</button>"; }).join("") + '<button type="button" data-add="0">지우기</button>';
      el.closest(".row").after(d);
      d.addEventListener("click", function (e) { var b = e.target.closest("[data-add]"); if (!b) return; var n = +b.getAttribute("data-add"); el.value = n ? String(fitMoney(el.value) + n) : ""; el.dispatchEvent(new Event("input")); });
    });
  }
  function fitView(v) {
    FIT.view = v; var want = v === "result" ? "#fit/result" : "#fit";
    if (screen === "fit" && location.hash !== want) location.hash = want;
    fitPaint(); if (v === "result") window.scrollTo(0, 0);
  }
  function fitPaint() { var r = FIT.view === "result"; document.getElementById("fit-form").hidden = r; document.getElementById("fit-out").hidden = !r; drawPagebar(); }
  // AI 답 아래 관련 화면 바로가기
  function askLinks(L) {
    L = (L || []).filter(validPlace).slice(0, 3); if (!L.length) return "";
    var un = L.map(scUnit).filter(Boolean);
    return '<span class="ask-lk">' + L.map(function (p) { return '<button type="button" class="chip" data-lk="' + esc(p) + '">' + esc(p) + " 분석</button>"; }).join("") + (un.length > 1 && un[0] !== un[1] ? '<button type="button" class="chip" data-lkc="' + esc(un[0].name + "|" + un[1].name) + '">비교표 보기</button>' : "") + "</span>";
  }
  function wireLinks(el) {
    el.querySelectorAll("[data-lk]").forEach(function (b) { b.onclick = function () { goPlace(b.getAttribute("data-lk"), "report"); }; });
    el.querySelectorAll("[data-lkc]").forEach(function (b) { b.onclick = function () { var x = b.getAttribute("data-lkc").split("|"); goCompare(x[0], x[1]); }; });
  }
/*@@ drawHomeNews */
  function drawHomeNews() {
    var inBM = function (d) { return d.slice(0, 7) === BM; };
    var cand = rows.filter(function (r) { return r.known && NEW[r.gb] && r.area > 0 && evIn(r, inBM); })
      .map(function (r) { return { r: r, st: evIn(r, inBM), sc: r.area + (+r.hhld || 0) * 85 }; })
      .sort(function (a, b) { return b.sc - a.sc; });
    var seen = {}, top = [];
    for (var i = 0; i < cand.length && top.length < 3; i++) { var dn = dongOf(cand[i].r); if (seen[dn]) continue; seen[dn] = 1; top.push(cand[i]); }
    var ul = document.getElementById("news-l");
    ul.innerHTML = top.length ? top.map(function (x) { return newsLi(x.r, x.st, dongOf(x.r), false); }).join("") : '<li class="empty">' + monthName(BM) + " 기록이 아직 없어요.</li>";
    ul.querySelectorAll("button").forEach(function (b) {
      b.onclick = function () { var dn = b.getAttribute("data-p"); trackEv("homenewsitem"); if (validPlace(dn)) goPlace(dn, "report"); else location.hash = "#outlook"; };
    });
    var all = 0, kn = 0; rows.forEach(function (r) { if (r.pms && inBM(r.pms)) { all++; if (r.known) kn++; } });
    document.getElementById("news-meta").textContent = monthName(BM) + " 새 허가 전체 " + nf(all) + "건 (용도 확인 " + nf(kn) + " · 미기재 " + nf(all - kn) + "). 자료가 다 들어온 가장 최근 달이에요.";
    document.getElementById("news-all").onclick = function () { trackEv("homenews"); };
  }
/*@@ drawHomeFav */
  function drawHomeFav() {
    var box = document.getElementById("home-fav");
    if (!FAVP.length) { box.innerHTML = ""; return; }
    box.innerHTML = '<div class="card"><div class="card-head"><h2>관심 동네 소식</h2><a class="linkbtn" href="#fav">모두 보기' + ic("right") + '</a></div><ul class="hf">' + FAVP.map(function (p) {
      var u = scUnit(p), nn = favNewCount(p), o3 = fromN(3), n = { p: 0, w: 0 };
      rows.forEach(function (r) { if (!r.known || !inPlace(r, p)) return; if (since(r.pms, o3)) n.p++; if (NEW[r.gb] && r.stcns && !r.apr && !r.stall) n.w++; });
      return '<li><button type="button" class="fname' + (nn ? " hasnew" : "") + '" data-go="report" data-p="' + esc(p) + '"><b>' + esc(p) + (nn ? '<span class="favnew">새 소식 ' + nf(nn) + "</span>" : "") + "</b><small>최근 3달 새 허가 " + nf(n.p) + "건, 공사 중 " + nf(n.w) + "곳</small>" + (u ? "<strong>" + u.score + "점</strong>" : "") + "</button></li>";
    }).join("") + "</ul></div>";
    bindGo(box);
    box.querySelectorAll(".hasnew").forEach(function (b) { b.addEventListener("click", function () { trackEv("favbadge"); }); });
  }
/*@@ drawTownApts */
  function drawTownApts(p) {
    var el = document.getElementById("rp-apts"); if (!el || !FIT.data) return;
    var A = FIT.data.apts, L = [];
    A.forEach(function (a, i) { if (a[0] === p || a[2] === p || a[0] === p.split(" ")[0]) L.push(i); });
    if (!L.length) { el.innerHTML = ""; return; }
    L.sort(function (x, y) { return (A[y][8] || 0) - (A[x][8] || 0); });
    el.innerHTML = '<article class="card ap-list"><div class="card-head"><h3>아파트 단지 ' + L.length + '곳</h3><span class="meta">세대수 많은 순</span></div><ul class="apl">' + L.slice(0, 3).map(aptLi).join("") + "</ul>" +
      (L.length > 3 ? '<a class="rmore" href="#apts" data-go="apts" data-p="' + esc(p) + '">전체 ' + L.length + "곳 보기" + ic("right") + "</a>" : "") + "</article>";
    bindGo(el); el.querySelectorAll("[data-ti]").forEach(function (b) { b.onclick = function () { openApt(+b.getAttribute("data-ti")); }; });
  }
/*@@ FITOUT */
    var top = scored[0].s || 1, PRL = { school: "학교·학원", transit: "교통", infra: "마트·병원", quiet: "조용한 곳", newapt: "새 아파트", park: "공원·자연", parking: "주차", change: "개발", shops: "상권", vital: "사람이 느는 곳" };
    FIT.top = scored.map(function (r) { return r.u.n; });
    var cond = [mode === "wol" ? "월세 " + won(dep) + " / " + nf(rent) + "만" : (mode === "sale" ? "매매 " : "전세 ") + won(max) + " 이하"].concat(band !== "" ? [BL[band]] : [], pri.map(function (k) { return PRL[k] || k; }), age ? [age + "년 안"] : [], size ? [nf(size) + "세대 이상"] : [], maxmin ? ["통근 " + maxmin + "분 안"] : []);
    var aptHtml = function (o) {
      var a = o.a, x = o.x, ai = D.apts.indexOf(a), dm = function (m) { return m < 1000 ? m + "m" : (m / 1000).toFixed(1) + "km"; };
      var zn = a[14] || [], row = function (k, v) { return "<dt>" + k + "</dt><dd>" + v + "</dd>"; }, na = '<span class="na">자료 없음</span>';
      var school = zn[0] ? "배정 " + esc(zn[0]) + "등학교" + (a[7] != null && a[6] && a[6].indexOf(zn[0]) === 0 ? " " + dm(a[7]) : "") : (a[6] ? esc(a[6]) + " " + dm(a[7]) : "");
      if (a[43] != null) school += (school ? " · " : "") + "중학교 " + dm(a[43]);
      var tr = []; if (a[41] != null) tr.push("500m 안 버스 정류장 " + a[41] + "곳"); if (a[10] != null) tr.push("정류장까지 걸어서 " + a[10] + "분");
      var inCmp = FIT.cmp.indexOf(ai) >= 0;
      return '<div class="fapt" data-apt="' + ai + '"><button type="button" class="fapt-h" data-aptgo="' + ai + '" aria-label="' + esc(a[1]) + ' 단지 상세">' + art(aptArt(a[3])) + "<span><b>" + esc(a[1]) + '</b><small>' + [a[3] ? a[3] + "년" : "", a[8] ? nf(a[8]) + "세대" : "", a[9] != null ? "주차 " + a[9] + "대" : ""].filter(Boolean).join(" · ") + '</small></span><span class="fapt-p"><span class="pr">' + money(x) + "</span><small>" + ["원룸급", "59㎡", "84㎡", "대형"][x[0]] + " · " + x[x.length - 1] + "건" + (x[x.length - 1] < 3 ? " (적음)" : "") + "</small></span></button>" +
        '<div class="fapt-b"><details class="fapt-m"><summary>학교·교통·상권' + ic("down") + '</summary><dl class="fapt-dl">' + row("가격 신뢰도", a[31] ? esc(a[31]) + " <small>(최근 12달 매매 " + (a[30] || 0) + "건 · 5건 이상 보통, 3~4 낮음, 1~2 매우 낮음)</small>" : na) +
        row("사용승인", a[3] ? a[3] + "년" : na) + row("세대수", a[8] ? nf(a[8]) + "세대" : na) + row("단지 주차", a[9] != null ? "세대당 " + a[9] + "대" : na) +
        row("주변 상권", a[32] != null ? "1km 안 상가 " + nf(a[32]) + "곳" + (a[33] != null ? " · 필수 업종 " + a[33] + "/15" : "") : na) + row("학교", school || na) + row("교통", tr.length ? tr.join(" · ") : na) +
        (a[18] ? row("주변 주차장", "500m 안 공영·민영 " + a[18] + "곳 (단지 주차와 별개)") : "") + "</dl></details>" +
        '<button type="button" class="fapt-c" data-aptcmp="' + ai + '" aria-pressed="' + inCmp + '">' + (inCmp ? "비교에서 빼기" : "비교에 담기") + "</button></div></div>";
    };
    out.innerHTML = '<div class="fres-top"><h2 class="fres-h">맞는 동네 ' + scored.length + '곳을 찾았어요</h2><p class="fconds">' + cond.map(function (t) { return "<span>" + esc(t) + "</span>"; }).join("") + "</p>" +
      '<p class="fres-sub">고른 조건으로 매긴 순서라 종합점수 순위와는 달라요.</p></div>' +
      scored.map(function (r, i) {
        var u = r.u, w = why(r), list = (byU[u.n] || []).slice().sort(function (a, b) { return aptScore(b) - aptScore(a); }).slice(0, FIT_APT ? 5 : 3), nAll = (byU[u.n] || []).length;
        var trip = function (km, name, lab, at) { return '<li class="fwork"' + at + ">" + art(move === "bus" ? "bus" : "car") + "<span><b>" + lab + "</b> " + esc(name) + " — " + (move === "bus" ? "대중교통으로" : "차로") + " 대략 " + estMin(km) + "분 <small>직선 " + (km < 1 ? "1km 안" : km.toFixed(1) + "km") + " 어림값</small></span></li>"; };
        var mins = r.km == null ? "" : trip(r.km, work, "직장까지", ' data-fw="' + i + '"') + (r.km2 != null ? trip(r.km2, wu2.n, "두 번째 직장까지", "") : "");
        return '<article class="card fdong"><div class="fd-h"><span class="fd-s">' + townShape(u.n) + '<span class="rk">' + (i + 1) + "</span></span><div><h3>" + esc(u.n) + "</h3><p>" + esc(CITY.name + " " + u.g) + " · 종합점수 <b>" + u.sc + "점</b></p></div>" + (hmPlaceFor(u.n, "") ? starBtn(hmPlaceFor(u.n, ""), "ico") : "") + "</div>" +
          '<div class="fd-m"><small>내 조건에 맞는 정도' + (i ? " (1위와 비교)" : "") + '</small><span class="mbar"><i style="width:' + Math.round(100 * r.s / top) + '%"></i></span></div>' +
          (w.good.length ? '<ul class="good">' + w.good.map(function (t) { return "<li>" + art(whyArt(t)) + "<span>" + esc(t) + "</span></li>"; }).join("") + "</ul>" : "") +
          (w.bad.length ? '<ul class="bad">' + w.bad.map(function (t) { return "<li>" + art(whyArt(t)) + "<span>아쉬운 점: " + esc(t) + "</span></li>"; }).join("") + "</ul>" : "") +
          (mins ? '<ul class="fcommute">' + mins + "</ul>" : "") +
          '<details class="fold in"><summary>학교·교통·시설 거리 보기</summary>' + (fitFacts(u, { fam: fam, pri: pri, far: far, avoid: avoid, vibe: vibe, move: move }, "") || '<p class="hint">고른 조건에 맞춰 보여 줄 시설 자료가 없어요.</p>') + "</details>" +
          (!FIT_APT ? "" : '<div class="fapts"><h4>예산에 맞게 거래된 아파트 ' + nAll + "곳</h4>" + (i ? "" : '<p class="fres-sub">값은 최근 12달(' + esc(D.meta.months[0].replace("-", ".")) + "~" + esc(D.meta.months[1].replace("-", ".")) + ") 실거래 중앙값이에요.</p>") + list.slice(0, 2).map(aptHtml).join("") + (list.length > 2 ? '<details class="fold in"><summary>단지 ' + (list.length - 2) + "곳 더 보기</summary>" + list.slice(2).map(aptHtml).join("") + "</details>" : "") +
            (list.length ? "" : '<p class="fres-sub">이 예산에 맞게 거래된 아파트는 없어요.</p>') + (nAll > 5 ? '<p class="fres-sub">조건에 가까운 5곳만 보여요.</p>' : "") + "</div>") +
          (nrOk[u.n] ? '<div class="fnr"><b>아파트 말고 (60㎡ 이하, 최근 12달 중앙값)</b><br>' + nrOk[u.n].map(function (x) {
            return esc(NRL[x[0]]) + " " + (mode === "wol" ? "보증금 " + won(x[1][0]) + " / 월 " + nf(x[1][1]) + "만" : "전세 " + won(x[1][0])) + " · " + x[1][x[1].length - 1] + "건";
          }).join("<br>") + "</div>" : "") +
          '<div class="flinks"><a class="btn" data-fitgo="report" href="#report/' + encodeURIComponent(u.n) + '">동네 분석</a><a class="btn" data-fitgo="trade" href="#trade/' + encodeURIComponent(u.n) + '">실거래</a></div></article>';
      }).join("") +
      '<div class="fres-end">' + (scored.length > 1 ? '<button type="button" class="btn solid xl" id="fit-cmp2">' + ic("scale") + "1위와 2위 비교하기</button>" : "") + aiBan("fit", "추천 이유를 AI에게 묻기", "동네 이름만 보내요. 예산·직장·가족 정보는 안 보내요") + '<button type="button" class="btn xl" id="fit-edit2">' + ic("sliders") + "조건 수정하기</button></div>" +
      '<p class="hint">지금 나와 있는 매물이 아니라 과거 실거래 기록이에요. 가격을 예측하거나 투자를 권하지 않아요.</p>' +
      '<div class="ffb" id="fit-fb"><span>이 결과가 도움이 됐나요?</span><button type="button" data-fb="good">도움 됐어요</button><button type="button" data-fb="bad">별로예요</button></div>';
    var f2 = document.getElementById("fit-cmp2"); if (f2) f2.onclick = function () { goCompare(scored[0].u.n, scored[1].u.n); };
    document.getElementById("fit-edit2").onclick = function () { fitShow(1); };
    fillShapes(out);
/*@@ drawLegend */
  function drawLegend() {
    document.getElementById("maplegend").innerHTML = MK === "stage" ? ["permit", "work", "done"].map(function (k) { return '<span><i class="mk ' + k + '"></i>' + STAGE[k] + "</span>"; }).join("") :
      CATS.filter(function (c) { return c.id !== "none"; }).map(function (c) { return '<span><i style="background:' + color(c.id) + '"></i>' + c.name.split("·")[0] + "</span>"; }).join("");
  }
/*@@ drawAnalysis */
  function drawAnalysis() {
    var nt = 0;
    Object.keys(GRP).forEach(function (k) {
      document.getElementById("pane-" + k).hidden = k !== sub;
      var b = document.getElementById("sub-" + k);
      b.setAttribute("aria-selected", String(k === sub));
      b.hidden = b.getAttribute("data-grp") !== grp; if (!b.hidden) nt++;
    });
    document.querySelector(".subtabs").hidden = nt < 2;
    document.querySelector(".subtabs").style.setProperty("--n", nt);
    var AB = { near: "생활 편의는 어떤 편이야?", popu: "사람이 늘고 있어?", apts: "거래가 많은 단지는 어디야?", trade: "최근 거래 가격대는 어때?", aging: "오래된 건물이 많은 편이야?", brief: "최근에 뭐가 들어와?", supply: "곧 완공되는 곳이 있어?", stall: "오래 멈춰 있는 곳이 많아?", flow: "허가받으면 다 지어져?", stats: "허가가 가장 많은 동네는 어디야?", livable: "교육 점수가 높은 동네는 어디야?" }[sub], ab = document.getElementById("grp-ai");
    ab.hidden = !AB; if (AB) { document.getElementById("grp-ai-t").textContent = (state.place === "all" ? CITY.name : state.place) + "에 대해 AI에게 묻기"; document.getElementById("grp-ai-s").textContent = AB; ab.onclick = function () { openAsk({ src: sub, q: AB }); }; }
    document.getElementById("qlink").innerHTML = grp === "outlook" ? '<a href="#quality">자료 상태 보기</a> · 공공데이터에 빈칸이 얼마나 있는지 그대로 보여 줘요.' : "";
    drawNext();
    if (sub === "stats") drawStats(); else if (sub === "flow") drawFlow(); else if (sub === "compare") { drawCompare2(); drawCompare(); } else if (sub === "trade") drawTrade(); else if (sub === "quality") drawQuality(); else if (sub === "aging") drawAging(); else if (sub === "near") { drawNear(); drawLife(); } else if (sub === "livable") drawLivable(); else if (sub === "popu") drawPopu(); else if (sub === "supply") drawSupply(); else if (sub === "report") drawReport(); else if (sub === "apts") drawApts(); else if (sub === "brief") drawBriefPane(); else drawStall();
  }
/*@@ toggleFavP */
  function toggleFavP(p) {
    if (!p || p === "all") return;
    var i = FAVP.indexOf(p);
    if (i >= 0) { FAVP.splice(i, 1); toast(jo(p, "을", "를") + " 관심에서 뺐어요"); }
    else if (FAVP.length >= 5) { toast("관심 동네는 5곳까지 넣을 수 있어요"); return; }
    else { FAVP.push(p); toast(jo(p, "을", "를") + " 관심에 저장했어요"); trackEv("fav"); }
    saveFavP(); drawFavUI();
    if (screen === "home") drawHomeFav();
    if (screen === "fav") drawFav();
  }
/*@@ drawFavUI */
  function drawFavUI() {   // 화면에 있는 저장 단추를 모두 지금 상태로 맞춘다
    document.querySelectorAll("[data-star]").forEach(function (b) {
      var p = b.getAttribute("data-star"), on = FAVP.indexOf(p) >= 0;
      b.setAttribute("aria-pressed", String(on)); b.setAttribute("aria-label", p + (on ? " 관심에서 빼기" : " 관심에 저장")); b.querySelector("span").textContent = on ? "저장됨" : "저장";
    });
  }
/*@@ openND */
  function openND(kind) {
    var d = ND.d || {}, city = CITY.name.replace(/시$/, ""), h = "";
    var f = function (x) { return x ? String(x).slice(0, 4) + "." + String(x).slice(4, 6) : ""; };
    if (kind === "mig") {
      var M = d.migration, ks = Object.keys(M.units).filter(function (k) { return M.units[k].city === city; }).sort(function (a, b) { return M.units[b].net - M.units[a].net; });
      var mx = Math.max.apply(null, ks.map(function (k) { return Math.abs(M.units[k].net); }).concat([1]));
      h = '<p class="result">' + f(M.window[0]) + "~" + f(M.window[1]) + " 주민등록 전입·전출(행정동). 같은 구 안에서 옮긴 것도 포함해요. " + esc(M.status === "ok" ? "" : M.status) + "</p>" +
        '<table class="rk-table nd"><thead><tr><th>행정동</th><th class="num">들어옴</th><th class="num">나감</th><th class="num">순이동</th></tr></thead><tbody>' +
        ks.map(function (k) { var u = M.units[k]; return "<tr><td><b>" + esc(k) + '</b><span class="ndbar ' + (u.net >= 0 ? "p" : "m") + '"><i style="width:' + Math.round(50 * Math.abs(u.net) / mx) + '%"></i></span></td><td class="num">' + nf(u.in) + '</td><td class="num">' + nf(u.out) + '</td><td class="num"><b>' + (u.net >= 0 ? "+" : "") + nf(u.net) + "</b></td></tr>"; }).join("") + "</tbody></table>" +
        '<p class="dc-note">출처: 행정안전부 지역별 인구이동 현황. 행정동 자료라 법정동으로 나누지 않았어요.</p>';
      openSheet("nd", "이사 오는 동네 · " + city, h);
    } else if (kind === "dev") {
      var L = (d.urban_dev.rows || []).filter(function (r) { return r.city === city; });
      h = '<p class="result">지자체가 공공데이터로 등록한 도시개발사업이에요. 착공·준공 같은 실제 진행 단계는 이 자료로 알 수 없어요.</p>' + L.map(function (r) {
        return '<article class="dev"><h3>' + esc(r.name) + '</h3><p class="dc-note">' + esc(r.addr) + "</p><dl class=\"fapt-dl\"><dt>사업 기간</dt><dd>" + (r.start ? f(r.start) + " ~ " + f(r.end) : "자료 없음") +
          "</dd><dt>수용 세대</dt><dd>" + (r.hh ? nf(+r.hh) + "세대" : "자료 없음") + "</dd><dt>사업 면적</dt><dd>" + (r.area ? nf(Math.round(+r.area)) + "㎡" : "자료 없음") +
          "</dd><dt>방식</dt><dd>" + (esc(r.way) || "자료 없음") + "</dd><dt>1㎞ 안 아파트</dt><dd>" + r.apts1km + "단지</dd></dl></article>";
      }).join("") + '<p class="dc-note">출처: 전국도시개발사업정보표준데이터(' + esc(d.urban_dev.updated || "") + ")</p>";
      openSheet("nd", "도시개발사업 · " + city, h);
    } else {
      var cm = d.restaurants.city_monthly[city], ms = Object.keys(cm).sort().slice(-24), m12 = ms.slice(-12), mm = Math.max.apply(null, m12.map(function (m) { return Math.max(cm[m][0], cm[m][1]); }).concat([1]));
      h = '<p class="result">일반음식점 인허가일·폐업일로 센 달별 개업·폐업이에요. 휴게음식점(카페 일부)과 다른 가게는 빠져 있어서 전체 상권 변화로 보면 안 돼요.</p>' +
        '<div class="ocbars" role="img" aria-label="최근 12달 새로 연 곳과 닫은 곳 막대그래프">' + m12.map(function (m) { return '<div><span class="o" style="height:' + Math.round(90 * cm[m][0] / mm) + 'px"></span><span class="c" style="height:' + Math.round(90 * cm[m][1] / mm) + 'px"></span><small>' + (+String(m).slice(4)) + "월</small></div>"; }).join("") + '</div><div class="legend"><span><i style="background:var(--brand)"></i>새로 연 곳</span><span><i style="background:var(--ink-3)"></i>닫은 곳</span><span>단위: 곳</span></div>' +
        '<table class="rk-table nd"><thead><tr><th>달</th><th class="num">새로 연 곳</th><th class="num">닫은 곳</th></tr></thead><tbody>' +
        ms.slice().reverse().map(function (m) { return "<tr><td>" + f(m) + '</td><td class="num">' + nf(cm[m][0]) + '</td><td class="num">' + nf(cm[m][1]) + "</td></tr>"; }).join("") + "</tbody></table>" +
        '<p class="dc-note">출처: 행정안전부 식품_일반음식점(' + esc(d.restaurants.updated || "") + " 기준). 최근 달은 신고가 늦게 들어와 늘어날 수 있어요.</p>";
      openSheet("nd", "음식점 개업·폐업 · " + city, h);
    }
  }
/*@@ drawAsk */
  function drawAsk() {
    // 대상이 하나면 사이트에서 보고 있는 동네와 늘 같게 둔다 (무료 버튼도 그 동네 기준으로 계산)
    var held = AIC.note && AIC.places.length === 1 && AIC.np === state.place; if (AIC.places.length < 2 && !held) { AIC.note = ""; if (AIC.src !== "apt" || AIC.places[0] !== state.place) { if (AIC.pre) { AIC.pre = ""; AIC.label = ""; } } AIC.places = state.place === "all" ? [] : [state.place]; }
    var qi = document.getElementById("chat-q"); if (AIPRE) { qi.value = AIPRE; AIPRE = ""; }
    if (!HM.sc) loadHomeMap(function () { if (screen === "ask" || !document.getElementById("aidock").hidden) drawAsk(); });
    drawAskCtx();
    document.getElementById("ask-asof").textContent = "건축 자료 " + dot(END) + " 기준.";
    if (!AG.data && !AG.loading) loadAging(function () {});
    var multi = AIC.places.length > 1, C = (multi ? [{ t: "점수 나란히 보기", f: chipScore, a: "score" }, { t: "분야별 1위 동네", f: chipTops, a: "trust" }] : [{ t: state.place === "all" ? "점수 높은 동네" : "이 동네 점수", f: chipScore, a: "score" }, { t: "분야별 1위 동네", f: chipTops, a: "trust" }].concat(CHIPS.map(function (c, i) { return { t: c.t, f: c.f, a: ["change", "done", "flow", "stall", "old", "newapt", "news"][i], s: ["짓고 있는 곳", "완공 예상", "착공 비율", "멈춘 공사", "건물 나이", "허가 순위", "이번 달"][i] }; })));
    C[0].s = multi ? "점수 비교" : state.place === "all" ? "점수 순위" : "동네 점수"; C[1].s = "분야별 1위";
    document.getElementById("chat-chips-h").innerHTML = "<b>바로 확인하기</b><small>무료 · 횟수 제한 없음</small>";
    document.getElementById("askbox").classList.toggle("talk", document.getElementById("chat-log").children.length > 0);
    var box = document.getElementById("chat-chips"), more = !AIC.more && C.length > 6; box.innerHTML = "";
    (more ? C.slice(0, 5) : C).forEach(function (c) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "atile"; b.setAttribute("aria-label", c.t); b.title = c.t; b.innerHTML = art(c.a) + "<span>" + c.s + "</span>";
      b.onclick = function () {
        document.getElementById("askbox").classList.add("talk"); chatAdd("me", esc((multi ? AIC.places.join("·") : placeLabel()) + " · " + c.t)); trackEv("chip");
        wireLinks(chatAdd("bot", c.f() + '<span class="foot">사이트 자료로 바로 답변 · 자료 ' + dot(END) + " 기준</span>"));
      };
      box.appendChild(b);
    });
    if (more) { var mb = document.createElement("button"); mb.type = "button"; mb.className = "atile ghost"; mb.innerHTML = art("any") + "<span>더 보기 " + (C.length - 5) + "</span>"; mb.onclick = function () { AIC.more = true; drawAsk(); }; box.appendChild(mb); }
    var sg = document.getElementById("ask-sug"); sg.innerHTML = AI.url ? askSugs().map(function (t) { return '<button type="button">' + ic("ai") + "<span>" + esc(t) + "</span></button>"; }).join("") : "";
    sg.querySelectorAll("button").forEach(function (b) { b.onclick = function () { qi.value = b.textContent; qi.focus(); }; });
    qi.placeholder = !AI.url ? "AI 질문 준비 중 (위 버튼은 사용 가능)" : multi ? "이 동네들에 대해 물어보세요" : (state.place === "all" ? CITY.name : state.place) + "에 대해 물어보세요";
    if (!AI.started) {
      AI.started = true;
      if (AI.url) loadQuota();
    }
    setQuota(null);
  }
/*@@ ROUTE */
  var TITLES = { home: "우리동네 터놓고", score: "점수지도", map: "개발지도", analysis: "동네 분석", ask: "터놓고 AI", fit: "맞춤추천", fav: "관심", aptrank: "아파트 단지 점수 순위" };
  // 동네 분석·동네 비교·지수 기준·개발 현황·자료 상태는 한 화면(scr-analysis)을 나눠 쓰고, 묶음마다 보이는 탭이 다르다
  var GRP = { report: "town", near: "town", popu: "town", apts: "town", trade: "town", aging: "town", compare: "cmp", livable: "index", brief: "outlook", supply: "outlook", stall: "outlook", flow: "outlook", stats: "outlook", quality: "quality" };
  var GRP_T = { town: "동네 분석", cmp: "동네 비교", index: "살기 좋은 동네 지수", outlook: "개발 현황", quality: "자료 상태" };
  var GRP_LAST = { outlook: "brief", town: "report" };
  var grp = "town", SCROLL = {};
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  function viewId() { return screen === "analysis" ? sub : screen === "fit" ? "fit:" + (FIT.view || "form") : screen; }
  function route() {
    var h = location.hash.slice(1), m = /^p=(.+)$/.exec(h), target = h, sharedItem = null, before = screen ? viewId() : "";
    if (before) SCROLL[before] = window.scrollY;
    if (m) { sharedItem = byPk[decodeURIComponent(m[1])] || null; target = "map"; }
    // '#report/율량동'처럼 화면 이름 뒤에 동네를 붙이면 그 동네로 연다 (공유 링크). '#compare/가경동,복대동'은 두 동네 비교
    var sp = !m && h.indexOf("/") > 0 ? h.indexOf("/") : -1, want = "";
    if (sp > 0) {
      try { want = decodeURIComponent(h.slice(sp + 1)); } catch (e) {}
      target = h.slice(0, sp);
      if (target === "compare" && want.indexOf(",") > 0) { CP.a = want.split(",")[0]; CP.b = want.split(",")[1]; }
      else if (validPlace(want)) { if (target === "compare") { CP.a = ""; CP.b = ""; } if (want !== state.place) { state.place = want; changed(); } }
    }
    // 예전 주소도 그대로 동작한다: #life #change #data #analysis #list
    if (target === "redev") { RB.on = true; RB.f = 0; target = "map"; } else RB.on = false;
    target = { life: "near", change: "outlook", data: "stats", analysis: "stats", list: "map" }[target] || target;
    if (GRP[target]) { sub = target; grp = GRP[target]; if (GRP_LAST[grp]) GRP_LAST[grp] = sub; target = "analysis"; }
    else if (GRP_LAST[target]) { grp = target; sub = GRP_LAST[grp]; target = "analysis"; }
    if (!TITLES[target]) target = "home";
    if (target === "fit") { FIT.view = want === "result" && FIT.top !== undefined ? "result" : "form"; if (want === "result" && FIT.view === "form") try { history.replaceState(null, "", location.pathname + location.search + "#fit"); } catch (e) {} }
    var swap = target !== screen;
    screen = target;
    var now = viewId(), moved = now !== before, isBack = STACK.length > 1 && STACK[STACK.length - 2] === now;
    if (moved) closeSheet();
    if (isBack) STACK.pop(); else if (STACK[STACK.length - 1] !== now) STACK.push(now);
    if (swap && screen === "ask") dockAsk(false);
    document.body.setAttribute("data-screen", screen); document.body.setAttribute("data-grp", screen === "analysis" ? grp : "");
    Object.keys(TITLES).forEach(function (k) { document.getElementById("scr-" + k).hidden = k !== screen; });
    var nk = screen === "analysis" ? (grp === "outlook" || grp === "quality" ? "outlook" : "score") : screen === "map" ? "outlook" : screen === "aptrank" ? "fit" : screen;
    document.querySelectorAll("[data-nav]").forEach(function (a) {
      var k = nk === "outlook" && a.closest(".bottomnav") ? "home" : nk;
      if (a.getAttribute("data-nav") === k) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    document.title = screen === "home" ? "우리동네 터놓고 - 우리 동네 종합 부동산 정보" : (screen === "analysis" ? GRP_T[grp] : TITLES[screen]) + " · 우리동네 터놓고";
    if (screen === "home") drawHome();
    if (screen === "score") drawScore();
    if (screen === "fav") drawFav();
    if (screen === "map") {
      drawStagebar(); drawList(); filterSummary();
      // 공유 링크나 '개발지도에서 보기'로 들어오면 상세를 바로 열고, 지도는 다 그린 뒤 그 위치로 간다
      var f = sharedItem || M.focus;
      if (f) { M.focus = f; M.dirty = true; openDetail(f); }
      if (M.dirty || !M.map) drawMap(); else M.map.relayout();
    }
    if (screen === "map") { rbInit(); if (RB.on) rbPaint(true); } document.body.classList.toggle("rb-on", RB.on && screen === "map");
    if (screen === "analysis") drawAnalysis();
    if (screen === "ask") drawAsk();
    if (screen === "fit") { drawFit(); fitPaint(); }
    if (screen === "aptrank") drawAptRank();
    drawPlacebar(); drawPagebar();
    if (moved) { var y = isBack ? SCROLL[now] || 0 : 0; window.scrollTo(0, y); if (y) setTimeout(function () { if (viewId() === now && window.scrollY < y - 40) window.scrollTo(0, y); }, 200); }
    syncHash();
  }
  (function () {
    if (!CFG.alertOn) document.getElementById("olk-alert").hidden = true;   // 메일 알림을 켠 때만
    var on = function (id, f) { document.getElementById(id).onclick = f; };
    on("olk-mig", function () { trackEv("olkmig"); openND("mig"); }); on("olk-dev", function () { trackEv("olkdev"); openND("dev"); }); on("olk-food", function () { trackEv("olkfood"); openND("food"); });
    on("olk-grow", function () { trackEv("olkgrow"); openGrow(); });
    on("olk-alert", function () { trackEv("olkalert"); location.hash = "#fav"; setTimeout(function () { var a = document.getElementById("home-alert"); if (a && !a.hidden) a.scrollIntoView({ behavior: smooth(), block: "start" }); }, 300); });
    document.querySelector(".skip").onclick = function (e) { e.preventDefault(); var t = document.getElementById("main"); t.setAttribute("tabindex", "-1"); t.focus(); };
  })();
  function validPlace(p) { return p === "all" || GU_LIST.indexOf(p) >= 0 || areas.indexOf(p) >= 0; }
  // 지금 보는 화면과 동네를 주소에 남겨 둔다 (주소를 복사하면 같은 화면이 열림). 화면 전환은 일으키지 않는다.
  function syncHash() {
    if (screen !== "analysis" && screen !== "map") return;
    if (/^#p=/.test(location.hash) || (screen === "map" && RB.on)) return;
    var tail = screen === "analysis" && sub === "compare" ? (CP.a && CP.b ? "/" + encodeURIComponent(CP.a + "," + CP.b) : "") : state.place !== "all" ? "/" + encodeURIComponent(state.place) : "";
    var want = "#" + (screen === "analysis" ? sub : "map") + tail;
    var cur = location.hash; try { cur = "#" + encodeURIComponent(decodeURIComponent(location.hash.slice(1))).replace(/%2F/g, "/"); } catch (e) {}
    if (cur !== want) try { history.replaceState(null, "", location.pathname + location.search + want); } catch (e) {}
  }
