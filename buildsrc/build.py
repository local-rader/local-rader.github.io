import re, sys
sys.dont_write_bytecode=True
import markup as M
from sprite import ic
src=open('/home/claude/orig/index.html',encoding='utf-8').read()
def cut(s,a,b,inc_b=False):
    i=s.index(a); j=s.index(b,i+len(a)); 
    if inc_b: j+=len(b)
    return i,j,s[i:j]
def sub1(s,a,b,cnt=1):
    n=s.count(a)
    assert n>=1,('없음',a[:90]); assert cnt==0 or n==cnt,('개수',n,a[:90])
    return s.replace(a,b)
i,j,css=cut(src,'<style>','</style>',True)
head=src[:i]; rest=src[j:]
about=re.search(r'<details class="about">.*?(<ul>.*?</ul>)',rest,re.S).group(1)
alert=re.search(r'<section class="card alertcard" id="home-alert".*?</section>',rest,re.S).group(0)
# ---- head
head=sub1(head,'<meta name="theme-color" content="#F8F9FB">','<meta name="theme-color" content="#F5F8FC" media="(prefers-color-scheme: light)">\n<meta name="theme-color" content="#0D1724" media="(prefers-color-scheme: dark)">')
# ---- body
a,b,_=cut(rest,'<header class="appbar">','</header>',True); rest=rest[:a]+M.HEADER+rest[b:]
rest=sub1(rest,'<main>','<main id="main">')
a=rest.index('  <!-- 홈: 한눈에 보는 대시보드 -->'); b=rest.index('  <!-- 개발지도: 왼쪽(휴대폰은 위)')
rest=rest[:a]+M.HOME.replace('@ABOUT@',about).replace('@ALERT@',alert)+'\n'+rest[b:]
# 개발지도
a,b,mp=cut(rest,'  <!-- 개발지도: 왼쪽(휴대폰은 위)','  <!-- 지역 분석:')
mp='''  <!-- 개발지도: PC는 왼쪽 목록·오른쪽 지도, 휴대폰은 지도가 화면을 채우고 목록은 전환 버튼으로 -->
  <section class="screen" id="scr-map" aria-label="개발지도" hidden>
    <div class="mapwrap" id="mapwrap" data-view="map">
      <aside class="side" aria-label="검색과 목록">
        <div class="side-tools">
          <h1 class="side-h">개발지도</h1>
          <div class="placebar" id="map-place"></div>
          <div class="mt-row">
            <form class="usearch sm" id="map-search" role="search" autocomplete="off">'''+ic('search')+'''<input type="search" id="q" placeholder="지번, 건물 이름, 용도" aria-label="동네, 지번, 건물 이름으로 찾기" enterkeyhint="search"></form>
            <button type="button" class="btn filterbtn" id="open-filter" aria-haspopup="dialog">'''+ic('sliders')+'''<span>필터</span><span class="cnt" id="filter-cnt" hidden></span></button>
          </div>
          <div class="stagebar" id="stagebar" role="group" aria-label="진행 단계"></div>
          <div class="hscroll" id="fchips" aria-label="적용된 조건"></div>
        </div>
        <div class="listpane">
          <div class="list-head">
            <h2>개발 기록 <span class="result" id="result" aria-live="polite"></span></h2>
            <div class="acts2"><button type="button" class="linkbtn" id="toggle-all" hidden>모두 펼치기</button><button type="button" class="linkbtn" id="reset" hidden>초기화</button></div>
          </div>
          <div id="view-list"></div>
        </div>
      </aside>
      <div class="mapcol">
        <div class="mapbox">
          <div id="mapcv"></div>
          <details class="mapopt" id="mapopt"><summary>'''+ic('info')+'''범례·표시</summary>
            <div class="mo-in">
              <div class="mo-r"><span>점 색</span><div class="seg" role="group" aria-label="점 색 기준"><button type="button" data-mk="stage" aria-pressed="true">진행 단계</button><button type="button" data-mk="cat" aria-pressed="false">건물 용도</button></div></div>
              <div class="mo-r"><span>점 크기</span><div class="seg" role="group" aria-label="점 크기 기준"><button type="button" data-size="area" aria-pressed="true">연면적</button><button type="button" data-size="jiga" aria-pressed="false">공시지가</button></div></div>
              <div class="maplegend" id="maplegend"></div>
              <p class="hint" id="size-hint"></p>
            </div>
          </details>
          <button type="button" class="mapfull" id="map-full" aria-pressed="false">전체 화면</button>
          <div class="sc-zoom mapzoom" role="group" aria-label="지도 확대·축소"><button type="button" id="mz-in" aria-label="확대">'''+ic('plus')+'''</button><button type="button" id="mz-out" aria-label="축소">'''+ic('minus')+'''</button></div>
          <div class="mapmsg" id="mapmsg">지도를 불러오는 중입니다.</div>
        </div>
        <p class="mapstat" id="mapstat"></p>
      </div>
      <div class="seg viewtoggle" role="group" aria-label="보기 방식"><button type="button" data-view="map" aria-pressed="true">'''+ic('map')+'''지도</button><button type="button" data-view="list" aria-pressed="false">'''+ic('list')+'''<span id="vt-list">목록</span></button></div>
    </div>
  </section>

'''
rest=rest[:a]+mp+rest[b:]
# 동네 분석·개발 현황
a=rest.index('    <div class="wrap narrow screen-pad">\n      <a class="gohome"'); b=rest.index('      <div class="pane stats" id="pane-stats"')
rest=rest[:a]+'    <div class="wrap mid">\n'+M.SUBT+'\n'+M.BRIEF+'\n'+M.APTS+'\n'+rest[b:]
a,b,_=cut(rest,'        <form class="searchbox" id="rp-form"','</form>\n',True); rest=rest[:a]+rest[b:]
a,b,_=cut(rest,'        <form class="searchbox" id="tr-form"','</form>\n',True); rest=rest[:a]+rest[b:]
rest=sub1(rest," 동네는 위의 '보는 곳'에서 바꿀 수 있습니다.</p>"," 동네는 맨 위 이름을 눌러 바꿀 수 있어요.</p>")
rest=sub1(rest,'<div class="pane" id="pane-compare" role="tabpanel" aria-labelledby="sub-compare" hidden>\n','<div class="pane" id="pane-compare" role="tabpanel" aria-labelledby="sub-compare" hidden>\n'+M.CMP2)
a=rest.index('      <div class="pane" id="pane-popu"'); k=rest.rindex('      </div>\n',0,a); rest=rest[:k]+'        </details>\n'+rest[k:]
rest=sub1(rest,'<li><b>판</b>: 5판(2027년 1월 갱신부터).','<li><b>판</b>: 5판(2026년 12월 20일부터 적용).')
rest=sub1(rest,'      <nav class="next" id="nextbox"','      <button type="button" class="aiban" id="grp-ai">'+ic('ai')+'<span><b id="grp-ai-t"></b><span id="grp-ai-s"></span></span>'+ic('right','go')+'</button>\n      <nav class="next" id="nextbox"')
# 긴 설명은 '기준과 유의사항'으로 옮기고, 화면에는 한 줄만 남긴다
SHORT={'flow':'허가받은 건물이 실제로 착공하고 완공까지 갔는지 비율로 봐요.','popu':'주민등록 인구가 늘었는지 줄었는지 봐요.','trade':'국토교통부에 신고된 매매·전월세 거래예요. 취소된 거래는 뺐어요.',
 'supply':'공사 중인 건물이 언제 끝날지 비슷한 건물의 공사 기간으로 <b>추정</b>했어요.','stall':'허가나 착공 뒤 오랫동안 다음 기록이 없는 곳이에요. 기준일 현재 상태예요.','aging':'건축물대장의 <b>사용승인 연도</b>로 건물 나이를 봐요.',
 'near':'주소를 넣으면 걸어서 갈 수 있는 생활 시설을 찾아 드려요.','livable':'6개 분야를 같은 비중으로 평균한 상대 점수예요. 아래에서 항목마다 실제 값을 볼 수 있어요.','quality':'공공데이터에 빈칸이 얼마나 있는지 그대로 보여 드려요.'}
