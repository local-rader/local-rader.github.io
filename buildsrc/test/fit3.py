from lib import *
import fitreg
R=[]; OUT='/home/claude/rd/v33'; os.makedirs(OUT,exist_ok=True)
def ck(n,ok,note=''): R.append((n,bool(ok),note)); print('OK ' if ok else 'XX ',n,str(note)[:300])
C=dict(city='cheongju',scope='all',mode='sale',max=30000,dep=1000,rent=60,band='',rooms='',fam='elem',work=False,move='car',maxmin='',pri=['newapt','school'],age='',size='',vibe='',avoid=[],near=['ktx'],must=[])
with sync_playwright() as p:
    log=[]; b,c,g,errs=ctx(p,390,844,True,scale=2,log=log); U='http://localhost:8102/?city=cheongju'; T=lambda s:g.locator(s).first.inner_text().replace('\n',' ')
    s=lambda n,full=False: g.screenshot(path=f'{OUT}/{n}.jpg',type='jpeg',quality=82,full_page=full)
    go=lambda h,w=1200,u=U:(g.goto('about:blank'),g.goto(u+'#'+h),g.wait_for_timeout(w))
    go('fit'); s('step1'); ck('기본은 전체',g.get_attribute('[data-name=city] [data-v=all]','aria-pressed')=='true'); ck('추천 화면 위 도시 단추 없음',g.locator('#pagebar [data-region]').count()==0)
    r=g.evaluate(fitreg.JS,C); us=[x.get('u') for x in r]; g.wait_for_timeout(400); s('result'); s('resultF',True); t=T('#fit-out'); ck('결과에 두 도시',"충주 · 종합" in t and '청주 ' in t,us); ck('범위 표시','청주·충주 전체' in T('.fconds'),T('.fconds'))
    cj=[u for u in us if u in ('호암동','용산동','연수동','중앙탑면','주덕읍','금릉동','안림동','칠금동','교현동','대소원면','문화동(충주)','지현동','봉방동','단월동','목행동')]; nu=cj[0]; i=us.index(nu); art=g.locator('#fit-out .fdong').nth(i); ck('도형 그림 나옴',art.locator('.tshape path').count()>0)
    art.locator('[data-aptgo]').first.click(); g.wait_for_timeout(600); s('apt'); nm=T('#sheet h2') if g.locator('#sheet h2').count() else ''; ck('충주 단지 상세에 충주 표시','충주 ' in T('#sheet .ap-hero'),T('#sheet .ap-hero'))
    g.click('#apt-fav'); g.wait_for_timeout(300); ck('충주 단지 저장 위치',len(json.loads(g.evaluate("localStorage.getItem('dr:favapt:chungju')") or '[]'))==1 and not json.loads(g.evaluate("localStorage.getItem('dr:favapt')") or '[]')); g.click('#apt-cmp'); g.wait_for_timeout(200); g.click('#sheet-x')
    k=next(j for j,u in enumerate(us) if u not in cj); g.locator('#fit-out .fdong').nth(k).locator('[data-aptcmp]').first.click(); g.wait_for_timeout(200); g.click('#cmp-go'); g.wait_for_timeout(500); s('aptcmp'); h=T('#sheet thead'); ck('청주·충주 단지 비교','청주' in h and '충주' in h,h); g.click('#sheet-x')
    art.locator('[data-star]').click(); g.wait_for_timeout(200); ck('충주 동네 저장',len(json.loads(g.evaluate("localStorage.getItem('dr:favp:chungju')") or '[]'))==1)
    # AI로 넘길 때
    g.locator('#fit-out .aiban').click(); g.wait_for_timeout(700); s('ask'); a=T('#ask-ctx') if 'chungju' not in g.url else g.url; ck('AI: 다른 도시는 빼고 알림' ,('한 도시 자료만' in a) or ('city=chungju' in g.url),a)
    if 'city=cheongju' in g.url:
        g.fill('#chat-q','어디가 학교가 가까워?'); g.click('#chat-send'); g.wait_for_timeout(500); L=[x[1] for x in log if x[0]=='ask'][-1:]; ck('AI에 충주 동네 안 보냄',L and nu.replace('(충주)','') not in L[0],L)
        g.go_back(); g.wait_for_timeout(500); ck('AI에서 돌아와도 결과 유지',g.locator('#fit-out .fdong').count()==5)
    art=g.locator('#fit-out .fdong').nth(i); art.locator('[data-fitgo=report]').click(); g.wait_for_timeout(1800); ck('충주 동네 분석으로','city=chungju' in g.url and '#report' in g.url,g.url[-60:])
    go('fav',1500); g.click('[data-fvt=apt]'); g.wait_for_timeout(1200); s('favapt'); ck('관심 아파트에 충주 단지',g.locator('#fv-body [data-ti]').count()==1 and '충주' in T('#fv-body'),T('#fv-body')[:120])
    go('fav',1500,'http://localhost:8102/?city=chungju'); g.click('[data-fvt=apt]'); g.wait_for_timeout(1200); ck('충주로 들어와도 같은 단지',g.locator('#fv-body [data-ti]').count()==1)
    g.locator('#fv-body [data-ti]').first.click(); g.wait_for_timeout(500); g.click('#apt-map'); g.wait_for_timeout(900); ck('단지 → 개발지도',g.evaluate('document.body.dataset.screen')=='map')
    # 비교에서 AI
    g.evaluate('localStorage.clear()'); go('compare/율량동,호암동',3000); g.locator('.cp-side .aiban').click(); g.wait_for_timeout(700); ck('비교 → AI 안내','한 도시 자료만' in T('#ask-ctx'),T('#ask-ctx'))
    # 자료 실패
    c.route('**/chungju/fit.json',lambda r:r.abort()); go('fit'); g.evaluate(fitreg.JS,C); g.wait_for_timeout(900); ck('충주 자료 실패 안내','불러오지 못했어요' in T('#fit-msg'),T('#fit-msg')); r=g.evaluate(fitreg.JS,dict(C,scope='청주')); ck('청주만은 계속 됨',len(r)==5)
    ck('오류 없음',not errs,errs[:3]); b.close()
with sync_playwright() as p:   # 실제 브라우저처럼 뒤로가기 보관을 켜고 확인
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox','--no-proxy-server'],ignore_default_args=['--disable-back-forward-cache']); g=b.new_page(viewport={'width':390,'height':844})
    g.goto('http://localhost:8102/?city=cheongju#fit'); g.wait_for_timeout(3000); r=g.evaluate(fitreg.JS,C); g.wait_for_timeout(500); j=[x['u'] for x in r].index('호암동')
    g.locator('#fit-out .fdong').nth(j).locator('[data-fitgo=report]').click(); g.wait_for_timeout(2500); u1=g.url; g.evaluate('history.back()'); g.wait_for_timeout(2500); ck('충주 동네 보고 뒤로 가면 추천 결과 그대로','chungju' in u1 and g.locator('#fit-out .fdong').count()==5); b.close()
print('합계',len(R),'실패',[r[0] for r in R if not r[1]])
