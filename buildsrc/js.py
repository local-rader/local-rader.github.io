import re
core=open('/home/claude/rd/p/core.js',encoding='utf-8').read(); pages=open('/home/claude/rd/p/pages.js',encoding='utf-8').read(); tail=open('/home/claude/rd/p/tail.js',encoding='utf-8').read()
def span(s,name):
    m=re.search(r'^  function '+re.escape(name)+r'\(',s,re.M); assert m,('함수 없음',name)
    i=m.start(); e=s.index('\n',i); line=s[i:e]
    if line.rstrip().endswith('}') and line.count('{')==line.count('}'): return i,e+1
    k=re.compile(r'^  \}\n',re.M).search(s,i); return i,k.end()
def rm(s,*names):
    for n in names: i,j=span(s,n); s=s[:i]+s[j:]
    return s
def rf(s,name,new): i,j=span(s,name); return s[:i]+new.strip('\n')+'\n'+s[j:]
def cutb(s,a,b,new=''):
    i=s.index(a); j=s.index(b,i)+len(b); return s[:i]+new+s[j:]
def apply(s,sub1):
    s=cutb(s,'  document.querySelectorAll(".citysw button").forEach(','  });\n')
    s=rf(s,'drawPlace','  function drawPlace() { drawFavUI(); }')
    s=cutb(s,'  document.getElementById("f-place").onchange = function () {','\n  };\n')
    s=sub1(s,'    s.classList.toggle("short", kind === "detail" && screen === "map");','    s.classList.remove("unit"); s.classList.toggle("short", kind === "detail" && screen === "map");')
    # 홈·지도·순위표
    i=s.index('  function drawHome() {'); j=s.index('  // ---------- 홈 동네 지도: home-map.json')
    old=s[i:j]
    brief=old.replace('  function drawHome() {\n    drawHomeNews();\n    drawRankCard();\n    drawHomeFav();\n','  // 개발 현황 › 이번 달: 월간 브리핑, 기간별 건수, 눈에 띄는 동네, 주요 개발 (예전 홈 아래쪽)\n  function drawBriefPane() {\n    drawOlkND();\n').replace('    drawHomeMap();\n','')
    assert 'drawOlkND' in brief
    s=s[:i]+brief+s[j:]
    s=rm(s,'hmColor','drawHomeMap','hmBox','hmPick')
    s=cutb(s,'  // 고른 동네의 바깥 상자를 기준으로','\n','')
    i=s.index('  // ---------- 점수 순위표 (홈 위에 뜨는 창)'); j=s.index("  // 홈 '사람이 늘어나는 동네'"); s=s[:i]+s[j:]
    s=rm(s,'drawGrowCard')
    s=sub1(s,'  document.getElementById("grow-card").onclick = function () { openGrow(); };\n','')
    s=cutb(s,'  document.querySelectorAll(".qbtn").forEach(','\n')
    s=sub1(s,'HM.geo = x[0]; HM.sc = x[1]; HM.places = (x[2] && x[2].places) || {}; HM.loading = false;','HM.geo = x[0]; HM.sc = x[1]; HM.places = (x[2] && x[2].places) || {}; HM.loading = false;\n      HM.life = {}; ((x[2] && x[2].units) || []).forEach(function (u) { HM.life[u.name] = u; });')
    s=cutb(s,'      // 도시 안 순위 (사이트 전체 순위가 아니라 이 도시 안에서)\n','      });\n')
    s=cutb(s,'  function loadHomeMap(cb) {\n    if ((HM.geo && HM.sc) || HM.failed) return cb();\n    if (HM.loading) return;','return;','  HM.wait = [];\n  function loadHomeMap(cb) {\n    if ((HM.geo && HM.sc) || HM.failed) return cb();\n    HM.wait.push(cb); if (HM.loading) return;')
    s=sub1(s,'      cb();\n    }).catch(function () { HM.loading = false; HM.failed = true; cb(); });','      var w = HM.wait; HM.wait = []; w.forEach(function (f) { f(); });\n    }).catch(function () { HM.loading = false; HM.failed = true; var w = HM.wait; HM.wait = []; w.forEach(function (f) { f(); }); });')
    s=sub1(s,'''    else { LV.pick = unit; LV.pickFor = state.place; location.hash = "#livable"; }''','''    else { LV.pick = unit; LV.pickFor = state.place; location.hash = "#livable"; }''')
    s=sub1(s,"동네를 누르면 \\'이 동네 어때?\\'로 가요.","동네를 누르면 동네 분석으로 가요.")
    s=sub1(s,'["grp-place", "map-place"].forEach','["map-place"].forEach')
    s=cutb(s,'    document.getElementById("pp-city").onclick = function () {','    };\n','    document.getElementById("pp-city").onclick = function () { goCity(other); };\n')
    s=sub1(s,'if (screen === "home") drawMonthly(); }','if (screen === "analysis" && sub === "brief") drawMonthly(); }')
    s=rf(s,'drawHomeNews',tailfn('drawHomeNews')); s=rf(s,'drawHomeFav',tailfn('drawHomeFav'))
    # 맞춤추천
    s=sub1(s,'''    if (mode === "sale") fitCalcWire();
  }''','''    if (mode === "sale") fitCalcWire();
    fitQuick(box, mode);
  }''')
    s=sub1(s,'"예: 3억 또는 30000" : "예: 2억 또는 20000"','"예: 3억 5천" : "예: 2억"')
    s=sub1(s,'''    document.getElementById("fit-progbar").style.width = (n * 25) + "%";''','''    document.getElementById("fit-progbar").style.width = (n * 25) + "%"; document.getElementById("fit-bar").setAttribute("aria-valuenow", n);''')
    s=sub1(s,'    var top = document.getElementById("fit-form").getBoundingClientRect().top + window.scrollY - 90;\n    if (window.scrollY > top) window.scrollTo({ top: top, behavior: "smooth" });','    fitView("form"); window.scrollTo(0, 0);')
    s=sub1(s,'    fitBudget();\n    document.getElementById("fit-work-find").onclick = fitFind;','    fitBudget(); fitDress();\n    document.getElementById("fit-work-find").onclick = fitFind;')
    s=rf(s,'drawTownApts',tailfn('drawTownApts'))
    s=sub1(s,'  function drawFit() {\n    fitWire();','  function drawFit() {\n    fitWire(); loadHomeMap(function () {});')
    s=cutb(s,'''        '<div class="hp-acts"><button type="button" id="apt-cmp">\'''',"#map\">개발지도에서 보기</a></div>');",'''        '<div class="acts apt-acts"><button type="button" class="btn solid" id="apt-fav" aria-pressed="' + (FAVA.indexOf(aptKey(a)) >= 0) + '">' + ic("bookmark") + (FAVA.indexOf(aptKey(a)) >= 0 ? "관심에서 빼기" : "관심에 저장") + '</button><button type="button" class="btn" id="apt-cmp">' + ic("scale") + (inCmp ? "비교에서 빼기" : "비교에 담기") + "</button>" +
        '<button type="button" class="btn" id="apt-ai">' + ic("ai", "pur") + 'AI에게 묻기</button><button type="button" class="btn" id="apt-map">' + ic("pin") + '개발지도</button></div><p class="hint">비교는 최대 3곳까지 담을 수 있어요.' + (FIT.cmp.length > 1 ? ' <button type="button" class="linkbtn" id="apt-cmpgo">담은 ' + FIT.cmp.length + "곳 비교하기</button>" : "") + "</p>");
      document.getElementById("apt-fav").onclick = function () { toggleFavA(i); openApt(i); };
      document.getElementById("apt-ai").onclick = function () { closeSheet(); openAsk({ src: "apt", town: a[0], apt: a[1] }); };
      document.getElementById("apt-map").onclick = function () { closeSheet(); goPlace(a[2].split(" ")[0], "map"); };
      var cg = document.getElementById("apt-cmpgo"); if (cg) cg.onclick = openCompare;''')
    s=sub1(s,"return fitSay(msg, \"자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.\", \"err\");","return fitSay(msg, \"자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.\", \"err\");",1)
    # 추천 결과 그리기 (계산은 그대로, 보여 주는 부분만 교체)
    i=s.index("    var top = scored[0].s || 1;\n"); j=s.index("    out.querySelectorAll(\"[data-fb]\")",i); s=s[:i]+tailblk('FITOUT')+s[j:]
    s=sub1(s,'''        body: JSON.stringify({ m: move''','''        body: JSON.stringify({ m: move''')
    a='''        }).catch(function () {});
    }
    out.scrollIntoView({ behavior: "smooth", block: "start" });
  }'''
    s=sub1(s,a,'''        }).catch(function () {});
    }
    fitView("result");
  }''')
    s=s.replace('      return out.scrollIntoView({ behavior: "smooth", block: "start" });','      FIT.top = null; return fitView("result");')
    assert s.count('return fitView("result");')==2
    s=sub1(s,'el.innerHTML = "<b>직장까지</b> " + esc(work) + " — " + (move === "bus" ? "대중교통" : "차") + "로 약 " + mn + "분 (카카오 길찾기, 직선 " + (r.km < 1 ? "1km 안" : r.km.toFixed(1) + "km") + ")";','el.innerHTML = ic(move === "bus" ? "bus" : "car") + "<span><b>직장까지</b> " + esc(work) + " — " + (move === "bus" ? "대중교통" : "차") + "로 약 " + mn + "분 <small>카카오 길찾기, 직선 " + (r.km < 1 ? "1km 안" : r.km.toFixed(1) + "km") + "</small></span>";')
    # 브리핑: 용도 확인·미기재를 나눠 보여 준다
    s=sub1(s,'''    // 신규 허가가 가장 많은 동네, 늘어난 집\n''','''    var pAll = 0, pKn = 0; rows.forEach(function (r) { if (r.pms && r.pms.slice(0, 7) === BM && placeOk(r)) { pAll++; if (r.known) pKn++; } });
    document.getElementById("brief-split").innerHTML = "<b>" + monthName(BM) + " 허가 기록 전체 " + nf(pAll) + "건</b> = 용도 확인 " + nf(pKn) + "건 + 용도 미기재 " + nf(pAll - pKn) + "건" + '<span class="mbar"><i style="width:' + (pAll ? 100 * pKn / pAll : 0) + '%"></i></span>브리핑은 ' + (state.blank ? "전체 기록을" : "용도가 확인된 기록만") + " 세요. 미기재는 대부분 아주 작은 건축물이에요.";
    // 신규 허가가 가장 많은 동네, 늘어난 집\n''')
    s=cutb(s,'  document.getElementById("home-search").addEventListener("submit", function (e) {\n','\n  });\n')
    # 개발지도
    s=sub1(s,'''      b.onclick = function () { state.ev = e.v; changed(); };
      el.appendChild(b);
    });''','''      b.onclick = function () { state.ev = e.v; changed(); };
      el.appendChild(b);
    });
    var ns = rows.filter(function (r) { return r.stall && placeOk(r); }).length, sa = document.createElement("a");
    sa.href = "#stall"; sa.style.setProperty("--k", "var(--s-stall)"); sa.innerHTML = "<b>" + nf(ns) + "</b>장기 미진행"; el.appendChild(sa);''')
    s=sub1(s,'  document.querySelectorAll("[data-size]").forEach(function (b) { b.onclick = function () { setSize(b.getAttribute("data-size")); }; });','''  document.querySelectorAll("[data-size]").forEach(function (b) { b.onclick = function () { setSize(b.getAttribute("data-size")); }; });
  // 점 색: 진행 단계(허가 동그라미·착공 네모·사용승인 마름모) 또는 건물 용도
  var MK = "stage"; try { if (localStorage.getItem("tn:mk") === "cat") MK = "cat"; } catch (e) {}
  function setMk(v) { MK = v; try { localStorage.setItem("tn:mk", v); } catch (e) {} drawMk(); drawLegend(); dotsLater(); }
  function drawMk() { document.querySelectorAll("[data-mk]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-mk") === MK)); }); }
  document.querySelectorAll("[data-mk]").forEach(function (b) { b.onclick = function () { setMk(b.getAttribute("data-mk")); }; }); drawMk();''')
    s=sub1(s,'function colorOf(cat) { return col[cat] || (col[cat] = (css.getPropertyValue("--c-" + cat) || css.getPropertyValue("--c-etc") || "#888").trim()); }','function colorOf(k) { return col[k] || (col[k] = (css.getPropertyValue((MK === "stage" ? "--s-" : "--c-") + k) || css.getPropertyValue("--c-etc") || "#888").trim()); }\n    function keyOf(r) { return MK === "stage" ? r.stage : r.cat; }\n    var SHP = MK === "stage" ? { permit: 0, work: 1, done: 2 } : {};')
    s=sub1(s,'"|" + (p.rk < 0 ? 1 : 0) + "|" + p.r.cat;','"|" + (p.rk < 0 ? 1 : 0) + "|" + keyOf(p.r);')
    s=sub1(s,'''    function path(list, r) {
      ctx.beginPath();
      list.forEach(function (i) { ctx.moveTo(xs[i] + r, ys[i]); ctx.arc(xs[i], ys[i], r, 0, 6.2832); });
    }''','''    function path(list, r, sh) {
      ctx.beginPath();
      list.forEach(function (i) {
        var x = xs[i], y = ys[i], q = r * 0.9, d = r * 1.25;
        if (sh === 1) ctx.rect(x - q, y - q, 2 * q, 2 * q);
        else if (sh === 2) { ctx.moveTo(x, y - d); ctx.lineTo(x + d, y); ctx.lineTo(x, y + d); ctx.lineTo(x - d, y); ctx.closePath(); }
        else { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, 6.2832); }
      });
    }''')
    s=sub1(s,'      path(groups[k], r);','      path(groups[k], r, SHP[bits[2]]);')
    s=sub1(s,'ctx.fillStyle = colorOf(p.r.cat); ctx.fill();','ctx.fillStyle = colorOf(keyOf(p.r)); ctx.fill();')
    s=sub1(s,'      var bits = k.split("|"), r = DOT_R[+bits[0]];','      var bits = k.split("|"), r = DOT_R[+bits[0]] * zf;')
    s=sub1(s,'    keys.sort(function (a, b) { return a.split("|")[0] - b.split("|")[0]; });','    keys.sort(function (a, b) { return a.split("|")[0] - b.split("|")[0]; });\n    var lv = M.map.getLevel(), zf = lv >= 9 ? 0.72 : lv >= 7 ? 0.86 : 1;   // 넓게 볼 때는 점을 줄여 덜 겹치게 한다')
    s=sub1(s,'ctx.lineWidth = 2.6; ctx.strokeStyle = "rgba(15,30,51,.55)"; ctx.stroke();','ctx.lineWidth = 2 * zf; ctx.strokeStyle = "rgba(15,30,51,.45)"; ctx.stroke();')
    s=sub1(s,'ctx.lineWidth = 1.5; ctx.strokeStyle = "#FFFFFF"; ctx.stroke();','ctx.lineWidth = 1.2 * zf; ctx.strokeStyle = "#FFFFFF"; ctx.stroke();')
    s=sub1(s,'"㎡당 공시지가가 높을수록 큰 원" : "연면적이 클수록 큰 원"','"㎡당 공시지가가 높을수록 큰 점" : "연면적이 클수록 큰 점"')
    s=sub1(s,'      mpTxt = mp.map(function (x, i)','      // 원자료(K-apt)의 면적별 세대수 합이 총세대수를 넘으면 믿을 수 없어 숫자를 보여 주지 않는다\n      if (o.households && mp.reduce(function (t, x) { return t + (+x || 0); }, 0) > o.households * 1.05) mpTxt = \'<span class="na">원자료 확인 중</span>\';\n      else mpTxt = mp.map(function (x, i)')
    s=rf(s,'drawLegend',tailfn('drawLegend'))
    s=sub1(s,'    if (screen !== "home") return;\n    if (!M.mini)','    if (!(screen === "analysis" && sub === "brief")) return;\n    if (!M.mini)')
    # 분석 화면
    i=s.index('  var GRP_AI = {'); j=s.index('  function drawAnalysis() {'); s=s[:i]+s[j:]
    s=rf(s,'drawAnalysis',tailfn('drawAnalysis'))
    i=s.index('  var NEXT = {'); j=s.index('  };\n',i)+5; s=s[:i]+'''  var NEXT = {
    brief: [], flow: ["map", "stats"], supply: ["map", "trade"], stall: ["map", "aging"], stats: ["compare", "map"], compare: [], trade: ["apts", "compare"], popu: ["compare", "trade"],
    apts: ["trade", "near"], aging: ["apts", "map"], near: ["livable", "compare"], livable: ["score", "near"], report: [], quality: []
  };
'''+s[j:]
    s=sub1(s,'    report: ["동네 리포트", "이 동네 정보를 한 화면에 모아서"]','    report: ["동네 분석", "이 동네 정보를 한 화면에 모아서"],\n    apts: ["아파트 단지", "최근 거래가 있었던 단지 목록"],\n    score: ["점수지도", "분야를 바꿔 가며 동네끼리 비교"]')
    s=sub1(s,'compare: ["지역 비교", "다른 동네와 나란히 놓고 보기"]','compare: ["동네 비교", "다른 동네와 나란히 놓고 보기"]')
    s=sub1(s,'livable: ["살기 좋은 동네", "생활·주거·환경·활력·교통·교육 6개 분야로"]','livable: ["지수 산정 기준", "항목별 점수와 가중치, 자료 출처"]')
    s=rf(s,'toggleFavP',tailfn('toggleFavP')); s=rf(s,'drawFavUI',tailfn('drawFavUI'))
    s=sub1(s,'  document.getElementById("fav-star").onclick = function () { toggleFavP(state.place); };\n','')
    s=s.replace('+ "명"; }).join(", ") + " ›";','+ "명"; }).join(", ");')
    s=sub1(s,'mt.textContent = "최근 12달 순이동이 많은 행정동: " + top','mt.textContent = "12달 순이동 " + top.slice(0, 1)')
    s=sub1(s,'"곳 (사업명·시작 연월·방식) ›"','"곳"'); s=sub1(s,'dt.textContent = du.length ? city + " 도시개발사업 "','dt.textContent = du.length ? "공공데이터에 등록된 사업 "')
    s=sub1(s,'ft.textContent = "최근 12달 일반음식점 새로 연 곳 " + nf(op) + " · 닫은 곳 " + nf(cl) + " (음식점만, 전체 상권 아님) ›"','ft.textContent = "12달 동안 연 곳 " + nf(op) + ", 닫은 곳 " + nf(cl)')
    s=rf(s,'openND',tailfn('openND'))
    # 동네 분석(리포트)
    i=s.index('''      '<div class="rhead"><h2 class="sec">' + esc(p)'''); j=s.index("      recentNewsHtml(p) +\n",i)
    s=s[:i]+'''      reportTop(p) + '<div id="rp-members"></div><h2 class="rp-sec">자세히 보기</h2>' +\n'''+s[j:]
    s=sub1(s,"      '<div class=\"rgrid\">' +\n      // 개발 현황","      (FIT_APT ? '<div id=\"rp-apts\"></div>' : \"\") + '<div class=\"rp-page\" id=\"rp-page\"></div>' +\n      '<div class=\"rgrid\">' +\n      // 개발 현황")
    i=s.index('    document.getElementById("rp-star").onclick'); j=s.index('    document.getElementById("rp-near").onclick',i); s=s[:i]+'    wireReportTop(box, p);\n'+s[j:]
    s=sub1(s,'한 장 요약 보기 — 상권(집에서 1㎞)·아파트·인구 변화 ›</a>','한 장 요약 페이지 열기</a>')
    s=sub1(s,"아래에서 동네를 고르면, 개발·공급·실거래·노후도·생활권을 한 화면에 모아 보여드려요.","동네를 고르면 점수와 인구·실거래·개발 현황을 한 화면에 모아 보여드려요.")
    s=sub1(s,'M = D.months, n = M.length, W = 640, H = 220, pl = 54,','M = D.months, n = M.length, W = isWide() ? 640 : 350, H = isWide() ? 220 : 190, pl = 46,')
    s=sub1(s,'(+y % 2 === 0)','(+y % (isWide() ? 2 : 4) === 0)')
    s=sub1(s,'textContent = "공급 예고 · " + pl;','textContent = "완공 예상 · " + pl;')
    # AI
    s=sub1(s,'if (!q) return "AI 질문은 무료로 한 주에 2번 쓸 수 있어요. 질문 버튼은 횟수 제한이 없어요.";','if (!q) return "직접 질문은 무료로 한 주에 5번 쓸 수 있어요.";')
    s=sub1(s,'return "AI 질문: " + (q.per === "day" ? "오늘 " : "이번 주 ") + q.remaining + "번 남았어요 (" + (q.per === "day" ? "내일 0시" : "월요일 0시") + "에 다시 " + q.limit + "번). 질문 버튼은 횟수 제한이 없어요.";','return "직접 질문은 " + (q.per === "day" ? "오늘 " : "이번 주 ") + q.remaining + "번 남았어요. " + (q.per === "day" ? "내일 0시" : "월요일 0시") + "에 다시 " + q.limit + "번이 돼요.";')
    i=s.index('  // ---------- 기능 화면 안의 AI 질문:'); j=s.index('  function drawAsk() {'); s=s[:i]+'  var AIPRE = "";\n'+s[j:]
    s=rf(s,'drawAsk',tailfn('drawAsk'))
    s=sub1(s,'return esc(t).replace(/\\*\\*(.+?)\\*\\*/g, "<b>$1</b>").split(/\\n{2,}/).map(function (p) { return "<p>" + p.replace(/\\n/g, "<br>") + "</p>"; }).join("");','return esc(t).replace(/\\*\\*(.+?)\\*\\*/g, "<b>$1</b>").split(/\\n{2,}/).map(function (p, i) { return "<p" + (i ? "" : \' class="lead"\') + ">" + p.replace(/\\n/g, "<br>") + "</p>"; }).join("");')
    s=sub1(s,'    chatAdd("me", esc(q)); trackEv("askai");\n','    chatAdd("me", (AIC.places.length ? "<small>" + esc(AIC.places.join("·")) + "</small>" : "") + esc(q)); trackEv("askai");\n')
    s=sub1(s,'body: JSON.stringify({ q: q, place: state.place, city: CITY.key, history: AI.hist.slice(-2) })','body: JSON.stringify({ q: askCompose(q), place: state.place, city: CITY.key, history: AI.hist.slice(-2) })')
    s=sub1(s,'''aiSources(x.j.sources) + '<span class="foot">자료 기준일 \'''','''aiSources(x.j.sources) + askLinks(x.j.places) + '<span class="foot">자료 기준일 \'''')
    s=sub1(s,'''          chatAdd("bot", '<span class="tag">AI 답변 · Claude</span>\'''','''          var ael = chatAdd("bot", '<span class="tag">AI 답변 · Claude</span>\'''')
    s=sub1(s,'''AI 답변은 틀릴 수 있어요</span>");''','''AI 답변은 틀릴 수 있어요</span>"); wireLinks(ael);''')
    s=sub1(s,'    log.scrollTop = log.scrollHeight;\n','    if (document.getElementById("aidock").hidden) { if (kind !== "bot" || log.children.length > 1) el.scrollIntoView({ block: "nearest", behavior: smooth() }); } else document.getElementById("aid-body").scrollTop = el.offsetTop - 60;\n')
    # 화면 전환
    i=s.index('  var TITLES = {'); j=s.index('  window.addEventListener("hashchange", route);'); s=s[:i]+tailblk('ROUTE')+s[j:]
    s=rf(s,'setTitle','  function setTitle() {}')
    s=sub1(s,'    if (screen === "home") drawHome();\n    if (screen === "map") { drawStagebar(); drawList(); drawMap(); }','    if (screen === "home") drawHome();\n    if (screen === "score") drawScore();\n    if (screen === "fav") drawFav();\n    if (screen === "map") { drawStagebar(); drawList(); drawMap(); }')
    s=sub1(s,'drawPlace(); drawPeriods(); filterSummary(); drawPlacebar();\n    M.dirty = true;','drawPlace(); drawPeriods(); filterSummary(); drawPlacebar(); drawPagebar();\n    M.dirty = true;')
    s=sub1(s,'''    if (screen === "ask") drawAsk();
    drawFilterSheet();''','''    if (screen === "ask" || !document.getElementById("aidock").hidden) drawAsk();
    drawFilterSheet();''')
    # 작은 고침
    s=sub1(s,'<a class="go" href="#home">홈의 월간 브리핑 보기 →</a>','<a class="go" href="#brief">월간 브리핑 보기</a>')
    s=sub1(s,"위치를 ' + CITY.name + '에서 찾지 못했어요.",'위치를 " + CITY.name + "에서 찾지 못했어요.')
    s=sub1(s,'var G = (LV.data && LV.data.meta.growth) || {}','var G = ((LV.data || HM.sc || {}).meta || {}).growth || {}')
    s=sub1(s,'  // ---------- 화면 전환: 주소(','\n'+core+pages+'\n'+tail.split('/*@@')[0]+'\n  // ---------- 화면 전환: 주소(')
    # 홈 지도·검색 코드가 쓰는 screen 등은 아래에서 정해지므로 처음 그리기는 route()가 한다
    s=sub1(s,'"공공누리 제1유형)" : "")','"공공누리 제1유형)" : "")') if '"공공누리 제1유형)" : "")' in s else s
    return s
def tailfn(n):
    m=re.search(r'/\*@@ '+n+r' \*/\n(.*?)(?=/\*@@|\Z)',tail,re.S); assert m,n; return m.group(1)
tailblk=tailfn
