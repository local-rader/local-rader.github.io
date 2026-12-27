import json
a=json.load(open('fit_before.json')); b=json.load(open('fit_after.json')); bad=0; n=0
import re
N=lambda x:re.sub(r'(청주|충주) 안에서 생활','청주·충주 84곳 안에서 생활',x).replace('오송역(KTX)이','KTX역이').replace('오송역(KTX) 약','가까운 KTX역 약').strip()   # 일부러 고친 두 문구
f=lambda L:[N(x) for x in L if '직장까지' not in x]
for i,(x,y) in enumerate(zip(a,b)):
    if len(x)!=len(y): bad+=1; print(i,'개수 다름',len(x),len(y)); continue
    for p,q in zip(x,y):
        n+=1
        if 'none' in p or 'none' in q:
            if p!=q: bad+=1; print(i,p,q)
            continue
        for k in('u','apts','nr'):
            if p[k]!=q[k]: bad+=1; print(i,k,p[k],q[k])
        for k in('good','bad','facts'):
            if f(p[k])!=f(q[k]): bad+=1; print(i,k,f(p[k])[:3],f(q[k])[:3])
print('조건',len(a),'동네 결과',n,'다른 곳',bad)
