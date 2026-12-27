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
        g.goto('https://turnoko.kr/'+hs); g.wait_for_timeout(t)
    for k,hs in [('home',''),('score','#score'),('map','#map'),('near','#near/가경동'),('report','#report/가경동'),('fit','#fit')]:
        go('?r='+k+hs,7000)
        step(k+' SDK', lambda: g.evaluate("!!(window.kakao&&kakao.maps&&kakao.maps.Map)"))
        step(k+' 화면', lambda: g.evaluate("""()=>{const v=[...document.querySelectorAll('img')].filter(i=>/daumcdn|kakaocdn|map\\d?\\./.test(i.src)&&i.offsetParent&&i.complete&&i.naturalWidth>0);const r=document.querySelector('.scr.on,.screen.on,[data-scr].on');return '지도 그림 '+v.length+'장, 가로 넘침 '+(document.documentElement.scrollWidth-innerWidth)}"""))
        shot(k)
    go('?r=m2#map',7000)
    step('확대', lambda:(g.evaluate("()=>{const b=[...document.querySelectorAll('button')].find(b=>b.offsetParent&&/확대/.test(b.getAttribute('aria-label')||b.title||b.textContent));if(!b)throw 'no 확대';b.click();b.click();return 1}"),g.wait_for_timeout(3000),shot('map_zoom'),True)[-1])
    res.append([name,'오류 없음',not errs,errs]); res.append([name,'카카오 응답(정상/실패)',tiles[1]==0,tiles]); print(errs,tiles)
    b.close()
with sync_playwright() as p:
    run(p,'m',390,844,True); run(p,'pc',1440,900,False)
json.dump(res,open('maptest/out/result.json','w'),ensure_ascii=False,indent=1)
