"""받은 표제부 → CSV + 건수·누락률·확보율 보고. 사용: python build_csv.py 이름 원본.jsonl.gz 기록.json 출력폴더 [parcels.json]
원본 값은 고치지 않는다(높이 0, 층수 0도 그대로 두고 따로 표시)."""
import collections, csv, gzip, json, os, statistics as st, sys
NM, SRC, LOG, OUT = sys.argv[1:5]; PAR = json.load(open(sys.argv[5], encoding="utf-8"))["parcels"] if len(sys.argv) > 5 and os.path.exists(sys.argv[5]) else {}
os.makedirs(OUT, exist_ok=True)
S = lambda x, k: "" if x.get(k) is None else str(x[k]).strip()
def N(x, k):
    try: return float(x.get(k) or 0)
    except (TypeError, ValueError): return 0.0
rows = [json.loads(l) for l in gzip.open(SRC, "rt", encoding="utf-8")]; raw = len(rows)
uniq = {}
for x in rows: uniq.setdefault(S(x, "mgmBldrgstPk") or f"없음{len(uniq)}", x)
rows = list(uniq.values())
def pnu(x):
    g, b, j = S(x, "platGbCd"), S(x, "bun"), S(x, "ji")
    if g not in ("0", "1") or not b.isdigit() or int(b) == 0: return ""
    return S(x, "sigunguCd") + S(x, "bjdongCd") + ("2" if g == "1" else "1") + b.zfill(4) + (j if j.isdigit() else "0").zfill(4)
# 층당 높이(중앙값): 대장에 높이와 층수가 다 있는 건물에서 계산. 층수만 있는 건물의 추정에만 씀
R = collections.defaultdict(list); one = collections.defaultdict(list)
def okh(x):
    h, f = N(x, "heit"), N(x, "grndFlrCnt"); return h > 0 and f > 0 and 2 <= h / f <= 20
for x in rows:
    if okh(x): (one if N(x, "grndFlrCnt") == 1 else R)[S(x, "mainPurpsCdNm")].append(N(x, "heit") / N(x, "grndFlrCnt"))
allR = [v for q in R.values() for v in q]; all1 = [v for q in one.values() for v in q]
def per(x):
    q, a = (one, all1) if N(x, "grndFlrCnt") == 1 else (R, allR); v = q.get(S(x, "mainPurpsCdNm"), [])
    return st.median(v) if len(v) >= 30 else (st.median(a) if a else 3.0)
def model(x):
    h, f = N(x, "heit"), N(x, "grndFlrCnt")
    if h >= 2 and (f == 0 or h / f >= 2): return round(h, 2), "대장" + ("(층당 20m 넘음, 확인 필요)" if f and h / f > 20 else "")
    if f > 0: return round(f * per(x), 1), "층수로 추정" + ("(대장 높이가 층당 2m 미만이라 안 씀)" if h > 0 else "")
    return "", "없음"
C = [("건축물대장_관리번호", lambda x: S(x, "mgmBldrgstPk")), ("PNU", pnu), ("법정동코드", lambda x: S(x, "sigunguCd") + S(x, "bjdongCd")), ("구", lambda x: x["_gu"]), ("법정동리", lambda x: x["_place"]),
     ("지번주소", lambda x: S(x, "platPlc")), ("도로명주소", lambda x: S(x, "newPlatPlc")), ("도로명코드", lambda x: S(x, "naRoadCd")), ("도로명_지하여부", lambda x: S(x, "naUgrndCd")), ("도로명_건물본번", lambda x: S(x, "naMainBun")), ("도로명_건물부번", lambda x: S(x, "naSubBun")), ("대지구분", lambda x: {"0": "대지", "1": "산", "2": "블록"}.get(S(x, "platGbCd"), S(x, "platGbCd"))), ("본번", lambda x: S(x, "bun")), ("부번", lambda x: S(x, "ji")),
     ("건물명", lambda x: S(x, "bldNm")), ("동명칭", lambda x: S(x, "dongNm")), ("주부속구분", lambda x: S(x, "mainAtchGbCdNm")), ("대장구분", lambda x: S(x, "regstrGbCdNm")), ("대장종류", lambda x: S(x, "regstrKindCdNm")),
     ("지상층수", lambda x: S(x, "grndFlrCnt")), ("지하층수", lambda x: S(x, "ugrndFlrCnt")), ("높이_m", lambda x: S(x, "heit")), ("모델링용_높이_m", lambda x: model(x)[0]), ("모델링용_높이_출처", lambda x: model(x)[1]),
     ("대지면적_m2", lambda x: S(x, "platArea")), ("건축면적_m2", lambda x: S(x, "archArea")), ("연면적_m2", lambda x: S(x, "totArea")), ("용적률산정연면적_m2", lambda x: S(x, "vlRatEstmTotArea")), ("건폐율", lambda x: S(x, "bcRat")), ("용적률", lambda x: S(x, "vlRat")),
     ("주용도코드", lambda x: S(x, "mainPurpsCd")), ("주용도", lambda x: S(x, "mainPurpsCdNm")), ("기타용도", lambda x: S(x, "etcPurps")), ("건축구조코드", lambda x: S(x, "strctCd")), ("건축구조", lambda x: S(x, "strctCdNm")), ("기타구조", lambda x: S(x, "etcStrct")),
     ("지붕구조코드", lambda x: S(x, "roofCd")), ("지붕구조", lambda x: S(x, "roofCdNm")), ("기타지붕", lambda x: S(x, "etcRoof")), ("사용승인일", lambda x: S(x, "useAprDay")), ("허가일", lambda x: S(x, "pmsDay")), ("착공일", lambda x: S(x, "stcnsDay")),
     ("세대수", lambda x: S(x, "hhldCnt")), ("가구수", lambda x: S(x, "fmlyCnt")), ("호수", lambda x: S(x, "hoCnt")), ("승용승강기수", lambda x: S(x, "rideUseElvtCnt")), ("대장생성일", lambda x: S(x, "crtnDay")),
     ("필지중심_위도(보유분)", lambda x: (PAR.get(pnu(x)) or ["", ""])[0]), ("필지중심_경도(보유분)", lambda x: (PAR.get(pnu(x)) or ["", ""])[1])]
