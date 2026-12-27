import re
from sprite import sprite, ic
LOGO='<svg class="logo-mark" width="34" height="34" viewBox="0 0 48 48" aria-hidden="true"><path d="M7 28 L7 21 L24 9 L41 21 L41 28" fill="none" stroke="currentColor" stroke-width="5" stroke-linejoin="round"/><rect x="32" y="5" width="4" height="12" fill="currentColor"/><rect x="20.5" y="18.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="24.5" y="18.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="20.5" y="22.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="24.5" y="22.5" width="3" height="3" rx=".6" fill="currentColor"/><path d="M4 32 L24 27 L44 32 L24 39 Z" fill="#4DA8FF"/></svg>'
NAV=[('home','홈','house'),('score','점수지도','map'),('fit','맞춤추천','compass'),('ask','AI 질문','ai'),('fav','관심','bookmark')]
HEADER=f'''{sprite()}
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="appbar">
  <div class="wrap appbar-in">
    <button type="button" class="brand" id="brand" aria-label="우리동네 터놓고 홈으로">{LOGO}<span id="appbar-title">우리동네 <em>터놓고</em></span></button>
    <nav class="topnav" aria-label="메뉴">
      <a href="#home" data-nav="home">홈</a>
      <a href="#score" data-nav="score">점수지도</a>
      <a href="#fit" data-nav="fit">맞춤추천</a>
      <a href="#outlook" data-nav="outlook">개발 현황</a>
      <a href="#ask" data-nav="ask">AI 질문</a>
      <a href="#fav" data-nav="fav">관심</a>
    </nav>
    <button type="button" class="regionbtn" data-region aria-haspopup="dialog" aria-label="지역 바꾸기"><span class="cityname">청주</span>{ic('down')}</button>
  </div>
</header>
<!-- 홈이 아닌 화면의 제목 줄: 뒤로 가기, 지금 보는 동네, 저장·공유. 휴대폰에서는 위에 붙는다 -->
<div class="pagebar" id="pagebar" hidden><div class="wrap pgb-in">
  <button type="button" class="pgb-back" id="pgb-back" aria-label="뒤로 가기">{ic('left')}</button>
  <h1 class="pgb-title" id="pgb-title"></h1>
  <div class="pgb-acts" id="pgb-acts"></div>
</div></div>
'''
ILLU='''<svg class="fb-illu" viewBox="0 0 168 150" aria-hidden="true" focusable="false">
          <circle cx="104" cy="82" r="62" fill="#2F72EA"/><circle cx="38" cy="36" r="13" fill="#FFD27A"/>
          <path d="M12 134 88 112l72 14-66 22z" fill="#8CC4FF"/>
          <path d="m50 134 64-19 8 2-66 20z" fill="#DDEEFF"/><path d="m64 131 8-2.4m10-3 8-2.4m10-3 8-2.4" stroke="#8CC4FF" stroke-width="2" stroke-linecap="round"/>
          <path d="M84 34 116 22v96l-32 8z" fill="#FFF"/><path d="M116 22l28 13v88l-28-5z" fill="#C6E2FF"/><path d="M84 34 116 22l28 13-29 11z" fill="#EAF4FF"/>
          <path d="m92 50 6-2v7l-6 2zm11-4 6-2v7l-6 2zM92 66l6-2v7l-6 2zm11-4 6-2v7l-6 2zM92 82l6-2v7l-6 2zm11-4 6-2v7l-6 2zM92 98l6-2v7l-6 2zm11-4 6-2v7l-6 2z" fill="#155CDB"/>
          <path d="m123 48 6 2v7l-6-2zm10 3.500 6 2v7l-6-2zM123 64l6 2v7l-6-2zm10 3.500 6 2v7l-6-2zM123 80l6 2v7l-6-2zm10 3.500 6 2v7l-6-2zM123 96l6 2v7l-6-2zm10 3.500 6 2v7l-6-2z" fill="#4C8DF0"/>
          <path d="M26 92h44v36H26z" fill="#FFF"/><path d="M18 95 48 68l30 27-6 6-24-22-24 22z" fill="#FFB454"/><path d="M42 107h13v21H42z" fill="#155CDB"/><path d="M60 100h6v7h-6zM31 100h6v7h-6z" fill="#A9D0FF"/>
          <path d="M150 104v26" stroke="#7A5A3A" stroke-width="3" stroke-linecap="round"/><path d="M150 82c8 0 13 7 13 14s-5 13-13 13-13-6-13-13 5-14 13-14z" fill="#35B58A"/><path d="M150 92v18m0-8 5-5m-5 10-5-5" stroke="#1D8E69" stroke-width="1.800" stroke-linecap="round" fill="none"/>
        </svg>'''
