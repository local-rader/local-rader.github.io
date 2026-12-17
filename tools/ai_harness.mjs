// AI 질문 서버(ai-worker/worker.js)를 그대로 불러와 시험한다. GitHub Actions에서 돌린다.
//   node tools/ai_harness.mjs regress audit/ai-questions.json audit/ai-results.json   실제 Claude API로 질문 (비용 발생, 토큰 기록)
//   node tools/ai_harness.mjs quota  audit/ai-quota.json                              횟수 제한 시험 (가짜 AI, 비용 없음)
// 저장소(KV)는 메모리로 흉내 낸다. 운영 KV·운영 기록에는 아무것도 남기지 않는다.
// 질문·답변은 시험 결과 파일에만 남고, 토큰 수는 API 응답의 usage에서 그대로 읽는다.
import fs from "node:fs";

const mode = process.argv[2];
const realFetch = globalThis.fetch;

function memKV() {
  const m = new Map();
  return {
    m,
    async get(k) { const v = m.get(k); return v ? v.v : null; },
    async put(k, v, o = {}) { m.set(k, { v: String(v), meta: o.metadata }); },
    async delete(k) { m.delete(k); },
    async list({ prefix = "", limit = 1000 } = {}) {
      const keys = [...m.keys()].filter((k) => k.startsWith(prefix)).slice(0, limit).map((name) => ({ name, metadata: m.get(name).meta }));
      return { keys, list_complete: true, cursor: "" };
    },
  };
}
const ectx = { waitUntil(p) { return p; } };
// Durable Object 흉내: 객체마다 저장소 하나, blockConcurrencyWhile은 한 번에 하나씩 실행(실제 보장과 같게)
function doNS(Cls) {
  const objs = new Map();
  return {
    objs,
    idFromName: (n) => n,
    get(id) {
      if (!objs.has(id)) {
        const m = new Map(); let lock = Promise.resolve();
        const tick = () => new Promise((r) => setTimeout(r, 5));
        const storage = { async get(k) { await tick(); return m.has(k) ? structuredClone(m.get(k)) : undefined; }, async put(k, v) { await tick(); m.set(k, structuredClone(v)); } };
        const state = { storage, blockConcurrencyWhile(fn) { const p = lock.then(fn); lock = p.catch(() => {}); return p; } };
        objs.set(id, new Cls(state));
      }
      const o = objs.get(id);
      return { fetch: (u, init) => o.fetch(new Request(u, init)) };
    },
  };
}

async function ask(worker, env, q, city = "cheongju", dev = "t1", place = "all", ip = "203.0.113.1") {
  const req = new Request("https://turnoko-ai.test/ask", {
    method: "POST",
    headers: { Origin: "https://turnoko.kr", "content-type": "application/json", "X-Device": ("harness-device-" + dev).padEnd(20, "0"), "CF-Connecting-IP": ip },
    body: JSON.stringify({ q, city, place }),
  });
  const t0 = Date.now();
  const r = await worker.fetch(req, env, ectx);
  return { status: r.status, ms: Date.now() - t0, body: await r.json() };
}

