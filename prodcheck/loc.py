# 위치 수정 배포 확인 (읽기만)
import json,hashlib,urllib.request,urllib.parse,os
from playwright.sync_api import sync_playwright
H=json.loads('{"index.html": "c44ab57da75a04e560c0be96f8e014924e8e7d22f09d324be7ccb2826fc2e6bb", "livable-score-bj.json": "04f501df2c8ca428c4878d2e1297210568b3d28879a38f01bc87f08452483f0b", "livable-score.json": "bc036124672bc424238e4688805ff5e4fe0c9b7e15dbb06d08ac4c4774d2ba01", "life-all-bj.json": "7908ee60507c35d1d005bbb5f31bec515df9ef51d7e027cbf43ed3e65db2b768", "life-all.json": "348e9bb1968778189b293fcadfd5f0524a6d79083bbf7084fbc70d4cb07402de", "life.json": "c20c820cf2c4cf1b68732a1c87e1111b4a9c8ba13b170d6b84791b1b4dc7edaa", "fit.json": "f24ef6c53f10c5a57925c0e2d3eff9420a8dd273781490916d0f83ab635793e6", "chungju/fit.json": "88c852657d024735997559af7bc81ad37382f40e58637312b0c2820ea7988268", "aging.json": "b3ec79955ace11404b55a77f2cb796012f52a37325a2630b1c47aa5692aa67ad", "chungju/aging.json": "30ec821e639015271546597438403d1bc699dc1fd2b7d2f0c90d136527980920", "동네/summary.json": "9e389efbe2f139dbd8d935d6da23c9b0feedcd53d727a5401b0f0149c6fb6239", "동네/places.json": "5da6345ca42ebe610c0dcc2e665a6998c4a5147e34524c24f754581211a9e5bf", "sitemap.xml": "c335bd03f4756f9c2487a59de7f4a7ea0c8ac030dba747e1cb47171b3f582e55"}'); U='https://turnoko.kr/'; R=[]; os.makedirs('prodcheck/out',exist_ok=True)
def ck(*a): R.append(list(a)); print(*a,flush=True)
for f,h in H.items():
    t=urllib.request.urlopen(urllib.request.Request(U+urllib.parse.quote(f)+'?v=loc1',headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read(); ck('파일',f,'같음' if hashlib.sha256(t).hexdigest()==h else '다름',len(t))
with sync_playwright() as p:
    for eng,dev in (('webkit','iPhone 13'),('chromium',None)):
        b=getattr(p,eng).launch(**({'channel':'chrome'} if eng=='chromium' else {})); c=b.new_context(**(p.devices[dev] if dev else {'viewport':{'width':1440,'height':900}}),locale='ko-KR'); c.route('**/*',lambda r:r.abort() if r.request.method=='POST' else r.continue_()); g=c.new_page(); errs=[]; g.on('pageerror',lambda e:errs.append(str(e)[:200])); n=eng
        for nm in ('문화동','죽림동','강서동'):
            g.goto(U+'?city=cheongju&x='+str(len(R))+'#report/'+nm); g.wait_for_timeout(4000); ck(n,nm,g.inner_text('#rp-body')[:70].replace('\n',' '))
        for ct in('chungju','cheongju'):
            g.goto(U+'?city='+ct+'&x='+str(len(R))+'#aging'); g.wait_for_timeout(9000); ck(n,'노후도 점 '+ct,g.locator('#ag-map .agdot').count())
        g.screenshot(path='prodcheck/out/loc_'+n+'.jpg',type='jpeg',quality=70); ck(n,'오류',errs); b.close()
json.dump(R,open('prodcheck/out/loc.json','w'),ensure_ascii=False,indent=1)
