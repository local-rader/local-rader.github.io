import re
DEAD=r'''\.rankcard|\.rc-|\.qbtn|\.hmap|\.citysw|\.favrow|\.favhint|\.favbar|\.grp-ai|\.grp-ex|\.grp-chip|\.grp-head|\.aimini|\.fit-tiles|\.fit-soon|\.fit-rules|\.fit-sub|\.sitenav|\.entry|\.gohome|\.side-brand|\.sheet-brand|\.tapt|\.tapts|\.newsk|\.newsact|\.homefav|\.homenews|\.favstar|\.home-top|\.home-sec|\.home-more|\.home-head|\.page-head|\.place\b|\.appbar|\.brand|\.topnav|\.bottomnav|\.teo|\.fitbeta|\.fmore|\.fstep-h|\.fstep-top|\.fdong|\.fit-bar|\.cmpbar|\.maplegend|\.sizerow|\.viewtoggle|\.filterrow|\.filterbtn|\.stagebar|\.subtabs|\.searchbox|\.chat-|\.msg|\.olk-|\.alertcard|\.racts|\.rhead|\.rp-page|\.placebar|\.lifeblock|\.totop|\.asof|\.stamp|\.screen-pad|\.dc-chip|\.flinks|\.fapts|\.fapt\b|\.fapt-|\.fres|\.fnav|\.fskip|\.fnone|\.apt-sc|body\[data-screen="analysis"\]|\.next|\.next h2|\.cp-pick|\.rstat|\.rmore|\.ar-|\.fgo|\.mapfull|\.sheet-bar|\.fchips|\.fq\b|\.legend i|\.fstep\b|\.qkey|\.kpi\.all'''
def split_rules(css):
    out=[];i=0;n=len(css)
    while i<n:
        m=re.match(r'\s+|/\*.*?\*/',css[i:],re.S)
        if m: out.append(('ws',m.group(0)));i+=m.end();continue
        j=css.index('{',i);d=1;k=j+1
        while d: 
            c=css[k]; d+= 1 if c=='{' else -1 if c=='}' else 0; k+=1
        out.append(('rule',css[i:j].strip(),css[j+1:k-1]));i=k
    return out
def clean(css):
    R=[]
    for r in split_rules(css):
        if r[0]=='ws': 
            if r[1].startswith('/*'): R.append(r[1]+'\n')
            continue
        sel,body=r[1],r[2]
        if sel.startswith('@media') or sel.startswith('@supports') or sel in('html.touch','html:not(.touch)'):
            b=clean(body)
            if b.strip(): R.append(sel+' {\n'+b+'}\n')
            continue
        if sel.startswith(':root'): 
            if '--ag0' in body or '--ag-na' in body or '--lf0' in body or '--po-dn' in body: R.append(sel+' {'+body+'}\n')
            continue
        keep=[s.strip() for s in re.split(r',(?![^(]*\))',sel) if not re.search(r'(^|[\s>+~])('+DEAD+')',s) and not re.match('('+DEAD+')',s.strip())]
        if keep: R.append(', '.join(keep)+' {'+body+'}\n')
    return ''.join(R)
NEW=open('/home/claude/rd/p/new.css',encoding='utf-8').read()
TOK=open('/home/claude/rd/p/tokens.css',encoding='utf-8').read()
def apply(css):
    inner=css[len('<style>'):-len('</style>')]
    c=clean(inner)
    c=re.sub(r'/\* 우리동네 터놓고 디자인 기준.*?\*/\n','',c,flags=re.S)
    return '<style>\n'+TOK+c+NEW+'</style>'
