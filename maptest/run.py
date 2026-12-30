# 진짜 카카오 지도 SDK로 개편 화면을 여는 시험 (운영 사이트와 무관, 이 브랜치에서만)
import http.server, ssl, threading, os, json, sys, time
from playwright.sync_api import sync_playwright
os.makedirs('maptest/out',exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',443),H)
c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain('/tmp/c.pem','/tmp/k.pem'); s.socket=c.wrap_socket(s.socket,server_side=True)
threading.Thread(target=s.serve_forever,daemon=True).start()
res=[]
def run(p,name,w,h,mobile):
    b=p.chromium.launch(channel='chrome',args=['--host-resolver-rules=MAP turnoko.kr 127.0.0.1','--ignore-certificate-errors'])
    x=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile,device_scale_factor=2 if mobile else 1,locale='ko-KR',ignore_https_errors=True)
    # AI 서버와 통계 서버로는 아무것도 보내지 않는다
    x.route('**/*',lambda r: r.abort() if ('workers.dev' in r.request.url or r.request.method=='POST') else r.continue_())
    g=x.new_page(); errs=[]; tiles=[0,0]
    g.on('pageerror',lambda e:errs.append(str(e)[:300]))
    def rs(r):
        if 'daumcdn' in r.url or 'kakaocdn' in r.url or 'dapi.kakao' in r.url:
            tiles[0 if r.status<400 else 1]+=1
    g.on('response',rs)
    def step(k,f):
        try: v=f(); ok=bool(v); 
        except Exception as e: v=str(e)[:300]; ok=False
        res.append([name,k,ok,v if not isinstance(v,bool) else '']); print(name,k,ok,v)
    def shot(k): g.screenshot(path=f'maptest/out/{name}_{k}.jpg',type='jpeg',quality=78)
    def go(hs,t=5000):
        
        for i in range(3):
            try: g.goto('https://turnoko.kr/'+hs,wait_until='domcontentloaded'); break
            except Exception as e: print('다시',hs,str(e)[:80])
        g.wait_for_timeout(t)
    for k,hs in [('home',''),('score','#score'),('map','#map'),('near','#near/가경동'),('report','#report/가경동'),('popu','#popu'),('aging','#aging')]:
        go('?r='+k+hs,7000)
        step(k+' SDK', lambda: g.evaluate("!!(window.kakao&&kakao.maps&&kakao.maps.Map)"))
        step(k+' 화면', lambda: g.evaluate("""()=>{const v=[...document.querySelectorAll('img')].filter(i=>/daumcdn|kakaocdn|map\\d?\\./.test(i.src)&&i.offsetParent&&i.complete&&i.naturalWidth>0);const r=document.querySelector('.scr.on,.screen.on,[data-scr].on');return '지도 그림 '+v.length+'장, 가로 넘침 '+(document.documentElement.scrollWidth-innerWidth)}"""))
        if k in('popu','aging','near'): g.evaluate("()=>{const e=document.querySelector('.agmap');if(e)e.scrollIntoView({block:'center'})}"); g.wait_for_timeout(1500)
        shot(k)
        if k=='map':
            step('화면 위치 0', lambda: g.evaluate('scrollY')==0)
            g.click('#mapopt summary'); g.wait_for_timeout(500); shot('mapopt'); g.click('#mapopt summary')
            step('가림 확인', lambda: g.evaluate('''()=>{const a=['#mz-in','#mz-out','#map-full','#mapopt summary'].map(s=>{const r=document.querySelector(s).getBoundingClientRect(),e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return s+':'+!!e.closest(s)});return a.every(x=>x.endsWith('true'))?a.join(' '):(()=>{throw a.join(' ')})()}'''))
            g.click('#map-full'); g.wait_for_timeout(2500); shot('map_full'); g.click('#map-full'); g.wait_for_timeout(1500)
    # 도시 단추 없이: 홈에서 다른 도시 주소·지번 찾기
    def home(q,btn):
        go('?city=cheongju&r=h'+str(len(res))+'#home',4000); g.fill('#home-q',q); g.wait_for_timeout(2500); l=g.locator('#home-sug button',has_text=btn); (l.tap if mobile else l.click)(); g.wait_for_timeout(8000)
        return g.url[-30:]+' '+(g.inner_text('#nr-out')[:60] if 'near' in g.url else g.inner_text('#vt-list')).replace('\n',' ')
    step('홈 단추 없음', lambda: g.locator('.appbar .regionbtn').count()==0)
    for q in ('충주시청','연수동 1450','충북대학교병원','탄금공원'): step('홈 주소 '+q, lambda: home(q,'주변 생활'))
    step('홈 지번 연수동 1', lambda: home('연수동 1','개발지도에서')); shot('home_site')
    # 진짜 카카오 주소 검색으로 직장을 넣고 두 도시에서 추천
    def fit(q):
        go('?city=cheongju&r=f'+str(len(res))+'#fit',4500); T=lambda l:(l.tap if mobile else l.click)()
        g.fill('#fit-max','30000'); T(g.locator('#fit-next')); T(g.locator('[data-name=fam] [data-v=couple]')); g.fill('#fit-work-q',q); T(g.locator('#fit-work-find')); g.wait_for_timeout(3000); m=g.inner_text('#fit-work-msg'); T(g.locator('#fit-next')); T(g.locator('#fit-skip')); g.wait_for_timeout(1800)
        return m+' → '+' / '.join(x.replace('\n',' ') for x in g.locator('.fdong .fd-h > div').all_inner_texts())
    step('추천: 직장 충주시청', lambda: fit('충주시청')); shot('fit_cj'); step('추천: 직장 청주시청', lambda: fit('청주시청')); shot('fit_cc')
    go('?r=nr#near',4000); g.fill('#nr-q','청주시청'); g.press('#nr-q','Enter'); g.wait_for_timeout(5000)
    step('생활권 지도', lambda: g.evaluate("()=>{const e=document.getElementById('nr-map');e.scrollIntoView({block:'center'});return [...e.querySelectorAll('img')].filter(i=>i.naturalWidth>0).length+'장'}")); g.wait_for_timeout(1500); shot('nrmap')
    go('?r=c&city=chungju#map',8000); shot('map_cj')
    # 위치 수정(2026-12-31): 충주 노후도 지도 점, 문화동·탑동 분석, 추천 단지 지도
    for ct in('chungju','cheongju'):
        go('?city='+ct+'&r=ag'+ct+'#aging',9000); g.evaluate("()=>{const e=document.querySelector('.agmap');if(e)e.scrollIntoView({block:'center'})}"); g.wait_for_timeout(2500)
        step('노후도 지도 점 '+ct, lambda: g.evaluate("()=>{const m=document.getElementById('ag-map');const t=[...m.querySelectorAll('button,.agdot,[data-agp]')].length;const s=document.getElementById('agmsg');return t+'개 / 안내: '+(s&&s.offsetParent?s.innerText:'없음')}")); shot('aging_'+ct)
    for nm in('문화동','탑동'):
        go('?city=cheongju&r=rp#report/'+nm,5000); step('분석 '+nm, lambda: g.inner_text('#rp-body')[:160].replace('\n',' ')); shot('rp_'+nm)
    go('?city=cheongju&r=rb#redev',9000); step('재개발 구역 표시', lambda: str(g.locator('.rbpin').count())+'개'); shot('redev')
    step('재개발 가림', lambda: g.evaluate("()=>{const r=document.getElementById('mapcv').getBoundingClientRect();const n=[...document.querySelectorAll('.rbpin')].filter(p=>{const q=p.getBoundingClientRect();return q.x>=r.x-2&&q.right<=r.right+2&&q.y>=r.y&&q.bottom<=r.bottom}).length;return '지도 안 '+n+'개'}"))
    def grp():
        if g.locator('.rbpin.grp').count()==0: return '묶음 없음'
        l=g.locator('.rbpin.grp').first; (l.tap if mobile else l.click)(); g.wait_for_timeout(2500); return '묶음 누른 뒤 '+str(g.locator('.rbpin').count())+'개'
    step('묶음 누르면 확대', grp); shot('redev_zoom')
    def one():
        l=g.locator('.rbpin:not(.grp)'); 
        for i in range(l.count()):
            try:
                (l.nth(i).tap if mobile else l.nth(i).click)(timeout=2500); g.wait_for_timeout(700)
                s=g.locator('.rbt'); 
                if s.count(): return g.locator('#sheet').inner_text()[:40]
            except Exception: pass
        return False
    step('구역 누르기', one); shot('redev_pin')
    g.evaluate('localStorage.clear()'); go('?city=cheongju&r=m2#map',9000)
    for _ in range(3): g.click('#mz-in'); g.wait_for_timeout(900)
    g.wait_for_timeout(1500); shot('map_zoom')
    def pin():
        r=g.evaluate("()=>{const r=document.getElementById('mapcv').getBoundingClientRect();return [r.x,r.y,r.width,r.height]}")
        for a in range(3,17):
            for b in range(4,17):
                x=r[0]+r[2]*a/20; y=r[1]+r[3]*b/20
                (g.touchscreen.tap if mobile else g.mouse.click)(x,y); g.wait_for_timeout(60)
                if g.evaluate("location.hash.startsWith('#p=')||document.body.classList.contains('sheet-open')"): return g.evaluate("document.querySelector('.sheet').innerText.slice(0,60)")
        return False
    step('점 누르기', pin); g.wait_for_timeout(1200); shot('map_pin')
    res.append([name,'오류 없음',not errs,errs]); res.append([name,'카카오 응답(정상/실패)',tiles[1]==0,tiles]); print(errs,tiles)
    b.close()
with sync_playwright() as p:
    run(p,'m',390,844,True); run(p,'pc',1440,900,False)
json.dump(res,open('maptest/out/result.json','w'),ensure_ascii=False,indent=1)
# 3차