for k,t in SHORT.items():
    a=rest.index(f'id="pane-{k}"'); n=re.compile(r'\n      </div>\n').search(rest,a); 
    i=rest.index('<p class="panel-note">',a); j=rest.index('</p>',i)+4; old=rest[i+len('<p class="panel-note">'):j-4]
    rest=rest[:i]+f'<p class="panel-note">{t}</p>'+rest[j:]
    if k=='livable':
        i2=rest.index('<p class="panel-note">',i+10); j2=rest.index('</p>',i2)+4; old+=' '+rest[i2+len('<p class="panel-note">'):j2-4]; rest=rest[:i2]+rest[j2:].lstrip()
    d=re.compile(r'<(div|p) class="disclaimer">').search(rest,i); assert d and d.start()-i<9000,k
    if d.group(1)=='p':
        e=rest.index('</p>',d.end()); rest=rest[:d.start()]+'<div class="disclaimer"><p>'+old+'</p><p>'+rest[d.end():e]+'</p></div>'+rest[e+4:]
    else: rest=rest[:d.end()]+'<p>'+old+'</p>'+rest[d.end():]
i=rest.index('<p class="panel-note">생활 시설 17가지를'); j=rest.index('</p>',i)+4; old=rest[i+22:j-4]
rest=rest[:i]+'<p class="panel-note">생활 시설 17가지로 청주·충주 84곳을 비교한 상대 점수예요.</p>'+rest[j:]
d=rest.index('<div class="disclaimer">',i)+len('<div class="disclaimer">'); rest=rest[:d]+'<p>'+old+'</p>'+rest[d:]
# 맞춤추천
a=rest.index('    <div class="wrap narrow screen-pad">\n      <div class="sec-head"><h2 class="sec" id="fit-h">'); b=rest.index('      <form id="fit-form"')
rest=rest[:a]+'''    <div class="wrap narrow">
      <h2 class="vh" id="fit-h">나한테 맞는 동네는?</h2>
'''+rest[b:]
rest=sub1(rest,'<div class="fstep-top"><span id="fit-prog">1 / 4</span><div class="fstep-bar" aria-hidden="true"><i id="fit-progbar"></i></div></div>','<div class="fstep-top"><div class="fstep-bar" role="progressbar" aria-valuemin="1" aria-valuemax="4" aria-valuenow="1" aria-label="진행 단계" id="fit-bar"><i id="fit-progbar"></i></div><span id="fit-prog">1 / 4</span></div>')
rest=sub1(rest,'<h3 class="fstep-h">돈 이야기부터 할게요</h3>','<div class="fstep-hd"><h3 class="fstep-h">얼마까지 생각하세요?</h3><p><span class="cityname">청주</span>에서 최근 12달 실제 거래가 있었던 동네만 골라요. 넣은 정보는 저장하지 않아요.</p></div>')
rest=sub1(rest,'<h3 class="fstep-h">누가, 어디로 다니세요?</h3>','<div class="fstep-hd"><h3 class="fstep-h">누가, 어디로 다니세요?</h3><p>가족 구성과 통근 거리를 반영해요.</p></div>')
rest=sub1(rest,'<h3 class="fstep-h">가장 중요한 걸 골라 주세요 <span>안 골라도 돼요</span></h3>','<div class="fstep-hd"><h3 class="fstep-h">무엇이 가장 중요하세요?</h3><p>최대 3개까지 골라요. 고르지 않아도 돼요.</p></div>')
rest=sub1(rest,'<h3 class="fstep-h">더 정확하게 <span>건너뛰어도 돼요</span></h3>','<div class="fstep-hd"><h3 class="fstep-h">더 정확하게 골라 볼까요?</h3><p>모두 선택 항목이에요. 그대로 결과를 봐도 돼요.</p></div>')
rest=sub1(rest,'<fieldset class="fq"><legend>면적 <i>선택</i></legend>','<details class="fold" id="fit-more"><summary>면적·방 개수 <small id="fit-more-s">상관없음</small></summary>\n          <fieldset class="fq"><legend>면적 <i>선택</i></legend>')
rest=sub1(rest,'<p class="fbud-note">실거래 기록에는 방 개수가 없어서, 면적으로 어림해요. 실제 구조는 단지마다 달라요.</p>\n          </fieldset>','<p class="fbud-note">실거래 기록에는 방 개수가 없어서, 면적으로 어림해요. 실제 구조는 단지마다 달라요.</p>\n          </fieldset>\n          </details>')
rest=sub1(rest,'<legend>최대 3개</legend>','<legend class="vh">중요한 조건 최대 3개</legend>')
i=rest.index('<p class="fnote">넣은 예산'); j=rest.index('</p>',i)+4
rest=rest[:i]+'<details class="disc" id="fit-note"><summary>'+ic('right')+'넣은 정보와 추천 기준</summary><div class="disclaimer">'+rest[i:j]+'</div></details>'+rest[j:]
# 단지 순위·AI·시트·메뉴
rest=sub1(rest,'<div class="wrap narrow screen-pad">\n      <div class="sec-head"><h2 class="sec" id="ar-h">','<div class="wrap narrow">\n      <div class="sec-head vh"><h2 class="sec" id="ar-h">')
a=rest.index('  <section class="screen" id="scr-ask"'); b=rest.index('</main>'); rest=rest[:a]+M.ASK+rest[b:]
rest=re.sub(r'<span class="sheet-brand" aria-hidden="true">.*?</b></span>','',rest,count=1,flags=re.S)
rest=sub1(rest,'<button type="button" class="x" id="sheet-x" aria-label="닫기">✕</button>','<button type="button" class="xbtn" id="sheet-x" aria-label="닫기">'+ic('x')+'</button>')
rest=sub1(rest,'<button type="button" class="totop" id="totop" hidden>↑ 위로</button>','<button type="button" class="totop" id="totop" aria-label="맨 위로" hidden>'+ic('up')+'</button>')
a,b,_=cut(rest,'<footer class="sitenav"','</footer>\n',True); rest=rest[:a]+M.DOCK+rest[b:]
a,b,_=cut(rest,'<nav class="bottomnav"','</nav>\n',True); rest=rest[:a]+M.BNAV+rest[b:]
# ---- JS
import js
rest=js.apply(rest,sub1)
import css as C
css2=C.apply(css); assert css2.count('#map {')==1; css2=css2.replace('#map {','#mapcv {')
# 지도 칸 이름이 주소(#map)와 같으면 브라우저가 화면을 끌어내린다 → 이름을 나눈다
assert rest.count('getElementById("map")')==3; rest=rest.replace('getElementById("map")','getElementById("mapcv")')
rest=sub1(rest,'      M.map.addControl(new kakao.maps.ZoomControl(), kakao.maps.ControlPosition.RIGHT);\n','      document.getElementById("mz-in").onclick = function () { M.map.setLevel(Math.max(1, M.map.getLevel() - 1), { animate: true }); };\n      document.getElementById("mz-out").onclick = function () { M.map.setLevel(Math.min(14, M.map.getLevel() + 1), { animate: true }); };\n')
# 처음 범위는 고른 도시만 (다른 도시 점은 넓히면 보인다)
rest=sub1(rest,'dotsAdd(r, [r.lat, r.lng]); bounds.extend(new kakao.maps.LatLng(r.lat, r.lng)); });','dotsAdd(r, [r.lat, r.lng]); });')
out=head+css2+rest
import v31; out=v31.apply(out,sub1,js)
import v32; out=v32.apply(out,sub1,js)
open('/home/claude/redesign/index.html','w',encoding='utf-8').write(out)
print('ok',len(out.encode()),'was',len(src.encode()))
