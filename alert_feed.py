"""주변 새 건물 알림용 자료 → alert-feed.json

permits.json(청주)과 chungju/permits.json(충주)의 '새로 들어온 기록'(events) 중
최근 35일 안의 새 허가(new)와 착공(stcns)만 골라, 알림 서버(ai-worker)가 거리 계산에 쓸 만큼만 담는다.
지번은 넣지 않는다(동 단위 + 좌표). 알림 서버는 매주 이 파일을 받아 등록된 위치와 거리를 잰다.
"""
import datetime
import json
import os

DAYS = 35
SOURCES = [("cheongju", "permits.json"), ("chungju", "chungju/permits.json")]


def plain_use(p):
    if not p:
        return "용도 미기재 건물"
    table = [
        (("공동주택", "아파트", "연립", "다세대"), "아파트·빌라"),
        (("단독",), "단독·다가구주택"),
        (("1종",), "동네 가게·의원"),
        (("2종",), "음식점·학원·사무실"),
        (("기숙사",), "기숙사"),
        (("교육", "연구"), "학교·연구시설"),
        (("업무",), "사무용 건물"),
        (("노유자",), "어린이집·경로당 등"),
        (("의료",), "병원"),
        (("종교",), "종교시설"),
        (("문화", "집회"), "문화·집회시설"),
        (("운동",), "운동시설"),
        (("숙박",), "숙박시설"),
        (("판매",), "판매시설"),
        (("위험물",), "주유소·가스 시설"),
        (("동물", "식물"), "축사·온실"),
        (("자동차",), "주차장·정비소"),
        (("공장",), "공장"),
        (("창고",), "창고"),
    ]
    for keys, name in table:
        if any(k in p for k in keys):
            return name
    return p


GB = {"신축": "새로 짓기", "증축": "넓히기", "개축": "헐고 다시 짓기", "재축": "다시 짓기", "이전": "옮겨 짓기",
      "대수선": "크게 고치기", "용도변경": "용도 바꾸기"}
NEW = {"신축", "개축", "재축", "이전"}


def main(out="alert-feed.json"):
    today = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    cut = (today - datetime.timedelta(days=DAYS)).strftime("%Y-%m-%d")
    items = []
    for city, path in SOURCES:
        if not os.path.exists(path):
            continue
        store = json.load(open(path, encoding="utf-8"))
        recs = store.get("records", {})
        coords = {}
        # 좌표는 사이트용 data.js와 같은 출처(parcels.json)에서 온다. permits.json에 없으면 data.js에서 찾는다.
        djs = os.path.join(os.path.dirname(path), "data.js")
        if os.path.exists(djs):
            s = open(djs, encoding="utf-8").read()
            j = json.loads(s[s.index("{"):s.rstrip().rstrip(";").rindex("}") + 1])
            f = j["fields"]
            ip, ila, ilo = f.index("pk"), f.index("lat"), f.index("lng")
            for row in j["rows"]:
                if row[ila] and row[ilo]:
                    coords[row[ip]] = (row[ila], row[ilo])
        for e in store.get("events", []):
            if e.get("t") not in ("new", "stcns") or e.get("d", "") < cut:
                continue
            r = recs.get(e["pk"])
            ll = coords.get(e["pk"])
            if not r or not ll:
                continue
            nw = r.get("gb") in NEW
            items.append({
                "d": e["d"], "t": e["t"], "c": city, "pk": e["pk"],
                "la": round(float(ll[0]), 5), "lo": round(float(ll[1]), 5),
                "p": (r.get("place") or "").split(" ")[0],
                "u": plain_use(r.get("purp", "")),
                "g": GB.get(r.get("gb", ""), r.get("gb", "")),
                "a": round(float(r.get("area") or 0)) if nw else 0,
                "h": int(r.get("hhld") or 0) if nw else 0,
                "s": r.get("sched", "") if e["t"] == "new" else "",
                "dt": r.get("pms", "") if e["t"] == "new" else r.get("stcns", ""),
            })
    items.sort(key=lambda x: x["d"])
    data = {"asof": today.strftime("%Y-%m-%d"), "days": DAYS, "items": items}
    with open(out, "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, separators=(",", ":"))
    print(f"alert-feed.json: {len(items)}건 (최근 {DAYS}일)")


if __name__ == "__main__":
    main()
