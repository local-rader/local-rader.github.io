from lib import *
V=[(320,568,1),(360,800,1),(375,812,1),(390,844,1),(393,852,1),(412,915,1),(430,932,1),(768,1024,1),(1024,1366,1),(1366,768,0),(1440,900,0),(1920,1080,0),(844,390,1)]
S=['home','score','report/율량동','report/상당구','livable/율량동','compare/가경동,복대동','near/율량동','popu/율량동','apts/율량동','trade/율량동','aging/율량동','brief','supply','stall','flow','stats','quality','map','fit','fav','ask','aptrank','redev']
CK='''()=>{const vw=document.documentElement.clientWidth,out=[];const inScr=e=>{let p=e.parentElement;while(p&&p!==document.body){const s=getComputedStyle(p);if(/(auto|scroll|hidden|clip)/.test(s.overflowX))return true;p=p.parentElement}return false};
 for(const e of document.querySelectorAll('main *, .pagebar *, .appbar *, .bottomnav *')){const r=e.getBoundingClientRect();if(!r.width||!r.height||e.closest('svg')&&e.tagName!=='svg')continue;const cs=getComputedStyle(e);if(cs.visibility==='hidden'||e.closest('.vh'))continue;
  if((r.right>vw+1||r.left<-1)&&!inScr(e)&&!e.closest('.fitban'))out.push('밖:'+e.tagName+'.'+String(e.className.baseVal??e.className).slice(0,30)+' '+Math.round(r.right));
  if(/^(BUTTON|A)$/.test(e.tagName)&&e.scrollWidth>e.clientWidth+2&&cs.overflow!=='visible'&&!e.closest('.hscroll'))out.push('잘림:'+e.textContent.trim().slice(0,20));}
 return {ox:document.documentElement.scrollWidth-vw,out:[...new Set(out)].slice(0,4)}}'''
TT='''()=>{const m={};for(const e of document.querySelectorAll('button,a[href],select,input:not([type=radio]):not([type=checkbox]),summary')){const r=e.getBoundingClientRect();if(!r.width||e.closest('.vh')||e.classList.contains('vh')||r.width<=1)continue;if(e.tagName==='A'&&getComputedStyle(e).display==='inline')continue;const h=Math.min(r.height,r.width);if(h<40){const k=(e.className||e.id||e.tagName)+'';m[k]=Math.round(h)}}return m}'''
with sync_playwright() as p:
    tot=0;badn=0
    for w,h,m in V:
        for city in (['cheongju','chungju'] if w in(320,390,1440) else ['cheongju']):
            b,c,pg,errs=ctx(p,w,h,bool(m)); small={}
            for s in S:
                if city=='chungju': s=s.replace('율량동','호암동').replace('가경동,복대동','성내·충인동,칠금동').replace('/상당구','/충주시')
                pg.goto('about:blank'); pg.goto(f'http://localhost:8102/?city={city}#'+s); pg.wait_for_timeout(650); r=pg.evaluate(CK); tot+=1
                if r['ox']>0 or r['out']: badn+=1; print(f'{w}x{h}',city[:4],s,r)
                if w==390: small.update(pg.evaluate(TT))
            if errs: print(w,city,'오류',errs[:3])
            if small: print('40px 미만 누름 영역',small)
            b.close()
    print('검사',tot,'문제 화면',badn)
