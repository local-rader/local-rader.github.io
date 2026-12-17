"""인스타그램 콘텐츠용 자료 뽑기 → content/ (CSV + JSON, 표마다 가정·기준 기간·링크를 같이 적는다)
  python tools/content_export.py            기본 가정으로 전부
  python tools/content_export.py --own 7000 보유자금 가정을 바꿔서
가격은 사이트 맞춤 화면과 같은 fit.json(최근 12달 아파트 매매 실거래 중앙값, 직거래·지분거래·해제 거래는 가격에서 뺌)만 쓴다.
소득·자산은 콘텐츠용 가정값일 뿐 실제 사람의 정보가 아니며, 링크에 넣지 않는다.
"""
import csv
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "content")
ARG = dict(zip(sys.argv[1::2], sys.argv[2::2]))
OWN = float(ARG.get("--own", 5000))           # 만원
A = {"dsr": 40, "rate": 4, "yrs": 30, "cost": 2}  # 사이트 맞춤 계산과 같은 기본 가정
LTV = float(ARG.get("--ltv", 70)) / 100       # 콘텐츠용 가정: 대출은 집값의 70%까지 (실제 한도는 지역·주택 수·생애최초 여부로 다름)
SITE = "https://turnoko.kr"


def budget(inc, own):
    """사이트 index.html fitCalc와 같은 식 (만원)"""
    cap = max(0, inc * A["dsr"] / 100)
    r, n, c = A["rate"] / 1200, A["yrs"] * 12, A["cost"] / 100
    loan_max = cap * (1 - (1 + r) ** -n) / r if r > 0 else cap * n
    price = (own + loan_max) / (1 + c)
    loan = max(0, price * (1 + c) - own)
    pay = loan * r / (1 - (1 + r) ** -n) if loan > 0 else 0
    ltv_cap = own / (1 + c - LTV)          # 대출이 집값의 LTV%를 넘지 않는다고 가정한 상한
    use = min(price, ltv_cap)
    return {"소득기준_계산상최대": int(price // 100 * 100), "대출비율": round(loan / price, 2) if price else 0, "월상환_최대일때": round(pay),
            f"집값대비대출{int(LTV*100)}%가정_상한": int(ltv_cap // 100 * 100), "예산": int(use // 100 * 100),
            "예산기준": "두 값 중 낮은 쪽"}


def load(city):
    f = "fit.json" if city == "청주" else "chungju/fit.json"
    d = json.load(open(os.path.join(HERE, f), encoding="utf-8"))
    F = d["meta"]["aptFields"]
    return d, [dict(zip(F, a)) for a in d["apts"]]


S = json.load(open(os.path.join(HERE, "동네", "summary.json"), encoding="utf-8"))["units"]
PAGE = {(v["도시"], v["동네"]): SITE + "/" + urllib.parse.quote(f"동네/{k}/") for k, v in S.items()}


def link(city, unit):
    return PAGE.get((city, unit), SITE + "/?city=" + ("cheongju" if city == "청주" else "chungju") + "#fit")


def write(name, rows, meta):
    meta = {"만든날": __import__("datetime").date.today().isoformat(), "출처": "우리동네 터놓고(turnoko.kr) 공공데이터 가공", **meta}
    os.makedirs(OUT, exist_ok=True)
    if rows:
        with open(os.path.join(OUT, name + ".csv"), "w", encoding="utf-8-sig", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    json.dump({"meta": meta, "rows": rows}, open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{name}: {len(rows)}행")


def apt_rows(city, apts, bands, months, cond, limit=30, key=None):
    out = []
    for a in apts:
        for x in a.get("sale[band,median만원,n]") or []:
            b, med, n = x[0], x[1], x[-1]
            if n < 3 or not cond(b, med):
                continue
            out.append({"도시": city, "동네": a["unit"], "단지": a["name"], "면적": bands[b], "최근12달_중앙값_만원": med, "거래건수": n,
                        "가격신뢰도": a.get("priceTrust"), "사용승인": a.get("year"), "세대수": a.get("households"),
                        "세대당주차": a.get("parkPerHH"), "기간": f"{months[0]}~{months[1]}", "동네페이지": link(city, a["unit"])})
    out.sort(key=key or (lambda r: (-r["거래건수"], r["최근12달_중앙값_만원"])))
    return out[:limit]


BASE_NOTE = ("국토교통부 아파트 매매 실거래(계약일 기준) 최근 12달 단지·면적대별 중앙값. 직거래·지분거래·해제 거래는 가격 통계에서 뺌. "
             "거래 3건 이상만. 지금 나와 있는 매물·호가가 아님. 가격 예측·투자 권유 아님.")

cj, cja = load("청주")
cz, cza = load("충주")
BL = cj["meta"]["bands"]

# 1. 소득별 (청주)
SCEN = [(300, OWN), (500, OWN), (300, 5000), (500, 10000)] if "--own" in ARG else [(300, 5000), (300, 10000), (500, 10000), (500, 15000)]
for inc, own in SCEN:
    B = budget(inc, own)
    rows = apt_rows("청주", cja, BL, cj["meta"]["months"], lambda b, m, lim=B["예산"]: m <= lim and m >= lim * 0.75,
                    key=lambda r: (-r["거래건수"], -r["최근12달_중앙값_만원"]))
    write(f"청주_월소득{inc}만_보유{int(own)}만", rows, {"제목": f"월 {inc}만원 벌고 {int(own)}만원 있으면 청주에서 살 수 있는 아파트(실거래 기준)",
          "가정": {"가구 세전 월소득": f"{inc}만원", "보유자금": f"{int(own)}만원", "소득 중 대출 상환 비율": f"{A['dsr']}%", "금리": f"연 {A['rate']}%",
                 "기간": f"{A['yrs']}년 원리금균등", "부대비용": f"집값의 {A['cost']}%", "집값 대비 대출": f"최대 {int(LTV*100)}% (가정)"},
          "계산": B, "선정": "중앙값이 계산 예산의 75~100%인 단지·면적대, 거래 많은 순 30개",
          "주의": "단순 계산. 실제 대출은 LTV·스트레스 DSR·은행 심사·신용에 따라 달라짐. 계산상 최대치이지 권장액이 아님. " + BASE_NOTE,
          "링크": SITE + "/?city=cheongju#fit"})

# 2. 현금 1억 (충주)
rows = apt_rows("충주", cza, BL, cz["meta"]["months"], lambda b, m: m <= 10000, key=lambda r: (-r["거래건수"], -r["최근12달_중앙값_만원"]))
write("충주_현금1억", rows, {"제목": "현금 1억원으로 살 수 있는 충주 아파트(실거래 중앙값 1억 이하)", "가정": "대출 없음, 취득세·중개보수 등 부대비용은 별도",
      "주의": BASE_NOTE, "링크": SITE + "/?city=chungju#fit"})

# 3. 같은 4억 비교 (청주, 84㎡ 안팎)
rows = apt_rows("청주", cja, BL, cj["meta"]["months"], lambda b, m: 38000 <= m <= 42000, key=lambda r: (-r["거래건수"],))
write("청주_4억비교", rows, {"제목": "같은 4억원(3.8억~4.2억)으로 비교하는 청주 아파트", "주의": BASE_NOTE})

# 3-1. 같은 예산으로 청주·충주 비교 (기본 3억, --budget 만원으로 바꿈)
BUD = int(ARG.get("--budget", 30000))
rows = apt_rows("청주", cja, BL, cj["meta"]["months"], lambda b, m: BUD * 0.9 <= m <= BUD, limit=15) + \
    apt_rows("충주", cza, BL, cz["meta"]["months"], lambda b, m: BUD * 0.9 <= m <= BUD, limit=15)
write(f"청주충주_같은예산{BUD}만", rows, {"제목": f"같은 {BUD // 10000}억 {BUD % 10000 // 1000 or ''}{'천' if BUD % 10000 else ''}원으로 살 수 있는 청주·충주 아파트(중앙값이 예산의 90~100%)".replace("  ", " "), "주의": BASE_NOTE})

# 4. 거래 많은 단지
for city, apts, d in (("청주", cja, cj), ("충주", cza, cz)):
    r = sorted([a for a in apts if a.get("sale12n")], key=lambda a: -a["sale12n"])[:20]
    write(f"{city}_거래많은단지", [{"도시": city, "동네": a["unit"], "단지": a["name"], "최근12달_매매건수": a["sale12n"], "사용승인": a.get("year"),
          "세대수": a.get("households"), "기간": "~".join(d["meta"]["months"]), "동네페이지": link(city, a["unit"])} for a in r],
          {"제목": f"{city} 최근 12달 매매 거래가 많은 아파트", "주의": "거래 건수는 직거래·지분·해제 거래를 뺀 수. 세대수가 많으면 거래도 많음(세대수와 같이 보기)."})

# 5. 주차 여건 좋은 단지
for city, apts in (("청주", cja), ("충주", cza)):
    r = sorted([a for a in apts if a.get("parkPerHH") and a.get("households", 0) >= 300], key=lambda a: -a["parkPerHH"])[:20]
    write(f"{city}_주차좋은단지", [{"도시": city, "동네": a["unit"], "단지": a["name"], "세대당주차": a["parkPerHH"], "주차대수": a.get("parkTotal"),
          "세대수": a.get("households"), "자료": a.get("parkSrc"), "동네페이지": link(city, a["unit"])} for a in r],
          {"제목": f"{city} 세대당 주차가 넉넉한 단지(300세대 이상)", "주의": "주차 대수는 K-apt 또는 건축물대장 기재값. 자료 없는 단지는 빠짐(주차가 나쁘다는 뜻 아님)."})

# 6. 인구가 늘어난 동네
for city in ("청주", "충주"):
    U = [v for v in S.values() if v["도시"] == city and v.get("3년인구증감률") is not None and not v.get("인구적음")]
    U.sort(key=lambda v: -v["3년인구증감률"])
    write(f"{city}_인구증가동네", [{"도시": city, "동네": v["동네"], "3년증감률": round(v["3년인구증감률"] * 100, 1), "1년증감률": round((v.get("1년인구증감률") or 0) * 100, 1),
          "인구": v.get("인구"), "인구적음": v.get("인구적음"), "동네페이지": link(city, v["동네"])} for v in U[:10]],
          {"제목": f"{city} 최근 3년 주민등록 인구가 많이 늘어난 동네", "주의": "주민등록 인구 증감(전입·전출만이 아니라 출생·사망 포함). 3년 전 인구 3천 명 미만(인구 적음) 동네는 순위에서 뺌. 인구가 적은 곳은 몇 백 명 변화로도 비율이 크게 나옴. 순이동(이사)과 다른 지표."})

# 7. 개발사업이 가까운 동네
nd = json.load(open(os.path.join(HERE, "newdata-summary.json"), encoding="utf-8"))
near = (nd.get("urban_dev") or {}).get("near3km") or {}
rows = sorted([{"동네": k, "3km안_도시개발사업수": len(v), "사업": ", ".join(f"{x[0]}({x[1]}km)" for x in v)} for k, v in near.items() if v], key=lambda r: -r["3km안_도시개발사업수"])
write("도시개발사업_가까운동네", rows[:20], {"제목": "동네 중심 3km 안 도시개발사업이 많은 동네", "주의": "전국 도시개발사업정보 표준데이터, 동네 중심에서 사업 지점까지 직선거리. 사업 단계(착공·준공)는 자료에 없어 판단하지 않음."})

# 7-1. 전입 인구가 많은 동네 (인구이동 12달이 다 들어온 경우만)
MG = nd.get("migration") or {}
if MG.get("units") and MG.get("status") == "ok":
    rows = sorted([{"도시": v.get("city"), "행정동": k, "들어옴": v.get("in"), "나감": v.get("out"), "순이동": v.get("net")} for k, v in MG["units"].items()], key=lambda r: -(r["순이동"] or 0))
    write("전입많은동네", rows[:15], {"제목": "최근 12달 순이동(들어온 사람 − 나간 사람)이 많은 동네", "기간": MG.get("window"), "주의": "행정안전부 지역별 인구이동(전입신고 기준), 행정동 단위. 주민등록 인구 증감(출생·사망 포함)과 다른 지표."})
else:
    print("인구이동: 12달 자료가 다 들어오지 않아 건너뜀")

# 8. 음식점 변화 (자료가 다 들어온 경우만)
R = nd.get("restaurants") or {}
if R.get("units") and R.get("status") == "ok":
    rows = sorted([{"도시": v.get("city"), "동네": k, "영업중": v.get("open_now"), "최근12달_새로연곳": v.get("opened12"), "최근12달_닫은곳": v.get("closed12"),
                    "순증": (v.get("opened12") or 0) - (v.get("closed12") or 0)} for k, v in R["units"].items()], key=lambda r: -r["순증"])
    write("음식점_순증동네", rows[:20] + rows[-10:], {"제목": "최근 12달 일반음식점 순증·순감 동네", "주의": "행정안전부 일반음식점 인허가(휴게음식점·카페 일부 제외)만. 전체 상권 변화가 아님.", "기준": R.get("asof") or R.get("updated")})
else:
    print("음식점: 자료 수집 중이라 건너뜀")
