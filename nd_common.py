"""새 API 수집 공통: 인증키는 환경변수(DATA_GO_KR_KEY)에서만 읽고 저장·출력하지 않는다."""
import json
import os
import time
import urllib.parse
import urllib.request

KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
HERE = os.path.dirname(os.path.abspath(__file__))
CALLS = {"n": 0}


def mask(s):
    return s.replace(KEY, "***").replace(urllib.parse.quote(KEY, safe=""), "***") if KEY else s


def get_json(url, q, raw="", tries=4, timeout=40):
    """JSON 응답(dict) 또는 None. 일시 오류는 다시 시도"""
    q = dict(q)
    q["serviceKey"] = KEY
    full = url + "?" + urllib.parse.urlencode(q) + raw
    last = ""
    for i in range(tries):
        CALLS["n"] += 1
        try:
            req = urllib.request.Request(full, headers={"User-Agent": "turnoko-data"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", errors="replace")
            return json.loads(body)
        except Exception as e:  # noqa: BLE001
            last = mask(str(e))[:160]
            time.sleep(2 + 3 * i)
    print("  실패:", url.rsplit("/", 1)[-1], last)
    return None


def items_of(o):
    """공공데이터포털 응답에서 항목 목록 찾기"""
    if isinstance(o, list):
        return o if (o and all(isinstance(x, dict) for x in o)) else ([] if not o else next((r for r in map(items_of, o) if r), []))
    if isinstance(o, dict):
        for k in ("item", "items", "row", "data"):
            if k in o:
                r = items_of(o[k])
                if r is not None:
                    return r
        for v in o.values():
            if isinstance(v, (dict, list)):
                r = items_of(v)
                if r:
                    return r
    return []


def total_of(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("totalCount", "total_count") and not isinstance(v, (dict, list)):
                try:
                    return int(v)
                except (TypeError, ValueError):
                    return None
            r = total_of(v)
            if r is not None:
                return r
    if isinstance(o, list):
        for x in o:
            r = total_of(x)
            if r is not None:
                return r
    return None


def load(name, default):
    try:
        return json.load(open(os.path.join(HERE, name), encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(name, obj, indent=None):
    p = os.path.join(HERE, name)
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":") if indent is None else None, indent=indent)
    os.replace(tmp, p)
    if KEY:
        assert KEY not in open(p, encoding="utf-8").read()


def portal_ok(url="https://apis.data.go.kr/1741000/rnPpltnHhStus/selectRnPpltnHhStus"):
    """공공데이터포털이 응답하는지 한 번만 확인(20초). 안 되면 수집을 건너뛴다"""
    o = get_json(url, {"roadNmCd": "431130000000", "srchFrYm": "202610", "srchToYm": "202610", "type": "JSON", "numOfRows": 1, "pageNo": 1}, tries=2, timeout=20)
    if o is None:
        print("공공데이터포털이 응답하지 않아 이번 수집을 건너뜀(다음 실행 때 이어받음)", flush=True)
    return o is not None
