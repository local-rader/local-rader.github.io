"""법정동 기준 신축 허가 집계 → bjdong-permits.json
읍·면은 리 단위 법정동을 읍·면 이름으로 합친다 (예: '남일면 고은리' → '남일면')."""
import json, datetime
from collections import defaultdict

def load_js(path):
    s = open(path, encoding="utf-8").read()
    return json.loads(s[s.index("{"):s.rstrip().rstrip(";").rindex("}") + 1])

out = {"asof": datetime.date.today().isoformat(), "source": "국토교통부 건축HUB 건축인허가정보", "unit": "법정동(읍·면 합산)", "units": {}}
for city, path, sg in (("청주", "data.js", "청주"), ("충주", "chungju/data.js", "충주")):
    D = load_js(path)
    F = D["fields"]; ix = {f: i for i, f in enumerate(F)}; P = D["places"]
    agg = defaultdict(lambda: defaultdict(int))  # name -> month -> count
    for r in D["rows"]:
        if r[ix["gb"]] != "신축":
            continue
        p = r[ix["place"]]
        name = P[p] if isinstance(p, int) else p
        name = name.split()[0]
        agg[name][str(r[ix["pms"]])[:7]] += 1
    for name, months in agg.items():
        out["units"][f"{city}:{name}"] = {"city": city, "monthly": dict(sorted(months.items()))}
json.dump(out, open("bjdong-permits.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out["units"]), "units")
