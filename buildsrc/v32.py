import re
from sprite import ic
ic_down=ic('down')
D='/home/claude/rd/p/'
def apply(s,sub1,js):
    v=open(D+'v32.js',encoding='utf-8').read(); css=open(D+'v32.css',encoding='utf-8').read()
    B={m.group(1):m.group(2) for m in re.finditer(r'/\*@@ (\w+) \*/\n(.*?)(?=/\*@@|\Z)',v,re.S)}
    new=B.pop('NEW')
    for n,c in B.items(): s=js.rf(s,n,c)
    s=sub1(s,'\n  // ---------- 화면 전환: 주소(','\n'+new+'\n  // ---------- 화면 전환: 주소(')
    s=sub1(s,'openSheet("grow", CITY.name + " 사람이 늘어나는 동네", html);','openSheet("grow", "사람이 늘어나는 동네 (청주·충주)", html);')
    s=sub1(s,'return o; }).filter(function (r) { return +r.lat && +r.lng; }).map(function (r) {\n        r.cat = catOf(r);','return o; }).map(function (r) {\n        r.cat = catOf(r);')
    s=sub1(s,'r.other = oc.key; r.otherName = oc.name;\n        return r;\n      });','r.other = oc.key; r.otherName = oc.name;\n        return r;\n      });\n      OTHER.rows.forEach(function (r) { r.stall = stallOf(r); });\n      OTHER.all = OTHER.rows; OTHER.rows = OTHER.all.filter(function (r) { return r.lat && r.lng; });   // 건수는 전체, 지도는 좌표 있는 것만')
    s=sub1(s,'.catch(function () { OTHER.loading = false; OTHER.rows = []; });','.catch(function () { OTHER.loading = false; OTHER.failed = true; OTHER.rows = []; });')
    # ---- 맞춤추천·단지 상세: 두 도시
    def R(a,b,n=1):
        nonlocal s
        assert s.count(a)==n,(s.count(a),a[:100]); s=s.replace(a,b)
    R('    var D = FIT.data, msg = document.getElementById("fit-msg");\n    if (!D) return fitSay(msg, "자료를 불러오는 중이에요. 잠시 뒤 다시 눌러 주세요.", "err");','    var D = fitPool(), msg = document.getElementById("fit-msg");\n    if (!D) return fitWait(msg);')
    R('ai = D.apts.indexOf(a), dm','ai = aptIdx(a), dm')
    R('esc(CITY.name + " " + u.g) + " · 종합점수','esc(guTxt({ city: cityOf(u.n), gu: u.g })) + " · 종합점수')
    R('</span></span><div><h3>" + esc(u.n) + "</h3>','</span></span><div><h3>" + esc(u.n.replace("(충주)", "")) + "</h3>')
    R('(hmPlaceFor(u.n, "") ? starBtn(hmPlaceFor(u.n, ""), "ico") : "")','(placeOf(u.n, "").p ? starBtn(placeOf(u.n, "").p, "ico", placeOf(u.n, "").ck) : "")')
    R('<a class="btn" data-fitgo="report" href=','<a class="btn" data-fitgo="report" data-fu="\' + esc(u.n) + \'" href=')
    R('<a class="btn" data-fitgo="trade" href=','<a class="btn" data-fitgo="trade" data-fu="\' + esc(u.n) + \'" href=')
    R('a.addEventListener("click", function () { trackEv("fitgo_" + a.getAttribute("data-fitgo")); });','a.addEventListener("click", function (e) { var v = a.getAttribute("data-fitgo"), po = placeOf(a.getAttribute("data-fu"), ""); trackEv("fitgo_" + v); if (po.ck !== CITY.key) { e.preventDefault(); goCity(po.ck, po.p, "#" + v); } });')
    R('var cond = [mode === "wol"','var cond = [fitScope() === "all" ? "청주·충주 전체" : fitScope() + "만", mode === "wol"')
    R('    if (FIT.data || FIT.loading) return;\n    FIT.loading = true;','    if (fitScope() !== CITY.name) loadOD(function () {});\n    if (FIT.data || FIT.loading) return;\n    FIT.loading = true;')
    R('var a = FIT.data && FIT.data.apts[i]; if (!a) return;','var a = FIT.data && aptAt(i); if (!a) return; var ck = aptCk(i), fv = favAptArr(ck);')
    R('FAVA.indexOf(aptKey(a)) >= 0','fv.indexOf(aptKey(a)) >= 0',2)
    R('closeSheet(); openAsk({ src: "apt", town: a[0], apt: a[1] });','closeSheet(); if (ck !== CITY.key) return goCity(ck, placeOf(a[0], a[2].split(" ")[0]).p, "#ask"); openAsk({ src: "apt", town: a[0], apt: a[1] });')
    R('closeSheet(); goPlace(a[2].split(" ")[0], "map");','closeSheet(); goAny(a[2].split(" ")[0], ck, "map");')
    R('return esc(FIT.data.apts[i][1]); }).join(", ")','return esc(aptAt(i)[1]); }).join(", ")')
    R('FIT.cmp.map(function (i) { return aptF(FIT.data.apts[i]); })','FIT.cmp.map(function (i) { var o = aptF(aptAt(i)); o._c = CN[aptCk(i)]; return o; })')
    R('FIT.score.apts[CITY.name + "|" + o.unit','FIT.score.apts[o._c + "|" + o.unit')
    R('esc(o.name) + "<small>" + esc(o.place)','esc(o.name) + "<small>" + esc(o._c + " " + o.place)')
    # 사실과 다르던 글: 생활시설 순위는 84곳 기준, 충주는 오송역이 아니라 가까운 KTX역 기준
    R('cityN + " 안에서 생활시설이 많은 순으로 상위 "','"청주·충주 84곳 안에서 생활시설이 많은 순으로 상위 "'); R(', L = first ? [first] : [], cityN = CITY.name;',', L = first ? [first] : [];')
    R('add("오송역(KTX)", ','add("가까운 KTX역", '); R('["오송역(KTX)이 가까워요", "오송역(KTX)이 먼 편이에요"]','["KTX역이 가까워요", "KTX역이 먼 편이에요"]')
    i=s.index('data-v="ktx"'); j=s.index('오송역(KTX)',i); assert j-i<200; s=s[:j]+'KTX역'+s[j+len('오송역(KTX)'):]
    R('p 값은 같은 도시 안 백분위(높을수록 좋음)','p 값은 청주·충주 84곳 안 백분위(높을수록 좋음)')
    R('<p><span class="cityname">청주</span>에서 최근 12달 실제 거래가 있었던 동네만 골라요. 넣은 정보는 저장하지 않아요.</p></div>','<p>최근 12달 실제 거래가 있었던 동네만 골라요. 넣은 정보는 저장하지 않아요.</p></div>\n          <fieldset class="fq"><legend>어디에서 찾을까요?</legend><div class="fchips c3" data-name="city"><button type="button" data-v="all" aria-pressed="true">전체</button><button type="button" data-v="청주" aria-pressed="false">청주만</button><button type="button" data-v="충주" aria-pressed="false">충주만</button></div></fieldset>')
    # ---- 도시 고르기 단추 없애기: 검색이 두 도시를 함께 찾는다
    R('    <button type="button" class="regionbtn" data-region aria-haspopup="dialog" aria-label="지역 바꾸기"><span class="cityname">청주</span>'+ic_down+'</button>\n','')
    R('<span id="region-name">청주시</span> 동네 점수와','청주·충주 동네 점수와'); R('  document.getElementById("region-name").textContent = REGION;\n','')
    R('try { RECENT = JSON.parse(localStorage.getItem(SK("tn:recent")) || "[]").filter(function (x) { return x && x.l; }).slice(0, 6); }','try { [["tn:recent", "cheongju"], ["tn:recent:chungju", "chungju"]].forEach(function (z) { RECENT = RECENT.concat(JSON.parse(localStorage.getItem(z[0]) || "[]").filter(function (x) { return x && x.l; }).map(function (x) { if (!x.ck) x.ck = z[1]; return x; })); }); RECENT = RECENT.slice(0, 6); }')
    R('!(x.l === o.l && x.k === o.k)','!(x.l === o.l && x.k === o.k && (o.k !== "town" && o.k !== "apt" || x.ck === o.ck))')
    R('if (x.k === "town") return goTown(x.l);','if (x.k === "town") return goTown(x.l, x.ck);')
    R('{ town: "동네", apt: "아파트", site: "개발지도 검색", near: "생활권" }[x.k]','{ town: CN[x.ck] + " 동네", apt: CN[x.ck] + " 아파트", site: "개발지도 검색", near: "생활권" }[x.k]')
    R('fitLoad(function () { var h = FIT.data.apts.findIndex(function (a) { return a[1] === x.l && a[0] === x.u; }); if (h >= 0) goApt(h); });','fitLoad(function () { var f = function () { var D = x.ck === CITY.key ? FIT.data : FIT.od, h = D ? D.apts.findIndex(function (a) { return a[1] === x.l && a[0] === x.u; }) : -1; if (h >= 0) goApt(aptIdx(D.apts[h])); else toast(D ? "최근 12달 거래 자료에 없는 단지예요" : "자료를 불러오지 못했어요"); }; if (x.ck === CITY.key) f(); else loadOD(f); });')
    R('var u = t.city === CITY.key ? scUnit(t.n) : null; return { ic: "pin", l: t.n, s: t.city === CITY.key ? (u ? u.gu : CITY.full) : (CJ ? "청주시" : "충주시"),','var u = unitAt(t.n, t.city); return { ic: "pin", l: t.n, s: u ? guTxt(u) : CN[t.city],')
    R('var x = FIT.data.apts[a.i]; return { ic: "building", l: x[1], s: x[2] +','var x = aptAt(a.i); return { ic: "building", l: x[1], s: CN[aptCk(a.i)] + " " + x[2] +')
    R('if (!opt.townOnly) fitLoad(function () { if (document.activeElement === inp && inp.value.trim()) paint(); });','if (!opt.townOnly) { var rp = function () { if (document.activeElement === inp && inp.value.trim()) paint(); }; fitLoad(rp); loadOD(rp); }')
    R('\n  route();\n})();\n','\n  route();\n  try { var go0 = JSON.parse(sessionStorage.getItem("tn:go") || "null"); sessionStorage.removeItem("tn:go"); if (go0 && go0.q) { if (go0.k === "site") showSite(go0.q); else { document.getElementById("nr-q").value = go0.q; document.getElementById("nr-form").requestSubmit(); } } } catch (e) {}\n})();\n')
    # 주소로 생활권 보기: 다른 도시 주소면 그 도시로 넘어간다
    i=s.index('  document.getElementById("nr-form").onsubmit'); j=s.index('\n  };\n',i)+6
    s=s[:i]+"""  document.getElementById("nr-form").onsubmit = function (e) {
    e.preventDefault();
    var q = document.getElementById("nr-q").value.trim(); if (!q) return;
    trackEv("near");
    var out = document.getElementById("nr-out"), O = window.TN_CITIES[OCK], OKS;
    out.innerHTML = '<article class="card"><p class="result">위치를 찾는 중입니다…</p></article>';
    var found = function (la, ln, label) {
      var a = fitKm([la, ln], CITY.hall), b = fitKm([la, ln], O.hall);
      if (b < a && b < 40) return handOff("near", label);   // 다른 도시 주소면 그 도시 자료로
      NR.at = [la, ln]; NR.label = label; NR.res = null; drawNear();
    };
    var none = function () { out.innerHTML = '<article class="card"><p class="empty" style="padding:0">‘' + esc(q) + "’ 위치를 청주·충주에서 찾지 못했어요. 동 이름과 번지, 또는 건물 이름으로 다시 넣어 보세요.</p></article>"; };
    loadSDK(function () {
      OKS = kakao.maps.services.Status.OK;
      var P = new kakao.maps.services.Places(), addr = function (t, no) { M.geo.addressSearch(t, function (r, st) { if (st === OKS && r[0]) found(+r[0].y, +r[0].x, r[0].address_name || q); else no(); }); };
      var kw = function (c, no) { P.keywordSearch(q, function (d, st) { if (st === OKS && d[0]) found(+d[0].y, +d[0].x, d[0].place_name); else no(); }, { location: new kakao.maps.LatLng(c.hall[0], c.hall[1]), radius: 20000 }); };
      var words = function () { kw(CITY, function () { kw(O, none); }); };
      if (/청주|충주/.test(q)) addr(q, words); else addr("충청북도 " + CITY.full + " " + q, function () { addr("충청북도 " + O.full + " " + q, words); });
    });
  };
"""+s[j:]
    i=s.rindex('</style>'); s=s[:i]+css+s[i:]
    return s
