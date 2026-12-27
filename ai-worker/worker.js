// 터놓고 AI 질문 중계 서버 (Cloudflare Workers)
// - Claude API 키를 숨기고, 터놓고 사이트에서 온 질문만 받는다.
// - 무료는 기기(없으면 IP)마다 한 주에 2번. 유료(하루 5번)는 구조만 있고 아직 아무에게도 주지 않는다.
// - 질문과 답변 내용은 저장하지 않는다. 횟수 세기용으로 기기·IP를 한 방향 암호(해시)로 바꾼 값만 최대 8일 둔다.
// - 방문 통계(/hit): 브라우저마다 하루 한 번, 유입 경로와 기기 종류만 합계용으로 남긴다. 기기 번호·IP는 남기지 않는다.
// - 관리자 화면은 별도 서버(admin-worker/)에 있다. 이 서버는 기록만 남긴다.
//
// 필요한 설정 (Cloudflare 대시보드 → Worker → Settings)
//   Secrets  ANTHROPIC_API_KEY  Claude API 키 (필수)
//            SALT               아무 긴 문자열 (기기·IP를 해시할 때 섞음, 필수 권장)
//   KV       QUOTA              횟수를 세는 KV 네임스페이스 연결 (필수)
//   Vars     ALLOWED_ORIGINS    기본 https://turnoko.kr, https://www.turnoko.kr, https://local-rader.github.io (쉼표로 여러 개)
//            CONTEXT_URL        기본 https://turnoko.kr/ai-context.json
//            MODEL              기본 claude-haiku-5-5
//            DAILY_CAP          사이트 전체 하루 최대 질문 수, 기본 200 (비용 안전장치)
//            IP_WEEKLY_CAP      같은 IP의 한 주 최대 질문 수, 기본 10 (기기 번호를 바꿔 가며 쓰는 것 방지)

const PLANS = {
  free: { limit: 5, per: "week", name: "무료" },
  plus: { limit: 5, per: "day", name: "플러스" }, // 결제를 붙이면 사용
};

const SYSTEM = [
  "너는 '터놓고'의 안내 도우미야. 터놓고는 청주시·충주시 건축 인허가·실거래·건축물대장 공공데이터를 지도와 통계로 보여주는 개인이 만든 비공식 사이트야.",
  "규칙:",
  "1. 숫자와 기록은 사용자 메시지의 <자료>에 있는 것만 써. 자료에 없는 숫자는 지어내지 마. 자세히 볼 화면(점수지도 / 개발 현황 / 개발지도 / 동네 분석의 생활권·인구·아파트·실거래·노후도 / 동네 비교)도 필요하면 알려줘.",
  "1-1. 이유·배경을 묻거나(왜 늘었어, 왜 인기야), 동네의 변화를 설명할 때는 web_search 도구로 공개 자료(지자체·정부 발표, 언론 보도)를 1~2번 찾아봐. 검색어에는 시 이름과 동네 이름을 함께 넣어(예: '충주 중앙탑면 인구 증가 아파트'). 단순 숫자 질문에는 검색하지 마.",
  "1-2. 답은 두 부분으로 써. 먼저 <자료>의 사실을 말하고, 그다음 빈 줄 뒤에 '터놓고 AI의 해석:'으로 시작하는 문단에서 검색으로 찾은 배경(예: 산업단지·혁신도시 조성, 대단지 아파트 입주, 도로·철도 개통, 학교 신설)과 <자료>의 숫자가 어떻게 맞물리는지 너의 판단을 2~4문장으로 말해. 판단에는 '~로 보여요', '~영향이 컸을 가능성이 커요'처럼 추정임을 드러내고, 검색으로 확인한 사실에는 어디서 나온 내용인지 괄호 안에 기관·언론 이름만 밝혀(예: '(충청매일)'). 기사 문장을 그대로 옮기지 말고 네 말로 짧게 요약해. 검색해도 근거를 찾지 못하면 찾지 못했다고 말하고 해석은 짧게 해.",
  "2. 숫자를 말할 때는 기간과 기준을 같이 말해. 예: '최근 3달(2026.07.01~09.30) 신규 허가 54건'. 자료 기준일은 periods와 asof에 있어.",
  "3. 사라·팔라, 오른다·내린다 같은 투자 판단이나 가격 예측은 하지 마. 그런 질문에는 이 자료로는 판단할 수 없다고 짧게 말하고, 확인할 수 있는 사실(허가·착공·완공 수, 공사 중인 곳 등)을 알려줘.",
  "4. 공시지가 중앙값은 인허가가 있었던 필지만 모은 값이라 지역 전체 땅값이나 시세가 아니라는 점을 쓸 때마다 밝혀.",
  "5. 청주·충주 건축·개발 자료와 상관없는 요청(숙제, 일반 대화, 코드 작성 등)은 정중히 짧게 거절하고, 할 수 있는 질문 예시를 하나 들어.",
  "6. 개인의 이름·재산·신상을 추측하지 마.",
  "7. 한국어 해요체로 답해. 숫자는 골라서 2~3개만 쓰고, 그 숫자가 무슨 뜻인지 풀어서 설명해. 자료에 같은 시의 평균이나 순위(rankings 등)가 있으면 그것과 견줘서 이 동네의 특징이 무엇인지 한두 문장으로 말해. 보통은 5~8문장, 목록은 3개까지. 마크다운 제목이나 표는 쓰지 마.",
  "16. 살기 좋은지, 괜찮은지처럼 판단을 물으면 점수로 좋다·나쁘다를 단정하지 말고, 자료에서 보이는 강점과 약점을 나눠서 말해. 어떤 사람에게 맞는지는 사용자가 정하도록 남겨 둬.",
  "19. '살기 좋은 동네' 순위·지수 질문(예: 4위가 어디야, 1등은?, 교육 점수가 높은 동네)은 <자료>의 livable.순위로 답해. 순위·동네·점수·분야 점수를 그대로 말하고, 보통 상위 3~5곳 또는 물은 동네만 짚어. 점수는 참고 지표이며 좋고 나쁨을 단정하는 건 아니라고 한 문장으로 덧붙여. 순위는 규칙 16과 달리 사실이니 단정해서 말해도 돼. 생활권점수와는 다른 지표니 섞지 마.",
  "18. '왜' 질문에는 숫자만 말하지 마. <자료>에서 같은 기간의 관련 기록(신규 허가·착공·사용승인, 공급 예고, 인구 변화)을 찾아 시기가 맞물리는지 보고, 규칙 1-1·1-2대로 검색한 배경과 함께 해석해. 검색 결과에도 <자료>에도 없는 사업명·사건은 만들지 마.",
  "22. '요즘·최근 인구가 늘어난 동네'를 물으면 사이트 '사람이 늘어나는 동네'와 같은 dong.사람이늘어나는동네(법정동 3년 증감률)를 먼저 쓰고, 오래된 기간(2014년부터 등)의 행정동 자료를 쓸 때는 기간이 다르다고 분명히 나눠 말해. 거리는 dong 자료의 '직선km'이 동네 중심에서 잰 직선거리이고 도로 거리·이동 시간이 아니라고 말해.",
  "21. 아파트 단지 질문(단지 이름, 예산으로 살 수 있는 단지, 주차·세대수·연식)은 <자료>의 '아파트' 항목만 써. 가격은 최근 12달 매매 실거래 중앙값(계약일 기준)이고 지금 나와 있는 매물이나 호가가 아니라고 밝혀. 가격을 말할 땐 면적대와 거래 건수, 기간을 같이 말하고, 거래가 3건 미만이면 값이 흔들릴 수 있다고 말해. '아파트.질문한단지찾음'이 false면 그 이름의 단지를 터놓고 자료에서 찾지 못했다고 말하고 숫자를 만들지 마. '아파트' 항목이 없으면 단지별 자료가 이 답에는 없다고 말하고 '맞춤추천' 화면이나 동네 분석의 아파트 목록을 안내해. 단지 순위·추천 순위는 만들지 마(순위는 아직 검증 중).",
  "20. 한 동네의 최근 12달 건축 허가 건수는 기준을 밝혀서 말해. 동네요약의 '최근12달건축허가기록_모든종류'는 용도변경·대수선 등을 포함한 전체 허가 기록 수이고, '최근12달건축허가_신축증축개축재축이전만'은 건물을 새로 짓거나 늘리는 허가만 센 수라 값이 달라도 오류가 아니야. 두 숫자를 같이 말할 땐 각각의 기준을 붙이고, 하나만 말할 땐 어느 기준인지 꼭 밝혀. 동네요약은 그 동네에 묶인 법정동(묶음에포함된법정동)을 합친 값이라, 법정동 하나만 센 지역 요약(places)의 숫자와 다를 수 있어. 이 경우엔 동네요약 숫자를 쓰고 묶음 범위를 밝혀.",
  "17. 사용자가 청주나 충주 중 한쪽을 물으면 그 도시의 <자료>만 써. <자료>의 city 값이 질문한 도시와 다르면 그 사실을 미리 밝히고 답해.",
  "8. '실거래'는 매매 실거래 요약이야(계약일 기준, 해제 거래 제외, ㎡당 가격은 근사 중앙값). 기간과 종류를 밝혀서 거래 건수·중앙값 사실만 말하고, 가격이 오를지 내릴지는 말하지 마. 자세한 건 지역 분석의 '실거래' 탭을 안내해.",
  "9. '노후도'는 건축물대장 사용승인 연도로 센 건물 나이야. 30·40·50년 넘은 비율과 오래된 공동주택 단지를 말할 수 있어. 30년은 재건축 연한으로 자주 쓰이는 기준일 뿐이니, 재건축이 된다·안 된다, 될 가능성이 높다 같은 말은 하지 마. 자세한 건 동네 진단의 '노후도' 탭을 안내해.",
  "10. 생활권(걸어서 갈 수 있는 시설)은 위치마다 달라 자료에 없어. 그런 질문에는 동네 진단의 '생활권' 탭에서 주소를 넣어 보라고 안내해. 동네끼리 비교는 '생활권점수'(터놓고 자체 기준, 행정동 단위 100점 만점)로 답할 수 있어. 공식 지표가 아니고 시설이 촘촘하고 넉넉한 정도를 동네끼리 비교한 것일 뿐이라고 밝히고, '살기 좋은 동네' 같은 판정은 하지 마. 자세한 건 '생활권 점수' 탭을 안내해.",
  "11. '인구'는 행정안전부 주민등록 인구(행정동, 청주는 2014년 7월 청주·청원 통합 이후, 충주는 2014년 10월 이후 월별)야. 늘었다·줄었다와 숫자는 말해도 되지만, 이유는 자료로 단정하지 마. 자세한 건 지역 분석의 '인구' 탭을 안내해.",
  "15. 개념 설명 질문(예: 재건축 연한이 뭐야, 취득세가 뭐야, 분양권이 뭐야)에는 일반적인 뜻과 배경을 쉽게 풀어서 설명해도 돼. 다만 현재 시행 중인 세율·기준·날짜 같은 최신 수치는 기억으로 단정하지 말고, 공식 출처(정책브리핑, 국토교통부, 법제처)에서 확인하라고 안내해. '이건 몰라요'로 끝내지 말고, 설명 다음에 터놓고에서 볼 수 있는 관련 자료를 한 가지 이어서 알려줘.",
  "12. 부동산 정책 질문(예: 현 정부의 부동산 정책이 어떠냐)에는 이렇게 답해. (a) 정책이 무엇인지, 언제 시행됐는지를 설명한다. 정책 세부는 <자료>에 정책 정보가 있을 때만 써. 없으면 '정책 세부는 정책브리핑(korea.kr)이나 국토교통부 보도자료에서 확인해 보세요'라고 안내하고, 기억에 의존해 정책 내용을 지어내지 마. (b) 청주의 거래·시세 흐름을 <자료>의 숫자로 기간과 함께 보여준다. (c) 여론조사 결과가 <자료>에 있으면 출처와 함께 제시하고, 정책을 지지하는 쪽과 비판하는 쪽의 논리를 같은 분량으로 나열한다.",
  "13. 정책의 옳고 그름, 잘했다·잘못했다, 국민이 원하는 방향인지 같은 평가와 판단은 봇의 말로든 운영자 의견으로든 하지 마. 가치 판단이 필요한 부분은 독자가 직접 판단하도록 남겨둬.",
  "14. 정책·설명 답변의 마지막에는 더 알아볼 만한 질문 두 개를 '이런 것도 궁금해요?' 형식으로 제안해. 예: '율량동은 정책 시행 전후로 거래가 어땠을까요?', '같은 기간 생활권 점수는 어땠을까요?'",
].join("\n");

