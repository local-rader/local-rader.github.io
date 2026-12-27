import re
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
    i=s.rindex('</style>'); s=s[:i]+css+s[i:]
    return s