HOME=f'''  <!-- 홈: 검색 → 점수 지도 → 맞춤추천 → AI → 바로가기 → 분야별 순위 → 관심 동네 → 최근 변화 -->
  <section class="screen" id="scr-home" aria-labelledby="home-h">
    <div class="wrap home">
      <h1 class="vh" id="home-h">우리동네 터놓고 — <span id="region-name">청주시</span> 동네 점수와 맞춤 동네·아파트 추천</h1>
      <form class="usearch" id="home-search" role="search" autocomplete="off">
        {ic('search')}
        <input type="search" id="home-q" placeholder="동네·아파트·주소 검색" role="combobox" aria-expanded="false" aria-controls="home-sug" aria-autocomplete="list" aria-label="동네, 아파트, 주소, 건물 검색" enterkeyhint="search">
        <button type="submit" class="vh">검색</button>
        <div class="sug" id="home-sug" role="listbox" aria-label="검색 제안" hidden></div>
      </form>

      <div class="home-grid">
        <section class="card hmcard" aria-labelledby="hmap-h">
          <div class="card-head"><h2 id="hmap-h">우리 동네는 몇 점일까?</h2><a class="linkbtn" href="#score">점수지도 열기{ic('right')}</a></div>
          <div class="hm-body">
            <div class="hmap" id="hmap"><div class="skel skel-map" aria-label="지도를 불러오는 중"></div></div>
            <div class="hm-top"><p id="hm-top-h">살기 좋은 동네 지수</p><ol id="hm-top"></ol><button type="button" class="linkbtn" id="rank-open">순위 보기{ic('right')}</button></div>
          </div>
          <div class="hm-foot"><div class="ramp" aria-hidden="true"><span>낮음</span><i class="ramp5"><b></b><b></b><b></b><b></b><b></b></i><span>높음</span></div><span id="hm-n"></span></div>
          <div class="hm-pick" id="hmap-pick" aria-live="polite"></div>
        </section>

        <div class="home-side">
          <a class="fitban" href="#fit" data-ev="homeq_fit">
            <span class="fb-t"><b>나한테 맞는 동네는?</b><span>예산과 출퇴근 조건을 반영해요.</span><em>맞춤추천 시작하기{ic('arrow')}</em></span>
            {ILLU}
          </a>
          <button type="button" class="aiban" id="home-ai">{ic('ai')}<span><b>터놓고 AI에게 물어보세요</b><span id="home-ai-ex">가경동이랑 복대동은 뭐가 달라?</span></span>{ic('right','go')}</button>
          <nav class="quick" aria-label="바로가기">
            <a href="#compare">{ic('scale')}<span>동네 비교</span></a>
            <a href="#map">{ic('pin')}<span>개발지도</span></a>
            <a href="#apts">{ic('building')}<span>아파트 찾기</span></a>
            <a href="#trade">{ic('chart')}<span>실거래가</span></a>
          </nav>
        </div>
      </div>

      <div class="home-two">
        <section class="card" aria-labelledby="ax-h">
          <div class="card-head"><h2 id="ax-h">분야별 동네 순위</h2><button type="button" class="linkbtn" id="ax-all">전체 보기{ic('right')}</button></div>
          <div class="axchips" id="ax-chips" role="group" aria-label="분야 고르기"></div>
          <ol class="axrank" id="ax-rank"></ol>
        </section>
        <div class="home-col">
          <section class="homefav" id="home-fav" aria-label="관심 동네 소식"></section>
          <section class="card homenews" id="home-news" aria-labelledby="news-h">
            <div class="card-head"><h2 id="news-h">최근 동네 변화</h2><a href="#brief" class="linkbtn" id="news-all">개발 현황{ic('right')}</a></div>
            <ul class="newsl" id="news-l"></ul>
            <p class="hint" id="news-meta"></p>
          </section>
        </div>
      </div>

      <nav class="rows card" aria-label="더 보기">
        <a href="#brief">{ic('cal')}<span><b id="hl-brief">월간 부동산 브리핑</b><small>허가·착공·사용승인을 전달, 작년과 비교</small></span>{ic('right','go')}</a>
        <button type="button" id="hl-grow">{ic('users')}<span><b>사람이 늘어나는 동네</b><small id="hl-grow-s">최근 3년 주민등록 인구 증감률</small></span>{ic('right','go')}</button>
        <a href="/동네/">{ic('list')}<span><b>동네별 정보 페이지</b><small>청주·충주 84곳을 한 장씩</small></span>{ic('right','go')}</a>
      </nav>

      <details class="about">
        <summary>데이터 기준과 유의사항</summary>
        @ABOUT@
      </details>
      <p class="foot" id="foot"></p>
    </div>
  </section>

  <!-- 점수지도: 분야를 바꿔 지도와 순위 목록으로 본다 -->
  <section class="screen" id="scr-score" aria-label="동네 점수 지도" hidden>
    <div class="wrap score">
      <div class="sc-ctl">
        <form class="usearch sm" id="sc-search" role="search" autocomplete="off">{ic('search')}<input type="search" id="sc-q" placeholder="동네 이름 검색" aria-label="동네 이름 검색" role="combobox" aria-expanded="false" aria-controls="sc-sug" aria-autocomplete="list" enterkeyhint="search"><div class="sug" id="sc-sug" role="listbox" aria-label="동네 제안" hidden></div></form>
        <div class="seg sc-view" role="group" aria-label="보기 방식"><button type="button" data-scv="map" aria-pressed="true">{ic('map')}지도</button><button type="button" data-scv="list" aria-pressed="false">{ic('list')}순위</button></div>
      </div>
      <div class="seg wide3 sc-city" role="group" aria-label="볼 도시"><button type="button" data-scc="all" aria-pressed="true">전체</button><button type="button" data-scc="청주" aria-pressed="false">청주만</button><button type="button" data-scc="충주" aria-pressed="false">충주만</button></div>
      <div class="axchips" id="sc-axes" role="group" aria-label="점수 종류"></div>
      <div class="sc-body" id="sc-body" data-view="map">
        <div class="card sc-map" id="sc-mapcard">
          <div class="sc-svg" id="sc-svg"><div class="skel skel-map"></div></div>
          <div class="sc-zoom" role="group" aria-label="지도 크기"><button type="button" id="sc-in" aria-label="확대">{ic('plus')}</button><button type="button" id="sc-out" aria-label="축소">{ic('minus')}</button><button type="button" id="sc-core">도심</button></div>
          <div class="sc-legend" id="sc-legend"></div>
        </div>
        <div class="card sc-list" id="sc-listcard">
          <div class="sc-lctl"><select class="sel" id="sc-gu" aria-label="구 고르기"></select><select class="sel" id="sc-sort" aria-label="정렬"><option value="score">점수 높은 순</option><option value="pop">인구 많은 순</option></select></div>
          <ol class="axrank" id="sc-list"></ol>
        </div>
        <aside class="card sc-side" id="sc-side" aria-live="polite"></aside>
      </div>
      <p class="hint" id="sc-note"></p>
      <nav class="rows card" aria-label="점수 더 알아보기">
        <a href="#livable">{ic('info')}<span><b>산정 기준과 항목별 점수</b><small>가중치, 자료 출처, 행정동 기준 보기</small></span>{ic('right','go')}</a>
        <a href="#compare">{ic('scale')}<span><b>두 동네 비교</b><small>점수·시설·인구·거래를 나란히</small></span>{ic('right','go')}</a>
        <button type="button" data-aigo="score">{ic('ai','pur')}<span><b>점수에 대해 AI에게 묻기</b><small>교육 점수가 높은 동네는 어디야?</small></span>{ic('right','go')}</button>
      </nav>
    </div>
  </section>

  <!-- 관심: 이 기기에만 저장 -->
  <section class="screen" id="scr-fav" aria-label="관심" hidden>
    <div class="wrap narrow">
      <div class="seg wide3" id="fv-tabs" role="group" aria-label="관심 종류"><button type="button" data-fvt="town" aria-pressed="true">동네</button><button type="button" data-fvt="apt" aria-pressed="false">아파트</button><button type="button" data-fvt="site" aria-pressed="false">개발 필지</button></div>
      <div id="fv-body"></div>
      @ALERT@
      <p class="hint">관심 목록은 이 기기의 브라우저에만 저장돼요. 브라우저 기록을 지우면 함께 사라져요.</p>
    </div>
  </section>
'''
BRIEF=f'''      <div class="pane" id="pane-brief" role="tabpanel" aria-labelledby="sub-brief" hidden>
        <article class="card brief" aria-labelledby="brief-h">
          <div class="card-head"><h2 id="brief-h">월간 브리핑</h2><span class="meta" id="brief-meta"></span></div>
          <div class="brief-kpis" id="brief-kpis"></div>
          <p class="split-note" id="brief-split"></p>
          <ul class="brief-facts" id="brief-facts"></ul>
          <h3 class="brief-sub" id="brief-top-h" hidden>이 달 새로 허가된 큰 건물</h3>
          <div class="group" id="brief-top"></div>
          <div class="brief-acts"><button type="button" class="btn" id="brief-map">{ic('pin')}이 달 기록을 개발지도에서 보기</button></div>
          <p class="hint" id="brief-note"></p>
        </article>
        <div class="olk-x" id="olk-x">
          <h2 class="vh">지역 변화 더 보기</h2>
          <button type="button" class="olk-b" id="olk-grow">{ic('users')}<b>사람이 늘어나는 동네</b><span>3년 인구 증감 순위</span></button>
          <button type="button" class="olk-b" id="olk-mig">{ic('truck')}<b>이사 오는 동네</b><span id="olk-mig-t">자료를 불러오는 중…</span></button>
          <button type="button" class="olk-b" id="olk-dev">{ic('hammer')}<b>도시개발사업</b><span id="olk-dev-t">자료를 불러오는 중…</span></button>
          <button type="button" class="olk-b" id="olk-food">{ic('food')}<b>음식점 개업·폐업</b><span id="olk-food-t">자료를 불러오는 중…</span></button>
          <button type="button" class="olk-b" id="olk-alert">{ic('bell')}<b>새 건물 메일 알림</b><span>우리 집 근처 새 허가를 메일로</span></button>
        </div>
        <article class="card" aria-labelledby="sum-h">
          <div class="kpi-top"><h2 id="sum-h"><span id="sum-title">개발 현황</span><span class="meta" id="sum-range"></span></h2><div class="period" data-period></div></div>
          <div class="kpis" id="kpis"></div>
          <p class="hint">누르면 해당 기록을 개발지도에서 볼 수 있어요. 용도가 확인된 기록만 센 수예요. 장기 미진행은 기간과 상관없이 자료 기준일 현재 값이에요.</p>
        </article>
        <article class="card monthly" aria-labelledby="mon-h">
          <div class="card-head"><h2 id="mon-h">눈에 띄는 동네</h2><span class="meta" id="mon-meta"></span></div>
          <div class="mcards" id="mcards"></div>
          <p class="hint" id="mon-note"></p>
        </article>
        <div class="grid-2">
          <article class="card" aria-labelledby="minimap-h">
            <div class="card-head"><h2 id="minimap-h">주요 개발 위치</h2><a href="#map" class="linkbtn" id="go-map">개발지도 열기{ic('right')}</a></div>
            <div class="minimap"><div id="minimap"></div><div class="mapmsg" id="minimsg">지도를 불러오는 중입니다.</div></div>
          </article>
          <article class="card" aria-labelledby="top5-h">
            <div class="card-head"><h2 id="top5-h">이 기간 주요 개발</h2><a href="#map" class="linkbtn" id="go-big">규모순 전체 보기{ic('right')}</a></div>
            <p class="card-desc">연면적이 큰 순서. 같은 지번은 한 번만 보여줍니다.</p>
            <div class="group" id="top5"></div>
          </article>
        </div>
        <p class="hint"><span id="asof"></span> <span id="stamp"></span></p>
        <p class="notice" id="coverage" hidden></p>
      </div>
'''
APTS=f'''      <div class="pane" id="pane-apts" role="tabpanel" aria-labelledby="sub-apts" hidden>
        <div class="ap-ctl"><form class="usearch sm" id="ap-form" role="search" autocomplete="off">{ic('search')}<input type="search" id="ap-q" placeholder="단지 이름 (예: 푸르지오)" aria-label="아파트 단지 이름 검색" enterkeyhint="search"></form>
          <select class="sel" id="ap-sort" aria-label="정렬"><option value="hh">세대수 많은 순</option><option value="new">새 아파트 순</option><option value="old">오래된 순</option><option value="deal">매매 많은 순</option></select></div>
        <p class="result" id="ap-n" aria-live="polite"></p>
        <div class="card ap-list" id="ap-list"><div class="skel skel-rows"></div></div>
        <p class="hint">최근 12달 거래가 있었던 단지만 나와요. 지금 나와 있는 매물이 아니라 국토교통부 실거래 기록이에요. <a href="#aptrank">단지 점수 순위</a>는 자료 검증이 끝난 뒤 공개해요.</p>
      </div>
'''
CMP2='''        <div id="cp2"></div>
        <details class="fold" id="cp-more"><summary>개발 기록으로 자세히 비교 <small>구·동네 최대 3곳</small></summary>
'''
SUBT='''      <div class="subtabs" role="tablist" aria-label="분석 종류">
'''+''.join(f'        <button type="button" role="tab" id="sub-{k}" aria-controls="pane-{k}" data-sub="{k}" data-grp="{g}">{t}</button>\n' for k,t,g in [('report','요약','town'),('near','생활권','town'),('popu','인구','town'),('apts','아파트','town'),('trade','실거래','town'),('aging','노후도','town'),('compare','동네 비교','cmp'),('livable','지수 기준','index'),('brief','이번 달','outlook'),('supply','들어설 곳','outlook'),('stall','멈춘 곳','outlook'),('flow','진행 흐름','outlook'),('stats','통계','outlook'),('quality','자료 상태','quality')])+'      </div>\n'
ASK=f'''  <section class="screen" id="scr-ask" aria-label="터놓고 AI" hidden>
    <div class="wrap narrow ask-wrap" id="ask-home">
      <div class="askbox" id="askbox">
        <div class="ask-ctx" id="ask-ctx"></div>
        <div class="chat-log" id="chat-log" aria-live="polite"></div>
        <div class="ask-bottom">
          <p class="chat-chips-h" id="chat-chips-h"></p>
          <div class="chat-chips" id="chat-chips" role="group" aria-label="바로 답하는 질문 버튼"></div>
          <div class="ask-direct">
            <p class="chat-quota" id="chat-quota"></p>
            <div class="ask-sug" id="ask-sug" role="group" aria-label="AI에게 물어볼 질문 예시"></div>
            <form class="chat-form" id="chat-form">
              {ic('ai')}<input type="text" id="chat-q" maxlength="150" autocomplete="off" aria-label="AI에게 직접 질문하기" enterkeyhint="send">
              <button type="submit" id="chat-send" aria-label="보내기">{ic('up')}</button>
            </form>
          </div>
        </div>
        <p class="ask-note"><span id="ask-asof"></span> AI 답변은 틀릴 수 있어요. 거래·투자 판단의 근거로 쓰지 말고, 중요한 내용은 <a href="https://www.eais.go.kr" target="_blank" rel="noopener">세움터</a>에서 확인하세요. 직접 쓴 질문은 답을 만들기 위해 Anthropic(Claude)에 전달되며, 우리동네 터놓고는 질문과 답을 저장하지 않아요. <a href="privacy.html">개인정보처리방침</a></p>
      </div>
    </div>
  </section>
'''
DOCK=f'''<aside class="aidock" id="aidock" aria-label="터놓고 AI" hidden><div class="aid-head"><b>{ic('ai','pur')}터놓고 AI</b><button type="button" class="btn ghost" id="aid-new">새 질문</button><button type="button" class="xbtn" id="aid-x" aria-label="AI 닫기">{ic('x')}</button></div><div class="aid-body" id="aid-body"></div></aside>
'''
BNAV='<nav class="bottomnav" aria-label="메뉴"><div class="wrap">\n'+''.join(f'    <a href="#{k}" data-nav="{k}">{ic(i)}<span>{t}</span></a>\n' for k,t,i in NAV)+'</div></nav>\n'
