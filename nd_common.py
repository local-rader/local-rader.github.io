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


ERRORS = {}          # 실패 원인 종류별 횟수: 인증, 호출한도, 서버, 네트워크, 응답형식
STOP = {"why": None}  # 인증 오류·호출 한도 초과면 그날 수집을 멈춤(다시 시도해도 소용없음)


def classify(code=None, body="", exc=None):
    t = (body or "")[:2000]
    if exc is not None:
        m = str(exc).lower()
        if "timed out" in m or "timeout" in m:
            return "네트워크(시간 초과)"
        if "handshake" in m or "ssl" in m or "connection" in m or "remote end" in m or "reset" in m:
            return "네트워크(연결 끊김)"
        return "네트워크(기타)"
    if code in (401, 403) or "SERVICE_KEY_IS_NOT_REGISTERED" in t or "SERVICE_ACCESS_DENIED" in t or "<returnReasonCode>30<" in t or '"resultCode":"30"' in t or '"resultCode":"20"' in t:
        return "인증(키·활용신청)"
    if code == 429 or "LIMITED_NUMBER_OF_SERVICE_REQUESTS" in t or "<returnReasonCode>22<" in t or '"resultCode":"22"' in t:
        return "호출 한도 초과"
    if code and code >= 500:
        return f"서버({code})"
    return "응답 형식(JSON 아님·기타)"


def get_json(url, q, raw="", tries=3, timeout=25):
    """JSON 응답(dict) 또는 None. 네트워크·서버 오류만 짧게 다시 시도(최대 tries번).
    인증 오류·호출 한도 초과는 다시 시도하지 않고 STOP에 기록 → 수집 스크립트가 멈춘다."""
    if STOP["why"]:
        return None
    q = dict(q)
    q["serviceKey"] = KEY
    full = url + "?" + urllib.parse.urlencode(q) + raw
    kind = ""
    for i in range(tries):
        CALLS["n"] += 1
        body, code = "", None
        try:
            req = urllib.request.Request(full, headers={"User-Agent": "turnoko-data"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                code = r.status
                body = r.read().decode("utf-8", errors="replace")
            o = json.loads(body)
            rc = str((o.get("response", {}).get("header", {}) if isinstance(o, dict) and isinstance(o.get("response"), dict) else {}).get("resultCode", "00"))
            if rc in ("20", "30", "31"):
                kind = "인증(키·활용신청)"
            elif rc == "22":
                kind = "호출 한도 초과"
            else:
                return o
        except urllib.error.HTTPError as e:
            code = e.code
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                body = ""
            kind = classify(code, body)
        except ValueError:
            kind = classify(code, body)
        except Exception as e:  # noqa: BLE001
            kind = classify(exc=e)
        ERRORS[kind] = ERRORS.get(kind, 0) + 1
        if kind in ("인증(키·활용신청)", "호출 한도 초과"):
            STOP["why"] = kind
            print("  멈춤:", url.rsplit("/", 1)[-1], kind, flush=True)
            return None
        time.sleep(2 + 3 * i)
    print("  실패:", url.rsplit("/", 1)[-1], kind, flush=True)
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


def recent(name, days):
    """name 파일을 오류 없이 days일 안에 받았으면 True(하루 두 번 실행해도 다 받은 자료는 다시 요청하지 않게)"""
    from datetime import date, timedelta
    m = load(name, {}).get("meta") or {}
    return bool(m.get("updated")) and not m.get("error") and m["updated"] >= (date.today() - timedelta(days=days)).isoformat()


def portal_ok(url="https://apis.data.go.kr/1741000/rnPpltnHhStus/selectRnPpltnHhStus", q=None):
    """이 수집이 쓰는 서버가 응답하는지 한 번만 확인(20초). 안 되면 이번 수집만 건너뛴다(포털 전체 장애로 단정하지 않음)"""
    q = q or {"roadNmCd": "431130000000", "srchFrYm": "202610", "srchToYm": "202610", "type": "JSON", "numOfRows": 1, "pageNo": 1}
    o = get_json(url, q, tries=2, timeout=20)
    if o is None:
        host = url.split("/")[2]
        print("응답 확인 실패(" + host + ") — 이번 수집 건너뜀. 원인:", ERRORS, flush=True)
        log_run("응답 확인 실패 " + host + " " + url.rsplit("/", 1)[-1], {})
    return o is not None


def log_run(what, extra):
    """수집 기록(실행마다 한 줄): 진행·실패 원인을 newapis-log.json에 남김(최근 60줄)"""
    from datetime import datetime
    L = load("newapis-log.json", {"runs": []})
    L["runs"].append({"at": datetime.now().isoformat(timespec="seconds"), "what": what, "calls": CALLS["n"], "errors": dict(ERRORS), "stop": STOP["why"], **extra})
    L["runs"] = L["runs"][-60:]
    save("newapis-log.json", L, indent=1)