if (mode === "regress") {
  const [, , , qfile, out] = process.argv;
  const Q = JSON.parse(fs.readFileSync(qfile, "utf8"));
  const calls = [];
  globalThis.fetch = async (u, init) => {
    const url = String(u && u.url ? u.url : u);
    if (!url.startsWith("https://api.anthropic.com/")) return realFetch(u, init);
    const reqBody = JSON.parse(init.body);
    const r = await realFetch(u, init);
    const txt = await r.text();
    let j = {};
    try { j = JSON.parse(txt); } catch (e) {}
    calls.push({ status: r.status, model: j.model || reqBody.model, usage: j.usage || null, promptChars: init.body.length, stop: j.stop_reason });
    return new Response(txt, { status: r.status, headers: r.headers });
  };
  const { default: worker } = await import("../ai-worker/worker.js");
  const env = { QUOTA: memKV(), ANTHROPIC_API_KEY: process.env.ANTHROPIC_API_KEY, SALT: "harness", IP_WEEKLY_CAP: "100000", DAILY_CAP: "100000", ...(process.env.MODEL ? { MODEL: process.env.MODEL } : {}) };
  const res = [];
  for (const [i, t] of Q.entries()) {
    const c0 = calls.length;
    let r;
    try { r = await ask(worker, env, t.q, t.city || "cheongju", "q" + i, t.place || "all", "198.51.100." + (i % 250)); } catch (e) { r = { status: 0, body: { error: String(e) } }; }
    const my = calls.slice(c0);
    const ans = (r.body && r.body.answer) || "";
    const must = (t.must || []).filter((x) => !new RegExp(x).test(ans));
    const mustNot = (t.mustNot || []).filter((x) => new RegExp(x).test(ans));
    const usage = my.reduce((a, c) => {
      const u = c.usage || {};
      a.in += (u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0);
      a.out += u.output_tokens || 0;
      a.web += (u.server_tool_use && u.server_tool_use.web_search_requests) || 0;
      return a;
    }, { in: 0, out: 0, web: 0 });
    res.push({ id: t.id, cat: t.cat, city: t.city, q: t.q, expect: t.expect, status: r.status, ms: r.ms, answer: ans, error: r.body && r.body.error, places: r.body && r.body.places,
      auto: r.status === 200 && !must.length && !mustNot.length ? "통과" : "검토", missing: must, forbidden: mustNot,
      calls: my.length, model: my[0] && my[0].model, tokens: usage, promptChars: my[0] && my[0].promptChars });
    console.log(i + 1, t.id, r.status, res.at(-1).auto, usage, ans.slice(0, 90).replace(/\n/g, " "));
    fs.writeFileSync(out, JSON.stringify(res, null, 1));
  }
}