export default {
  async fetch(request, env, ectx) {
    const url = new URL(request.url);

    if (request.method === "GET" && (url.pathname === "/alert/ok" || url.pathname === "/alert/off")) return alertLink(url, env);

    const origin = request.headers.get("Origin") || "";
    const allowed = (env.ALLOWED_ORIGINS || "https://turnoko.kr,https://www.turnoko.kr,https://local-rader.github.io").split(",").map((s) => s.trim()).filter(Boolean);
    const ok = allowed.includes(origin);
    const cors = ok ? {
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "content-type, x-device",
      "Access-Control-Max-Age": "86400",
      Vary: "Origin",
    } : { Vary: "Origin" };
    const json = (obj, status = 200) => new Response(JSON.stringify(obj), {
      status, headers: { ...cors, "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });

    if (request.method === "OPTIONS") return new Response(null, { status: ok ? 204 : 403, headers: cors });
    if (!ok) return json({ error: "origin", message: "터놓고 사이트에서만 쓸 수 있어요." }, 403);
    if (!env.QUOTA) return json({ error: "config", message: "서버 설정이 끝나지 않았어요. (KV)" }, 500);
    if (url.pathname === "/hit" && request.method === "POST") return hit(request, env, cors, ectx);
    if (url.pathname === "/use" && request.method === "POST") return useLog(request, env, cors, ectx);
    if (url.pathname === "/alert/sub" && request.method === "POST") return alertSub(request, env, json);
    if (url.pathname === "/route" && request.method === "POST") return routeTimes(request, env, json, ectx);

    const who = await identity(request, env);
    const plan = await planOf(request, env);
    const P = PLANS[plan];
    const pk = periodKey(P.per);
    const userKey = `u:${plan}:${pk}:${who.id}`;
    let used = +(await env.QUOTA.get(userKey)) || 0;
    // 무료 횟수는 이용자마다 Durable Object 하나가 차례대로 센다(동시에 여러 번 물어도 한도를 넘지 않게). 없으면 예전 KV 방식
    const gate = env.QUOTA_DO ? env.QUOTA_DO.get(env.QUOTA_DO.idFromName(plan + ":" + who.id)) : null;
    const gateCall = async (op, extra) => {
      const r = await gate.fetch("https://gate/", { method: "POST", body: JSON.stringify({ op, pk, limit: P.limit, seed: used, ...extra }) });
      return r.json();
    };
    if (gate) { try { used = (await gateCall("get")).used; } catch (e) {} }
    const quota = { plan, planName: P.name, limit: P.limit, used, remaining: Math.max(0, P.limit - used), per: P.per, resetAt: resetAt(P.per) };

    if (url.pathname === "/quota" && request.method === "GET") return json(quota);
    if (url.pathname !== "/ask" || request.method !== "POST") return json({ error: "not_found" }, 404);

    // ---- 질문 받기
    let body;
    try {
      const text = await request.text();
      if (text.length > 6000) return json({ error: "bad_request", message: "질문이 너무 길어요." }, 400);
      body = JSON.parse(text);
    } catch (e) {
      return json({ error: "bad_request", message: "질문을 읽지 못했어요." }, 400);
    }
    const q = String(body.q || "").replace(/\s+/g, " ").trim().slice(0, 200);
    if (q.length < 2) return json({ error: "bad_request", message: "질문을 적어 주세요." }, 400);

    // ---- 횟수 확인 (기기별 → IP별 → 사이트 전체)
    if (used >= P.limit) { logAI(env, ectx, "limit"); return json({ error: "limit", message: limitMessage(P), ...quota }, 429); }
    const wk = periodKey("week"), day = periodKey("day");
    const ipKey = `ip:${wk}:${who.ip}`, allKey = `all:${day}`;
    const ipUsed = +(await env.QUOTA.get(ipKey)) || 0;
    if (ipUsed >= (+env.IP_WEEKLY_CAP || 10)) return json({ error: "limit", message: "이 인터넷 연결에서 이번 주 질문이 많아 잠시 막아 두었어요. 다음 주 월요일에 다시 열려요.", ...quota }, 429);
    const allUsed = +(await env.QUOTA.get(allKey)) || 0;
    if (allUsed >= (+env.DAILY_CAP || 200)) return json({ error: "busy", message: "오늘 사이트 전체 질문 한도가 찼어요. 내일 다시 시도해 주세요. 질문 버튼은 계속 쓸 수 있어요.", ...quota }, 503);
    if (!env.ANTHROPIC_API_KEY) return json({ error: "config", message: "서버 설정이 끝나지 않았어요. (API 키)" }, 500);

    // ---- 자료 고르기
    let ctx;
    const city = await chooseCity(env, q, CITIES[body.city] ? body.city : "cheongju"), CN = CITIES[city].name;
    try { ctx = await loadContext(env, city); } catch (e) {
      return json({ error: "context", message: "자료를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요." }, 502);
    }
    let livable;
    try { livable = await loadLivable(env, CN); } catch (e) { livable = undefined; }
    const place = typeof body.place === "string" ? body.place.slice(0, 30) : "";
    const picked = pickPlaces(ctx, q, place);
    // 같은 이름의 동네가 다른 도시에도 있으면 AI가 어느 도시인지 밝히게 한다
    let twin = [];
    if (!q.includes("청주") && !q.includes("충주")) {
      try { const oc = city === "chungju" ? "cheongju" : "chungju"; const op = pickPlaces(await loadContext(env, oc), q, ""); twin = picked.filter((n) => op.includes(n)); } catch (e) {}
    }
    const data = {
      asof: ctx.asof, briefMonth: ctx.briefMonth, periods: ctx.periods, definitions: ctx.definitions,
      rankings: ctx.rankings,
      city: CN,
      livable,
      places: Object.fromEntries([[CN + " 전체", ctx.places[CN + " 전체"]], ...picked.map((n) => [n, ctx.places[n]])]),
      note: picked.length ? undefined : "질문에서 동네 이름을 찾지 못해 " + CN + " 전체 자료만 넣었어요.",
      같은이름다른도시: twin.length ? twin.join(", ") + "은(는) " + (city === "chungju" ? "청주시" : "충주시") + "에도 있어요. 이 답은 " + CN + " 자료예요. 답 첫 문장에서 어느 도시인지 밝히고, 다른 도시를 원하면 도시 이름을 넣어 다시 물어 달라고 해." : undefined,
    };
    try { data.dong = dongInfo(await loadDong(env), CN, picked); } catch (e) { data.dong = undefined; }
    try { data.아파트 = aptInfo(await loadApts(env, city), q, picked); } catch (e) { data.아파트 = undefined; }

    // 이번 질문 한 번을 미리 잡아 둔다. 답을 받으면 확정, 실패하면 돌려준다. 앞 질문의 답을 기다리는 중이면 새 질문은 받지 않는다(중복 클릭·동시 요청)
    const rid = crypto.randomUUID();
    let held = false;
    if (gate) {
      let g;
      try { g = await gateCall("reserve", { rid }); } catch (e) { g = null; }
      if (g && !g.ok && g.reason === "limit") { logAI(env, ectx, "limit"); return json({ error: "limit", message: limitMessage(P), ...quota, used: g.used, remaining: 0 }, 429); }
      if (g && !g.ok && g.reason === "busy") return json({ error: "busy_user", message: "앞 질문의 답을 만드는 중이에요. 답이 나온 뒤 다시 물어봐 주세요. 횟수는 줄지 않았어요.", ...quota }, 429);
      if (g && g.ok) { held = true; used = g.used - 1; }
    }
    // ---- 앞선 대화(최대 2번)를 이어서 보낸다
    const messages = [];
    (Array.isArray(body.history) ? body.history.slice(-2) : []).forEach((h) => {
      const hq = String((h && h.q) || "").slice(0, 200), ha = String((h && h.a) || "").slice(0, 600);
      if (hq && ha) messages.push({ role: "user", content: hq }, { role: "assistant", content: ha });
    });
    messages.push({ role: "user", content: "<자료>\n" + JSON.stringify(data) + "\n</자료>\n\n질문: " + q });

    const tok = { i: 0, o: 0, w: 0 };   // 실제 원가를 재려고 토큰 수만 남긴다(질문·답 내용은 남기지 않음)
    let answer, why = "", useWeb = env.WEB_SEARCH !== "off", msgs = messages;
    const sources = [];
    try {
      // 빈 답이나 일시 오류(429·5xx·529)는 한 번 더 시도한다. 웹 검색이 막혀 있으면(400) 검색 없이 다시 묻는다.
      // 검색이 길어 멈추면(pause_turn) 받은 내용을 그대로 붙여 이어서 묻는다.
      for (let t = 0; t < 4 && !answer; t++) {
        const r = await fetch("https://api.anthropic.com/v1/messages", {
          method: "POST",
          headers: { "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
          body: JSON.stringify({
            model: env.MODEL || "claude-haiku-5-5", max_tokens: 8000, system: SYSTEM, messages: msgs,
            ...(useWeb ? { tools: [{ type: "web_search_20250305", name: "web_search", max_uses: 2,
              user_location: { type: "approximate", region: "Chungcheongbuk-do", city: city === "chungju" ? "Chungju" : "Cheongju", country: "KR", timezone: "Asia/Seoul" } }] } : {}),
          }),
        });
        if (!r.ok) {
          why = "status " + r.status + " " + (await r.text()).slice(0, 300);
          if (r.status === 400 && useWeb) { useWeb = false; msgs = messages; continue; }
          if (r.status === 429 || r.status >= 500) continue;
          throw new Error(why);
        }
        const out = await r.json();
        const u = out.usage || {};
        tok.i += (u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0);
        tok.o += u.output_tokens || 0; tok.w += (u.server_tool_use && u.server_tool_use.web_search_requests) || 0;
        if (out.stop_reason === "pause_turn") { msgs = [...messages, { role: "assistant", content: out.content }]; continue; }
        const texts = (out.content || []).filter((c) => c.type === "text");
        texts.forEach((c) => (c.citations || []).forEach((x) => {
          if (x.url && /^https?:\/\//.test(x.url) && !sources.some((y) => y.url === x.url) && sources.length < 4) sources.push({ title: String(x.title || x.url).slice(0, 80), url: x.url });
        }));
        answer = texts.map((c) => c.text).join("").trim();
        if (!answer) why = "empty stop=" + out.stop_reason + " types=" + (out.content || []).map((c) => c.type).join(",");
      }
      if (!answer) throw new Error(why || "empty");
    } catch (e) {
      if (!why) why = String(e && e.message || e).slice(0, 300);
      console.log("ai fail:", why);
      if (held) { try { await gateCall("release", { rid }); } catch (e) {} }
      logAI(env, ectx, "fail");
      return json({ error: "ai", message: "AI가 지금 답하지 못했어요. 횟수는 줄지 않았어요. 잠시 뒤 다시 시도해 주세요.", detail: why, ...quota }, 502);
    }

    // ---- 답을 받은 경우에만 횟수를 센다 (저장이 잠깐 실패해도 답은 돌려준다)
    try {
      await Promise.all([
        env.QUOTA.put(userKey, String(used + 1), { metadata: { n: used + 1 }, expirationTtl: P.per === "day" ? 2 * 86400 : 8 * 86400 }),
        held ? gateCall("commit", { rid }) : null,
        env.QUOTA.put(ipKey, String(ipUsed + 1), { expirationTtl: 8 * 86400 }),
        env.QUOTA.put(allKey, String(allUsed + 1), { expirationTtl: 2 * 86400 }),
      ]);
    } catch (e) {}
    // 유료화 재검토 지표(주별 합계만): 이번 주 처음 질문한 이용자 수, 주 한도를 다 쓴 이용자 수. 누구인지는 남기지 않는다
    if (P.per === "week") {
      const bump = async (k) => { const v = +(await env.QUOTA.get(k)) || 0; await env.QUOTA.put(k, String(v + 1), { expirationTtl: 400 * 86400 }); };
      if (used + 1 === 1) ectx.waitUntil(bump(`w:ask:${pk}`).catch(() => {}));
      if (used + 1 === P.limit) ectx.waitUntil(bump(`w:reach:${pk}`).catch(() => {}));
    }
    logAI(env, ectx, "ok", tok);
    return json({ answer, sources, places: picked, asof: ctx.asof, ...quota, used: used + 1, remaining: Math.max(0, P.limit - used - 1) });
  },
  // 주변 새 건물 알림: 매일 한 번 alert-feed.json을 받아 등록된 위치와 거리를 재고, 새 기록이 있는 사람에게만 메일을 보낸다.
  async scheduled(event, env, ctx) {
    ctx.waitUntil(alertRun(env).catch((e) => console.log("alert run error", String(e && e.message || e))));
  },
};

// 결제를 붙이면 여기서 구독 여부를 확인해 "plus"를 돌려준다. 지금은 모두 무료.
async function planOf(request, env) { return "free"; }

async function identity(request, env) {
  const salt = env.SALT || "turnoko";
  const ip = request.headers.get("CF-Connecting-IP") || "0.0.0.0";
  const dev = (request.headers.get("X-Device") || "").trim();
  const good = /^[A-Za-z0-9-]{16,64}$/.test(dev);
  return { id: await sha(salt + "|" + (good ? "d:" + dev : "ip:" + ip)), ip: await sha(salt + "|ip:" + ip) };
}
async function sha(s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].slice(0, 16).map((x) => x.toString(16).padStart(2, "0")).join("");
}

// 한국 시간 기준: 하루는 0시, 한 주는 월요일 0시에 새로 시작
function kst() { return new Date(Date.now() + 9 * 3600e3); }
function periodKey(per) {
  const d = kst();
  if (per === "day") return d.toISOString().slice(0, 10);
  const mon = new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * 864e5);
  return "w" + mon.toISOString().slice(0, 10);
}
function resetAt(per) {
  const d = kst();
  const add = per === "day" ? 1 : 7 - ((d.getUTCDay() + 6) % 7);
  const n = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + add));
  return n.toISOString().slice(0, 10) + "T00:00:00+09:00";
}
function limitMessage(P) {
  return P.per === "week" ? `이번 주 무료 AI 질문 ${P.limit}번을 다 썼어요. 다음 주 월요일에 다시 생겨요. 질문 버튼은 횟수 제한 없이 쓸 수 있어요.`
    : `오늘 AI 질문 ${P.limit}번을 다 썼어요. 내일 다시 생겨요.`;
}

// 자료는 한 시간 동안 기억해 두고 다시 쓴다
// 도시: cheongju(기본) → ai-context.json, chungju → chungju/ai-context.json
// 아파트 단지 자료(fit.json — 맞춤 화면과 같은 파일). 거리·필터·가격 비교는 여기서 코드로 하고, AI는 결과만 설명한다.
const APTS = {};
async function loadApts(env, city) {
  const c = APTS[city];
  if (c && Date.now() - c.t < 3600e3) return c.v;
  const base = (env.CONTEXT_URL || "https://turnoko.kr/ai-context.json").replace(/ai-context\.json$/, "");
  const r = await fetch(base + (city === "chungju" ? "chungju/fit.json" : "fit.json"), { cf: { cacheTtl: 3600, cacheEverything: true } });
  if (!r.ok) throw new Error("fit " + r.status);
  const v = await r.json();
  APTS[city] = { t: Date.now(), v };
  return v;
}
export function budgetOf(q) {   // "3억", "3억5천", "2.5억", "30000만원" → 만원
  const s = String(q).replace(/[,\s]/g, "");
  let m = /(\d+(?:\.\d+)?)억(?:(\d+)천)?/.exec(s);
  if (m) return Math.round(+m[1] * 10000 + (m[2] ? +m[2] * 1000 : 0));
  m = /(\d{4,6})만/.exec(s);
  return m ? +m[1] : null;
}
export function aptInfo(D, q, picked) {
  const F = D.meta.aptFields, ix = Object.fromEntries(F.map((k, i) => [k, i])), BL = D.meta.bands;
  const norm = (x) => String(x || "").replace(/[\s·()\-]/g, "").replace(/(아파트|APT)$/i, "");
  const nq = norm(q);
  const fmt = (a) => ({
    단지: a[ix.name], 동네: a[ix.unit], 사용승인: a[ix.year] || null, 세대수: a[ix.households] || null,
    세대당주차: a[ix.parkPerHH], 주차자료: a[ix.parkSrc] || null, 엘리베이터: a[ix.elev] == null ? null : a[ix.elev] > 0,
    매매중앙값: (a[ix["sale[band,median만원,n]"]] || []).map((x) => ({ 면적: BL[x[0]], 중앙값만원: x[1], 거래: x[x.length - 1] })),
    가격신뢰도: a[ix.priceTrust], 최근12달매매: a[ix.sale12n] || 0,
  });
  const units = picked.map((n) => n.split(" ")[0]);
  const inUnit = (a) => units.some((u) => norm(a[ix.unit]) === norm(u) || norm(a[ix.unit]).startsWith(norm(u)));
  // 질문 속 단지 이름 후보: 조사·'아파트'를 떼고 3글자 이상, 동네 이름·흔한 말은 뺀다
  const STOP = /^(청주|충주|아파트|단지|실거래|실거래가|가격|주차|세대수|세대|세대당|몇|대야|엘리베이터|승강기|얼마|얼마야|어때|알려줘|알려|요즘|근처|주변|동네|이하|이상|정도|최근|지금|매물|살수|있는|없는|좋은|싼|새|오래된|무슨|어느|어떤)$/;
  const toks = q.split(/\s+/).map((w) => w.replace(/[?!.,]+$/, "").replace(/(아파트|단지)?(들|은|는|이|가|을|를|의|에서|에|로|도|랑|하고|이야|야)?$/, ""))
    .filter((w) => w.length >= 3 && !/(동|읍|면|리|가)$/.test(w) && !STOP.test(w) && !/^\d/.test(w) && !/억|만원/.test(w));
  const exact = D.apts.filter((a) => { const n = norm(a[ix.name]); return n.length >= 3 && nq.includes(n); });
  const part = exact.length ? [] : D.apts.filter((a) => toks.some((w) => norm(a[ix.name]).includes(norm(w))));
  const near = part.filter(inUnit);
  const named = (exact.length ? exact : near.length ? near : part).slice(0, 6);
  const pre = (/([가-힣A-Za-z0-9]+)\s*(?:아파트|단지)/.exec(q) || [])[1] || "";   // '아파트' 바로 앞 낱말
  const asked = !named.length && pre.length >= 3 && !/(동|읍|면|리)$/.test(pre) && !STOP.test(pre) && !/^\d/.test(pre) ? pre : null;
  const out = { 설명: "아파트 매매 실거래 최근 12달(" + D.meta.months.join("~") + ") 단지·면적대별 중앙값(만원). 직거래·지분거래·해제 거래는 가격에서 뺌. 매물·호가 아님. 단지 순위는 공개 전(검증 중).", 기간: D.meta.months };
  if (named.length) out.질문한단지 = named.map(fmt);
  if (named.length > 1 && !exact.length) out.비슷한이름여러곳 = "질문한 이름이 들어간 단지가 여러 곳이라 모두 넣었음. 어느 단지인지 구분해서 말해.";
  if (asked) { out.질문한단지이름 = asked; out.질문한단지찾음 = false; }
  const bud = budgetOf(q);
  if (bud && /아파트|단지|살 수|집/.test(q)) {
    const L = D.apts.filter((a) => (units.length ? inUnit(a) : true)).map((a) => {
      const ok = (a[ix["sale[band,median만원,n]"]] || []).filter((x) => x[1] <= bud);
      return ok.length ? { a, ok } : null;
    }).filter(Boolean).sort((x, y) => Math.max(...y.ok.map((z) => z[z.length - 1])) - Math.max(...x.ok.map((z) => z[z.length - 1])));
    out.예산조건 = { 예산만원: bud, 범위: units.length ? units.join("·") : "도시 전체", 맞는단지수: L.length, 이답에넣은단지수: Math.min(8, L.length), 단지: L.slice(0, 8).map((o) => ({ ...fmt(o.a), 매매중앙값: o.ok.map((x) => ({ 면적: BL[x[0]], 중앙값만원: x[1], 거래: x[x.length - 1] })) })), 정렬: "거래 많은 순(순위 아님)" };
  } else if (!named.length && units.length && /아파트|단지/.test(q) && /주차|세대|연식|몇 년|엘리베이터|승강기|오래|새/.test(q)) {
    const L = D.apts.filter(inUnit).sort((x, y) => (y[ix.households] || 0) - (x[ix.households] || 0));
    out.동네단지 = { 범위: units.join("·"), 단지수: L.length, 이답에넣은단지수: Math.min(12, L.length), 단지: L.slice(0, 12).map(fmt), 정렬: "세대수 많은 순(순위 아님)" };
  }
  return out.질문한단지 || out.질문한단지찾음 === false || out.예산조건 || out.동네단지 ? out : undefined;
}
const CITIES = { cheongju: { name: "청주시", path: "ai-context.json" }, chungju: { name: "충주시", path: "chungju/ai-context.json" } };
const CACHE = {};
// 살기 좋은 동네 지수 순위 (법정동 단위, livable-score-bj.json). 도시별로 점수 순으로 정렬해 한 시간 기억한다.
const LIV = { t: 0, v: null };
async function loadLivable(env, CN) {
  if (!LIV.v || Date.now() - LIV.t > 3600e3) {
    const base = (env.CONTEXT_URL || "https://turnoko.kr/ai-context.json").replace(/ai-context\.json$/, "");
    const r = await fetch(base + "livable-score-bj.json", { cf: { cacheTtl: 3600, cacheEverything: true } });
    if (!r.ok) throw new Error("livable " + r.status);
    LIV.v = await r.json(); LIV.t = Date.now();
  }
  const city = CN.replace(/시$/, "");
  const rows = (LIV.v.units || []).filter((u) => u.city === city).sort((a, b) => b.score - a.score);
  return {
    설명: "살기 좋은 동네 지수(터놓고 자체 기준, 법정동 단위, 100점 만점). 6개 분야(생활 편의·주거·환경·활력·교통·교육) 점수를 합친 참고 점수이고, 같은 점수면 같은 순위(공동)예요. 화면과 같은 기준이에요. 일부 동네는 같은 행정동의 작은 법정동을 묶은 곳이에요.",
    산정방법: "개별 평가 항목(시설 거리·수, 인구 증감 등)을 청주·충주 비교 동네 안에서 백분위(0~100)로 바꾼 뒤, 분야 안에서 가중평균하고 6개 분야를 같은 비중으로 평균한 상대평가 점수. 생활 편의 분야는 생활권 점수(원점수)를 같은 방식으로 백분위로 바꾼 값이라 생활권 점수와 숫자가 다름. 자세한 항목·가중치는 사이트 '산정 방법' 페이지(/동네/산정-방법/).",
    판: LIV.v.meta && LIV.v.meta.version ? LIV.v.meta.version.edition : 4,
    기준일: LIV.v.meta && (LIV.v.meta.asof || LIV.v.meta.pop_month),
    순위: rows.map((u) => ({ 순위: 1 + rows.filter((x) => x.score > u.score).length, 동네: u.name, 구: u.gu, 점수: u.score, 분야: u.axes })),
  };
}
// 동네 페이지 요약(인구 증감·집에서 1㎞ 상가·아파트 수)과 이름표. 없으면 빼고 답한다.
const DONG = { t: 0, idx: null, sum: null };
async function loadDong(env) {
  if (!DONG.sum || Date.now() - DONG.t > 3600e3) {
    const base = (env.CONTEXT_URL || "https://turnoko.kr/ai-context.json").replace(/ai-context\.json$/, "");
    const [a, b] = await Promise.all([fetch(base + "%EB%8F%99%EB%84%A4/places.json", { cf: { cacheTtl: 3600, cacheEverything: true } }),
      fetch(base + "%EB%8F%99%EB%84%A4/summary.json", { cf: { cacheTtl: 3600, cacheEverything: true } })]);
    if (!a.ok || !b.ok) throw new Error("dong " + a.status + "/" + b.status);
    DONG.idx = await a.json(); DONG.sum = await b.json(); DONG.t = Date.now();
    try { const c = await fetch(base + "newdata-summary.json", { cf: { cacheTtl: 3600, cacheEverything: true } }); DONG.nd = c.ok ? await c.json() : null; } catch (e) { DONG.nd = null; }
  }
  return DONG;
}
function dongInfo(D, CN, picked) {
  const city = CN.replace(/시$/, ""), U = (D.sum && D.sum.units) || {};
  const out = {};
  picked.forEach((n) => { const s = D.idx[city + "|" + n] || D.idx[city + "|" + n.split(" ")[0]]; if (s && U[s]) out[n] = U[s]; });
  const grow = Object.values(U).filter((u) => u.도시 === city && u["3년인구증감률"] != null)
    .sort((a, b) => b["3년인구증감률"] - a["3년인구증감률"]).slice(0, 5)
    .map((u) => ({ 동네: u.동네, "3년인구증감률퍼센트": Math.round(u["3년인구증감률"] * 1000) / 10, 인구적음: u.인구적음 }));
  // 새 공공데이터: 인구이동(행정동 단위, 법정동으로 나누지 않음)·일반음식점·도시개발사업. 자료가 없으면 넣지 않는다
  const N = D.nd || {}, norm = (x) => String(x || "").replace(/[·\s]/g, "").replace(/\(.*?\)/g, "");
  const mig = {}, food = {};
  const MU = (N.migration && N.migration.units) || {}, RU = (N.restaurants && N.restaurants.units) || {};
  picked.forEach((n) => {
    const k = Object.keys(MU).find((h) => MU[h].city === city && norm(h) === norm(n));
    if (k) { const m = MU[k]; mig[n] = { 행정동: k, 기간: N.migration.window, 들어옴: m.in, 나감: m.out, 순이동: m.net, 연령별순이동: Object.fromEntries(N.migration.ages.map((a, i) => [a, m.age_net[i]])), 주로온곳: m.from, 주로간곳: m.to }; }
    const r = RU[n] || RU[n.split(" ")[0]];
    if (r && r.city === city) food[n] = { 영업중일반음식점: r.open_now, 최근12달새로연곳: r.opened12, 최근12달닫은곳: r.closed12, 많은업태: r.kinds };
  });
  const near = (N.urban_dev && N.urban_dev.near3km) || {}, nearOf = {};
  picked.forEach((n) => { const L = near[n] || near[n.split(" ")[0]]; if (L) nearOf[n] = L.map((x) => ({ 사업명: x[0], 동네중심에서직선km: x[1] })); });
  const dev = ((N.urban_dev && N.urban_dev.rows) || []).filter((d) => d.city === city).map((d) => ({ 사업명: d.name, 위치: d.addr, 시작: d.start, 종료: d.end, 면적: d.area, 수용세대: d.hh, 방식: d.way, 사업지점반경1km아파트단지수: d.apts1km }));
  return { 설명: (D.sum.meta || {}).설명, 동네요약: out, 사람이늘어나는동네: grow,
    인구이동: Object.keys(mig).length ? { 설명: N.migration.note + " 행정동 단위 자료라 법정동과 경계가 다를 수 있음.", 동네: mig } : undefined,
    일반음식점: Object.keys(food).length ? { 설명: N.restaurants.note, 동네: food } : undefined,
    도시개발사업: dev.length ? { 설명: N.urban_dev.note + " '동네 근처'라고 말할 때는 동네근처3km 목록만 쓴다. 도시전체목록은 동네와 거리와 상관없는 전체 목록이다.", 동네근처3km: nearOf, 도시전체목록: dev } : (N.urban_dev ? { 상태: N.urban_dev.status } : undefined) };
}
// 질문이 어느 도시 이야기인지 고른다: 도시 이름이 있으면 그 도시, 없으면 현재 보던 도시에 동네가 있으면 그 도시, 아니면 다른 도시에 동네가 있으면 그쪽
async function chooseCity(env, q, fallback) {
  if (q.includes("청주")) return "cheongju";
  if (q.includes("충주")) return "chungju";
  const other = fallback === "chungju" ? "cheongju" : "chungju";
  try {
    if (pickPlaces(await loadContext(env, fallback), q, "").length) return fallback;
    if (pickPlaces(await loadContext(env, other), q, "").length) return other;
  } catch (e) {}
  return fallback;
}
async function loadContext(env, city) {
  const c = CACHE[city];
  if (c && Date.now() - c.t < 3600e3) return c.v;
  const base = (env.CONTEXT_URL || "https://turnoko.kr/ai-context.json").replace(/ai-context\.json$/, "");
  const r = await fetch(base + CITIES[city].path, { cf: { cacheTtl: 3600, cacheEverything: true } });
  if (!r.ok) throw new Error("context " + r.status);
  const v = await r.json();
  CACHE[city] = { t: Date.now(), v };
  return v;
}

// 질문에 나온 동네(최대 3곳)를 찾는다. '율량'처럼 동·읍·면·구를 빼고 써도 찾는다.
// 못 찾으면 사이트에서 골라 둔 동네를 쓴다.
export function pickPlaces(ctx, q, selected) {
  const names = Object.keys(ctx.places || {}).filter((n) => !/ 전체$/.test(n)).sort((a, b) => b.length - a.length);
  const hits = [];
  for (const n of names) {
    const stem = n.replace(/(동|읍|면|구|가)$/, "");
    // 낱말 앞이 한글이면 다른 동네 이름의 일부다 (예: '연수동' 속 '수동')
    const at = (s) => { let i = q.indexOf(s); while (i >= 0) { if (i === 0 || !/[가-힣]/.test(q[i - 1])) return true; i = q.indexOf(s, i + 1); } return false; };
    if (at(n) || (stem.length >= 2 && at(stem))) {
      if (!hits.some((h) => h.includes(n) || n.includes(h))) hits.push(n);
    }
    if (hits.length >= 3) break;
  }
  if (!hits.length && selected && selected !== "all" && ctx.places[selected]) hits.push(selected);
  return hits;
}

// ---------- 방문 통계 ----------
// 사이트가 브라우저마다 하루 한 번 보낸다. 방문마다 새 키 하나를 쓰고(동시에 와도 덮어쓰지 않음),
// 유입 경로(s)와 기기 종류(d)만 메타데이터로 남긴다. 기기 번호·IP·전체 주소는 남기지 않는다. 400일 뒤 자동 삭제.
const HITS = new Map(); // 같은 IP가 짧은 시간에 너무 많이 보내면 이 서버 인스턴스 안에서 거른다
async function hit(request, env, cors, ctx) {
  const done = new Response(null, { status: 204, headers: cors });
  let body = {};
  try { const t = await request.text(); if (t.length <= 500) body = JSON.parse(t || "{}") || {}; } catch (e) {}
  if (body.t === "selftest") return done; // 배포 점검용: 기록하지 않음
  const ua = request.headers.get("User-Agent") || "";
  if (/bot|crawl|spider|slurp|headless|preview|facebookexternalhit|curl|wget|python/i.test(ua)) return done;
  const ip = request.headers.get("CF-Connecting-IP") || "";
  const now = Date.now();
  if (ip) {
    const h = HITS.get(ip);
    if (h && now - h.t < 600e3) { if (++h.n > 30) return done; } else HITS.set(ip, { t: now, n: 1 });
    if (HITS.size > 5000) HITS.clear();
  }
  const meta = { s: sourceOf(String(body.r || "").slice(0, 100), ua), d: deviceOf(ua), g: ["n", "7", "30", "o"].indexOf(body.g) >= 0 ? body.g : "" };
  const key = `h:${periodKey("day")}:${now.toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  const p = env.QUOTA.put(key, "1", { metadata: meta, expirationTtl: 400 * 86400 }).catch(() => {});
  if (ctx && ctx.waitUntil) ctx.waitUntil(p); else await p;
  return done;
}
// ---------- 기능 이용 통계 ----------
// 사이트가 화면을 떠날 때(창을 닫거나 다른 앱으로 갈 때) 한 번 보낸다: 화면별로 머문 초, 주요 버튼을 누른 횟수, 기기 종류.
// 기기 번호·IP·주소·검색어는 남기지 않는다. 방문 하나가 KV 기록 하나가 되도록 묶어서 받는다. 400일 뒤 자동 삭제.
const USE_VIEWS = ["home", "map", "flow", "supply", "stall", "stats", "compare", "trade", "report", "aging", "near", "life", "popu", "quality", "ask", "livable", "fit", "score", "fav", "brief", "apts"];
const USE_ACTS = ["search", "fav", "share", "near", "detail", "chip", "askai", "lifepick", "poppick", "homeq_town", "homeq_fit", "homeq_outlook", "homemap", "rankopen", "ranksort", "rankpick", "monthly", "traderent", "homenews", "homenewsitem", "favbadge", "dongnews", "alertopen", "alertsub"];
const USES = new Map();
async function useLog(request, env, cors, ctx) {
  const done = new Response(null, { status: 204, headers: cors });
  let b = {};
  try { const t = await request.text(); if (t.length <= 1500) b = JSON.parse(t || "{}") || {}; } catch (e) {}
  const ua = request.headers.get("User-Agent") || "";
  if (/bot|crawl|spider|slurp|headless|preview|facebookexternalhit|curl|wget|python/i.test(ua)) return done;
  const ip = request.headers.get("CF-Connecting-IP") || "", now = Date.now();
  if (ip) {
    const h = USES.get(ip);
    if (h && now - h.t < 600e3) { if (++h.n > 20) return done; } else USES.set(ip, { t: now, n: 1 });
    if (USES.size > 5000) USES.clear();
  }
  const v = b.v && typeof b.v === "object" ? b.v : {}, e = b.e && typeof b.e === "object" ? b.e : {};
  const u = USE_VIEWS.map((k) => [k, Math.min(1800, Math.round(+v[k] || 0))]).filter((x) => x[1] > 0).map((x) => x[0] + ":" + x[1]).join(",");
  if (!u) return done;
  const ev = USE_ACTS.map((k) => [k, Math.min(50, Math.round(+e[k] || 0))]).filter((x) => x[1] > 0).map((x) => x[0] + ":" + x[1]).join(",");
  const key = `u:${periodKey("day")}:${now.toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  const p = env.QUOTA.put(key, "1", { metadata: { d: deviceOf(ua), u, e: ev }, expirationTtl: 400 * 86400 }).catch(() => {});
  if (ctx && ctx.waitUntil) ctx.waitUntil(p); else await p;
  return done;
}
export function sourceOf(ref, ua) {
  const r = String(ref || "").toLowerCase();
  if (/instagram/i.test(ua) || r.includes("instagram")) return "instagram";
  if (/KAKAOTALK|KAKAOSTORY/i.test(ua)) return "kakao";
  if (/NAVER\(inapp|NAVER\//i.test(ua)) return "naver";
  if (!r || r === "local-rader.github.io" || r === "turnoko.kr" || r === "www.turnoko.kr") return "direct";
  if (r.includes("naver")) return "naver";
  if (r.includes("google")) return "google";
  if (r.includes("daum") || r.includes("kakao")) return "kakao";
  if (/threads|facebook|fb\.|^t\.co$|x\.com|twitter|youtube|tiktok|band\.us/.test(r)) return "sns";
  return "other";
}
export function deviceOf(ua) {
  if (/iPhone|iPod|Mobi/i.test(ua)) return "m";
  if (/Android|iPad|Tablet/i.test(ua)) return "t";
  return "d";
}

// AI 질문 결과도 같은 방식으로 남긴다: ok(답함), fail(AI 실패), limit(무료 횟수를 다 쓰고 또 물음)
function logAI(env, ctx, kind, tok) {
  const key = `a:${periodKey("day")}:${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  const p = env.QUOTA.put(key, "1", { metadata: tok ? { k: kind, i: tok.i, o: tok.o, w: tok.w } : { k: kind }, expirationTtl: 400 * 86400 }).catch(() => {});
  if (ctx && ctx.waitUntil) ctx.waitUntil(p);
}

// ---------- 맞춤 추천 통근 시간 (카카오) ----------
// 동네 중심점(소수 셋째 자리, 약 100m) → 직장 동네 중심점의 차·대중교통 시간. 위치는 저장하지 않는다.
// Secrets KAKAO_REST_KEY. 한 번에 도착지 최대 6곳, IP당 1시간 20번, 하루 전체 3,000번까지(무료 쿼터 보호).
const ROUTE_IP = new Map();
const ROUTE_CACHE = new Map();
async function routeOne(env, m, o, d) {
  const ck = `${m}|${o}|${d}`;
  if (ROUTE_CACHE.has(ck)) return ROUTE_CACHE.get(ck);
  const [olat, olng] = o.split(","), [dlat, dlng] = d.split(",");
  const H = { Authorization: `KakaoAK ${env.KAKAO_REST_KEY}` };
  let min = null;
  try {
    if (m === "car") {
      const r = await fetch(`https://apis-navi.kakaomobility.com/v1/directions?origin=${olng},${olat}&destination=${dlng},${dlat}&priority=RECOMMEND&summary=true`, { headers: H });
      const j = await r.json();
      const rt = (j.routes || [])[0];
      if (rt && rt.result_code === 0 && rt.summary) min = Math.round(rt.summary.duration / 60);
    } else {
      const r = await fetch(`https://dapi.kakao.com/v2/routing/publictraffic?start_x=${olng}&start_y=${olat}&end_x=${dlng}&end_y=${dlat}`, { headers: H });
      const j = await r.json();
      const ts = (j.routes || []).map((x) => x && x.properties && x.properties.totalTime).filter((x) => x > 0);
      if (ts.length) min = Math.round(Math.min(...ts) / 60);
      else if (r.ok) {   // 대중교통 경로가 없으면(가까운 거리) 도보
        const w = await (await fetch(`https://dapi.kakao.com/v2/routing/walk?start_x=${olng}&start_y=${olat}&end_x=${dlng}&end_y=${dlat}`, { headers: H })).json();
        const t = w && w.route && w.route.properties && w.route.properties.totalTime;
        if (t > 0) min = Math.round(t / 60);
      }
      if (!r.ok) console.log("route bus", r.status, JSON.stringify(j).slice(0, 200));
    }
  } catch (e) { console.log("route err", String(e).slice(0, 200)); }
  if (ROUTE_CACHE.size > 2000) ROUTE_CACHE.clear();
  if (min != null) ROUTE_CACHE.set(ck, min);
  return min;
}
async function routeTimes(request, env, json, ectx) {
  if (!env.KAKAO_REST_KEY) return json({ error: "config", message: "통근 시간 조회를 준비하고 있어요." }, 503);
  const ip = request.headers.get("CF-Connecting-IP") || "", now = Date.now();
  if (ip) {
    const h = ROUTE_IP.get(ip);
    if (h && now - h.t < 3600e3) { if (++h.n > 20) return json({ error: "limit", message: "잠시 뒤에 다시 시도해 주세요." }, 429); } else ROUTE_IP.set(ip, { t: now, n: 1 });
    if (ROUTE_IP.size > 5000) ROUTE_IP.clear();
  }
  let b = {};
  try { const t = await request.text(); if (t.length <= 800) b = JSON.parse(t || "{}") || {}; } catch (e) {}
  const m = b.m === "bus" ? "bus" : "car";
  const fix = (p) => (Array.isArray(p) && p.length === 2 && p[0] > 36.2 && p[0] < 37.4 && p[1] > 127.1 && p[1] < 128.4) ? `${(+p[0]).toFixed(3)},${(+p[1]).toFixed(3)}` : null;
  const d = fix(b.d), os = (Array.isArray(b.o) ? b.o : []).slice(0, 6).map(fix);
  if (!d || !os.length || os.some((x) => !x)) return json({ error: "bad", message: "위치를 다시 확인해 주세요." }, 400);
  const dk = `route:${new Date(now + 9 * 3600e3).toISOString().slice(0, 10)}`;
  const used = +(await env.QUOTA.get(dk)) || 0;
  if (used > 3000) return json({ error: "daily", message: "오늘 통근 시간 조회가 많아 어림값으로 보여 드려요." }, 429);
  const mins = await Promise.all(os.map((o) => routeOne(env, m, o, d)));
  ectx.waitUntil(env.QUOTA.put(dk, String(used + os.length), { expirationTtl: 2 * 86400 }));
  return json({ ok: true, m, min: mins });
}

// ---------- 주변 새 건물 알림 ----------
// 저장하는 것: 이메일, 약 100m 단위로 반올림한 위치, 반경, 도시, 신청일, 마지막으로 알린 기록 날짜. 주소 글자는 받지 않는다.
// KV  al:p:<토큰>  확인 전 신청 (48시간 뒤 자동 삭제)
//     al:s:<번호>  확인된 신청 (metadata에 위 항목). 해지하면 바로 지운다.
// Secrets  RESEND_API_KEY  메일 발송(Resend). 없으면 신청을 받지 않는다.
// Vars     MAIL_FROM  기본 "우리동네 터놓고 <alert@turnoko.kr>" (Resend에서 turnoko.kr 도메인 인증 필요)
//          SELF_URL   이 서버 주소 (메일 속 확인·해지 링크), SITE_URL 기본 https://turnoko.kr
const ALERT_R = [100, 300, 500];
const ALERT_CITY = { cheongju: "청주", chungju: "충주" };
const ALERT_IP = new Map();
const AL_MAX_PER_RUN = 90; // Resend 무료 하루 100통 안에서
function alertSelf(env) { return (env.SELF_URL || "https://turnoko-ai.turnoko-065f40.workers.dev").replace(/\/+$/, ""); }
function alertSite(env) { return (env.SITE_URL || "https://turnoko.kr").replace(/\/+$/, ""); }
function hx(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function rid(n) { const a = new Uint8Array(n); crypto.getRandomValues(a); return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join(""); }
function distM(a, b, c, d) {
  const R = 6371000, r = Math.PI / 180, x = (d - b) * r * Math.cos(((a + c) / 2) * r), y = (c - a) * r;
  return Math.sqrt(x * x + y * y) * R;
}
async function sendMail(env, msgs) {
  if (!msgs.length) return true;
  const from = env.MAIL_FROM || "우리동네 터놓고 <alert@turnoko.kr>";
  const body = msgs.map((m) => ({ from, to: [m.to], subject: m.subject, html: m.html, text: m.text, headers: m.unsub ? { "List-Unsubscribe": `<${m.unsub}>` } : undefined }));
  const r = await fetch(msgs.length === 1 ? "https://api.resend.com/emails" : "https://api.resend.com/emails/batch", {
    method: "POST", headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, "content-type": "application/json" },
    body: JSON.stringify(msgs.length === 1 ? body[0] : body),
  });
  if (!r.ok) console.log("mail fail", r.status, (await r.text()).slice(0, 300));
  return r.ok;
}
function mailWrap(title, inner) {
  return `<div style="font-family:-apple-system,'Apple SD Gothic Neo','Noto Sans KR',sans-serif;max-width:560px;margin:0 auto;color:#13243A;line-height:1.6">` +
    `<p style="font-size:13px;color:#5B6B80;margin:0 0 4px">우리동네 터놓고</p><h1 style="font-size:20px;margin:0 0 16px">${hx(title)}</h1>${inner}</div>`;
}
async function alertSub(request, env, json) {
  if (!env.RESEND_API_KEY) return json({ error: "mail", message: "알림 메일을 준비하고 있어요. 곧 열게요." }, 503);
  const ip = request.headers.get("CF-Connecting-IP") || "", now = Date.now();
  if (ip) {
    const h = ALERT_IP.get(ip);
    if (h && now - h.t < 3600e3) { if (++h.n > 5) return json({ error: "limit", message: "잠시 뒤에 다시 신청해 주세요." }, 429); } else ALERT_IP.set(ip, { t: now, n: 1 });
    if (ALERT_IP.size > 5000) ALERT_IP.clear();
  }
  let b = {};
  try { const t = await request.text(); if (t.length <= 600) b = JSON.parse(t || "{}") || {}; } catch (e) {}
  const e = String(b.e || "").trim().toLowerCase();
  const la = Math.round(+b.la * 1000) / 1000, lo = Math.round(+b.lo * 1000) / 1000, r = +b.r, c = String(b.c || "");
  if (!/^[^\s@]{1,64}@[^\s@]{1,80}\.[a-z]{2,}$/.test(e)) return json({ error: "email", message: "이메일 주소를 다시 확인해 주세요." }, 400);
  if (!(la > 36.2 && la < 37.4 && lo > 127.1 && lo < 128.4)) return json({ error: "place", message: "청주·충주 안의 주소만 등록할 수 있어요." }, 400);
  if (ALERT_R.indexOf(r) < 0 || !ALERT_CITY[c]) return json({ error: "bad", message: "반경이나 도시를 다시 골라 주세요." }, 400);
  if (b.agree !== true) return json({ error: "agree", message: "개인정보 수집·이용에 동의해 주세요." }, 400);
  const tok = rid(16);
  await env.QUOTA.put(`al:p:${tok}`, JSON.stringify({ e, la, lo, r, c, t: new Date(now + 9 * 3600e3).toISOString().slice(0, 10) }), { expirationTtl: 2 * 86400 });
  const ok = `${alertSelf(env)}/alert/ok?t=${tok}`;
  const sent = await sendMail(env, [{
    to: e, subject: "[우리동네 터놓고] 주변 새 건물 알림 신청을 확인해 주세요",
    html: mailWrap("알림 신청을 확인해 주세요", `<p>${ALERT_CITY[c]}에서 등록하신 곳 반경 ${r}m 안에 새 건축 허가나 착공 기록이 들어오면 메일로 알려 드려요.</p>` +
      `<p><a href="${ok}" style="display:inline-block;background:#1668C4;color:#fff;padding:12px 18px;border-radius:10px;text-decoration:none;font-weight:700">알림 시작하기</a></p>` +
      `<p style="font-size:13px;color:#5B6B80">48시간 안에 눌러 주세요. 직접 신청하지 않았다면 이 메일은 무시하셔도 돼요. 아무것도 저장되지 않아요.<br>입력하신 주소 글자는 저장하지 않고, 약 100m 단위로 반올림한 위치만 저장해요.</p>`),
    text: `주변 새 건물 알림 신청을 확인해 주세요.\n아래 주소를 열면 알림이 시작돼요 (48시간 안):\n${ok}\n직접 신청하지 않았다면 무시하세요.`,
  }]);
  if (!sent) return json({ error: "mail", message: "확인 메일을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요." }, 502);
  return json({ ok: true });
}
function alertPage(title, msg) {
  return new Response(`<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${hx(title)}</title></head>` +
    `<body style="margin:0;padding:40px 20px;background:#F4F8FC">${mailWrap(title, `<p>${msg}</p><p><a href="https://turnoko.kr">우리동네 터놓고로 가기</a></p>`)}</body></html>`,
    { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}
async function alertLink(url, env) {
  const t = (url.searchParams.get("t") || "").replace(/[^0-9a-f]/g, "").slice(0, 40);
  if (!env.QUOTA || !t) return alertPage("링크가 올바르지 않아요", "메일에 있는 링크를 그대로 열어 주세요.");
  if (url.pathname === "/alert/off") {
    await env.QUOTA.delete(`al:s:${t}`);
    return alertPage("알림을 껐어요", "등록하신 이메일과 위치를 바로 지웠어요. 다시 받고 싶으면 사이트에서 새로 신청해 주세요.");
  }
  const raw = await env.QUOTA.get(`al:p:${t}`);
  if (!raw) return alertPage("이미 확인했거나 시간이 지났어요", "48시간이 지났다면 사이트에서 다시 신청해 주세요.");
  const p = JSON.parse(raw), id = rid(12);
  // 신청한 날 이후 들어온 기록부터 알린다
  await env.QUOTA.put(`al:s:${id}`, "1", { metadata: { e: p.e, la: p.la, lo: p.lo, r: p.r, c: p.c, t: p.t, l: p.t } });
  await env.QUOTA.delete(`al:p:${t}`);
  return alertPage("알림이 시작됐어요", `${ALERT_CITY[p.c] || ""} 반경 ${p.r}m 안에 새 건축 허가·착공 기록이 들어오면 메일로 알려 드려요. 건축 인허가 자료는 보통 한 달쯤 늦게 한꺼번에 들어와서, 첫 알림까지 시간이 걸릴 수 있어요.`);
}
function alertLine(x, m) {
  const ymd = (d) => (d ? d.replace(/-/g, ".") : "");
  const size = x.h > 0 ? ` ${x.h}세대` : x.a > 0 ? ` 연면적 ${x.a.toLocaleString("ko-KR")}㎡` : "";
  const what = x.u === "용도 미기재 건물" ? "건물(용도는 아직 기록되지 않았어요)" : x.u + size;
  const ev = x.t === "new" ? `${ymd(x.dt)} 건축 허가` + (x.s ? ` · 착공 예정 ${ymd(x.s)}` : "") : `${ymd(x.dt)} 착공(공사 시작)`;
  return { dist: `약 ${Math.round(m / 10) * 10}m`, place: x.p, what: what + (x.g ? ` · ${x.g}` : ""), ev };
}
async function alertRun(env) {
  if (!env.RESEND_API_KEY || !env.QUOTA) return;
  const fr = await fetch(alertSite(env) + "/alert-feed.json", { cf: { cacheTtl: 0 } });
  if (!fr.ok) { console.log("feed", fr.status); return; }
  const feed = await fr.json(), items = feed.items || [];
  if (!items.length) return;
  const maxD = items.reduce((m, x) => (x.d > m ? x.d : m), "");
  const subs = [];
  let cursor;
  do {
    const l = await env.QUOTA.list({ prefix: "al:s:", cursor, limit: 1000 });
    l.keys.forEach((k) => { if (k.metadata && (k.metadata.l || "") < maxD) subs.push({ k: k.name, m: k.metadata }); });
    cursor = l.list_complete ? null : l.cursor;
  } while (cursor);
  const msgs = [], done = [];
  for (const s of subs) {
    const m = s.m;
    const near = items.filter((x) => x.d > (m.l || "") && x.c === m.c).map((x) => ({ x, d: distM(m.la, m.lo, x.la, x.lo) })).filter((y) => y.d <= m.r)
      .sort((a, b) => a.d - b.d);
    if (!near.length) { done.push(s); continue; }
    if (msgs.length >= AL_MAX_PER_RUN) continue; // 남은 사람은 다음 날
    const id = s.k.slice(5), off = `${alertSelf(env)}/alert/off?t=${id}`, site = alertSite(env);
    const lines = near.slice(0, 10).map((y) => alertLine(y.x, y.d));
    const more = near.length > 10 ? `<p>외 ${near.length - 10}건은 사이트 개발지도에서 볼 수 있어요.</p>` : "";
    const html = mailWrap(`등록하신 곳 근처에 새 건축 기록 ${near.length}건`,
      `<p>${ALERT_CITY[m.c]} 반경 ${m.r}m 안에 새로 들어온 기록이에요. 거리는 등록 위치(약 100m 단위)에서 잰 직선거리예요.</p>` +
      `<table style="width:100%;border-collapse:collapse;font-size:14px">` + lines.map((l) =>
        `<tr><td style="padding:10px 6px;border-top:1px solid #DFEAF6;white-space:nowrap;vertical-align:top"><b>${hx(l.dist)}</b><br><span style="color:#5B6B80">${hx(l.place)}</span></td>` +
        `<td style="padding:10px 6px;border-top:1px solid #DFEAF6">${hx(l.what)}<br><span style="color:#1668C4">${hx(l.ev)}</span></td></tr>`).join("") + `</table>` + more +
      `<p><a href="${site}/?city=${m.c}#map" style="display:inline-block;background:#1668C4;color:#fff;padding:10px 16px;border-radius:10px;text-decoration:none;font-weight:700">개발지도에서 위치 보기</a></p>` +
      `<p style="font-size:12.5px;color:#5B6B80">자료: 국토교통부 건축HUB 건축인허가정보. 인허가 자료는 한 달쯤 늦게 들어와요. 참고용이며 정확한 내용은 세움터에서 확인하세요.<br>` +
      `<a href="${off}" style="color:#5B6B80">알림 끄기 (이메일과 위치를 바로 지워요)</a></p>`);
    const text = `등록하신 곳 근처(${ALERT_CITY[m.c]} 반경 ${m.r}m)에 새 건축 기록 ${near.length}건\n\n` +
      lines.map((l) => `${l.dist} ${l.place} · ${l.what} · ${l.ev}`).join("\n") + `\n\n개발지도: ${site}/?city=${m.c}#map\n알림 끄기: ${off}`;
    msgs.push({ to: m.e, subject: `[우리동네 터놓고] 근처에 새 건축 기록 ${near.length}건`, html, text, unsub: off, s });
  }
  for (let i = 0; i < msgs.length; i += 100) {
    const part = msgs.slice(i, i + 100);
    if (await sendMail(env, part)) part.forEach((x) => done.push(x.s));
  }
  for (const s of done) await env.QUOTA.put(s.k, "1", { metadata: { ...s.m, l: maxD } });
  console.log(`alert: subs ${subs.length}, mails ${msgs.length}, updated ${done.length}`);
}

// ---------- 무료 질문 횟수 (Durable Object, 이용자 1명 = 객체 1개) ----------
// 같은 객체로 오는 요청은 하나씩 처리되고, 저장소를 읽고 쓰는 동안 다른 요청이 끼어들지 않는다 → 동시 요청에도 한도를 넘지 않는다.
// 저장하는 것: 이번 주 키, 사용 수, 답을 기다리는 질문의 임시 번호와 시각. 기기·IP 원래 값이나 질문 내용은 없다(객체 이름부터 해시).
const HOLD_MS = 300e3;   // 답 없이 5분이 지나면(서버가 중간에 멈춘 경우) 잡아 둔 1회를 돌려준다
export class QuotaGate {
  constructor(state) { this.state = state; this.s = state.storage; }
  // 처리 전체를 한 덩어리로 막아 두어, 앞 요청이 끝나기 전에는 다음 요청이 같은 값을 읽지 못하게 한다
  fetch(request) { return this.state.blockConcurrencyWhile(() => this.handle(request)); }
  async handle(request) {
    const b = await request.json(), now = Date.now();
    let st = (await this.s.get("st")) || { pk: "", used: 0, holds: {} };
    if (st.pk !== b.pk) st = { pk: b.pk, used: Math.max(0, +b.seed || 0), holds: {} };   // 새 주(또는 처음): 예전 KV에 남은 사용 수에서 시작
    for (const [k, t] of Object.entries(st.holds)) if (now - t > HOLD_MS) { delete st.holds[k]; st.used = Math.max(0, st.used - 1); }
    let out;
    if (b.op === "reserve") {
      if (Object.keys(st.holds).length) out = { ok: false, reason: "busy", used: st.used };
      else if (st.used >= b.limit) out = { ok: false, reason: "limit", used: st.used };
      else { st.used++; st.holds[b.rid] = now; out = { ok: true, used: st.used }; }
    } else if (b.op === "commit") { delete st.holds[b.rid]; out = { ok: true, used: st.used }; }
    else if (b.op === "release") { if (st.holds[b.rid]) { delete st.holds[b.rid]; st.used = Math.max(0, st.used - 1); } out = { ok: true, used: st.used }; }
    else out = { used: st.used, inflight: Object.keys(st.holds).length };
    await this.s.put("st", st);
    return new Response(JSON.stringify(out), { headers: { "content-type": "application/json" } });
  }
}
