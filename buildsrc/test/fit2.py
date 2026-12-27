# 맞춤추천 두 도시: 어느 도시로 들어와도 같은 결과인지, 예산 안 단지인지
from lib import *
import fitreg, copy, re
bad=[]; n=0; mix=0; kinds={'청주':0,'충주':0}
base=json.load(open('fit_before.json'))
key=lambda r,off=0:[(x.get('u'),[re.sub(r'^\d+',lambda m:str((int(m.group())+off)),a) for a in x.get('apts',[])],x.get('good'),x.get('bad'),x.get('none')) for x in r]
U={x['n']:c for c,f in(('청주','fit.json'),('충주','chungju/fit.json')) for x in json.load(open('/home/claude/redesign/'+f))['units']}
with sync_playwright() as p:
    b,c,pg,errs=ctx(p,390,844)
    def run(C,enter,scope):
        global n
        n+=1; pg.goto(f'http://localhost:8102/?city={enter}&t={n}#fit'); pg.wait_for_timeout(450)
        D=dict(C,scope=scope); r=pg.evaluate(fitreg.JS,D); pg.wait_for_timeout(50); return r
    for i,C in enumerate(fitreg.cases()):
        A=run(C,'cheongju','all'); B=run(C,'chungju','all')
        ua=[x.get('u',x.get('none')) for x in A]; ub=[x.get('u',x.get('none')) for x in B]
        if ua!=ub or [[a.split('|')[1] for a in x.get('apts',[])] for x in A]!=[[a.split('|')[1] for a in x.get('apts',[])] for x in B]: bad.append((i,'들어온 도시에 따라 다름',ua,ub))
        cs={U.get(u) for u in ua if u in U}; mix+=len(cs)==2
        for u in ua:
            if u in U: kinds[U[u]]+=1
        o='chungju' if C['city']=='cheongju' else 'cheongju'; X=run(C,o,'청주' if C['city']=='cheongju' else '충주')
        ux=[x.get('u',x.get('none')) for x in X]; u0=[x.get('u',x.get('none')) for x in base[i]]
        if ux!=u0: bad.append((i,'다른 도시에서 들어와 한 도시만 고름',ux,u0))
    print('조건 40 × 3, 문제',len(bad),bad[:4],'/ 두 도시가 섞인 결과',mix,kinds,errs[:3]); b.close()
