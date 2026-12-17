// 운영 AI 서버 실제 점검 (실제 질문 약 9번 — 비용 약 50원): 무료 횟수 동시 요청·중복 클릭·실패 미차감, 대표 질문 3개
import fs from "node:fs";
const cfg = fs.readFileSync("config.js", "utf8");
const U = (/aiEndpoint\s*:\s*["']([^"']+)/.exec(cfg) || [])[1].replace(/\/+$/, "");
const run = Date.now().toString(36);
const H = (dev) => ({ Origin: "https://turnoko.kr", "content-type": "application/json", "X-Device": ("prodcheck-" + run + "-" + dev).padEnd(24, "0") });
const ask = async (dev, q, city = "cheongju") => { const t0 = Date.now(); const r = await fetch(U + "/ask", { method: "POST", headers: H(dev), body: JSON.stringify({ q, city, place: "all" }) }); return { s: r.status, ms: Date.now() - t0, j: await r.json() }; };
const quota = async (dev) => (await fetch(U + "/quota", { headers: H(dev) })).json();
const R = [];
const rec = (n, ok, d) => { R.push({ 점검: n, 결과: ok ? "통과" : "실패", 내용: d }); console.log(ok ? "✔" : "✘", n, d); };
// 1. 대표 질문 3개 (기기 a: 3번 사용)
for (const [q, c, must] of [["연수동 인구 어때?", "cheongju", /충주|연수동/], ["율량동에서 3억 이하로 살 수 있는 아파트 알려줘", "cheongju", /실거래|중앙값/], ["복대동 지웰시티 주차 어때?", "cheongju", /세대당/]]) {
  const r = await ask("a", q, c);
  rec("운영 AI: " + q, r.s === 200 && must.test(r.j.answer || ""), `${r.s} ${r.ms}ms 남은 ${r.j.remaining} | ${(r.j.answer || r.j.message || "").slice(0, 120).replace(/\n/g, " ")}`);
}
// 2. 남은 2번에서 1번 더 쓰고(4/5), 동시에 3번 → 1번만 답해야 함
const r4 = await ask("a", "율량동 최근 허가 몇 건이야?");
const par = await Promise.all([1, 2, 3].map(() => ask("a", "가경동 인구 어때?")));
const ok = par.filter((x) => x.s === 200).length;
const q1 = await quota("a");
rec("남은 1번에서 동시 3번 → 1번만 답", r4.s === 200 && ok === 1 && q1.used === 5 && q1.remaining === 0, `답 ${ok} · ${par.map((x) => x.s + ":" + (x.j.error || "ok")).join(",")} · 이후 사용 ${q1.used}/5`);
const r6 = await ask("a", "율량동 어때?");
rec("다 쓴 뒤 6번째는 막힘", r6.s === 429 && r6.j.error === "limit", `${r6.s} ${r6.j.error} · ${String(r6.j.message).slice(0, 50)}`);
// 3. 새 기기에서 중복 클릭(동시 2번) → 1번만 답, 사용 1
const dup = await Promise.all([ask("b", "율량동 어때?"), ask("b", "율량동 어때?")]);
const q2 = await quota("b");
rec("중복 클릭(동시 2번) → 1번만 답·1번만 차감", dup.filter((x) => x.s === 200).length === 1 && q2.used === 1, `${dup.map((x) => x.s + ":" + (x.j.error || "ok")).join(",")} · 사용 ${q2.used}`);
fs.mkdirSync("audit", { recursive: true });
fs.writeFileSync("audit/prod-check.json", JSON.stringify(R, null, 1));
