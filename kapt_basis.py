"""K-apt 단지 기본 정보 추가 항목 → kapt-basis.json (새 파일, 기존 kapt.json은 그대로)
  python kapt_basis.py          # 청주 (TURNOKO_CITY=충주 면 chungju/)
인증키: DATA_GO_KR_KEY. 국토교통부_공동주택 기본 정보제공 서비스(15058453) getAphusBassInfo (V6 → V5 순서로 되는 것)
저장 항목: 난방방식, 복도유형, 동 수, 최고층, 전용면적 구간별 세대 수(60㎡ 이하·60~85·85~135·135 초과),
          단지 전용면적 합계, 관리비 부과면적, 연면적, 세대 수, 사용승인일, 단지 분류
받은 단지는 30일 동안 다시 받지 않는다. 중간에 끊겨도 받은 만큼 저장한다.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = os.environ.get("TURNOKO_CITY", "청주").strip() or "청주"
CITY_DIR = {"청주": "", "충주": "chungju"}[CITY]
P = lambda n: os.path.join(HERE, CITY_DIR, n)
BASE = "https://apis.data.go.kr/1613000/"
PATHS = ["AptBasisInfoServiceV6/getAphusBassInfoV6", "AptBasisInfoServiceV5/getAphusBassInfoV5"]
KEEP = {"codeHeatNm": "heat", "codeHallNm": "hall", "kaptDongCnt": "dongs", "kaptdaCnt": "dongs2", "kaptTopFloor": "top",
        "kaptMparea60": "m60", "kaptMparea85": "m85", "kaptMparea135": "m135", "kaptMparea136": "m136",
        "privArea": "priv", "kaptMarea": "marea", "kaptTarea": "tarea", "kaptdaCnt_": "_", "hoCnt": "ho",
        "kaptUsedate": "use", "codeAptNm": "kind", "codeSaleNm": "sale", "kaptName": "name"}
KST = timezone(timedelta(hours=9))
BUDGET = int(os.environ.get("KAPT_BUDGET", 40 * 60))


def key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k:
        sys.exit("DATA_GO_KR_KEY가 없습니다.")
    return k


def get(path, code, k):
    q = {"kaptCode": code, "serviceKey": k, "type": "json"}
    for i in range(3):
        try:
            req = urllib.request.Request(BASE + path + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "turnoko-kapt"})
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.loads(r.read().decode("utf-8", errors="replace"))
            it = (j.get("response", {}).get("body") or {}).get("item")
            return it if isinstance(it, dict) else None
        except Exception:  # noqa: BLE001
            time.sleep(3 + 5 * i)
    return None


def main():
    k = key()
    K = json.load(open(P("kapt.json"), encoding="utf-8"))["apts"]
    try:
        D = json.load(open(P("kapt-basis.json"), encoding="utf-8"))
    except (OSError, ValueError):
        D = {"meta": {}, "apts": {}}
    old = (datetime.now(KST) - timedelta(days=30)).strftime("%Y-%m-%d")
    todo = [c for c in K if (D["apts"].get(c) or {}).get("got", "") < old]
    print(f"{CITY} 단지 {len(K)}곳, 받을 곳 {len(todo)}")
    used = {"path": None}
    deadline = time.time() + BUDGET

    def one(c):
        if time.time() > deadline:
            return c, None
        for p in ([used["path"]] if used["path"] else PATHS):
            it = get(p, c, k)
            if it:
                used["path"] = p
                return c, it
        return c, None

    today = datetime.now(KST).strftime("%Y-%m-%d")
    got = 0
    with ThreadPoolExecutor(3) as ex:
        for i, (c, it) in enumerate(ex.map(one, todo)):
            if not it:
                continue
            rec = {v: it.get(f) for f, v in KEEP.items() if f in it}
            rec["got"] = today
            D["apts"][c] = rec
            got += 1
            if got % 50 == 0:
                json.dump(D, open(P("kapt-basis.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    D["meta"] = {"source": "국토교통부_공동주택 기본 정보제공 서비스(15058453) " + (used["path"] or ""), "updated": today,
                 "fields": KEEP, "note": "priv=단지 전용면적 합계(㎡), m60~m136=전용면적 구간별 세대 수"}
    json.dump(D, open(P("kapt-basis.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"이번에 받은 단지 {got}곳, 저장된 단지 {len(D['apts'])}곳")


if __name__ == "__main__":
    main()