if (mode === "quota") {
  const [, , , out] = process.argv;
  // 가짜 AI: 정상 답 / 실패(500) / 느린 답을 고를 수 있다
  let behave = "ok", n = 0;
  globalThis.fetch = async (u, init) => {
    const url = String(u && u.url ? u.url : u);
    if (!url.startsWith("https://api.anthropic.com/")) return realFetch(u, init);
    n++;
    if (behave === "fail") return new Response("{}", { status: 500 });
    if (behave === "slow") await new Promise((r) => setTimeout(r, 300));
    return new Response(JSON.stringify({ model: "fake", stop_reason: "end_turn", content: [{ type: "text", text: "시험 답변" }], usage: { input_tokens: 1, output_tokens: 1 } }), { status: 200 });
  };
  const W = await import("../ai-worker/worker.js");
  const worker = W.default;
  const T = [];
  const rec = (name, ok, detail) => { T.push({ 시험: name, 결과: ok ? "통과" : "실패", 내용: detail }); console.log(ok ? "✔" : "✘", name, detail); };
  const base = () => ({ QUOTA: memKV(), ...(process.env.NO_DO ? {} : { QUOTA_DO: doNS(W.QuotaGate) }), ANTHROPIC_API_KEY: "fake", SALT: "harness", WEB_SEARCH: "off", ...(process.env.CONTEXT_URL ? { CONTEXT_URL: process.env.CONTEXT_URL } : {}) });

  // 1. 무료 주 5회
  let env = base(), st = [];
  for (let i = 0; i < 6; i++) st.push((await ask(worker, env, "율량동 허가 알려줘", "cheongju", "a")).status);
  rec("무료 주 5회: 5번 답, 6번째 막힘", st.slice(0, 5).every((s) => s === 200) && st[5] === 429, st.join(","));
  const q = await ask(worker, env, "율량동", "cheongju", "a");
  rec("한도 도달 응답에 남은 횟수·초기화 시점", q.body.remaining === 0 && /T00:00:00\+09:00$/.test(q.body.resetAt || ""), `remaining ${q.body.remaining} · resetAt ${q.body.resetAt} · ${String(q.body.message).slice(0, 40)}`);
  // 2. 다른 기기는 따로 센다, 같은 IP 주 10회 상한
  const s2 = [];
  for (let i = 0; i < 6; i++) s2.push((await ask(worker, env, "율량동", "cheongju", "b" + i)).status);
  rec("같은 인터넷 연결(IP) 주 10회 상한", s2.filter((s) => s === 200).length === 5 && s2.includes(429), "기기 a가 5번 쓴 뒤 다른 기기 6개: " + s2.join(","));
  // 3. AI 실패 시 차감 없음
  env = base(); behave = "fail"; n = 0;
  const f = await ask(worker, env, "율량동", "cheongju", "c");
  behave = "ok";
  const after = await worker.fetch(new Request("https://x/quota", { headers: { Origin: "https://turnoko.kr", "X-Device": "harness-device-c00000", "CF-Connecting-IP": "203.0.113.1" } }), env, ectx).then((r) => r.json());
  rec("AI 실패 시 횟수 차감 없음", f.status === 502 && after.used === 0, `상태 ${f.status} · 이후 사용 ${after.used} · AI 호출 ${n}번(재시도 포함)`);
  // 4. 동시 요청: 4번 쓴 상태에서 동시에 3번
  env = base(); behave = "slow";
  for (let i = 0; i < 4; i++) await ask(worker, env, "율량동", "cheongju", "d");
  const par = await Promise.all([1, 2, 3].map(() => ask(worker, env, "율량동", "cheongju", "d")));
  const okN = par.filter((r) => r.status === 200).length;
  rec("동시 요청 3번(남은 1번)일 때 1번만 답해야 함", okN === 1, `답한 수 ${okN} (KV는 원자적 차감이 안 돼 동시 요청이 한도를 넘을 수 있음)`);
  behave = "ok";
  // 5. 초기화 시점: 다음 월요일 0시
  const ra = q.body.resetAt ? new Date(q.body.resetAt) : null;
  rec("초기화 시점이 월요일 0시(한국)", !!ra && new Date(ra.getTime() + 9 * 3600e3).getUTCDay() === 1, String(q.body.resetAt));
  // 6. 긴 질문·빈 질문·다른 사이트
  env = base();
  const e1 = await ask(worker, env, "", "cheongju", "e");
  const e2 = await worker.fetch(new Request("https://x/ask", { method: "POST", headers: { Origin: "https://evil.example", "content-type": "application/json" }, body: "{}" }), env, ectx);
  rec("빈 질문 400, 다른 사이트 403", e1.status === 400 && e2.status === 403, `${e1.status} / ${e2.status}`);
  // 7. 질문 원문이 저장소에 남지 않음
  env = base();
  await ask(worker, env, "비밀문구XYZ 율량동", "cheongju", "g");
  const dump = JSON.stringify([...env.QUOTA.m.entries()]);
  rec("질문 원문을 저장하지 않음", !dump.includes("비밀문구XYZ"), `저장 키 ${env.QUOTA.m.size}개`);
  // 8. 기존 이용자: 이번 주 KV에 이미 3번 쓴 기록이 있으면 Durable Object도 3에서 시작
  env = base(); behave = "ok";
  const pre = await ask(worker, env, "율량동", "cheongju", "h");
  const uk = [...env.QUOTA.m.keys()].find((k) => k.startsWith("u:free:"));
  if (env.QUOTA_DO) {
    const env2 = { ...base(), QUOTA: env.QUOTA };          // 새 객체(배포 직후 상황), KV 기록은 그대로
    env2.QUOTA.m.set(uk, { v: "3" });
    const qq = await worker.fetch(new Request("https://x/quota", { headers: { Origin: "https://turnoko.kr", "X-Device": ("harness-device-h").padEnd(20, "0"), "CF-Connecting-IP": "203.0.113.1" } }), env2, ectx).then((r) => r.json());
    rec("배포 전 기존 사용 수 이어받기(KV 3 → 3)", qq.used === 3 && qq.remaining === 2, `used ${qq.used} remaining ${qq.remaining}`);
  }
  // 9. 동시 요청 중 하나가 실패해도 횟수 정확
  env = base(); behave = "slow";
  const p1 = ask(worker, env, "율량동", "cheongju", "k"), p2 = ask(worker, env, "율량동", "cheongju", "k");
  const rr = await Promise.all([p1, p2]);
  rec("답을 기다리는 중 같은 기기의 두 번째 질문은 받지 않음(중복 클릭)", rr.filter((r) => r.status === 200).length === 1 && rr.some((r) => r.body.error === "busy_user"), rr.map((r) => r.status + ":" + (r.body.error || "ok")).join(","));
  behave = "ok";
  fs.writeFileSync(out, JSON.stringify(T, null, 1));
}
