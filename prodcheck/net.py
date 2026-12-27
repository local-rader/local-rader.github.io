import json, os, re, time, urllib.request, subprocess
from playwright.sync_api import sync_playwright
R=[]; os.makedirs('prodcheck/out',exist_ok=True)
k=re.search(r"kakaoJsKey['\"]?\s*:\s*['\"]([^'\"]+)",urllib.request.urlopen('https://turnoko.kr/config.js',timeout=20).read().decode()).group(1)
def sdk():
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request('https://dapi.kakao.com/v2/maps/sdk.js?appkey='+k+'&autoload=false&libraries=services',headers={'Referer':'https://turnoko.kr/','User-Agent':'Mozilla/5.0'}),timeout=25); return [r.status,len(r.read()),round(time.time()-t,1)]
    except Exception as e: return [str(e)[:80],round(time.time()-t,1)]
for i in range(4): R.append(['SDK 주소 직접',i,sdk()]); time.sleep(3)
with sync_playwright() as p:
    for eng in ('chromium','webkit'):
        b=getattr(p,eng).launch(**({'channel':'chrome'} if eng=='chromium' else {}))
        for w,q in (('cheongju','청주시청'),('chungju','충주시청'),('home','충주시청'),('home','충주시청')):
            c=b.new_context(**p.devices['iPhone 13' if eng=='webkit' else 'Pixel 7'],locale='ko-KR'); c.route('**/*',lambda r:r.abort() if r.request.method=='POST' else r.continue_()); g=c.new_page(); errs=[]; L=[]; F=[]
            g.on('pageerror',lambda e:errs.append(str(e)[:200])); g.on('request',lambda r:L.append(re.sub(r'\?.*','',r.url)[:60]) if 'kakao' in r.url and 'daumcdn' not in r.url else None); g.on('response',lambda r:F.append(r.status) if 'dapi.kakao' in r.url else None)
            if w=='home': g.goto('https://turnoko.kr/?city=cheongju#home'); g.wait_for_timeout(3500); g.fill('#home-q',q); g.wait_for_timeout(1500); g.locator('#home-sug button',has_text='주변 생활').tap()
            else: g.goto('https://turnoko.kr/?city='+w+'#near'); g.wait_for_timeout(3500); g.fill('#nr-q',q); g.press('#nr-q','Enter')
            t=time.time(); ok=None
            while time.time()-t<30:
                g.wait_for_timeout(500)
                try:
                    if g.locator('#nr-map').count(): ok=round(time.time()-t,1); break
                except Exception: pass
            R.append([eng,w,q,'걸린 초',ok,g.url[-28:],g.inner_text('#nr-out')[:40].replace('\n',' '),'요청',len(L),sorted(set(L))[:6],'응답',{s:F.count(s) for s in set(F)},errs]); print(R[-1]); c.close()
        b.close()
for i in range(2): R.append(['SDK 주소 직접(끝)',i,sdk()])
json.dump(R,open('prodcheck/out/net.json','w'),ensure_ascii=False,indent=1)
