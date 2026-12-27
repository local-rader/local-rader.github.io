import json, os, time
from playwright.sync_api import sync_playwright
U='https://turnoko.kr/'; os.makedirs('prodcheck/out',exist_ok=True); R=[]
with sync_playwright() as p:
    for eng in ('webkit','chromium'):
        b=getattr(p,eng).launch(**({'channel':'chrome'} if eng=='chromium' else {}))
        for case in ('청주에서 청주시청','청주에서 청주시청','충주에서 충주시청','홈에서 충주시청','홈에서 충주시청','홈에서 충주시청'):
            c=b.new_context(**p.devices['iPhone 13' if eng=='webkit' else 'Pixel 7'],locale='ko-KR'); c.route('**/*',lambda r:r.abort() if r.request.method=='POST' else r.continue_()); g=c.new_page(); errs=[]; bad=[]; n=[0]
            g.on('pageerror',lambda e:errs.append(str(e)[:200])); g.on('requestfailed',lambda r:bad.append([r.url[:90],str(r.failure)[:60]]) if r.method!='POST' else None); g.on('response',lambda r:n.__setitem__(0,n[0]+('dapi.kakao' in r.url)))
            w,q=case.split('에서 ')
            if w=='홈':
                g.goto(U+'?city=cheongju#home'); g.wait_for_timeout(3500); g.fill('#home-q',q); g.wait_for_timeout(1500); g.locator('#home-sug button',has_text='주변 생활').tap()
            else:
                g.goto(U+'?city='+('chungju' if w=='충주' else 'cheongju')+'#near'); g.wait_for_timeout(3500); g.fill('#nr-q',q); g.press('#nr-q','Enter')
            t=time.time(); ok=None
            while time.time()-t<40:
                g.wait_for_timeout(500)
                try:
                    if g.locator('#nr-map').count(): ok=round(time.time()-t,1); break
                except Exception: pass
            R.append([eng,case,'걸린 초',ok,g.inner_text('#nr-out')[:60].replace('\n',' '),'카카오 응답',n[0],errs,bad[:4]]); print(R[-1]); c.close()
        b.close()
json.dump(R,open('prodcheck/out/near.json','w'),ensure_ascii=False,indent=1)
