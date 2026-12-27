from lib import *
M=[('supply',['#sup-chart','#sup-buckets','#sup-pipe','#sup-method']),('stall',['#st-tiles','#st-list','#st-bars']),('flow',['#fl-sum','#fl-cohort','#fl-year1','#fl-cat','#fl-area']),('stats',['#c-area','#c-cat','#c-year','#facts']),('quality',['#dq-sum','#dq-month','#dq-place']),('aging/P',['#ag-body']),('trade/P',['#tr-body']),('near/P',['#lf-body']),('livable/P',['#lv-body']),('popu/P',['#po-body']),('compare/P',['#cp-table','#cp-cat','#cp-year']),('BRIEF',['#brief-kpis','#brief-facts','#brief-top','#mcards','#top5','#kpis']),('map',['#result','#view-list'])]
def grab(pg,port,city,P,old):
    o={}
    for h,ids in M:
        k=h; h=('home' if old else 'brief') if h=='BRIEF' else h.replace('/P','/'+P if P else '')
        pg.goto('about:blank'); pg.goto(f'http://localhost:{port}/?city={city}#{h}'); pg.wait_for_timeout(1600)
        for i in ids: o[k+i]=' '.join((pg.evaluate("i=>{const e=document.querySelector(i);return e?e.textContent:'없음'}",i) or '').split())
    return o
n=bad=0
with sync_playwright() as p:
    for city,P in (('cheongju',''),('cheongju','율량동'),('cheongju','상당구'),('chungju','호암동')):
        A=[]
        for port in (8101,8102):
            b,c,pg,e=ctx(p,390,844); 
            if P: c.add_init_script("try{const k='dr:v2'+(location.search.includes('chungju')?':chungju':'');if(!localStorage.getItem(k))localStorage.setItem(k,JSON.stringify({place:'%s'}))}catch(e){}"%P)
            A.append(grab(pg,port,city,P,port==8101)); b.close()
        for k in A[0]:
            n+=1
            if A[0][k]!=A[1][k]:
                x,y=A[0][k],A[1][k]; i=next((i for i in range(min(len(x),len(y))) if x[i]!=y[i]),min(len(x),len(y))); bad+=1; print(city,P,k,len(x),len(y),'|',x[max(0,i-30):i+50],'|',y[max(0,i-30):i+50])
print('비교 칸',n,'다른 칸',bad)
