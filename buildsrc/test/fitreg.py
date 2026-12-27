from lib import *
import random
def cases():
    R=random.Random(20261227); out=[]
    for i in range(40):
        city='cheongju' if i%3 else 'chungju'; mode=R.choice(['sale','jeon','wol'])
        out.append(dict(city=city,mode=mode,max=R.choice([12000,20000,30000,40000,55000]),dep=R.choice([500,1000,3000]),rent=R.choice([40,60,90]),
          band=R.choice(['','','0','1','2','3']),rooms=R.choice(['','','2','3']),fam=R.choice(['solo','couple','baby','elem','teen','senior']),
          work=R.random()<.6,move=R.choice(['car','bus']),maxmin=R.choice(['','','30','45']),pri=R.sample(['school','transit','infra','quiet','newapt','park','parking','change','shops','vital'],R.randint(0,3)),
          age=R.choice(['','','10','20']),size=R.choice(['','','500']),vibe=R.choice(['','busy','calm','young']),avoid=R.sample(['build','stall','old'],R.randint(0,2)),near=R.sample(['big','hospital','lib','culture','sports','market','child','ktx','ic'],R.randint(0,3)),must=R.sample(['park1','elev','trust'],R.choice([0,0,1]))))
    return out
JS='''async (C)=>{
 const W=ms=>new Promise(r=>setTimeout(r,ms)), F=n=>document.querySelector('#fit-form .fchips[data-name="'+n+'"]');
 const pick=(n,v)=>{const b=F(n).querySelector('button[data-v="'+v+'"]'); if(b.getAttribute('aria-pressed')!=='true') b.click();};
 if(F('city')) pick('city',C.scope||(C.city==='chungju'?'충주':'청주')); pick('mode',C.mode); if(C.mode==='wol'){document.getElementById('fit-dep').value=C.dep;document.getElementById('fit-rent').value=C.rent;} else document.getElementById('fit-max').value=C.max;
 for(const k of ['band','rooms','fam','move','maxmin','age','size','vibe']) pick(k,C[k]);
 if(C.work){document.getElementById('fit-work-q').value=C.city==='chungju'?'충주시청':'청원구청';document.getElementById('fit-work-find').click();await W(120);} else pick('nowork','1');
 for(const k of ['pri','avoid','near','must']) for(const v of C[k]) pick(k,v);
 document.getElementById('fit-form').requestSubmit(); await W(250);
 const o=document.getElementById('fit-out');
 return [...o.querySelectorAll('.fdong')].map(d=>{const a=d.querySelector('[data-fitgo=report]');return a?{u:decodeURIComponent(a.getAttribute('href').split('/')[1]),good:[...d.querySelectorAll('ul:not(.bad):not(.ffacts ul) > li')].filter(x=>!x.closest('.ffacts')&&!x.closest('ul.bad')).map(x=>x.textContent),bad:[...d.querySelectorAll('ul.bad li')].map(x=>x.textContent.replace('아쉬운 점: ','')),facts:[...d.querySelectorAll('.ffacts li')].map(x=>x.textContent),apts:[...d.querySelectorAll('[data-apt]')].map(x=>x.dataset.apt+'|'+x.querySelector('.pr').textContent),nr:d.querySelector('.fnr')?d.querySelector('.fnr').textContent:''}:{none:d.querySelector('h3').textContent}});
}'''
def run(port,out):
    res=[]
    with sync_playwright() as p:
        b,c,pg,errs=ctx(p,390,844)
        for C in cases():
            pg.goto(f'http://localhost:{port}/?city={C["city"]}&t={len(res)}#fit'); pg.wait_for_timeout(500)
            res.append(pg.evaluate(JS,C))
        b.close()
    json.dump(res,open(out,'w'),ensure_ascii=False,indent=1); print(out,len(res),sum(len(r) for r in res),'none:',sum(1 for r in res if r and 'none' in r[0]),errs[:3])
if __name__=='__main__': run(int(sys.argv[1]),sys.argv[2])
