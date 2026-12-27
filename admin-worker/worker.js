// 터놓고 관리자 화면 (Cloudflare Workers, 사이트·AI 서버와 다른 주소)
// - "/"      관리자 화면. 비밀번호를 넣어야 숫자가 보인다.
// - "/stats" 숫자(JSON). X-Admin-Key 헤더의 SHA-256이 ADMIN_HASH와 같아야 준다.
// - AI 서버(ai-worker)가 남긴 방문·AI 기록(KV QUOTA)을 읽기만 한다.
//
// 필요한 설정: KV QUOTA(AI 서버와 같은 turnoko-quota), Vars ADMIN_HASH, DAILY_CAP(선택, 기본 200), SITE_URL(선택)

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return new Response("method", { status: 405 });
    if (url.pathname === "/" || url.pathname === "/index.html") {
      return new Response(ADMIN_HTML, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow", "referrer-policy": "no-referrer", "x-frame-options": "DENY" } });
    }
    if (url.pathname === "/stats") return adminStats(request, env);
    if (url.pathname === "/robots.txt") return new Response("User-agent: *\nDisallow: /\n", { headers: { "content-type": "text/plain" } });
    return new Response("not found", { status: 404 });
  },
};

// 한국 시간
function kst() { return new Date(Date.now() + 9 * 3600e3); }

