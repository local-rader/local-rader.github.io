"""운영 이용 기록(Cloudflare KV turnoko-quota)을 읽어 합계만 낸다 → audit/usage-stats.json
읽기만 한다(쓰기·삭제 없음). 기기 번호·IP·질문 원문은 원래 저장돼 있지 않고, 여기서도 합계만 남긴다.
필요: CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID (GitHub Actions secrets)
키 형식(ai-worker/worker.js): h:날짜:… 방문(meta s 유입, d 기기, g 재방문 간격) / u:날짜:… 화면·버튼(meta u, e)
  a:날짜:… AI 결과(meta k ok|fail|limit) / u:free:w주:해시 무료 질문 사용 수(값) / ip:w주:해시 / all:날짜
"""
import collections
import json
import os
import re
import urllib.parse
import urllib.request

ACC, TOK = os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["CLOUDFLARE_API_TOKEN"]
API = f"https://api.cloudflare.com/client/v4/accounts/{ACC}/storage/kv/namespaces"
H = {"Authorization": "Bearer " + TOK}


def get(url, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
        b = r.read()
    return b.decode() if raw else json.loads(b)


ns = next(n["id"] for n in get(API + "?per_page=100")["result"] if n["title"] == "turnoko-quota")


def keys(prefix):
    out, cur = [], ""
    while True:
        j = get(f"{API}/{ns}/keys?limit=1000&prefix={urllib.parse.quote(prefix)}" + (f"&cursor={cur}" if cur else ""))
        out += j["result"]
        cur = (j.get("result_info") or {}).get("cursor") or ""
        if not cur:
            return out


day = lambda k: k.split(":")[1]
R = {"설명": "운영 KV 합계. 날짜는 한국시간 기준 기록일. 사람 수가 아니라 '브라우저 하루 1번' 방문 수(hit)와 화면 이탈 1번 = 기록 1개(use)."}

# 방문
H_ = keys("h:")
v = collections.defaultdict(lambda: {"방문": 0, "유입": collections.Counter(), "기기": collections.Counter(), "재방문": collections.Counter()})
for k in H_:
    m, d = k.get("metadata") or {}, v[day(k["name"])]
    d["방문"] += 1
    d["유입"][m.get("s", "?")] += 1
    d["기기"][m.get("d", "?")] += 1
    d["재방문"][m.get("g") or "기록없음"] += 1
R["방문_일별"] = {d: {"방문": x["방문"], "유입": dict(x["유입"]), "기기": dict(x["기기"]), "재방문간격": dict(x["재방문"])} for d, x in sorted(v.items())}

# 기능 이용
U_ = [k for k in keys("u:") if re.match(r"u:\d{4}-\d\d-\d\d:", k["name"])]
uv, ue, un = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.Counter()
for k in U_:
    m, d = k.get("metadata") or {}, day(k["name"])
    un[d] += 1
    for x in filter(None, (m.get("u") or "").split(",")):
        a, b = x.split(":")
        uv[d][a] += 1
    for x in filter(None, (m.get("e") or "").split(",")):
        a, b = x.split(":")
        ue[d][a] += int(b)
R["이용_일별"] = {d: {"기록": un[d], "화면을본기록수": dict(uv[d]), "버튼누름": dict(ue[d])} for d in sorted(un)}

# AI
A_ = keys("a:")
ac = collections.defaultdict(collections.Counter)
for k in A_:
    ac[day(k["name"])][(k.get("metadata") or {}).get("k", "?")] += 1
R["AI_일별"] = {d: dict(x) for d, x in sorted(ac.items())}

# 무료 질문 사용 분포 (주별, 값을 읽음)
dist = {}
for wk in sorted({k["name"].split(":")[2] for k in keys("u:free:")}):
    ks = keys(f"u:free:{wk}:")
    c = collections.Counter()
    for k in ks:
        try:
            c[int(get(f"{API}/{ns}/values/{urllib.parse.quote(k['name'], safe='')}", raw=True))] += 1
        except Exception:  # noqa: BLE001
            c["읽기실패"] += 1
    dist[wk] = {"질문한기기수": len(ks), "사용횟수별기기수": {str(a): b for a, b in sorted(c.items(), key=lambda x: str(x[0]))}}
R["무료질문_주별분포"] = dist
R["KV_키수"] = {"h": len(H_), "u(이용)": len(U_), "a": len(A_)}
os.makedirs("audit", exist_ok=True)
json.dump(R, open("audit/usage-stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: R[k] for k in ("KV_키수", "무료질문_주별분포")}, ensure_ascii=False))
print("방문 일수", len(R["방문_일별"]), "AI 일수", len(R["AI_일별"]))
