"""건축HUB 건축물대장 표제부 전체 받기 (3D 모델링용, 운영 사이트와 별개)
  python collect.py gagyeong | cheongju | chungju
인증키는 환경변수 DATA_GO_KR_KEY. 기록·결과물에 남기지 않는다."""
import gzip, json, os, re, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
URL = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrTitleInfo"
K = os.environ.get("DATA_GO_KR_KEY", "").strip() or sys.exit("인증키 없음")
clean = lambda s: str(s).replace(K, "***").replace(urllib.parse.quote_plus(K), "***")[:200]
CALLS = [0]; LOCK = threading.Lock(); ROWS = [100]

def call(sg, bj, page, rows, tries=6):
    u = URL + "?" + urllib.parse.urlencode({"serviceKey": K, "sigunguCd": sg, "bjdongCd": bj, "numOfRows": rows, "pageNo": page, "_type": "json"})
    last = None
    for i in range(tries):
        with LOCK: CALLS[0] += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "turnoko-3d"}), timeout=40) as r: t = r.read().decode("utf-8", "replace")
            if t.lstrip().startswith("<"):
                m = re.search(r"<(returnAuthMsg|returnReasonCode|resultMsg)>(.*?)<", t); raise ValueError("오류응답 " + (m.group(2) if m else t[:80]))
            d = json.loads(t)["response"]
            if str(d["header"].get("resultCode", "00")) not in ("00", "0"): raise ValueError(str(d["header"]))
            b = d.get("body") or {}; it = b.get("items") or []
            if isinstance(it, dict): it = it.get("item", [])
            if isinstance(it, dict): it = [it]
            return int(b.get("totalCount") or 0), it
        except Exception as e:
            last = clean(e); time.sleep((1, 3, 8, 15, 30, 30)[i])
    raise RuntimeError(last)

def area(a):
    sg, bj, gu, nm = a
    for attempt in range(3):
        try:
            tot, it = call(sg, bj, 1, ROWS[0]); got = list(it)
            for p in range(2, -(-tot // ROWS[0]) + 1): got += call(sg, bj, p, ROWS[0])[1]
            pk = {str(x.get("mgmBldrgstPk")): x for x in got}
            if len(got) == tot: break
        except RuntimeError as e:
            if attempt == 2: return a, None, [], str(e)
    return a, tot, got, "" if len(got) == tot else f"건수 다름 {len(got)}/{tot}"

def main(mode):
    f = "codes_chungju.json" if mode == "chungju" else "codes_cheongju.json"
    A = [(sg, bj, v.get("gu", ""), n) for sg, v in json.load(open(f, encoding="utf-8"))["areas"].items() for bj, n in v["codes"].items()]
    if mode == "gagyeong": A = [a for a in A if a[3] == "가경동"]
    tot, it = call(A[0][0], A[0][1] if mode != "gagyeong" else "11300", 1, 1000)
    if len(it) > 100: ROWS[0] = len(it) if len(it) < tot else 1000
    print("한 번에 받는 줄", ROWS[0], "항목", sorted(it[0]) if it else None, flush=True)
    if mode != "gagyeong":   # 목록에 없는 번호에 자료가 있는지 (빠진 동네 찾기)
        have = {(a[0], a[1]) for a in A}; gus = {a[0]: a[2] for a in A}; probe = []
        for sg in gus:
            probe += [(sg, f"{i}00", gus[sg], f"미상{i}00") for i in range(101, 146)]
            for em in {b[:3] for s, b in have if s == sg and int(b[:3]) >= 250}:
                mx = max([int(b[3:]) for s, b in have if s == sg and b[:3] == em] + [21]); probe += [(sg, f"{em}{r}", gus[sg], f"미상{em}{r}") for r in range(21, min(mx + 9, 100))] + [(sg, em + "00", gus[sg], f"미상{em}00")]
        probe = [p for p in probe if (p[0], p[1]) not in have]
        def q(p):
            try: return p, call(p[0], p[1], 1, 1, 3)
            except RuntimeError as e: return p, (-1, [])
        with ThreadPoolExecutor(6) as ex: R = list(ex.map(q, probe))
        new = [(p, r) for p, r in R if r[0] > 0]; print("빠진 번호 확인", len(probe), "실패", sum(r[0] < 0 for _, r in R), "새로 찾음", [(p[0] + p[1], r[0], r[1][0].get("platPlc") if r[1] else "") for p, r in new], flush=True)
        for p, r in new:
            w = (r[1][0].get("platPlc") or "").split(); nm = " ".join(x for x in w if re.search(r"[동가읍면리]$", x)) if w else p[3]; A.append((p[0], p[1], p[2], nm or p[3]))
    t0 = time.time(); log = []; n = 0
    os.makedirs("out", exist_ok=True)
    with gzip.open(f"out/{mode}.jsonl.gz", "wt", encoding="utf-8") as g, ThreadPoolExecutor(6) as ex:
        for i, (a, tot, got, err) in enumerate(ex.map(area, A)):
            for x in got: x["_gu"], x["_place"] = a[2], a[3]; g.write(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
            n += len(got); log.append({"code": a[0] + a[1], "gu": a[2], "place": a[3], "total": tot, "got": len(got), "error": err})
            if err or i % 40 == 0: print(i + 1, "/", len(A), a[3], n, err, round(time.time() - t0), "초", flush=True)
    json.dump({"mode": mode, "at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "calls": CALLS[0], "areas": log}, open(f"out/{mode}_log.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("끝", n, "호출", CALLS[0], "실패 동네", [l["place"] for l in log if l["error"]])
main(sys.argv[1])
