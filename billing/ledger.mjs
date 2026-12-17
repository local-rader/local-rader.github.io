// 터놓고 AI 이용권 장부 (모의 구현 — 실제 결제·운영 서버에는 연결하지 않았다)
// 목적: 결제대행사를 정하기 전에 이용권 규칙(차감 순서·중복 방지·환불·만료·실패 시 미차감)을 코드와 시험으로 먼저 굳힌다.
// 운영에 붙일 때는 이 장부를 계정마다 하나씩 Cloudflare Durable Object(SQLite) 안에 두어, 한 계정의 요청이 차례대로 처리되게 한다.
// (지금 무료 횟수를 세는 KV는 동시에 들어온 요청을 한 번에 막지 못한다 — audit/ai-quota.json 시험 5번)
//
// 상품·가격·횟수는 config(billing/config.json)에서만 바꾼다. 코드에는 숫자를 박지 않는다.

const DAY = 864e5;

export function kstWeekKey(t) {
  const d = new Date(t + 9 * 3600e3);
  const mon = new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * DAY);
  return "w" + mon.toISOString().slice(0, 10);
}

export class Ledger {
  constructor(config, pg, now = () => Date.now()) {
    this.cfg = config;
    this.pg = pg;          // 결제대행사 어댑터: verify(paymentKey) → {status, amount, orderId}, cancel(paymentKey, amount)
    this.now = now;
    this.acct = new Map(); // 계정 id → {free:{wk,used}, sub, packs[], holds{}}
    this.orders = new Map(); // orderId → {acct, product, amount, status, paymentKey, granted, createdAt}
    this.paid = new Set();   // 처리한 paymentKey (중복 승인 방지)
    this.log = [];           // 결제 내역(관리자 확인용, 개인정보 없음)
  }
  _a(id) {
    if (!this.acct.has(id)) this.acct.set(id, { id, free: { wk: "", used: 0 }, sub: null, packs: [], holds: {} });
    return this.acct.get(id);
  }
  // ---------- 조회 ----------
  status(id) {
    const a = this._a(id), t = this.now(), wk = kstWeekKey(t);
    const freeUsed = a.free.wk === wk ? a.free.used : 0;
    const sub = a.sub && a.sub.end > t ? a.sub : null;
    const packs = a.packs.filter((p) => p.left > 0 && p.exp > t);
    return {
      free: { limit: this.cfg.free.perWeek, used: freeUsed, left: Math.max(0, this.cfg.free.perWeek - freeUsed) },
      sub: sub ? { product: sub.product, left: sub.left, periodEnd: new Date(sub.end).toISOString(), renew: sub.renew } : null,
      packs: packs.map((p) => ({ orderId: p.orderId, left: p.left, expires: new Date(p.exp).toISOString() })),
      total: Math.max(0, this.cfg.free.perWeek - freeUsed) + (sub ? sub.left : 0) + packs.reduce((s, p) => s + p.left, 0),
    };
  }
  // ---------- 질문 1번: 미리 잡아 두고(reserve) → 답을 받으면 확정(commit), 실패하면 돌려준다(release) ----------
  // 차감 순서: ① 이번 주 무료 → ② 월 구독 → ③ 추가 이용권(만료가 가까운 것부터)
  reserve(id, reqId) {
    const a = this._a(id), t = this.now(), wk = kstWeekKey(t);
    this._expireHolds(a, t);
    if (a.holds[reqId]) return { ok: false, reason: "duplicate" };          // 같은 요청 두 번(새로고침·이중 클릭)
    if (Object.keys(a.holds).length >= this.cfg.maxConcurrent) return { ok: false, reason: "busy" };
    if (a.free.wk !== wk) a.free = { wk, used: 0 };
    let from = null;
    if (a.free.used < this.cfg.free.perWeek) { a.free.used++; from = { k: "free" }; }
    else if (a.sub && a.sub.end > t && a.sub.left > 0) { a.sub.left--; from = { k: "sub" }; }
    else {
      const p = a.packs.filter((x) => x.left > 0 && x.exp > t).sort((x, y) => x.exp - y.exp)[0];
      if (p) { p.left--; from = { k: "pack", orderId: p.orderId }; }
    }
    if (!from) return { ok: false, reason: "no_credit", status: this.status(id) };
    a.holds[reqId] = { ...from, t, wk };
    return { ok: true, from: from.k };
  }
  commit(id, reqId) { const a = this._a(id); const h = a.holds[reqId]; if (!h) return false; delete a.holds[reqId]; return true; }
  release(id, reqId) {
    const a = this._a(id), h = a.holds[reqId];
    if (!h) return false;
    delete a.holds[reqId];
    if (h.k === "free" && a.free.wk === h.wk) a.free.used--;
    if (h.k === "sub" && a.sub) a.sub.left++;
    if (h.k === "pack") { const p = a.packs.find((x) => x.orderId === h.orderId); if (p) p.left++; }
    return true;
  }
  _expireHolds(a, t) {   // 서버가 죽어 확정·반환을 못 한 요청은 일정 시간 뒤 돌려준다
    for (const [k, h] of Object.entries(a.holds)) if (t - h.t > this.cfg.holdMs) this.release(a.id, k);
  }
  // ---------- 결제 ----------
  createOrder(id, productId) {
    if (!this.cfg.salesOpen) return { ok: false, reason: "sales_closed" };   // 실제 판매 전에는 주문 자체를 받지 않는다
    const p = this.cfg.products.find((x) => x.id === productId);
    if (!p) return { ok: false, reason: "no_product" };
    const orderId = "tn_" + this.now().toString(36) + Math.random().toString(36).slice(2, 8);
    this.orders.set(orderId, { acct: id, product: p.id, amount: p.price, status: "ready", createdAt: this.now() });
    return { ok: true, orderId, amount: p.price, name: p.name };
  }
  // 결제창이 끝나면 브라우저가 paymentKey를 보낸다 → 서버가 결제대행사에 직접 물어 금액·주문번호를 확인한 뒤에만 지급
  async confirm(orderId, paymentKey) {
    const o = this.orders.get(orderId);
    if (!o) return { ok: false, reason: "no_order" };
    if (o.status === "paid") return { ok: true, already: true };                // 같은 결제 두 번 확인 → 다시 지급하지 않음
    if (this.paid.has(paymentKey)) return { ok: false, reason: "payment_reused" };
    const v = await this.pg.verify(paymentKey);
    if (!v || v.status !== "DONE") { o.status = "failed"; return { ok: false, reason: "not_paid" }; }
    if (v.amount !== o.amount || v.orderId !== orderId) { o.status = "mismatch"; return { ok: false, reason: "amount_mismatch" }; }
    this.paid.add(paymentKey);
    o.status = "paid"; o.paymentKey = paymentKey; o.paidAt = this.now();
    this._grant(o, orderId);
    this.log.push({ t: this.now(), orderId, product: o.product, amount: o.amount, kind: "pay" });
    return { ok: true };
  }
  _grant(o, orderId) {
    const p = this.cfg.products.find((x) => x.id === o.product), a = this._a(o.acct), t = this.now();
    if (p.type === "pack") a.packs.push({ orderId, total: p.credits, left: p.credits, exp: t + p.validDays * DAY });
    if (p.type === "sub") {
      const start = a.sub && a.sub.end > t ? a.sub.end : t;     // 기간 중 갱신이면 이어서
      a.sub = { product: p.id, orderId, left: p.monthlyCredits, start, end: start + p.periodDays * DAY, renew: true };
    }
    o.granted = true;
  }
  // ---------- 취소·환불 ----------
  // 정책(cfg.refund): 결제 후 refundDays일 안이면 남은 횟수 비율만큼 환불, 하나도 안 썼으면 전액. 그 뒤는 환불 없음(법정 사유 제외).
  async refund(orderId, reason = "user") {
    const o = this.orders.get(orderId);
    if (!o || o.status !== "paid") return { ok: false, reason: "not_refundable" };
    const t = this.now(), a = this._a(o.acct), p = this.cfg.products.find((x) => x.id === o.product);
    const inWindow = t - o.paidAt <= this.cfg.refund.days * DAY;
    if (!inWindow && reason !== "service_fault") return { ok: false, reason: "window_over" };
    let total, left;
    if (p.type === "pack") { const pk = a.packs.find((x) => x.orderId === orderId); total = pk.total; left = pk.left; }
    else { total = p.monthlyCredits; left = a.sub && a.sub.orderId === orderId ? a.sub.left : 0; }
    const amount = reason === "service_fault" || left === total ? o.amount : Math.floor((o.amount * left) / total / 10) * 10;
    if (amount <= 0) return { ok: false, reason: "nothing_left" };
    const c = await this.pg.cancel(o.paymentKey, amount);
    if (!c || !c.ok) return { ok: false, reason: "pg_cancel_failed" };
    if (p.type === "pack") a.packs = a.packs.filter((x) => x.orderId !== orderId);
    else if (a.sub && a.sub.orderId === orderId) a.sub = null;
    o.status = amount === o.amount ? "refunded" : "partially_refunded"; o.refunded = amount;
    this.log.push({ t, orderId, product: o.product, amount: -amount, kind: "refund" });
    return { ok: true, amount };
  }
  // 정기결제 해지: 다음 결제만 멈추고, 이번 기간 남은 횟수는 기간 끝까지 쓴다
  cancelRenewal(id) { const a = this._a(id); if (!a.sub) return false; a.sub.renew = false; return true; }
}
