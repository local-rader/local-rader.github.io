from lib import *
R=[]; OUT='/home/claude/rd/v34'; os.makedirs(OUT,exist_ok=True)
def ck(n,ok,note=''): R.append((n,bool(ok),note)); print('OK ' if ok else 'XX ',n,str(note)[:260])
with sync_playwright() as p:
    b,c,g,errs=ctx(p,390,844,True,scale=2); U='http://localhost:8102/?city='; T=lambda s:g.locator(s).first.inner_text().replace('\n',' ')
    def go(h,ck='cheongju',w=1300): g.goto('about:blank'); g.goto(U+ck+'#'+h); g.wait_for_timeout(w)
    def q(t): g.fill('#home-q',t); g.wait_for_timeout(1300)
    for e in('cheongju','chungju'):
        go('home',e); g.evaluate('localStorage.clear()'); go('home',e,1800); g.screenshot(path=f'{OUT}/home_{e}.jpg',type='jpeg',quality=82); ck(e+' 도시 단추 없음',g.locator('.appbar .regionbtn').count()==0)
        q('세영더'); ck(e+' 충주 단지 검색','충주 호암동' in T('#home-sug'),T('#home-sug')[:120]); g.locator('#home-sug button').first.click(); g.wait_for_timeout(600); ck(e+' 단지 창','충주' in T('#sheet .ap-hero') and e in g.url); g.click('#sheet-x')
        q('대원칸타빌'); ck(e+' 청주 단지 검색','청주 ' in T('#home-sug'),T('#home-sug')[:120])
        q('문화동'); t=T('#home-sug'); ck(e+' 같은 이름 두 도시','청주 상당구' in t and '충주' in t,t[:100]); q('충주 문화동'); t=T('#home-sug'); ck(e+' 도시 붙여 찾기','상당구' not in t and '문화동' in t,t[:90]); g.press('#home-q','Enter'); g.wait_for_timeout(1700); ck(e+' → 충주 문화동','city=chungju' in g.url and 'report' in g.url and '문화동' in T('#pagebar'))
        go('home',e); g.click('#home-q'); g.wait_for_timeout(400); t=T('#home-sug'); ck(e+' 최근 검색 두 도시',('충주 아파트' in t) and ('충주 동네' in t),t[:120]); g.locator('#home-sug button',has_text='세영더').click(); g.wait_for_timeout(900); ck(e+' 최근 단지 다시 열기',g.locator('#sheet .ap-hero').count()==1); g.click('#sheet-x')
        for w,cty in(('연수동 1','chungju'),('율량동 5','cheongju')):
            go('home',e); q(w); g.locator('#home-sug button',has_text='개발지도에서').click(); g.wait_for_timeout(4500); ck(f'{e} 지번 {w}','city='+cty in g.url and '#map' in g.url and not T('#vt-list').startswith('목록 0'),g.url[-30:]+T('#vt-list'))
        go('home',e); q('없는건물이름쿼리'); g.locator('#home-sug button',has_text='개발지도에서').click(); g.wait_for_timeout(3500); ck(e+' 없는 지번','#map' in g.url and '0건' in T('#vt-list'),T('#vt-list'))
        for w,cty in(('충주시청','chungju'),('청원구청','cheongju')):
            go('home',e); q(w); g.locator('#home-sug button',has_text='주변 생활').click(); g.wait_for_timeout(3500); ck(f'{e} 주소 {w}','city='+cty in g.url and '#near' in g.url and g.locator('#nr-map').count()==1,g.url[-30:]+T('#nr-out')[:50])
    # 도시 단추 없이 도시별 화면에서 바꾸기
    for h in('map','apts','trade','brief','supply','stall','near','popu','aging','livable'):
        go(h); n=g.locator('#pagebar [data-placepick]').count(); g.locator('#pagebar [data-placepick]').first.click(); g.wait_for_timeout(250); k=g.locator('#pp-list [data-pp]',has_text='충주 전체').count(); g.locator('#pp-list [data-pp]',has_text='충주 전체').first.click(); g.wait_for_timeout(1500); ck('화면 안에서 충주로: '+h,n==1 and k==1 and 'city=chungju#'+h in g.url,g.url[-24:])
    ck('오류 없음',not errs,errs[:3]); b.close()
    b,c,g,errs=ctx(p,1440,900,False); g.goto(U+'cheongju#home'); g.wait_for_timeout(2200); g.screenshot(path=OUT+'/pc.jpg',type='jpeg',quality=80); g.goto(U+'cheongju#brief'); g.wait_for_timeout(1200); ck('PC에서도 화면 안에 동네 고르기',g.locator('#pagebar [data-placepick]').first.is_visible()); g.screenshot(path=OUT+'/pc_brief.jpg',type='jpeg',quality=80); b.close()
print('합계',len(R),'실패',[r[0] for r in R if not r[1]])
