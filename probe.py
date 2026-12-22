"""예전 주소와 새 주소 비교 → probe.json (키는 저장하지 않음)"""
import json, os, sys, time, urllib.parse, urllib.request, urllib.error
from nd_common import KEY, mask, items_of, total_of
OLD="https://apis.data.go.kr/1741000/general_restaurants/info"; NEW="https://apis.data.go.kr/1741000/general_restaurants_v2/info_v2"
C={"청주":("5710000","충청북도 청주시"),"충주":("4390000","충청북도 충주시")}
def call(url,cond,rows=100,page=1):
    q={"serviceKey":KEY,"pageNo":page,"numOfRows":rows,"returnType":"json",**cond}
    r={}
    for i in range(3):
        t=time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url+"?"+urllib.parse.urlencode(q),headers={"User-Agent":"turnoko-data"}),timeout=40) as x: r={"code":x.status,"body":x.read().decode("utf-8","replace")}
        except urllib.error.HTTPError as e: r={"code":e.code,"body":e.read().decode("utf-8","replace")}
        except Exception as e: r={"code":None,"body":mask(str(e))[:200]}
        r["sec"]=round(time.time()-t,1)
        if r["code"] and r["code"]<500: break
        time.sleep(3)
    return r
out={}
def one(name,url,cond,**k):
    r=call(url,cond,**k); d={"code":r["code"],"sec":r["sec"]}; its=[]
    try: o=json.loads(r["body"]); its=items_of(o); d["total"]=total_of(o); d["n"]=len(its)
    except ValueError: o=None
    if not its: d["body"]=mask(r["body"])[:300]
    out[name]=d; print(name,d,flush=True); return its
cd="cond[OPN_ATMY_GRP_CD::EQ]"; rd="cond[ROAD_NM_ADDR::LIKE]"
one("점검: 예전 주소",OLD,{rd:"충청북도 충주시"},rows=1)
one("점검: 다른 행안부 자료(도로명 인구)","https://apis.data.go.kr/1741000/rnPpltnHhStus/selectRnPpltnHhStus",{"roadNmCd":"431130000000","srchFrYm":"202610","srchToYm":"202610","type":"JSON"},rows=1)
one("점검: 새 주소",NEW,{cd:"4390000"},rows=1)
if all(v["code"] is None for v in out.values()): json.dump(out,open("probe.json","w"),ensure_ascii=False,indent=1); sys.exit(3)
for c,(code,addr) in C.items():
    n=one(c+" 새 주소 코드+도로명",NEW,{cd:code,rd:addr})
    one(c+" 새 주소 코드만",NEW,{cd:code})
    o=one(c+" 예전 주소 도로명",OLD,{rd:addr})
    a={i.get("MNG_NO"):i for i in o}; b={i.get("MNG_NO"):i for i in n}; both=set(a)&set(b)
    diff={}
    for k in both:
        for f in set(a[k])|set(b[k]):
            if a[k].get(f)!=b[k].get(f): diff[f]=diff.get(f,0)+1
    out[c+" 첫쪽 비교"]={"예전":len(a),"새":len(b),"겹침":len(both),"값이 다른 칸":diff,"예전 칸":sorted({f for i in o for f in i}),"새 칸":sorted({f for i in n for f in i})}
    print(c,out[c+" 첫쪽 비교"],flush=True)
one("새 주소 코드 없음",NEW,{},rows=1)
s=json.dumps(out,ensure_ascii=False,indent=1); assert KEY not in s; open("probe.json","w").write(s)
if not out["청주 새 주소 코드+도로명"].get("total"): sys.exit(3)
