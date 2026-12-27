# 청주·충주 함께 보기 점검 + 화면 저장
from lib import *
R=[]; OUT='/home/claude/rd/v32'; os.makedirs(OUT,exist_ok=True)
def ck(n,ok,note=''): R.append((n,bool(ok),note)); print('OK ' if ok else 'XX ',n,note)
with sync_playwright() as p:
    b,c,pg,errs=ctx(p,390,844,True,scale=2); U='http://localhost:8102/?city=cheongju'; T=lambda s:pg.locator(s).first.inner_text().replace('\n',' ')
    s=lambda n,full=False: pg.screenshot(path=f'{OUT}/{n}.jpg',type='jpeg',quality=82,full_page=full)
    def go(h,u=U,w=1200): pg.goto('about:blank'); pg.goto(u+'#'+h); pg.wait_for_timeout(w)
    tint=lambda: pg.evaluate("[...document.querySelectorAll('.bottomnav a')].map(a=>[a.dataset.nav,a.getAttribute('aria-current')||'',getComputedStyle(a).color,getComputedStyle(a.querySelector('.i')).backgroundColor,getComputedStyle(a.querySelector('.i')).color])")
    for scr in ('home','score','fit','ask','fav'):
        go(scr); N=tint(); on=[x for x in N if x[1]=='page']; off=[x for x in N if x[1]!='page']
        ck('메뉴 색: '+scr,len(on)==1 and on[0][0]==scr and len({tuple(x[2:]) for x in off})==1 and on[0][2]!=off[0][2] and off[0][3]=='rgba(0, 0, 0, 0)')
    go('home',w=1800); s('home'); s('homeF',True); ck('홈: 두 도시 지도·상위',pg.locator('#hmsvg .units path').count()==134,T('#hm-top')); ck('홈: 분야별 순위에 도시 표시','청주' in T('#ax-rank') or '충주' in T('#ax-rank'),T('#ax-rank')[:80])
    pg.locator('#home-news').scroll_into_view_if_needed(); pg.wait_for_timeout(2500); ck('홈: 새 소식 두 도시',{'청주','충주'}<=set(pg.locator('#news-l em').all_inner_texts()),T('#news-meta')); s('news')
    go('score'); s('score_all'); ck('점수지도 기본 전체',pg.get_attribute('[data-scc=all]','aria-pressed')=='true' and pg.locator('#scsvg .units path').count()==134)
    for k,n in (('청주',95),('충주',39)):
        pg.click(f'[data-scc="{k}"]'); pg.wait_for_timeout(250); ck(k+'만 지도',pg.locator('#scsvg .units path').count()==n); s('score_'+{'청주':'cj','충주':'ch'}[k])
    pg.click('[data-scc=all]'); pg.click('[data-scv=list]'); pg.wait_for_timeout(200); s('list_all'); ck('전체 순위 84',pg.locator('#sc-list li').count()==84)
    pg.locator('#sc-list button',has_text='충주').first.click(); pg.wait_for_timeout(300); s('sheet_ch'); ck('충주 동네 카드(페이지 이동 없이)','city=cheongju' in pg.url and '84곳 중' in T('#sheet .uc-s') and '충주' in T('#sheet .uc-s'),T('#sheet .uc-s')); nm=T('#sheet .uc h2')
    pg.click('#sheet [data-star]'); pg.wait_for_timeout(200); ck('충주 동네 저장(충주 목록에)',nm in (pg.evaluate("localStorage.getItem('dr:favp:chungju')") or ''),nm)
    pg.click('#sheet [data-uopen]'); pg.wait_for_timeout(1800); ck('상세 분석 → 알아서 충주로','city=chungju' in pg.url and pg.evaluate("document.body.dataset.screen")=='analysis' and nm in T('#pagebar'),T('#pagebar'))
    pg.evaluate("localStorage.setItem('dr:favp',JSON.stringify(['율량동','가경동']))")
    go('fav',w=2500); s('fav',True); ck('관심에 두 도시',pg.locator('#fv-body .fvc').count()==3 and '불러오는 중' not in T('#fv-body'),str(pg.locator('#fv-body .fvc').count()))
    go('home',w=2500); ck('홈 관심 소식 두 도시',pg.locator('#home-fav li').count()==3,T('#home-fav')); 
    pg.locator('#home-fav [data-ck=chungju]').first.click(); pg.wait_for_timeout(1500); ck('홈 관심 충주 → 충주 분석','city=chungju' in pg.url and '#report' in pg.url)
    go('compare/율량동,호암동',w=4500); t=T('#cp2'); s('compare',True); ck('청주·충주 비교','호암' in t and '불러오는 중' not in t,t[:260])
    # 충주에서 직접 셈한 값과 같은지
    o=pg.evaluate("(()=>{return [...document.querySelectorAll('.cp-tb')].map(t=>t.innerText)})()")
    u2='http://localhost:8102/?city=chungju'; go('compare/호암동,연수동',u=u2,w=3000); o2=pg.evaluate("[...document.querySelectorAll('.cp-tb')].map(t=>[...t.querySelectorAll('tr')].map(r=>[...r.children].map(c=>c.innerText.trim())))")
    go('compare/호암동,율량동',w=4500); o1=pg.evaluate("[...document.querySelectorAll('.cp-tb')].map(t=>[...t.querySelectorAll('tr')].map(r=>[...r.children].map(c=>c.innerText.trim())))")
    a1=[[r[0] for r in t] for t in o1]; a2=[[r[0] for r in t] for t in o2]; ck('호암동 값: 청주에서 보나 충주에서 보나 같음',a1==a2 and len(a1)>=4,str(a1)+(' / '+str(a2) if a1!=a2 else ''))
    pg.click('#cp-b'); pg.wait_for_timeout(300); s('pick'); ck('비교 고르기 84곳',pg.locator('#pu-l button').count()==84); pg.fill('#pu-q','문화'); ck('찾기',pg.locator('#pu-l button:visible').count()>=1,str(pg.locator('#pu-l button:visible').all_inner_texts()))
    go('report/율량동'); pg.click('#pgb-title .pgb-place'); pg.wait_for_timeout(300); s('place'); pg.fill('#pp-q','호암'); s('place_q'); pg.locator('#pp-list [data-pp]:visible').first.click(); pg.wait_for_timeout(1600); ck('동네 바꾸기에서 충주 동네 바로',('city=chungju' in pg.url) and '호암동' in T('#pagebar'),pg.url[-40:])
    go('ask'); pg.evaluate("(document.getElementById('ac-add')||document.querySelector('[id^=ac-]')).click()"); pg.wait_for_timeout(300); ck('AI 대상 고르기 84+전체',pg.locator('#pu-l button').count()==84,str(pg.locator('.pick-all button').all_inner_texts())); pg.click('[data-all=chungju]'); pg.wait_for_timeout(1500); ck('AI: 충주 전체로','city=chungju' in pg.url and '#ask' in pg.url)
    # 충주에서 시작해도 같게
    go('home',u=u2,w=2500); ck('충주로 들어와도 홈은 두 도시',pg.locator('#hmsvg .units path').count()==134); go('score',u=u2); pg.click('[data-scv=list]'); pg.locator('#sc-list button',has_text='청주').first.click(); pg.wait_for_timeout(300); pg.click('#sheet [data-uopen]'); pg.wait_for_timeout(1800); ck('충주 → 청주 동네 상세','city=cheongju' in pg.url and '#report' in pg.url)
    # 84곳 모두 상세로 갈 이름이 있는지는 점수표 저장 단추로 확인
    go('score'); pg.click('[data-scv=list]'); L=pg.evaluate("[...document.querySelectorAll('#sc-list [data-u]')].map(b=>{b.click();const s=document.querySelector('#sheet [data-star]');const r=[b.dataset.u,s&&s.dataset.star,s&&s.dataset.ck];document.getElementById('sheet-x').click();return r})"); bad=[x for x in L if not x[1]]; ck('84곳 모두 상세로 연결됨',len(L)==84 and not bad,str(bad)+str([x for x in L if x[1] and x[0]!=x[1]]))
    ck('오류 없음',not errs,str(errs[:4])); b.close()
    b,c,pg,errs=ctx(p,1440,900,False); pg.goto(U+'#home'); pg.wait_for_timeout(2500); pg.screenshot(path=OUT+'/pc_home.jpg',type='jpeg',quality=80); pg.goto(U+'#score'); pg.wait_for_timeout(1000); pg.screenshot(path=OUT+'/pc_score.jpg',type='jpeg',quality=80); ck('PC 오류 없음',not errs,str(errs[:3])); b.close()
print('합계',len(R),'실패',[r[0] for r in R if not r[1]])