rows.sort(key=lambda x: (S(x, "sigunguCd"), S(x, "bjdongCd"), S(x, "platGbCd"), S(x, "bun"), S(x, "ji"), S(x, "mainAtchGbCd"), S(x, "dongNm"), S(x, "mgmBldrgstPk")))
p = f"{OUT}/{NM}_건축물대장_표제부.csv"
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow([c for c, _ in C])
    for x in rows: w.writerow([fn(x) for _, fn in C])
# ---- 다시 읽어 검증
B = list(csv.DictReader(open(p, encoding="utf-8-sig"))); assert len(B) == len(rows) and len({b["건축물대장_관리번호"] for b in B}) == len(B)
L = json.load(open(LOG, encoding="utf-8")); ar = L["areas"]; g = lambda v: v not in ("", None); z = lambda v: g(v) and float(v or 0) > 0
M = [b for b in B if b["주부속구분"] != "부속건축물"]
def rate(q, fn): return round(100 * sum(fn(b) for b in q) / len(q), 1) if q else None
F = {k: (lambda b, k=k: g(b[k])) for k in ("건축물대장_관리번호", "PNU", "법정동코드", "지번주소", "도로명주소", "건물명", "동명칭", "주용도", "기타용도", "건축구조", "지붕구조", "사용승인일", "필지중심_위도(보유분)")}
F.update({k: (lambda b, k=k: z(b[k])) for k in ("지상층수", "지하층수", "높이_m", "건축면적_m2", "연면적_m2", "세대수")}); F["모델링용_높이_m"] = lambda b: g(b["모델링용_높이_m"])
rep = {"이름": NM, "받은 시각": L["at"], "호출 수": L["calls"], "동네 수": len(ar), "자료 있는 동네": sum(bool(a["got"]) for a in ar), "API 안내 건수 합": sum(a["total"] or 0 for a in ar), "받은 줄": raw, "중복 제거 뒤": len(B), "중복": raw - len(B),
       "건수가 안 맞는 동네": [a["place"] for a in ar if a["error"] or a["got"] != a["total"]], "주건축물": len(M), "부속건축물": len(B) - len(M), "필지 수(PNU)": len({b["PNU"] for b in B if b["PNU"]}),
       "확보율_전체": {k: rate(B, f) for k, f in F.items()}, "확보율_주건축물": {k: rate(M, f) for k, f in F.items()},
       "높이 출처(주건축물)": collections.Counter(b["모델링용_높이_출처"].split("(")[0] for b in M), "높이 의심(주건축물)": collections.Counter(b["모델링용_높이_출처"] for b in M if "(" in b["모델링용_높이_출처"]),
       "층수별 높이 확보율(주건축물)": {t: [len(q), rate(q, F["높이_m"])] for t, q in (("1층", [b for b in M if b["지상층수"] == "1"]), ("2~4층", [b for b in M if b["지상층수"].isdigit() and 2 <= int(b["지상층수"]) <= 4]), ("5~9층", [b for b in M if b["지상층수"].isdigit() and 5 <= int(b["지상층수"]) <= 9]), ("10층 이상", [b for b in M if b["지상층수"].isdigit() and int(b["지상층수"]) >= 10]))},
       "연면적 기준 높이 확보율(주건축물)": round(100 * sum(float(b["연면적_m2"] or 0) for b in M if z(b["높이_m"])) / max(1, sum(float(b["연면적_m2"] or 0) for b in M)), 1),
       "층당 높이 중앙값": {"2층 이상": round(st.median(allR), 2) if allR else None, "1층": round(st.median(all1), 2) if all1 else None}, "구별 건수": collections.Counter(b["구"] for b in B), "주용도 상위": collections.Counter(b["주용도"] for b in M).most_common(8),
       "가장 높은 건물": [(b["건물명"], b["동명칭"], b["법정동리"], b["지상층수"], b["높이_m"]) for b in sorted(M, key=lambda b: -float(b["높이_m"] or 0))[:6]], "파일 크기": os.path.getsize(p)}
json.dump(rep, open(f"{OUT}/{NM}_수집보고.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(f"{OUT}/{NM}_동네별건수.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["법정동코드", "구", "법정동리", "API안내건수", "받은건수", "오류"]); [w.writerow([a["code"], a["gu"], a["place"], a["total"], a["got"], a["error"]]) for a in ar]
print("보고", json.dumps(rep, ensure_ascii=False))
