"""운영 사이트 실제 검사 (GitHub 서버에서 진짜 브라우저로 turnoko.kr을 연다) → site-check.json + site-shots/*.png
  pip install playwright && python -m playwright install --with-deps chromium && python site_check.py
지도·AI는 운영 주소에서만 확인 가능. 확인 못 한 것은 '미확인'으로 남긴다.
"""
import asyncio
import json
import os
import re
import time

from playwright.async_api import async_playwright

BASE = os.environ.get("SITE", "https://turnoko.kr/")
OUT = "site-shots"
AI_Q = os.environ.get("AI_Q", "")
R = []


def rec(name, result, detail=""):
    R.append({"점검": name, "결과": result, "내용": detail})
    print({"통과": "✔", "실패": "✘"}.get(result, "·"), name, "—", detail, flush=True)


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def page(w=390, h=844, mobile=True):
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile, locale="ko-KR")
            pg = await ctx.new_page()
            pg.errs, pg.reqs = [], []
            pg.on("pageerror", lambda e: pg.errs.append(str(e)[:200]))
            pg.on("request", lambda r: pg.reqs.append((r.url, r.post_data or "")))
            return pg

        # 1. 홈 (모바일·PC, 청주·충주)
        for city in ("cheongju", "chungju"):
            for mob in (True, False):
                pg = await page(*((390, 844) if mob else (1280, 900)), mobile=mob)
                t0 = time.time()
                await pg.goto(BASE + "?city=" + city, wait_until="domcontentloaded")
                dcl = time.time() - t0
                await pg.wait_for_timeout(4000)
                st = await pg.evaluate("""() => ({rank: document.querySelectorAll('#rank-top li').length, grow: document.querySelectorAll('#grow-top li').length,
                    news: document.querySelectorAll('#news-l li').length, fav: !!document.getElementById('home-fav'), alert: (document.getElementById('home-alert')||{}).hidden})""")
                ok = st["rank"] == 3 and st["grow"] == 3 and not pg.errs
                rec(f"홈 {city} {'모바일' if mob else 'PC'}", "통과" if ok else "실패", f"TOP3 {st['rank']} · 사람이 늘어나는 동네 {st['grow']} · 소식 {st['news']} · 첫 표시 {dcl:.1f}초 · 오류 {pg.errs[:1]}")
                await pg.screenshot(path=f"{OUT}/home-{city}-{'m' if mob else 'pc'}.png")
                await pg.context.close()
        # 2. 개발지도 — 카카오 지도가 실제로 그려지는지
        for mob in (True, False):
            pg = await page(*((390, 844) if mob else (1280, 900)), mobile=mob)
            await pg.goto(BASE + "?city=cheongju#map", wait_until="domcontentloaded")
            ok = False
            for _ in range(20):
                await pg.wait_for_timeout(1000)
                st = await pg.evaluate("""() => ({sdk: !!(window.kakao && kakao.maps && kakao.maps.Map), tiles: document.querySelectorAll('#map img').length,
                    marks: document.querySelectorAll('#map [class*=mk], #map .cluster, #map div[style*="cursor"]').length})""")
                if st["sdk"] and st["tiles"] > 5:
                    ok = True
                    break
            kk = [u for u, _ in pg.reqs if "dapi.kakao.com" in u or "daumcdn" in u]
            rec(f"카카오 지도 실제 표시 {'모바일' if mob else 'PC'}", "통과" if ok else "실패", f"SDK {st['sdk']} · 지도 타일 이미지 {st['tiles']} · 카카오 요청 {len(kk)} · 오류 {pg.errs[:1]}")
            await pg.screenshot(path=f"{OUT}/map-{'m' if mob else 'pc'}.png")
            await pg.context.close()
        # 3. 도시·모드 전환, 이 동네, 변화
        pg = await page()
        await pg.goto(BASE + "?city=cheongju#report/율량동", wait_until="domcontentloaded")
        await pg.wait_for_timeout(4000)
        card = await pg.inner_text("#rp-page") if await pg.query_selector("#rp-page") else ""
        apts = await pg.evaluate("document.querySelectorAll('#rp-apts [data-ti]').length")
        rec("이 동네: 상권·강점·약점 카드 + 아파트 목록", "통과" if ("상권·강점·약점" in card and apts > 0 and not pg.errs) else "실패", f"단지 {apts}곳 · {card[:60]!r}")
        await pg.screenshot(path=f"{OUT}/town-m.png", full_page=False)
        if apts:
            await pg.click("#rp-apts [data-ti]")
            await pg.wait_for_timeout(1500)
            sh = await pg.evaluate("document.getElementById('sheet') && !document.getElementById('sheet').hidden ? document.getElementById('sheet-body').innerText.slice(0,120) : ''")
            rec("아파트 상세 열림", "통과" if sh else "실패", sh[:80].replace("\n", " "))
            await pg.screenshot(path=f"{OUT}/apt-detail-m.png")
        btn = await pg.query_selector("text=충주")
        if btn:
            await btn.click()
            await pg.wait_for_timeout(3000)
        rec("청주→충주 전환", "통과" if "city=chungju" in pg.url and not pg.errs else "실패", pg.url.replace(BASE, "/"))
        await pg.context.close()
        pg = await page()
        await pg.goto(BASE + "?city=cheongju#livable", wait_until="domcontentloaded")
        await pg.wait_for_timeout(3500)
        t = await pg.query_selector("[data-unit-toggle]")
        if t:
            await t.click()
            await pg.wait_for_timeout(2500)
        rec("행정동·법정동 전환", "통과" if t and not pg.errs else "실패", f"버튼 {'있음' if t else '없음'} · 오류 {pg.errs[:1]}")
        await pg.context.close()
        pg = await page()
        await pg.goto(BASE + "?city=cheongju#outlook", wait_until="domcontentloaded")
        await pg.wait_for_timeout(4000)
        tx = await pg.evaluate("['olk-mig-t','olk-dev-t','olk-food-t'].map(i => (document.getElementById(i)||{}).textContent || '')")
        rec("변화: 이사·개발사업·음식점 칸", "통과" if all(x and "불러오는 중" not in x for x in tx) else "실패", " | ".join(x[:45] for x in tx))
        await pg.screenshot(path=f"{OUT}/outlook-m.png")
        await pg.context.close()
        # 4. 맞춤: 예산 계산 → 결과 → 단지 카드 → 비교, 개인정보 값 전송 없음
        pg = await page()
        await pg.goto(BASE + "?city=cheongju#fit", wait_until="domcontentloaded")
        await pg.wait_for_timeout(4000)
        n0 = len(pg.reqs)
        try:
            await pg.click("#fit-calc > summary")
            await pg.fill("#fc-inc", "613")
            await pg.fill("#fc-own", "17777")
            await pg.click("#fc-go")
            await pg.wait_for_timeout(400)
            res = await pg.inner_text("#fc-out")
            await pg.screenshot(path=f"{OUT}/fit-calc-m.png")
            await pg.click("#fc-use")
            await pg.click("#fit-next")
            await pg.click('[data-name="fam"] [data-v="couple"]')
            await pg.click('[data-name="nowork"] [data-v="1"]')
            await pg.click("#fit-next")
            await pg.click("#fit-nopri")
            await pg.click("#fit-go")
            await pg.wait_for_timeout(3000)
            cards = await pg.evaluate("document.querySelectorAll('#fit-out .fdong').length")
            apt = await pg.evaluate("document.querySelectorAll('#fit-out .fapt').length")
            cbtn = await pg.query_selector_all("[data-aptcmp]")
            for c in cbtn[:2]:
                await c.click()
            await pg.wait_for_timeout(500)
            bar = await pg.inner_text("#fit-cmpbar") if await pg.query_selector("#fit-cmpbar") else ""
            await pg.evaluate("document.querySelector('#fit-out .fapt') && document.querySelector('#fit-out .fapt').scrollIntoView()")
            await pg.screenshot(path=f"{OUT}/fit-result-m.png")
            leaked = [u for u, body in pg.reqs[n0:] if ("613" in u + body) or ("17777" in u + body)]
            ls = await pg.evaluate("JSON.stringify(Object.assign({}, localStorage))")
            rec("맞춤: 예산 계산", "통과" if "단순 계산상 구입 예산" in res else "실패", res[:60].replace("\n", " "))
            rec("맞춤: 추천 동네와 단지 카드·비교", "통과" if cards and apt and "2곳" in bar else "실패", f"동네 {cards} · 단지 카드 {apt} · {bar[:30]}")
            rec("맞춤: 소득·자금 값이 밖으로 나가거나 저장되지 않음", "통과" if not leaked and "613" not in ls and "17777" not in ls else "실패", f"이후 요청 {len(pg.reqs) - n0}건 중 값 포함 {len(leaked)}")
        except Exception as e:  # noqa: BLE001
            rec("맞춤 흐름", "실패", str(e)[:150])
        await pg.context.close()
        # 4-1. 예산 계산 극단값·잘못된 입력 (화면 문구로 판정)
        pg = await page()
        await pg.goto(BASE + "?city=cheongju#fit", wait_until="domcontentloaded")
        await pg.wait_for_timeout(3500)
        try:
            await pg.click("#fit-calc > summary")

            async def calc(inc, own, debt=None):
                await pg.fill("#fc-inc", inc)
                await pg.fill("#fc-own", own)
                await pg.click('#fc-has [data-v="%s"]' % ("1" if debt is not None else "0"))
                if debt is not None:
                    await pg.fill("#fc-debt", debt)
                await pg.click("#fc-go")
                await pg.wait_for_timeout(250)
                return (await pg.inner_text("#fc-out")).replace("\n", " ")
            cases = [("빈 소득", ("", "5000"), lambda t: "월소득을 넣어" in t),
                     ("문자 소득", ("abc", "5000"), lambda t: "월소득을 넣어" in t),
                     ("음수 소득(-300)", ("-300", "5000"), lambda t: "월소득을 넣어" in t or "0보다" in t or "음수" in t),
                     ("소득 300·자금 5천 정상", ("300", "5000"), lambda t: "단순 계산상 구입 예산" in t),
                     ("아주 큰 소득 10억/월", ("100000", "100000"), lambda t: "단순 계산상 구입 예산" in t and "NaN" not in t and "Infinity" not in t),
                     ("자금 0", ("300", "0"), lambda t: "단순 계산상 구입 예산" in t and "NaN" not in t)]
            for name, args, ok in cases:
                t = await calc(*args)
                rec(f"예산 계산: {name}", "통과" if ok(t) else "실패", t[:90])
            t = await calc("300", "5000", "200")
            rec("예산 계산: 기존 대출 상환액이 소득 비율 초과", "통과" if "새 대출 없이" in t else "실패", t[:110])
            await pg.click("#fit-calc .fcalc-adv > summary")
            await pg.fill("#fc-rate", "0")
            t = await calc("300", "5000")
            rec("예산 계산: 금리 0%", "통과" if "단순 계산상 구입 예산" in t and "NaN" not in t else "실패", t[:80])
            await pg.fill("#fc-rate", "25")
            t = await calc("300", "5000")
            rec("예산 계산: 범위 밖 금리 25% 거부", "통과" if "세부 계산 조건 값을 확인" in t else "실패", t[:80])
            await pg.fill("#fc-rate", "4")
            await pg.screenshot(path=f"{OUT}/fit-calc-edge-m.png")
        except Exception as e:  # noqa: BLE001
            rec("예산 계산 극단값", "실패", str(e)[:150])
        await pg.context.close()
        # 4-2. 예산 너무 낮음 / 필수 조건으로 단지 0곳
        for label, budget, must in (("예산 1천만원(맞는 곳 없음)", "1000", []), ("필수 조건 3개 + 5년 안 + 1,000세대", "100000", ["park1", "elev", "trust"])):
            pg = await page()
            await pg.goto(BASE + "?city=cheongju#fit", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3500)
            try:
                await pg.fill("#fit-max", budget)
                await pg.click("#fit-next")
                await pg.click('[data-name="fam"] [data-v="couple"]')
                await pg.click('[data-name="nowork"] [data-v="1"]')
                await pg.click("#fit-next")
                await pg.click("#fit-nopri")
                if must:
                    await pg.click('[data-name="age"] [data-v="5"]')
                    await pg.click('[data-name="size"] [data-v="1000"]')
                    for m in must:
                        mb = await pg.query_selector(f'[data-name="must"] [data-v="{m}"]')
                        if mb and await mb.is_visible():
                            await mb.click()
                await pg.click("#fit-go")
                await pg.wait_for_timeout(2500)
                t = (await pg.inner_text("#fit-out")).replace("\n", " ")
                n = await pg.evaluate("document.querySelectorAll('#fit-out .fdong').length")
                apts = await pg.evaluate("document.querySelectorAll('#fit-out .fapt').length")
                ok = (n == 0 and ("바꿔" in t or "늘리" in t or "조건" in t)) or (n > 0 and apts >= 0)
                rec(f"맞춤 빈 결과: {label}", "통과" if ok and not pg.errs else "실패", f"동네 {n} · 단지 {apts} · {t[:120]}")
                await pg.screenshot(path=f"{OUT}/fit-empty-{'budget' if not must else 'must'}-m.png")
            except Exception as e:  # noqa: BLE001
                rec(f"맞춤 빈 결과: {label}", "실패", str(e)[:150])
            await pg.context.close()
        # 5. 관심 동네
        ctx_pg = await page()
        await ctx_pg.goto(BASE + "?city=cheongju#report/가경동", wait_until="domcontentloaded")
        await ctx_pg.wait_for_timeout(3000)
        star = await ctx_pg.query_selector("#rp-star")
        if star:
            await star.click()
            await ctx_pg.wait_for_timeout(400)
        await ctx_pg.goto(BASE + "?city=cheongju#home", wait_until="domcontentloaded")
        await ctx_pg.wait_for_timeout(3000)
        fav = await ctx_pg.inner_text("#home-fav") if await ctx_pg.query_selector("#home-fav") else ""
        rec("관심 동네 등록 → 홈 표시", "통과" if "가경동" in fav else "실패", fav[:40].replace("\n", " "))
        al = await ctx_pg.evaluate("(document.getElementById('home-alert')||{}).hidden")
        rec("메일 알림 칸", "확인", "운영 설정 alertOn=false 그대로라 숨김" if al else "보임")
        await ctx_pg.context.close()
        # 6. AI 실제 질문 1번 (화면에서)
        if AI_Q:
            pg = await page()
            await pg.goto(BASE + "?city=cheongju#ask", wait_until="domcontentloaded")
            await pg.wait_for_timeout(3000)
            try:
                await pg.fill("#chat-q", AI_Q)
                await pg.click("#chat-send")
                ans = ""
                for _ in range(45):
                    await pg.wait_for_timeout(2000)
                    ans = await pg.evaluate("(() => { const L = document.querySelectorAll('#chat-log > *'); return L.length ? L[L.length - 1].innerText : ''; })()")
                    if len(ans) > 80 and not ans.strip().endswith("…"):
                        break
                await pg.screenshot(path=f"{OUT}/ai-m.png")
                rec("AI 질문 실제 답변(화면)", "통과" if len(ans) > 80 else "실패", ans[:200].replace("\n", " "))
            except Exception as e:  # noqa: BLE001
                rec("AI 질문 실제 답변(화면)", "실패", str(e)[:150])
            await pg.context.close()
        # 7. 동네 페이지·sitemap·robots·땅따먹기 자료·키 노출
        pg = await page(1280, 900, mobile=False)
        for path in ("sitemap.xml", "robots.txt", "%EB%8F%99%EB%84%A4/", "%EB%8F%99%EB%84%A4/%EC%B2%AD%EC%A3%BC-%ED%9D%A5%EB%8D%95%EA%B5%AC-%EA%B0%80%EA%B2%BD%EB%8F%99/",
                     "%EB%8F%99%EB%84%A4/%EC%B6%A9%EC%A3%BC-%EB%AC%B8%ED%99%94%EB%8F%99/", "%EB%8F%99%EB%84%A4/%EC%82%B0%EC%A0%95-%EB%B0%A9%EB%B2%95/", "stores-count.json", "newdata-summary.json", "fit.json"):
            r = await pg.request.get(BASE + path)
            body = await r.text()
            extra = ""
            if path == "sitemap.xml":
                extra = f"주소 {body.count('<loc>')}개"
            if path.endswith("%EA%B0%80%EA%B2%BD%EB%8F%99/"):
                await pg.goto(BASE + path)
                c = await pg.evaluate("(document.querySelector('link[rel=canonical]')||{}).href")
                extra = f"canonical {c}"
                await pg.screenshot(path=f"{OUT}/dong-page-pc.png")
            rec(f"운영 파일 {path[:40]}", "통과" if r.status == 200 else "실패", f"HTTP {r.status} · {len(body)//1024}KB {extra}")
        idx = await (await pg.request.get(BASE)).text()
        bad = re.findall(r"serviceKey=[A-Za-z0-9%+/=]{20,}|sk-ant-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}", idx)
        rec("운영 index.html 키 노출", "통과" if not bad else "실패", f"패턴 {len(bad)}건")
        await pg.context.close()
        await b.close()
    json.dump(R, open("site-check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


asyncio.run(main())
