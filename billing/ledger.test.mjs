// node billing/ledger.test.mjs  → billing/test-result.json  (가짜 결제대행사로 모의 시험, 실제 결제 없음)
import fs from "node:fs";
import { Ledger } from "./ledger.mjs";

const base = JSON.parse(fs.readFileSync(new URL("./config.json", import.meta.url)));
const cfg = { ...base, salesOpen: true };   // 시험에서만 판매를 연다
let clock = Date.parse("2026-12-16T03:00:00Z");   // 수요일 정오(한국)
const now = () => clock;
const PG = { pays: new Map(), cancels: [],
  async verify(k) { return this.pays.get(k) || null; },
  async cancel(k, amt) { this.cancels.push([k, amt]); return { ok: true }; } };
const R = [];
const t = (name, ok, detail = "") => { R.push({ 시험: name, 결과: ok ? "통과" : "실패", 내용: detail }); console.log(ok ? "✔" : "✘", name, detail); };
const pay = async (L, acct, pid, opts = {}) => {
  const o = L.createOrder(acct, pid);
  const key = "pk_" + o.orderId;
  PG.pays.set(key, { status: opts.status || "DONE", amount: opts.amount ?? o.amount, orderId: opts.orderId || o.orderId });
  return { o, key, r: await L.confirm(o.orderId, key) };
};

// 1. 판매 전에는 주문을 받지 않음
t("판매 전(salesOpen=false) 주문 거부", new Ledger(base, PG, now).createOrder("u1", "pack20").reason === "sales_closed");

// 2. 무료 5회 → 추가 이용권 차감 순서
let L = new Ledger(cfg, PG, now);
for (let i = 0; i < 5; i++) { L.reserve("u1", "q" + i); L.commit("u1", "q" + i); }
t("무료 5회 뒤 이용권 없으면 거부", L.reserve("u1", "q5").reason === "no_credit");
let p = await pay(L, "u1", "pack20");
t("결제 확인 → 20회 지급", p.r.ok && L.status("u1").packs[0].left === 20, JSON.stringify(L.status("u1").packs));
const r1 = L.reserve("u1", "q6"); L.commit("u1", "q6");
t("무료 소진 후 이용권에서 1회 차감", r1.from === "pack" && L.status("u1").packs[0].left === 19);

// 3. 결제 위변조·중복
const dup = await L.confirm(p.o.orderId, p.key);
t("같은 결제 두 번 확인해도 한 번만 지급", dup.already && L.status("u1").packs[0].left === 19);
const bad = await pay(L, "u1", "pack20", { amount: 100 });
t("금액이 다르면 지급 안 함", !bad.r.ok && bad.r.reason === "amount_mismatch" && L.status("u1").packs.length === 1);
const fail = await pay(L, "u1", "pack20", { status: "ABORTED" });
t("결제 실패면 지급 안 함", !fail.r.ok && fail.r.reason === "not_paid");
const o2 = L.createOrder("u1", "pack20");
t("다른 주문에 쓴 결제키 재사용 거부", (await L.confirm(o2.orderId, p.key)).reason === "payment_reused");

// 4. AI 실패 시 돌려받기, 이중 요청·동시 요청
L.reserve("u1", "q7");
L.release("u1", "q7");
t("AI 실패 시 차감 취소", L.status("u1").packs[0].left === 19);
L.reserve("u1", "q8");
t("같은 요청 번호 두 번이면 거부", L.reserve("u1", "q8").reason === "duplicate");
t("한 계정 동시 질문 1개만", L.reserve("u1", "q9").reason === "busy");
clock += 3 * 60e3;
t("답 없이 2분 지난 요청은 자동 반환", L.status("u1").packs[0].left === 18 && L.reserve("u1", "q10").ok && L.status("u1").packs[0].left === 18, "q8 반환 후 q10 차감");
L.commit("u1", "q10");

// 5. 주가 바뀌면 무료 5회 다시
clock = Date.parse("2026-12-20T15:00:00Z");   // 월요일 0시(한국)
const r2 = L.reserve("u1", "q11"); L.commit("u1", "q11");
t("월요일 0시에 무료 5회 다시, 이용권보다 먼저 씀", r2.from === "free" && L.status("u1").free.left === 4);

// 6. 구독: 무료 다음, 이용권보다 먼저
const s = await pay(L, "u1", "plus_m");
for (let i = 0; i < 4; i++) { L.reserve("u1", "s" + i); L.commit("u1", "s" + i); }
const r3 = L.reserve("u1", "s4"); L.commit("u1", "s4");
t("무료 → 구독 → 이용권 순서", r3.from === "sub" && L.status("u1").sub.left === 99 && L.status("u1").packs[0].left === 18);

// 7. 환불: 7일 안, 남은 비율만큼
const before = PG.cancels.length;
const rf = await L.refund(s.o.orderId);
t("구독 7일 안 일부 사용 → 남은 비율 환불", rf.ok && rf.amount === Math.floor(4900 * 99 / 100 / 10) * 10, `환불 ${rf.amount}원`);
const pk2 = await pay(L, "u2", "pack20");
const rf2 = await L.refund(pk2.o.orderId);
t("이용권 미사용 → 전액 환불", rf2.ok && rf2.amount === 1900 && PG.cancels.length === before + 2);
clock += 8 * 864e5;
t("7일 지나면 환불 불가(서비스 잘못 제외)", (await L.refund(p.o.orderId)).reason === "window_over");
t("서비스 잘못이면 기간 지나도 전액", (await L.refund(p.o.orderId, "service_fault")).amount === 1900);

// 8. 만료·해지
L = new Ledger(cfg, PG, now);
const s2 = await pay(L, "u3", "plus_m");
L.cancelRenewal("u3");
t("정기결제 해지 → 이번 기간은 계속 사용", L.status("u3").sub && L.status("u3").sub.renew === false);
clock += 31 * 864e5;
t("구독 기간이 끝나면 남은 횟수 소멸(이월 없음)", L.status("u3").sub === null);
const pk3 = await pay(L, "u3", "pack20");
clock += 181 * 864e5;
t("추가 이용권 180일 지나면 만료", L.status("u3").packs.length === 0);

fs.writeFileSync(new URL("./test-result.json", import.meta.url), JSON.stringify(R, null, 1));
console.log(R.filter((x) => x.결과 === "통과").length + "/" + R.length + " 통과");
