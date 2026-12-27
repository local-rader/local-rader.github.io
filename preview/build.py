# 미리보기 묶음: 화면이 실제로 부르는 파일만 dist에 담는다 (운영 사이트와 별개, 검색 제외)
import re, os, shutil, glob
D='preview/dist'; shutil.rmtree(D,ignore_errors=True); os.makedirs(D)
t=open('index.html',encoding='utf-8').read()
names=set(re.findall(r'([\w-]+\.(?:json|js))',t))|{'privacy.html'}
n=0
for base in ('','chungju/'):
    for f in names:
        p=base+f
        if os.path.exists(p) and os.path.getsize(p)<24e6:
            os.makedirs(os.path.dirname(f'{D}/{p}') or D,exist_ok=True); shutil.copy(p,f'{D}/{p}'); n+=1
for d in ('동네','brand'): shutil.copytree(d,f'{D}/{d}')
for f in ('favicon.ico','favicon.svg'):
    if os.path.exists(f): shutil.copy(f,D)
bar='<div style="position:fixed;left:50%;top:0;transform:translateX(-50%);z-index:99;background:#142C49;color:#fff;font:600 11px/1 sans-serif;padding:4px 10px;border-radius:0 0 8px 8px;pointer-events:none;opacity:.85">미리보기 · 운영 사이트 아님</div>'
t=t.replace('<head>','<head>\n<meta name="robots" content="noindex,nofollow">',1).replace('</body>',bar+'</body>',1); assert 'noindex' in t and '미리보기 · 운영' in t
open(D+'/index.html','w',encoding='utf-8').write(t)
open(D+'/_headers','w').write('/*\n  X-Robots-Tag: noindex, nofollow\n  Cache-Control: no-cache\n'); open(D+'/robots.txt','w').write('User-agent: *\nDisallow: /\n')
print(n,sorted(names)); print(sum(os.path.getsize(p) for p in glob.glob(D+'/**',recursive=True) if os.path.isfile(p))//1024,'KB')
