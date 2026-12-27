import json, os, re, subprocess, time, sys
from playwright.sync_api import sync_playwright
STUB=open('/home/claude/rd/kakao_stub.js').read()
def ctx(p, w, h, mobile=True, stub=True, scale=1, dark=False, log=None):
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox','--no-proxy-server'])
    c=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile,device_scale_factor=scale,locale='ko-KR',color_scheme='dark' if dark else 'light')
    def route(r):
        u=r.request.url
        if u.startswith('http://localhost') or u.startswith('http://127.0.0.1'): return r.continue_()
        if 'dapi.kakao.com' in u and stub: return r.fulfill(status=200,content_type='application/javascript',body=STUB)
        if '/quota' in u: return r.fulfill(status=200,content_type='application/json',headers={'access-control-allow-origin':'*'},body=json.dumps({'limit':5,'used':1,'remaining':4,'per':'week'}))
        if u.endswith('/ask'):
            if r.request.method=='OPTIONS': return r.fulfill(status=204,headers={'access-control-allow-origin':'*','access-control-allow-headers':'*'})
            if log is not None: log.append(('ask',r.request.post_data))
            return r.fulfill(status=200,content_type='application/json',headers={'access-control-allow-origin':'*'},body=json.dumps({'answer':'(시험 응답) **가경동**이 교육 점수가 더 높아요.\n\n가경동 94점, 복대동 81점이에요.','remaining':3,'limit':5,'per':'week','asof':'2026-12-01'}))
        if log is not None and r.request.method=='POST': log.append(('post',u,r.request.post_data))
        return r.abort()
    c.route('**/*',route)
    pg=c.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)[:300]))
    pg.on('console',lambda m:errs.append('console:'+m.text[:200]) if m.type=='error' and 'net::' not in m.text and 'Failed to load' not in m.text else None)
    return b,c,pg,errs
