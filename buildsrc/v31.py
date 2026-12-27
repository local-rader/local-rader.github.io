# 2026-12 다듬기: 그림 한 벌, 추천·AI·관심·점수지도 읽기 쉽게, 재개발 단계
import re, art
D='/home/claude/rd/p/'
def apply(s,sub1,js):
    v=open(D+'v31.js',encoding='utf-8').read(); rb=open(D+'redev.js',encoding='utf-8').read(); css=open(D+'v31.css',encoding='utf-8').read()
    B={m.group(1):m.group(2) for m in re.finditer(r'/\*@@ (\w+) \*/\n(.*?)(?=/\*@@|\Z)',v,re.S)}
    new=B.pop('NEW'); fd=B.pop('fitDress'); i=fd.index('  function fitDress()'); s=js.rf(s,'fitDress',fd[i:])
    for n,c in B.items(): s=js.rf(s,n,c)
    i=s.index('  var FIT_IC = {'); j=s.index('  function fitDress()',i); s=s[:i]+fd[:fd.index('  function fitDress()')]+s[j:]
    s=sub1(s,'\n  // ---------- 화면 전환: 주소(',new+rb+'\n  // ---------- 화면 전환: 주소(')
    # AI 답 아래 그림과 바로가기
    s=sub1(s,"aiSources(x.j.sources) + askLinks(x.j.places) +","aiSources(x.j.sources) + askViz(q, x.j.places && x.j.places.length ? x.j.places : askAt) + askLinks(x.j.places && x.j.places.length ? x.j.places : askAt, q) +")
    s=sub1(s,'    inp.value = ""; AI.busy = true; setQuota(null);','    var askAt = AIC.places.slice(); document.getElementById("askbox").classList.add("talk");\n    inp.value = ""; AI.busy = true; setQuota(null);')
    s=sub1(s,'document.getElementById("vt-list").textContent = "목록 " + nf(data.length) + "건";','RB.vt = nf(data.length) + "건"; if (!RB.on) document.getElementById("vt-list").textContent = "목록 " + RB.vt;')
    # 재개발 단계를 보는 동안에는 점 지도가 범위를 옮기지 않는다
    s=sub1(s,'else if (shown) M.map.setBounds(bounds, 40, 40, 40, 40);','else if (shown && !RB.on) M.map.setBounds(bounds, 40, 40, 40, 40);')
    s=sub1(s,'if (shown && geoList.length) M.map.setBounds(bounds, 40, 40, 40, 40);','if (shown && geoList.length && !RB.on) M.map.setBounds(bounds, 40, 40, 40, 40);')
    # 그림 심볼
    s=sub1(s,'<svg class="sprite" width="0"',art.sprite()+'\n<svg class="sprite" width="0"')
    for n in range(1,5): s=s.replace('<div class="fstep-hd"><h3','<div class="fstep-hd"><svg class="scn" viewBox="0 0 160 92" aria-hidden="true"><use href="#a-sc%d"/></svg><h3'%n,1) if n==1 else re.sub(r'(data-step="%d" hidden>\s*)<div class="fstep-hd"><h3'%n,r'\1<div class="fstep-hd"><svg class="scn" viewBox="0 0 160 92" aria-hidden="true"><use href="#a-sc%d"/></svg><h3'%n,s,count=1)
    assert s.count('class="scn"')==4
    # AI 안내 글: 전달 사실은 보이게, 나머지는 접기
    i=s.index('<p class="ask-note">'); j=s.index('</p>',i)+4
    s=s[:i]+'<p class="ask-note">직접 쓴 질문은 답을 만들려고 Anthropic(Claude)에 전달돼요. AI 답변은 틀릴 수 있어요.</p><details class="disc ask-more"><summary>'+__import__('sprite').ic('right')+'자료와 개인정보 안내</summary><div class="disclaimer"><p><span id="ask-asof"></span> 거래·투자 판단의 근거로 쓰지 말고, 중요한 내용은 <a href="https://www.eais.go.kr" target="_blank" rel="noopener">세움터</a>에서 확인하세요. 우리동네 터놓고는 질문과 답을 저장하지 않아요. <a href="privacy.html">개인정보처리방침</a></p></div></details>'+s[j:]
    # 점수지도: 이름을 못 적은 동네
    s=sub1(s,'<div class="sc-legend" id="sc-legend"></div>','<div class="sc-legend" id="sc-legend"></div><div class="sc-seen" id="sc-seen" hidden></div>') if '<div class="sc-legend" id="sc-legend"></div>' in s else re.sub(r'(<div[^>]*id="sc-legend"[^>]*></div>)',r'\1<div class="sc-seen" id="sc-seen" hidden></div>',s,count=1)
    assert 'id="sc-seen"' in s
    # 재개발 단계
    ic=__import__('sprite').ic
    s=sub1(s,'          <div class="hscroll" id="fchips" aria-label="적용된 조건"></div>','          <div class="fc-row"><button type="button" class="fchip rbchip" id="rb-btn" aria-pressed="false" hidden><svg class="art" viewBox="0 0 48 48" aria-hidden="true"><use href="#a-rebuild"/></svg>재개발·재건축 <b id="rb-n"></b></button><div class="hscroll" id="fchips" aria-label="적용된 조건"></div></div>\n          <div class="rb-top"><div class="rb-h"><b>재개발·재건축 단계</b><button type="button" class="linkbtn" id="rb-x">닫기'+ic('x')+'</button></div><div class="stagebar rbbar" id="rb-steps" role="group" aria-label="정비사업 단계"></div></div>')
    s=sub1(s,'          <div id="view-list"></div>','          <div id="view-list"></div>\n          <div id="rb-list"></div>')
    s=sub1(s,'<p class="mapstat" id="mapstat"></p>','<p class="mapstat" id="mapstat"></p><p class="mapstat" id="rb-stat"></p>')
    i=s.index('id="olk-food"'); k=s.rindex('<button',0,i); s=s[:k]+'<button type="button" class="olk-b" id="olk-rb">'+ic('building')+'<b>재개발·재건축 단계</b><span id="olk-rb-t">구역별로 어디까지 왔는지 지도에서 봐요</span></button>\n          '+s[k:]
    s=sub1(s,'    on("olk-mig", function ()','    on("olk-rb", function () { location.hash = "#redev"; });\n    on("olk-mig", function ()')
    s=sub1(s,'</style>',art.VARS+css+'</style>')
    return s
