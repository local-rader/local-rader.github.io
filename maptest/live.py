# 미리보기 주소를 아이폰(사파리 엔진)·안드로이드(크롬) 크기로 연다. AI 질문은 보내지 않는다
import json, os
from playwright.sync_api import sync_playwright
U='https://turnoko-preview.turnoko-065f40.workers.dev/'; os.makedirs('maptest/live',exist_ok=True); R=[]
with sync_playwright() as p:
    for eng,dev in (('webkit','iPhone 13'),('chromium','Pixel 7')):
        b=getattr(p,eng).launch(); c=b.new_context(**p.devices[dev],locale='ko-KR'); 
        c.route('**/ask',lambda r:r.abort()); g=c.new_page(); errs=[]; g.on('pageerror',lambda e:errs.append(str(e)[:200]))
        for h in ['home','score','fit','fav','ask','brief','report/가경동','apts','compare/율량동,호암동','map','redev']:
            g.goto(U+'?city=cheongju&x='+str(len(R))+'#'+h); g.wait_for_timeout(5000 if h in('map','redev','home') else 2500)
            R.append([eng,h,g.evaluate("[document.documentElement.scrollWidth-innerWidth,document.querySelector('main').innerText.trim().length,(document.getElementById('mapmsg')||{}).innerText]")])
            g.screenshot(path=f"maptest/live/{eng}_{h.split('/')[0]}.jpg",type='jpeg',quality=75)
        g.goto(U+'?city=cheongju&y=1#score'); g.wait_for_timeout(2500); n=[]
        for k in('all','청주','충주'): g.locator(f'[data-scc="{k}"]').tap(); g.wait_for_timeout(500); n.append(g.locator('#sc-list li').count())
        R.append([eng,'점수 전체·청주·충주',n]); R.append([eng,'메뉴 색',g.evaluate("[...document.querySelectorAll('.bottomnav a')].map(a=>a.dataset.nav+':'+getComputedStyle(a).color+':'+getComputedStyle(a.querySelector('.i')).backgroundColor)")])
        g.goto(U+'?city=cheongju&z=1#fit'); g.wait_for_timeout(2500); g.fill('#fit-max','30000'); g.locator('#fit-next').tap(); g.locator('[data-name=fam] [data-v=couple]').tap(); g.locator('[data-name=nowork] button').tap(); g.locator('#fit-next').tap(); g.locator('[data-name=pri] [data-v=park]').tap(); g.locator('#fit-next').tap(); g.locator('#fit-go').tap(); g.wait_for_timeout(1500)
        R.append([eng,'추천 결과',g.locator('.fdong').count()]); g.screenshot(path=f'maptest/live/{eng}_result.jpg',type='jpeg',quality=75)
        g.locator('[data-aptgo]').first.tap(); g.wait_for_timeout(900); R.append([eng,'단지 상세',g.locator('.ap-near li').count()]); g.screenshot(path=f'maptest/live/{eng}_apt.jpg',type='jpeg',quality=75)
        R.append([eng,'스크립트 오류',errs]); b.close()
json.dump(R,open('maptest/live/result.json','w'),ensure_ascii=False,indent=1)
