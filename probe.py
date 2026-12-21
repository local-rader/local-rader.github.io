import os,urllib.request,urllib.parse,json,time
K=os.environ.get("VWORLD_KEY","").strip(); D=os.environ.get("VWORLD_DOMAIN","").strip() or "https://local-rader.github.io"
def t(name,url,ref=True):
    try:
        h={"User-Agent":"Mozilla/5.0 turnoko-ep06"}
        if ref: h["Referer"]=D
        with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=30) as r:
            b=r.read(400).decode("utf-8","replace")
        print(name,"OK",b.replace(K,"***")[:250]); OKS.append(name)
    except Exception as e: print(name,"FAIL",str(e).replace(K,"***")[:150])
bb="BOX(127.45,36.62,127.47,36.64)"
base={"service":"data","request":"GetFeature","data":"LT_C_UQ111","key":K,"domain":D,"geomFilter":bb,"size":"5","page":"1","format":"json","crs":"EPSG:4326"}
OKS=[]
for i in range(1):
    t(f"[{i}] data https", "https://api.vworld.kr/req/data?"+urllib.parse.urlencode(base))
    t(f"[{i}] data http", "http://api.vworld.kr/req/data?"+urllib.parse.urlencode(base))
    t(f"[{i}] address", "https://api.vworld.kr/req/address?"+urllib.parse.urlencode({"service":"address","request":"getcoord","type":"road","address":"충청북도 청주시 상당구 상당로 155","key":K,"format":"json"}))
    t(f"[{i}] parcel", "https://api.vworld.kr/req/data?"+urllib.parse.urlencode({**base,"data":"LP_PA_CBND_BUBUN","geomFilter":"POINT(127.4890 36.6424)"}))
    t(f"[{i}] wfs", "https://api.vworld.kr/req/wfs?"+urllib.parse.urlencode({"key":K,"domain":D,"SERVICE":"WFS","version":"1.1.0","request":"GetFeature","TYPENAME":"lt_c_uq111","BBOX":"36.62,127.45,36.64,127.47","SRSNAME":"EPSG:4326","maxFeatures":"3","output":"application/json"}))
    t(f"[{i}] root", "https://www.vworld.kr/",False)
    time.sleep(10)

import sys
if not any("data https" in n for n in OKS):
    print("브이월드 데이터 API 응답 없음 → 수집 건너뜀"); sys.exit(3)
