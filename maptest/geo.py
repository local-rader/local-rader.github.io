import http.server, ssl, threading, json
from playwright.sync_api import sync_playwright
A=json.load(open('maptest/probe/addr.json',encoding='utf-8'))
open('g.html','w').write('<div id=m style="width:300px;height:300px"></div>')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',443),H); c=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain('/tmp/c.pem','/tmp/k.pem'); s.socket=c.wrap_socket(s.socket,server_side=True)
threading.Thread(target=s.serve_forever,daemon=True).start()
import re
key=re.search(r'kakaoJsKey:\s*"([^"]+)"',open('config.js').read()).group(1)
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',args=['--host-resolver-rules=MAP turnoko.kr 127.0.0.1','--ignore-certificate-errors'])
    g=b.new_page(ignore_https_errors=True); g.goto('https://turnoko.kr/g.html')
    r=g.evaluate("""async([k,A])=>{await new Promise((o,x)=>{const s=document.createElement('script');s.src='https://dapi.kakao.com/v2/maps/sdk.js?appkey='+k+'&libraries=services&autoload=false';s.onload=()=>kakao.maps.load(o);s.onerror=x;document.head.append(s)});
      const G=new kakao.maps.services.Geocoder(),R={};for(const a of A){R[a]=await new Promise(o=>G.addressSearch(a,(d,s)=>o(s==='OK'?d.slice(0,2).map(x=>[+x.y,+x.x,x.address_name,x.address_type]):s)))}return R}""",[key,A])
    json.dump(r,open('maptest/probe/geo.json','w'),ensure_ascii=False,indent=1); b.close()
