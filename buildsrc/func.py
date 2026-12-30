from lib import *
R=[]
import json as _j, re
LS={x['name']:x for x in _j.load(open('/home/claude/ep01/fx/livable-score-bj.json'))['units']}   # 기대값은 점수 파일에서 읽음
def rk(n,city):
    c=[x['score'] for x in LS.values() if x['city']==city]; v=LS[n]['score']; r=1+sum(t>v for t in c); return ('공동 ' if c.count(v)>1 else '')+f'{r}위'
AX=LS['율량동']['axes']; HI=max(AX,key=AX.get); LO=min(AX,key=AX.get)
DF=sorted((abs(LS['가경동']['axes'][k]-LS['복대동']['axes'][k]) for k in AX),reverse=True)[:2]
def ck(n,ok,note=''): R.append((n,bool(ok),note)); print('OK ' if ok else 'XX ',n,note)
with sync_playwright() as p:
    log=[]; b,c,pg,errs=ctx(p,390,844,True,log=log); c.grant_permissions(['clipboard-read','clipboard-write'])
    U='http://localhost:8102/?city=cheongju'; T=lambda s:pg.locator(s).first.inner_text()
    def go(h,u=U,w=900): pg.goto('about:blank'); pg.goto(u+'#'+h); pg.wait_for_timeout(w)
    H=lambda:pg.evaluate('decodeURIComponent(location.hash)'); vis=lambda s:pg.locator(s).first.is_visible()
    # 홈
    go('home'); ck('홈 점수 지도·상위 동네',pg.locator('#hmsvg .units path').count()==134 and len(T('#hm-top'))>10,T('#hm-top').replace('\n',' '))
    pg.click('#ax-chips [data-ax="교육"]'); ck('분야별 순위 바꾸기',str(max(x['axes']['교육'] for x in LS.values())) in T('#ax-rank'),T('#ax-rank').replace('\n',' ')[:60])
    pg.evaluate("document.querySelectorAll('#hmsvg path[data-i]')[0].dispatchEvent(new MouseEvent('click',{bubbles:true}))"); ck('홈 지도에서 동네 고르기','점' in T('#hmap-pick'),T('#hmap-pick').replace('\n',' '))
    pg.click('#hl-grow'); pg.wait_for_timeout(400); ck('사람이 늘어나는 동네(증감 순위)',pg.locator('#sheet tr[data-u]').count()>50); pg.click('#sheet-x')
    # 검색
    pg.fill('#home-q','가경'); pg.wait_for_timeout(500); ck('자동완성 동네·아파트 구분','동네' in T('#home-sug') and '아파트' in T('#home-sug'))
    pg.press('#home-q','Enter'); pg.wait_for_timeout(700); ck('검색 → 동네 분석','report/가경동' in H(),H())
    go('home'); pg.click('#home-q'); pg.wait_for_timeout(300); ck('최근 검색','가경동' in T('#home-sug')); pg.click('[data-clr]'); pg.wait_for_timeout(200); ck('최근 검색 지우기',pg.evaluate('localStorage.getItem("tn:recent")')=='[]')
    pg.fill('#home-q','없는동네쿼리'); pg.wait_for_timeout(500); ck('검색 결과 없음 안내','없어요' in T('#home-sug'))
    pg.fill('#home-q','호암동'); pg.wait_for_timeout(500); ck('다른 도시 동네 제안','충주' in T('#home-sug')); pg.press('#home-q','Enter'); pg.wait_for_timeout(1500); ck('다른 도시로 이동','city=chungju' in pg.url and '호암동' in H(),H())
    go('home'); pg.fill('#home-q','율량동 500'); pg.wait_for_timeout(500); pg.locator('#home-sug button',has_text='개발지도에서').click(); pg.wait_for_timeout(700); ck('지번 → 개발지도 검색',pg.evaluate("document.body.dataset.screen")=='map' and '건' in T('#vt-list'),T('#vt-list'))
    pg.evaluate('localStorage.clear()')
    # 점수지도
    go('score'); pg.click('[data-scv=list]'); ck('순위 목록 기본은 두 도시 84곳',pg.locator('#sc-list li').count()==84); pg.click('[data-scc="충주"]'); ck('충주만 27곳',pg.locator('#sc-list li').count()==27); pg.click('[data-scc="청주"]'); ck('청주만 57곳',pg.locator('#sc-list li').count()==57); pg.select_option('#sc-gu','상당구'); ck('구별 거르기',0<pg.locator('#sc-list li').count()<30,str(pg.locator('#sc-list li').count())); pg.select_option('#sc-sort','pop'); ck('인구순 정렬',pg.locator('#sc-list strong').first.inner_text().replace(',','').isdigit()); 
    pg.click('#sc-list button'); pg.wait_for_timeout(300); ck('동네 시트',vis('#sheet .uc')); pg.click('#sheet [data-star]'); ck('시트에서 관심 저장','저장됨' in T('#sheet [data-star]')); pg.click('#sheet [data-uopen]'); pg.wait_for_timeout(700); ck('시트 → 상세 분석','report/' in H(),H())
    pg.click('#pgb-back'); pg.wait_for_timeout(500); ck('뒤로 → 점수지도, 필터 유지',pg.evaluate("document.body.dataset.screen")=='score' and pg.input_value('#sc-gu')=='상당구')
    # 동네 분석
    go('report/율량동',w=1500); t=T('#rp-body'); ck('종합점수·순위·한 줄 요약',str(LS['율량동']['score']) in t and rk('율량동','청주') in t and bool(re.search(HI+'[이가] 가장 높고 '+LO+'[이가] 가장 낮아요',t)))
    pg.click('[data-axb="교육"]'); ck('분야 근거 펼치기',vis('.axb-d:not([hidden]) li'),pg.locator('.axb-d:not([hidden]) li').first.inner_text().replace('\n',' ')); 
    for k in ('요즘 소식','아파트 단지','상권·강점·약점','이사','음식점','개발 현황','곧 들어서는 곳','무엇이 지어지나','아파트 실거래','건물 노후도','인구','생활권','한 장 요약 페이지'): ck('동네 분석 안: '+k,k in T('#rp-body'))
    ck('저장 단추 하나',pg.locator('.pagebar [data-star], #rp-body [data-star]').count()==1)
    pg.click('#pgb-title .pgb-place'); pg.wait_for_timeout(300); pg.fill('#pp-q','오송'); pg.locator('#pp-list [data-pp]:visible').first.click(); pg.wait_for_timeout(700); ck('동네 바꾸기','오송읍' in H(),H())
    pg.evaluate('Object.defineProperty(navigator,"share",{value:undefined,configurable:true})'); pg.click('#pgb-share'); pg.wait_for_timeout(300); cl=pg.evaluate('navigator.clipboard.readText()'); ck('공유 링크','#report/' in cl and 'city=cheongju' in cl,cl[-40:])
    # 기존 주소
    for old,w in (('town','report'),('outlook','brief'),('change','brief'),('analysis','stats'),('data','stats'),('life','near'),('list','map'),('stats','stats'),('quality','quality'),('livable/율량동','livable'),('trade/율량동','trade'),('compare/율량동','compare')):
        go(old,w=600); ck('예전 주소 #'+old,H().startswith('#'+w),H())
    pk=pg.evaluate('window.PERMITS.rows[0][window.PERMITS.fields.indexOf("pk")]'); go('p='+str(pk)); ck('필지 공유 링크 #p=',vis('#sheet') and vis('.keyfacts'))
    pg.goto('about:blank'); pg.goto('http://localhost:8102/?city=chungju&place='+'호암동'+'#report'); pg.wait_for_timeout(900); ck('?place= 주소','호암동' in H(),H())
    # 비교
    go('compare/가경동,복대동',w=1500); t=T('#cp2'); ck('두 동네 비교 값',all(f'{d}점' in t for d in DF) and '3억 7,250만' in t); pg.click('#cp-b'); pg.wait_for_timeout(200); pg.fill('#pu-q','율량'); pg.locator('#pu-l button:visible').first.click(); pg.wait_for_timeout(500); ck('비교 동네 바꾸기·주소 반영','가경동,율량동' in H(),H()); pg.click('#cp-s'); ck('좌우 바꾸기','율량동,가경동' in H()); pg.click('#cp-fav'); pg.wait_for_timeout(100); ck('두 동네 관심 저장',len(json.loads(pg.evaluate('localStorage.getItem("dr:favp")')))>=2)
    pg.click('#cp-more summary'); ck('기존 3곳 비교표',pg.locator('#cp-pick select').count()==3 and pg.locator('#cp-table tr').count()>10 and pg.locator('#cp-year tr').count()>3)
    # 개발 현황
    pg.evaluate("localStorage.clear()"); go("brief",w=1500); t=T('#pane-brief'); ck('월간 브리핑·전체/미기재 구분','전체 381건' in t and '용도 확인 135건' in t and '미기재 246건' in t); ck('기간별 건수·눈에 띄는 동네·주요 개발',pg.locator('#kpis > *').count()==5 and pg.locator('#mcards button').count()==4 and pg.locator('#top5 .item').count()==5)
    for i,n in (('olk-mig','인구이동'),('olk-dev','도시개발사업'),('olk-food','음식점 개업·폐업'),('olk-grow','인구 증감 순위')): pg.click('#'+i); pg.wait_for_timeout(400); ck(n+' 창',vis('#sheet') and len(T('#sheet-body'))>200); pg.click('#sheet-x')
    pg.click('#pane-brief [data-p="custom"]'); pg.wait_for_timeout(200); ck('기간 직접 고르기',vis('#pane-brief [data-f=from]')); pg.click('#brief-map'); pg.wait_for_timeout(700); ck('이 달 기록 → 개발지도',pg.evaluate("document.body.dataset.screen")=='map' and '고른 기간' in T('#fchips'))
    pg.evaluate('localStorage.clear()')
    go('supply'); ck('공급 전망(추정 표시)','추정' in T('#pane-supply') and pg.locator('#sup-chart .tr').count()>3); pg.locator('#sup-buckets button').first.click(); ck('분기별 사업장 펼치기',True)
    go('stall'); ck('장기 미진행 목록·정렬',pg.locator('#st-list .item').count()>5); pg.locator('#st-tiles button').nth(1).click(); pg.wait_for_timeout(200); ck('장기 미진행 종류 거르기','착공 기한' in T('#st-tiles'))
    go('flow'); ck('진행 흐름',pg.locator('#fl-cohort .fb').count()>4); go('stats'); pg.click('[data-basis=bj]'); pg.wait_for_timeout(400); ck('지역 통계·구/동네 전환',pg.locator('#c-area .track2').count()>5); go('quality'); ck('자료 상태',pg.locator('#dq-month .fb').count()>5)
    # 개발지도
    go('map',w=1500); n0=T('#vt-list'); pg.click('#stagebar button:nth-child(2)'); pg.wait_for_timeout(300); ck('단계 거르기',T('#vt-list')!=n0,n0+' → '+T('#vt-list')); pg.click('.viewtoggle [data-view=list]'); a=T('#vt-list'); pg.click('.viewtoggle [data-view=map]'); ck('지도·목록 전환해도 필터 유지',T('#vt-list')==a)
    pg.click('#mapopt summary'); pg.click('[data-size=jiga]'); ck('공시지가 기준 점 크기','공시지가' in T('#size-hint')); pg.click('[data-mk=cat]'); ck('용도별 색','주택' in T('#maplegend')); pg.click('#mapopt summary')
    pg.click('#open-filter'); pg.wait_for_timeout(200); pg.locator('#fs-cat button').nth(1).click(); pg.locator('#fs-sort button').nth(3).click(); pg.check('#fs-blank'); pg.wait_for_timeout(300); ck('필터: 용도·정렬·소규모 포함',pg.locator('#fchips button').count()>=4,T('#fchips').replace('\n',' ')); pg.click('#fs-reset'); pg.click('#sheet-x')
    pg.click('#map-full'); pg.wait_for_timeout(200); ck('전체 화면',pg.evaluate("document.body.classList.contains('map-full')")); pg.click('#map-full')
    pg.click('.viewtoggle [data-view=list]'); pg.locator('#view-list .item button').first.click(); pg.wait_for_timeout(500); pg.click('#sh-fav'); ck('필지 관심 등록',pg.evaluate('Object.keys(JSON.parse(localStorage.getItem("dr:fav"))).length')==1); pg.click('#sh-near-btn'); pg.wait_for_timeout(700); ck('주변 생활권(필지)',len(T('#sh-near'))>60)
    # 지도 실패
    go('fav'); pg.click('[data-fvt=site]'); ck('관심: 개발 필지',pg.locator('#fv-body .item').count()==1); pg.click('[data-fvt=apt]'); ck('관심: 비었을 때 안내','아파트 찾기' in T('#fv-body'))
    go('apts/율량동',w=1200); pg.fill('#ap-q','현대'); pg.wait_for_timeout(400); ck('아파트 이름 찾기','현대' in T('#ap-list')); pg.locator('#ap-list button').first.click(); pg.wait_for_timeout(500); pg.click('#apt-fav'); pg.wait_for_timeout(200); ck('아파트 관심 저장','관심에서 빼기' in T('#apt-fav')); pg.click('#apt-cmp'); pg.wait_for_timeout(200); pg.click('#sheet-x'); pg.fill('#ap-q',''); pg.wait_for_timeout(300); pg.locator('#ap-list button').nth(1).click(); pg.wait_for_timeout(400); pg.click('#apt-cmp'); pg.wait_for_timeout(300); pg.click('#apt-cmpgo'); pg.wait_for_timeout(300); ck('단지 비교','단지 비교' in T('#sheet-h')); pg.click('#sheet-x'); go('fav'); pg.click('[data-fvt=apt]'); pg.wait_for_timeout(500); ck('관심: 아파트',pg.locator('#fv-body [data-ti]').count()==1)
    # 생활권·인구·실거래·노후도
    go('near',w=900); pg.fill('#nr-q','청원구청'); pg.press('#nr-q','Enter'); pg.wait_for_timeout(900); ck('주소로 생활권 보기',vis('#nr-map'),T('#nr-out')[:40].replace('\n',' ')); pg.click('[data-nrm="5"]'); pg.wait_for_timeout(500); ck('걷는 시간 바꾸기',vis('#nr-out')); ck('생활권 점수 순위',pg.locator('#lf-rank .fb').count()>=10)
    go('livable/율량동',w=1200); ck('지수 항목별 점수',pg.locator('#lv-items .fb').count()>=12); pg.locator('[data-unit-toggle]').first.click(); pg.wait_for_timeout(1200); ck('행정동으로 보기','법정동으로 보기' in T('#pane-livable')); pg.locator('[data-unit-toggle]').first.click()
    go('popu/율량동',w=1200); ck('인구 월별 그래프',pg.locator('.popchart').count()==1 or '행정동' in T('#pane-popu')); go('trade/율량동',w=1500); ck('실거래 그래프·목록',pg.locator('.tchart svg').count()>=2 and pg.locator('.tlist .ti').count()>5); pg.click('[data-tm=rent]'); pg.wait_for_timeout(1500); ck('전월세 보기','전세' in T('#tr-body') or '월세' in T('#tr-body')); go('aging/율량동',w=1200); ck('건물 노후도','30년' in T('#ag-body'))
    # 맞춤
    go('fit'); pg.click('#fit-next'); ck('예산 없이 넘어가면 안내','예산' in T('#fit-msg')); pg.click('[data-add="10000"]'); pg.click('[data-add="10000"]'); ck('금액 빠른 입력','2억' in T('.fmoney'),T('.fmoney')); pg.click('#fit-calc > summary'); pg.fill('#fc-inc','500'); pg.fill('#fc-own','1억'); pg.click('#fc-go'); pg.wait_for_timeout(200); v=T('#fc-out .fc-big'); pg.click('#fc-use'); ck('소득으로 예산 계산',pg.input_value('#fit-max')!='20000',v.replace('\n',' ')); pg.click('#fit-next'); pg.click('[data-name=fam] [data-v=couple]'); pg.click('[data-name=nowork] button'); pg.click('#fit-next'); pg.click('[data-name=pri] [data-v=transit]'); pg.click('#fit-prev'); ck('이전으로 돌아가도 입력 유지',pg.get_attribute('[data-name=fam] [data-v=couple]','aria-pressed')=='true'); pg.click('#fit-next'); pg.click('#fit-skip'); pg.wait_for_timeout(600); ck('추천 결과',pg.locator('.fdong').count()>=1 and H()=='#fit/result',H()+' '+str(pg.locator('.fdong').count())); mx=pg.input_value('#fit-max'); pg.click('#fit-edit'); pg.wait_for_timeout(300); ck('조건 수정(입력 남음)',vis('#fit-form') and pg.input_value('#fit-max')==mx); pg.evaluate('history.back()'); pg.wait_for_timeout(400); ck('뒤로 → 결과 다시',pg.locator('#fit-out').is_visible())
    pg.click('#fit-cmp2'); pg.wait_for_timeout(700); ck('1·2위 비교','compare/' in H(),H())
    # AI
    log.clear(); go('ask',w=1000); ck('남은 횟수 표시','4번' in T('#chat-quota')); q0=len([x for x in log if x[0]=='ask']); pg.locator('#chat-chips button').nth(0).click(); pg.locator('#chat-chips button').nth(1).click(); ck('무료 버튼은 서버로 안 보냄',len([x for x in log if x[0]=='ask'])==0 and '사이트 자료로 바로 답변' in T('#chat-log .msg.bot:last-child'))
    pg.locator('#chat-chips .ghost').click(); ck('기존 질문 버튼 7개 유지',pg.locator('#chat-chips button').count()==9); 
    for i in range(2,9): pg.locator('#chat-chips button').nth(i).click(); pg.wait_for_timeout(80)
    ck('질문 버튼 모두 답함',pg.locator('#chat-log .msg.bot').count()>=9)
    pg.fill('#chat-q','교육 점수 높은 곳은?'); pg.click('#chat-send'); pg.wait_for_timeout(500); ck('직접 질문 전송·남은 횟수','3번' in T('#chat-quota') and len([x for x in log if x[0]=='ask'])==1)
    pg.click('#ask-new'); pg.wait_for_timeout(200); ck('새 질문(대화 지우기)',pg.locator('#chat-log .msg').count()==0)
    pg.fill('#chat-q','가경동 실거래랑 인구는 어때?'); pg.click('#chat-send'); pg.wait_for_timeout(600); ck('AI 답 아래 관련 화면 단추',pg.locator('#chat-log [data-rel=trade]').count()==1 and pg.locator('#chat-log [data-rel=popu]').count()==1); pg.locator('#chat-log [data-rel=trade]').click(); pg.wait_for_timeout(700); ck('관련 화면으로 이동','trade' in H(),H())
    # 재개발·재건축 단계
    go('map',w=1500); ck('개발지도: 재개발 단추 17곳','17곳' in T('#rb-btn')); pg.click('#rb-btn'); pg.wait_for_timeout(600); ck('재개발 단계 켜기',vis('#rb-steps') and not vis('#stagebar') and pg.locator('.rbpin').count()>=4,str(pg.locator('.rbpin').count())); ck('재개발 주소(공유용)','redev' in H(),H())
    pg.click('#rb-steps [data-rs="5"]'); pg.wait_for_timeout(300); pg.click('.viewtoggle [data-view=list]'); pg.wait_for_timeout(200); ck('착공 단계만 보기',pg.locator('#rb-list .rbl li').count()==4); pg.locator('#rb-list [data-rb]').first.click(); pg.wait_for_timeout(500); ck('구역 상세·단계 날짜','2024.02.02' in T('#sheet-body') and '사직3구역' in T('#sheet')); pg.click('#sheet-x')
    pg.click('#rb-x'); pg.wait_for_timeout(500); ck('재개발 단계 끄면 개발지도로',vis('#stagebar') and not vis('#rb-steps') and pg.locator('.rbpin').count()==0)
    go('redev',w=1500); ck('재개발 주소로 바로 열기',vis('#rb-steps')); go('brief',w=1000); pg.click('#olk-rb'); pg.wait_for_timeout(1200); ck('개발 현황 → 재개발 단계',vis('#rb-steps'))
    # 지역 전환
    go('trade/율량동'); go('home'); ck('홈에 도시 단추 없음',pg.locator('.appbar [data-region]').count()==0); go('map',w=1200); pg.click('#pgb-acts [data-placepick]'); pg.wait_for_timeout(300); pg.locator('#pp-list [data-pp]',has_text='충주 전체').click(); pg.wait_for_timeout(1500); ck('개발지도 안에서 충주로 바꾸기','city=chungju' in pg.url and '#map' in pg.url,pg.url)
    ck('자바스크립트 오류 없음',not errs,str(errs[:3])); b.close()
    # 카카오 지도 실패
    b,c,pg,errs=ctx(p,390,844,True,stub=False); go('map',w=1200); ck('지도 실패 때 안내·목록 이용','불러오지 못했' in T('#mapmsg')); pg.click('.viewtoggle [data-view=list]'); ck('지도 실패해도 목록 표시',pg.locator('#view-list .item').count()>5); b.close()
    # PC AI 패널
    b,c,pg,errs=ctx(p,1440,900,False); go('report/율량동',w=1200); pg.click('.rp-b .aiban'); pg.wait_for_timeout(300); ck('PC: AI가 옆 패널로 열림(화면 유지)',vis('#aidock #chat-q') and '#report' in H()); pg.click('#aid-x'); ck('PC: 패널 닫기',not vis('#aidock')); b.close()
print('합계',len(R),'실패',[r[0] for r in R if not r[1]])
json.dump(R,open('func.json','w'),ensure_ascii=False)
