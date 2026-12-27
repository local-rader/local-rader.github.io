# 추천 단계·결과·단지 상세·도심 확대·AI 답·재개발 상세의 넘침과 누름 크기
from lib import *
import fitreg, re
src=open('matrix.py',encoding='utf-8').read(); exec(src[src.index("CK='''"):src.index('with sync_playwright')])
bad=0;n=0;small={}
with sync_playwright() as p:
    for w,h,m in [(320,568,1),(360,800,1),(390,844,1),(430,932,1),(768,1024,1),(1440,900,0)]:
        b,c,g,errs=ctx(p,w,h,bool(m)); U='http://localhost:8102/?city=cheongju'
        def ck(t):
            global bad,n; r=g.evaluate(CK); n+=1
            if r['ox']>0 or r['out']: bad+=1; print(w,t,r)
            if w==390: small.update(g.evaluate(TT))
        go=lambda s,t=900:(g.goto('about:blank'),g.goto(U+'#'+s),g.wait_for_timeout(t))
        go('fit'); g.click('#fit-more summary'); ck('1단계'); g.fill('#fit-max','30000'); g.dispatch_event('#fit-max','input'); g.click('#fit-next'); g.wait_for_timeout(150); ck('2단계'); g.click('[data-name=fam] [data-v=elem]'); g.click('[data-name=nowork] button'); g.click('#fit-next'); g.wait_for_timeout(150); ck('3단계'); g.click('#fit-next'); g.wait_for_timeout(150); ck('4단계'); g.click('#fit-go'); g.wait_for_timeout(700)
        g.evaluate("document.querySelectorAll('#fit-out details').forEach(d=>d.open=true)"); ck('결과(모두 펼침)'); g.evaluate("document.querySelector('[data-aptgo]').click()"); g.wait_for_timeout(400); g.evaluate("document.querySelector('.ap-more').open=true"); ck('단지 상세')
        go('score'); ck('전체 두 도시'); g.click('[data-scc="충주"]'); g.wait_for_timeout(200); ck('충주만'); g.click('[data-scc="청주"]'); g.click('#sc-core'); g.wait_for_timeout(200); ck('도심'); 
        go('ask'); g.locator('#chat-chips .ghost').click()
        for i in range(9): g.locator('#chat-chips button').nth(i).click(); g.wait_for_timeout(60)
        g.fill('#chat-q','가경동이랑 복대동 살기 어디가 좋아?'); g.click('#chat-send'); g.wait_for_timeout(500); ck('AI 답변들')
        g.evaluate("localStorage.setItem('dr:favp',JSON.stringify(['율량동','가경동','오창읍']))"); go('fav',1200); g.evaluate("document.querySelectorAll('#fv-body details').forEach(d=>d.open=true)"); ck('관심(펼침)')
        go('redev',1500); g.evaluate("document.querySelector('#rb-list [data-rb]').click()"); g.wait_for_timeout(300); ck('재개발 상세')
        if errs: print(w,'오류',errs[:3])
        b.close()
print('검사',n,'문제',bad); print('40px 미만',small)