async function shaFull(s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}
function lastDays(n) {
  const d = kst(), out = [];
  for (let i = n - 1; i >= 0; i--) out.push(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() - i)).toISOString().slice(0, 10));
  return out;
}
async function listAll(kv, prefix, fn) {
  let cursor, pages = 0;
  do {
    const r = await kv.list({ prefix, cursor, limit: 1000 });
    r.keys.forEach((k) => fn(k.name, k.metadata));
    cursor = r.list_complete ? null : r.cursor;
    pages++;
  } while (cursor && pages < 10);
  return !!cursor;
}
async function adminStats(request, env) {
  const headers = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" };
  const given = (request.headers.get("X-Admin-Key") || "").trim();
  const want = String(env.ADMIN_HASH || "").trim().toLowerCase();
  if (!want || !given || (await shaFull(given)) !== want) {
    await new Promise((r) => setTimeout(r, 400));
    return new Response(JSON.stringify({ error: "auth" }), { status: 401, headers });
  }
  if (!env.QUOTA) return new Response(JSON.stringify({ error: "config" }), { status: 500, headers });
  const days = lastDays(30);
  const visits = {}, ai = {};
  days.forEach((d) => { visits[d] = { v: 0, s: {}, d: {}, g: {} }; ai[d] = { ok: 0, fail: 0, limit: 0 }; });
  let truncated = false;
  for (const m of [...new Set(days.map((d) => d.slice(0, 7)))]) {
    truncated = (await listAll(env.QUOTA, `h:${m}`, (k, meta) => {
      const x = visits[k.slice(2, 12)]; if (!x) return;
      const s = (meta && meta.s) || "other", dv = (meta && meta.d) || "d";
      x.v++; x.s[s] = (x.s[s] || 0) + 1; x.d[dv] = (x.d[dv] || 0) + 1;
      const g = (meta && meta.g) || ""; if (g) x.g[g] = (x.g[g] || 0) + 1;
    })) || truncated;
    truncated = (await listAll(env.QUOTA, `a:${m}`, (k, meta) => {
      const x = ai[k.slice(2, 12)]; if (!x) return;
      const kind = (meta && meta.k) || "ok"; x[kind] = (x[kind] || 0) + 1;
    })) || truncated;
  }
  // 기능 이용: 최근 30일·7일 합계 (방문 하나 = 기록 하나)
  const use = { d30: { n: 0, secs: 0, v: {}, e: {} }, d7: { n: 0, secs: 0, v: {}, e: {} } };
  const d7 = days.slice(-7);
  for (const m of [...new Set(days.map((d) => d.slice(0, 7)))]) {
    truncated = (await listAll(env.QUOTA, `u:${m}`, (k, meta) => {
      const day = k.slice(2, 12); if (days.indexOf(day) < 0 || !meta || !meta.u) return;
      [use.d30].concat(d7.indexOf(day) >= 0 ? [use.d7] : []).forEach((t) => {
        t.n++;
        String(meta.u).split(",").forEach((x) => { const [a, sec] = x.split(":"); const s2 = +sec || 0; const o = t.v[a] || (t.v[a] = { n: 0, s: 0 }); o.n++; o.s += s2; t.secs += s2; });
        String(meta.e || "").split(",").filter(Boolean).forEach((x) => { const [a, c] = x.split(":"); t.e[a] = (t.e[a] || 0) + (+c || 0); });
      });
    })) || truncated;
  }
  // 유료화 재검토 지표: 최근 8주(월요일 시작, 한국 시간)
  const IN = +env.AI_IN_PRICE || 0.10, OUT = +env.AI_OUT_PRICE || 0.50, WEB = +env.AI_WEB_PRICE || 10, FX = +env.FX || 1400;   // 달러/100만 토큰, 달러/1000검색, 원/달러
  const d56 = lastDays(56), wkOf = (d) => { const x = new Date(d + "T00:00:00Z"); return "w" + new Date(x.getTime() - ((x.getUTCDay() + 6) % 7) * 864e5).toISOString().slice(0, 10); };
  const weeks = {};
  d56.forEach((d) => { const w = wkOf(d); weeks[w] = weeks[w] || { q: 0, lim: 0, fail: 0, won: 0, tokN: 0, ask: 0, reach: 0 }; });
  for (const m of [...new Set(d56.map((d) => d.slice(0, 7)))]) {
    truncated = (await listAll(env.QUOTA, `a:${m}`, (k, meta) => {
      const d = k.slice(2, 12); if (d56.indexOf(d) < 0) return;
      const w = weeks[wkOf(d)], kind = (meta && meta.k) || "ok";
      if (kind === "ok") w.q++; else if (kind === "limit") w.lim++; else if (kind === "fail") w.fail++;
      if (meta && meta.i != null) { w.tokN++; w.won += ((meta.i || 0) * IN / 1e6 + (meta.o || 0) * OUT / 1e6 + (meta.w || 0) * WEB / 1000) * FX; }
    })) || truncated;
  }
  for (const w of Object.keys(weeks)) {
    weeks[w].ask = +(await env.QUOTA.get(`w:ask:${w}`)) || 0;
    weeks[w].reach = +(await env.QUOTA.get(`w:reach:${w}`)) || 0;
    weeks[w].won = Math.round(weeks[w].won);
  }
  const today = days[days.length - 1];
  const todayAsked = +(await env.QUOTA.get(`all:${today}`)) || 0;
  let data;
  try { data = await siteMeta(env); } catch (e) { data = { error: String((e && e.message) || e) }; }
  const now = kst().toISOString().slice(0, 16).replace("T", " ");
  return new Response(JSON.stringify({
    now, today, dailyCap: +env.DAILY_CAP || 200, todayAsked, truncated, data, use, weeks,
    days: days.map((d) => ({ day: d, ...visits[d], ai: ai[d] })),
  }), { headers });
}
// 사이트 data.js 맨 앞의 meta(자료 기준일, 마지막 확인 시각, 실패 목록)만 읽는다
async function siteMeta(env) {
  const base = (env.SITE_URL || "https://turnoko.kr").replace(/\/+$/, "");
  const r = await fetch(base + "/data.js", { cf: { cacheTtl: 300 } });
  if (!r.ok) throw new Error("data.js " + r.status);
  const reader = r.body.getReader(), dec = new TextDecoder();
  let buf = "";
  while (buf.length < 6000) { const { done, value } = await reader.read(); if (done) break; buf += dec.decode(value, { stream: true }); }
  try { await reader.cancel(); } catch (e) {}
  const i = buf.indexOf('"meta":'), j = buf.indexOf(',"places"', i);
  if (i < 0 || j < 0) throw new Error("meta를 찾지 못함");
  const m = JSON.parse(buf.slice(i + 7, j));
  return { asof: m.asof || "", checked: m.checked || "", failed: (m.failed || []).length, unfinished: (m.unfinished || []).length };
}

