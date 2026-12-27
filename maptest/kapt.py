import os,json,urllib.request,urllib.parse,time
k=os.environ['DATA_GO_KR_KEY'].strip(); out={}
codes=json.load(open('maptest/probe/codes.json'))
for p in ("AptBasisInfoServiceV6/getAphusBassInfoV6","AptBasisInfoServiceV5/getAphusBassInfoV5","AptBasisInfoServiceV4/getAphusBassInfoV4"):
    for c in codes:
        for i in range(3):
            try:
                with urllib.request.urlopen("https://apis.data.go.kr/1613000/"+p+"?"+urllib.parse.urlencode({'kaptCode':c,'serviceKey':k,'type':'json'}),timeout=30) as r: t=r.read().decode('utf-8','replace')
                try: out.setdefault(p,{})[c]=json.loads(t).get('response',{}).get('body')
                except ValueError: out.setdefault(p,{})[c]=t[:160].replace(k,'***')
                break
            except Exception as e: out.setdefault(p,{})[c]=type(e).__name__+' '+str(getattr(e,'code','')); time.sleep(4)
json.dump(out,open('maptest/probe/kapt.json','w'),ensure_ascii=False,indent=1)
