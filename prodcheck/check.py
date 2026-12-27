# 운영 사이트 열어 보기: 읽기만 한다. 통계·AI 질문은 보내지 않는다
import json, os, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright
U='https://turnoko.kr/'; os.makedirs('prodcheck/out',exist_ok=True); R=[]
def ck(*a): R.append(list(a)); print(*a)
for u in ['','privacy.html','redev.json','chungju/fit.json','sitemap.xml','robots.txt','동네/','동네/청주-흥덕구-가경동/','동네/충주-호암동/']:
    try:
        r=urllib.request.urlopen(urllib.request.Request(U+urllib.parse.quote(u)+'?n=1',headers={'User-Agent':'Mozilla/5.0'}),timeout=30); t=r.read(); ck('주소',u or '홈',r.status,len(t),*( ['새 화면' if 'data-scc="all"' in t.decode() else '옛 화면', '검색 막힘' if 'noindex' in t.decode()[:6000] else '검색 허용'] if u=='' else []))
    except Exception as e: ck('주소',u,'실패',str(e)[:120])
with sync_playwright() as p:
    for eng,dev in (('webkit','iPhone 13'),('chromium','Pixel 7'),('chromium',None)):
        n=eng+('' if dev else '_pc'); b=getattr(p,eng).launch(**({'channel':'chrome'} if eng=='chromium' else {})); c=b.new_context(**(p.devices[dev] if dev else {'viewport':{'width':1440,'height':900}}),locale='ko-KR')
        c.route('**/*',lambda r:r.abort() if r.request.method=='POST' else r.continue_()); g=c.new_page(); errs=[]; bad=[]; g.on('pageerror',lambda e:errs.append(str(e)[:200])); g.on('response',lambda r:bad.append([r.status,r.url[:120]]) if r.status>=400 else None)
        T=lambda s:(g.locator(s).first.tap if dev else g.locator(s).first.click)()
        shot=lambda k:g.screenshot(path=f'prodcheck/out/{n}_{k}.jpg',type='jpeg',quality=75)
        def go(h,t=3000): g.goto(U+'?city=cheongju&x='+str(len(R))+'#'+h); g.wait_for_timeout(t)
        for h in ['home','score','fit','fav','ask','brief','report/가경동','compare/율량동,호암동','map','redev']:
            go(h,8000 if h in('map','redev') else 3500); ck(n,h,g.evaluate("[document.documentElement.scrollWidth-innerWidth,document.querySelector('main').innerText.trim().length,[...document.querySelectorAll('#mapcv img')].filter(i=>i.naturalWidth>0).length,document.querySelectorAll('.rbpin').length]")); shot(h.split('/')[0])
            if h=='ask': ck(n,'AI 횟수',g.inner_text('#chat-quota')[:80])
        go('home',4000); ck(n,'홈 도시 단추',g.locator('.appbar .regionbtn').count(),'(0이어야 함)'); g.fill('#home-q','세영더'); g.wait_for_timeout(2500); ck(n,'충주 단지 검색',g.inner_text('#home-sug')[:60].replace('\n',' '))
        g.fill('#home-q','충주시청'); g.wait_for_timeout(1500); (lambda l:(l.tap if dev else l.click)())(g.locator('#home-sug button',has_text='주변 생활')); g.wait_for_timeout(9000); ck(n,'충주 주소 찾기',g.url[-28:],g.inner_text('#nr-out')[:50].replace('\n',' '))
        go('home'); g.fill('#home-q','연수동 1'); g.wait_for_timeout(1500); (lambda l:(l.tap if dev else l.click)())(g.locator('#home-sug button',has_text='개발지도에서')); g.wait_for_timeout(9000); ck(n,'충주 지번 찾기',g.url[-28:],g.inner_text('#vt-list'))
        go('score'); q=[]
        for k in('all','청주','충주'): T(f'[data-scc="{k}"]'); g.wait_for_timeout(500); q.append(g.locator('#sc-list li').count())
        ck(n,'점수 전체·청주·충주',q)
        go('fit',4000); g.fill('#fit-max','30000'); T('#fit-next'); T('[data-name=fam] [data-v=couple]'); g.fill('#fit-work-q','충주시청'); T('#fit-work-find'); g.wait_for_timeout(3000); ck(n,'직장 찾기',g.inner_text('#fit-work-msg')); T('#fit-next'); T('#fit-skip'); g.wait_for_timeout(2000); ck(n,'추천',g.locator('.fdong h3').all_inner_texts()); shot('result')
        T('[data-aptgo]'); g.wait_for_timeout(1000); ck(n,'단지 상세',g.locator('.ap-near li').count())
        ck(n,'오류',errs,'4xx',bad); b.close()
json.dump(R,open('prodcheck/out/result.json','w'),ensure_ascii=False,indent=1)