// ---------- 관리자 화면 (비밀번호는 이 기기 브라우저에만 저장) ----------
const ADMIN_HTML = `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>터놓고 관리자</title>
<style>
:root{--blue:#4DA8FF;--ink:#222222;--bg:#F8F9FB;--line:#E6E9EF;--mut:#6b717c;--bad:#d64545}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:system-ui,-apple-system,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif;font-size:15px}
header{display:flex;align-items:center;gap:10px;flex-wrap:wrap;max-width:980px;margin:0 auto;padding:18px 16px 6px}
header svg{width:32px;height:32px;color:var(--ink)}
header b{font-size:20px;letter-spacing:-.5px}
#msg{color:var(--mut);font-size:13px;margin-left:auto}
main{max-width:980px;margin:0 auto;padding:0 16px 48px}
.card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin-top:12px}
.card h2{font-size:16px;margin:0 0 12px;letter-spacing:-.3px}
.card h2 small{font-weight:400;color:var(--mut);font-size:12px;margin-left:6px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.kpi{background:var(--bg);border-radius:12px;padding:12px}
.kpi small{display:block;color:var(--mut);font-size:12px;margin-bottom:4px}
.kpi b{font-size:26px;letter-spacing:-.5px;font-variant-numeric:tabular-nums}
.bars{display:flex;align-items:flex-end;gap:3px;height:120px;margin-top:16px;border-bottom:1px solid var(--line)}
.bars.sm{height:70px}
.bars i{flex:1;background:var(--blue);border-radius:3px 3px 0 0;min-height:2px}
.bars i:last-child{background:var(--ink)}
.axis{display:flex;justify-content:space-between;color:var(--mut);font-size:11px;margin-top:4px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}
.row{display:flex;align-items:center;gap:10px;margin:8px 0;font-size:14px}
.row span{width:120px;flex:none}
.row em{flex:1;height:10px;background:var(--bg);border-radius:5px;overflow:hidden}
.row em i{display:block;height:100%;background:var(--blue);border-radius:5px}
.row b{width:84px;text-align:right;font-weight:600;font-variant-numeric:tabular-nums}
dl{display:grid;grid-template-columns:110px 1fr;gap:8px 12px;margin:0}
dt{color:var(--mut)} dd{margin:0;font-weight:600}
.links{display:flex;flex-wrap:wrap;gap:8px}
.links a,button{display:inline-block;border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:999px;padding:8px 14px;font:inherit;font-size:14px;text-decoration:none;cursor:pointer}
.tbl{width:100%;border-collapse:collapse;font-size:13px}.tbl th,.tbl td{border-bottom:1px solid #e5e7eb;padding:5px 4px;text-align:right}.tbl th:first-child,.tbl td:first-child{text-align:left}
.links a:hover,button:hover{border-color:var(--blue)}
.tools{display:flex;gap:8px;justify-content:flex-end;margin-top:8px}
.mut{color:var(--mut);font-size:13px;line-height:1.6}
.bad{color:var(--bad)!important}
form{display:flex;gap:8px}
input{flex:1;border:1px solid var(--line);border-radius:10px;padding:10px 12px;font:inherit}
form button{background:var(--ink);color:#fff;border-color:var(--ink);border-radius:10px;flex:none;white-space:nowrap;padding:8px 18px}
@media (max-width:640px){.kpis{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}.row span{width:96px}}
</style></head><body>
<header>
<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M7 28 L7 21 L24 9 L41 21 L41 28" fill="none" stroke="currentColor" stroke-width="5" stroke-linejoin="round"/><rect x="32" y="5" width="4" height="12" fill="currentColor"/><rect x="20.5" y="18.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="24.5" y="18.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="20.5" y="22.5" width="3" height="3" rx=".6" fill="currentColor"/><rect x="24.5" y="22.5" width="3" height="3" rx=".6" fill="currentColor"/><path d="M4 32 L24 27 L44 32 L24 39 Z" fill="#4DA8FF"/></svg>
<b>터놓고 관리자</b><span id="msg"></span>
</header>
<main>
<section id="login" class="card" hidden>
<h2>비밀번호</h2>
<form id="lf"><input id="pw" type="password" autocomplete="current-password" placeholder="관리자 비밀번호" aria-label="관리자 비밀번호"><button>열기</button></form>
<p id="err" class="bad mut"></p>
<p class="mut">한 번 열면 이 브라우저에 기억해요. 다른 사람과 같이 쓰는 기기라면 다 본 뒤 '잠그기'를 누르세요.</p>
</section>
<div id="dash" hidden>
<div class="tools"><button id="re" type="button">새로고침</button><button id="out" type="button">잠그기</button></div>
<section class="card"><h2>방문자<small>브라우저 기준, 하루 한 번만 셈</small></h2>
<div class="kpis"><div class="kpi"><small>오늘</small><b id="v-today">-</b></div><div class="kpi"><small>어제</small><b id="v-yest">-</b></div><div class="kpi"><small>최근 7일</small><b id="v-7">-</b></div><div class="kpi"><small>최근 30일</small><b id="v-30">-</b></div></div>
<div class="bars" id="v-bars" role="img" aria-label="최근 30일 일별 방문자"></div><div class="axis"><span id="v-ax0"></span><span>최근 30일 (검은 막대가 오늘)</span><span id="v-ax1"></span></div>
</section>
<div class="two">
<section class="card"><h2>유입 경로<small>최근 30일</small></h2><div id="src"></div></section>
<section class="card"><h2>기기<small>최근 30일</small></h2><div id="dev"></div></section>
<section class="card"><h2>다시 온 방문<small>최근 30일, 지난 방문과의 간격</small></h2><div id="gap"></div></section>
</div>
<section class="card"><h2>많이 쓰는 기능<small>화면을 떠날 때 보낸 기록 기준</small></h2>
<div class="tools" style="justify-content:flex-start;margin:0 0 10px"><button type="button" id="u-30" aria-pressed="true">최근 30일</button><button type="button" id="u-7" aria-pressed="false">최근 7일</button></div>
<div class="kpis"><div class="kpi"><small>기록된 방문</small><b id="u-n">-</b></div><div class="kpi"><small>방문당 이용 시간</small><b id="u-avg">-</b></div></div>
<div id="u-views"></div>
<h3 style="font-size:14px;margin:16px 0 6px">버튼 사용</h3><div id="u-ev"></div>
<p class="mut">막대는 그 화면에 머문 시간의 합이에요. '본 방문'은 그 화면을 한 번이라도 연 방문 수, '평균'은 그 방문들이 그 화면에 머문 평균 시간이에요. 화면이 보이는 동안만 세고, 한 화면에 30분이 넘으면 30분으로 잘라요. 내 기기는 ?me=1로 빼 두세요.</p>
</section>
<section class="card"><h2>AI 질문</h2>
<div class="kpis"><div class="kpi"><small>오늘 답변 / 하루 상한</small><b id="a-today">-</b></div><div class="kpi"><small>최근 7일 답변</small><b id="a-ok">-</b></div><div class="kpi"><small>최근 7일 실패</small><b id="a-fail">-</b></div><div class="kpi"><small>최근 7일 횟수 초과</small><b id="a-lim">-</b></div></div>
<div class="bars sm" id="a-bars" role="img" aria-label="최근 30일 일별 AI 답변 수"></div>
<p class="mut">'횟수 초과'는 무료 2번을 다 쓰고 또 물어보려 한 횟수예요. 유료 플랜 수요를 가늠하는 숫자예요. 비용은 Claude 결제 화면에서 확인하세요.</p>
</section>
<section class="card"><h2>유료화 재검토 지표 (주별)</h2>
<div id="pw"></div>
<p class="mut">'질문한 사람'·'한도를 다 쓴 사람'은 2026-12-18 이후부터 셉니다(기기·IP 해시 기준, 누구인지는 남기지 않음). 비용은 답변마다 남긴 토큰 수 × 공식 요금(Haiku 5.5, 1달러 1,400원 가정)으로 어림한 값이에요. 재검토 기준 후보: 한도를 다 쓴 사람이 4주 연속 주 20명 이상. 기준을 넘어도 자동으로 유료화하지 않아요.</p>
</section>
<section class="card"><h2>데이터 상태</h2>
<dl><dt>자료 기준일</dt><dd id="d-asof">-</dd><dt>마지막 확인</dt><dd id="d-chk">-</dd><dt>수집 실패</dt><dd id="d-fail">-</dd></dl>
<p id="d-err" class="bad mut"></p>
<p class="mut">국토교통부는 월 단위로 자료를 공개해요. 사이트는 매일 새벽 확인해요. 마지막 확인이 하루 넘게 지났으면 GitHub Actions의 자동 갱신 작업을 확인하세요.</p>
</section>
<section class="card"><h2>바로가기</h2><div class="links">
<a href="https://turnoko.kr" target="_blank" rel="noopener">터놓고 사이트</a>
<a href="https://github.com/local-rader/local-rader.github.io/actions" target="_blank" rel="noopener">GitHub Actions</a>
<a href="https://console.anthropic.com/settings/billing" target="_blank" rel="noopener">Claude 결제·잔액</a>
<a href="https://dash.cloudflare.com" target="_blank" rel="noopener">Cloudflare</a>
<a href="https://www.instagram.com/turnoko.kr/" target="_blank" rel="noopener">인스타그램</a>
</div></section>
<p class="mut" id="trunc" hidden>기록이 많아 일부만 셌어요.</p>
<p class="mut">숫자는 대략값이에요. 광고 차단 프로그램을 쓰는 방문은 빠지고, 같은 인터넷 연결에서 짧은 시간에 아주 많이 들어오면 일부만 세요. 내 기기를 집계에서 빼려면 그 기기에서 <a href="https://local-rader.github.io/?me=1" target="_blank" rel="noopener">이 링크</a>를 한 번 여세요.</p>
</div>
</main>
<script>
(function () {
  var K = "tk:admin";
  var LBL = { instagram: "인스타그램", naver: "네이버", google: "구글", kakao: "카카오·다음", sns: "기타 SNS", direct: "직접 방문", other: "기타 사이트" };
  var DEV = { m: "휴대폰", t: "태블릿", d: "PC" };
  function $(id) { return document.getElementById(id); }
  function getKey() { try { return localStorage.getItem(K) || ""; } catch (e) { return MEM; } }
  var MEM = "";
  function setKey(v) { MEM = v; try { if (v) localStorage.setItem(K, v); else localStorage.removeItem(K); } catch (e) {} }
  function n(x) { return Number(x || 0).toLocaleString("ko-KR"); }
  function sum(a, f) { return a.reduce(function (s, x) { return s + f(x); }, 0); }
  function show(w) { $("login").hidden = w !== "login"; $("dash").hidden = w !== "dash"; }
  function md(d) { return d.slice(5).replace("-", "."); }
  function bars(el, arr, f) {
    var mx = Math.max(1, Math.max.apply(null, arr.map(f)));
    el.innerHTML = arr.map(function (x) { var v = f(x); return '<i style="height:' + Math.max(2, Math.round(v / mx * 100)) + '%" title="' + md(x.day) + " · " + v + '"></i>'; }).join("");
  }
  function rows(el, obj, lbl) {
    var ks = Object.keys(obj).sort(function (a, b) { return obj[b] - obj[a]; });
    var tot = sum(ks, function (k) { return obj[k]; });
    if (!tot) { el.innerHTML = '<p class="mut">아직 기록이 없어요.</p>'; return; }
    el.innerHTML = ks.map(function (k) {
      var p = Math.round(obj[k] / tot * 100);
      return '<div class="row"><span>' + (lbl[k] || "기타") + '</span><em><i style="width:' + p + '%"></i></em><b>' + n(obj[k]) + " · " + p + "%</b></div>";
    }).join("");
  }
  function draw(j) {
    show("dash");
    var D = j.days, t = D[D.length - 1], y = D[D.length - 2] || { v: 0 }, w = D.slice(-7);
    $("msg").textContent = "기준 " + j.now + " (한국 시간)";
    $("v-today").textContent = n(t.v); $("v-yest").textContent = n(y.v);
    $("v-7").textContent = n(sum(w, function (x) { return x.v; })); $("v-30").textContent = n(sum(D, function (x) { return x.v; }));
    bars($("v-bars"), D, function (x) { return x.v; });
    $("v-ax0").textContent = md(D[0].day); $("v-ax1").textContent = md(t.day);
    var S = {}, V = {}, G = {};
    D.forEach(function (x) {
      Object.keys(x.s).forEach(function (k) { S[k] = (S[k] || 0) + x.s[k]; });
      Object.keys(x.d).forEach(function (k) { V[k] = (V[k] || 0) + x.d[k]; });
      Object.keys(x.g || {}).forEach(function (k) { G[k] = (G[k] || 0) + x.g[k]; });
    });
    rows($("src"), S, LBL); rows($("dev"), V, DEV);
    if (Object.keys(G).length) rows($("gap"), G, GAP); else $("gap").innerHTML = '<p class="mut">2026-12 개편 뒤부터 쌓여요.</p>';
    $("a-today").textContent = n(j.todayAsked) + " / " + n(j.dailyCap);
    $("a-ok").textContent = n(sum(w, function (x) { return x.ai.ok; }));
    $("a-fail").textContent = n(sum(w, function (x) { return x.ai.fail; }));
    $("a-lim").textContent = n(sum(w, function (x) { return x.ai.limit; }));
    $("a-fail").className = sum(w, function (x) { return x.ai.fail; }) ? "bad" : "";
    bars($("a-bars"), D, function (x) { return x.ai.ok; });
    var d = j.data || {};
    $("d-err").textContent = d.error ? "자료 상태를 읽지 못했어요: " + d.error : "";
    if (!d.error) {
      var hrs = d.checked ? (Date.parse(j.now.replace(" ", "T") + ":00Z") - Date.parse(d.checked.replace(" ", "T") + ":00Z")) / 36e5 : 999;
      $("d-asof").textContent = d.asof || "-";
      $("d-chk").textContent = (d.checked || "-") + (hrs <= 36 ? " · 정상" : " · 확인 필요");
      $("d-chk").className = hrs <= 36 ? "" : "bad";
      $("d-fail").textContent = (d.failed || 0) + "건" + (d.unfinished ? " · 미완료 " + d.unfinished + "건" : "");
      $("d-fail").className = (d.failed || d.unfinished) ? "bad" : "";
    }
    $("trunc").hidden = !j.truncated;
    var W = j.weeks || {}, wk = Object.keys(W).sort().reverse(), streak = 0;
    for (var i = 0; i < wk.length && W[wk[i]].reach >= 20; i++) streak++;
    $("pw").innerHTML = '<table class="tbl"><tr><th>주(월요일)</th><th>AI 답변</th><th>질문한 사람</th><th>1인 평균</th><th>한도 다 씀</th><th>비율</th><th>한도 뒤 시도</th><th>실패</th><th>AI 비용(원)</th></tr>' +
      wk.map(function (k) { var x = W[k]; return "<tr><td>" + k.slice(6).replace("-", ".") + "</td><td>" + n(x.q) + "</td><td>" + n(x.ask) + "</td><td>" + (x.ask ? (x.q / x.ask).toFixed(1) : "-") + "</td><td>" + n(x.reach) + "</td><td>" + (x.ask ? Math.round(100 * x.reach / x.ask) + "%" : "-") + "</td><td>" + n(x.lim) + "</td><td>" + n(x.fail) + "</td><td>" + (x.tokN ? n(x.won) + (x.tokN < x.q ? " (일부)" : "") : "-") + "</td></tr>"; }).join("") +
      "</table><p>4주 연속 '한도 다 씀' 20명 이상: <b>" + (streak >= 4 ? "예 — 재검토 시점" : "아니오 (연속 " + streak + "주)") + "</b></p>";
    UJ = j.use; drawUse();
  }
  var UJ = null, UP = "d30";
  var VL = { home: "홈", map: "개발지도", flow: "진행 흐름", supply: "완공 예상", stall: "장기 미진행", stats: "지역 통계", compare: "지역 비교", trade: "실거래", report: "동네 리포트", aging: "노후도", near: "생활권", life: "생활권 점수", popu: "인구", quality: "자료 상태", ask: "AI 질문", livable: "살기 좋은 동네", fit: "맞춤추천", score: "점수지도", fav: "관심", brief: "이번 달(브리핑)", apts: "아파트 찾기" };
  var EL = { search: "홈 검색", fav: "관심 동네 등록", share: "링크 공유", near: "생활권 보기", detail: "건물 상세 열기", chip: "질문 버튼", askai: "AI 직접 질문", lifepick: "생활권 점수 동네 고르기", poppick: "인구 동네 고르기", homeq_town: "홈 버튼: 이 동네 어때?", homeq_fit: "홈 버튼: 나한테 맞는 동네는?", homeq_outlook: "홈 버튼: 어디가 변하는 동네?", homemap: "홈 지도에서 동네 열기", rankopen: "점수 순위표 열기", ranksort: "순위표 정렬 바꾸기", rankpick: "순위표에서 동네 열기", monthly: "이번 달 카드 누름", traderent: "실거래에서 전월세 보기", homenews: "홈 소식 숫자·전체 보기", homenewsitem: "홈 소식 건물 누름", favbadge: "관심 동네 새 소식 누름", dongnews: "동네 리포트 요즘 소식 누름", alertopen: "주변 알림 신청 열기", alertsub: "주변 알림 신청 완료(확인 메일 발송)" };
  var GAP = { n: "처음 온 방문", "7": "7일 안에 다시", "30": "8~30일 만에 다시", o: "30일 넘어 다시" };
  function dur(s) { s = Math.round(s); return s >= 60 ? Math.floor(s / 60) + "분 " + (s % 60) + "초" : s + "초"; }
  function drawUse() {
    if (!UJ) return;
    var t = UJ[UP] || { n: 0, secs: 0, v: {}, e: {} };
    $("u-30").setAttribute("aria-pressed", String(UP === "d30")); $("u-7").setAttribute("aria-pressed", String(UP === "d7"));
    $("u-n").textContent = n(t.n); $("u-avg").textContent = t.n ? dur(t.secs / t.n) : "-";
    var ks = Object.keys(t.v).sort(function (a, b) { return t.v[b].s - t.v[a].s; });
    var mx = Math.max(1, ks.length ? t.v[ks[0]].s : 1);
    $("u-views").innerHTML = ks.length ? ks.map(function (k) {
      var o = t.v[k];
      return '<div class="row"><span>' + (VL[k] || k) + '</span><em><i style="width:' + Math.round(o.s / mx * 100) + '%"></i></em><b>' + n(o.n) + "번 · 평균 " + dur(o.s / o.n) + "</b></div>";
    }).join("") : '<p class="mut">아직 기록이 없어요. 사이트에 이 기능을 넣은 뒤부터 쌓여요.</p>';
    var es = Object.keys(t.e).sort(function (a, b) { return t.e[b] - t.e[a]; });
    $("u-ev").innerHTML = es.length ? es.map(function (k) { return '<div class="row"><span>' + (EL[k] || k) + '</span><em></em><b>' + n(t.e[k]) + "번</b></div>"; }).join("") : '<p class="mut">아직 기록이 없어요.</p>';
  }
  $("u-30").onclick = function () { UP = "d30"; drawUse(); };
  $("u-7").onclick = function () { UP = "d7"; drawUse(); };
  function load() {
    var k = getKey();
    if (!k) { show("login"); setTimeout(function () { $("pw").focus(); }, 0); return; }
    $("msg").textContent = "불러오는 중…";
    fetch("/stats", { headers: { "X-Admin-Key": k }, cache: "no-store" }).then(function (r) {
      if (r.status === 401) { setKey(""); show("login"); $("err").textContent = "비밀번호가 맞지 않아요."; $("msg").textContent = ""; return null; }
      if (!r.ok) throw new Error("서버 응답 " + r.status);
      return r.json();
    }).then(function (j) { if (j) draw(j); }).catch(function (e) { $("msg").textContent = "불러오지 못했어요: " + e.message; });
  }
  $("lf").onsubmit = function (e) { e.preventDefault(); var v = $("pw").value.trim(); if (!v) return; setKey(v); $("pw").value = ""; $("err").textContent = ""; load(); };
  $("out").onclick = function () { setKey(""); show("login"); $("msg").textContent = ""; };
  $("re").onclick = load;
  load();
})();
</script>
</body></html>`;
