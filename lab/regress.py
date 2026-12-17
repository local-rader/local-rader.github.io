"""통합 회귀 점검 — 결과를 lab/out/regress.json 에 남긴다. 통과라고 적는 것은 여기서 실제로 확인된 것만.
  python lab/regress.py
"""
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "lab", "out")
R = []


def rec(name, ok, detail=""):
    R.append({"점검": name, "결과": "통과" if ok is True else ("실패" if ok is False else str(ok)), "내용": detail})
    print(("✔" if ok is True else "✘" if ok is False else "·"), name, "—", detail)


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def git(*a):
    return subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout


def main():
    os.makedirs(OUT, exist_ok=True)
    # 1) 6일 자동 갱신 산식(4판)이 그대로인지: main의 livable_score.py와 브랜치의 것을 같은 입력으로 돌려 바이트 비교
    #    (지금 저장된 livable-score.json과 직접 비교하면 그 뒤 들어온 새 인구·거래 자료 때문에 달라지므로 코드끼리 비교)
    tmp = tempfile.mkdtemp()
    main_py = os.path.join(HERE, "_main_livable_score.py")
    open(main_py, "w").write(git("show", "origin/main:livable_score.py"))
    same = []
    try:
        for tag, env_add, la in (("행정동", {}, "life-all.json"), ("법정동", {"LIFE_UNIT": "bj"}, "life-all-bj.json")):
            outs = []
            for who, py in (("main", main_py), ("branch", os.path.join(HERE, "livable_score.py"))):
                lp = os.path.join(tmp, f"{who}-{la}")
                shutil.copy(os.path.join(HERE, la), lp)
                env = {k: v for k, v in os.environ.items() if k not in ("LIFE_UNIT", "LIFE_ALL")}
                env.update(env_add, LIFE_ALL=lp)
                op = os.path.join(tmp, f"{who}-{tag}.json")
                subprocess.run([sys.executable, py, op], cwd=HERE, capture_output=True, env=env, timeout=900)
                outs.append((md5(op) if os.path.exists(op) else None, md5(lp)))
            same.append((tag, outs[0] == outs[1] and outs[0][0] is not None))
    finally:
        os.remove(main_py)
        shutil.rmtree(tmp, ignore_errors=True)
    life_same = git("diff", "--name-only", "origin/main...HEAD", "--", "life.py").strip() == ""
    rec("6일 자동 갱신 기본 출력 = 4판 그대로(main 코드와 같은 입력에서 바이트 동일)", all(x[1] for x in same) and life_same,
        ", ".join(f"{t} {'동일' if ok else '다름'}" for t, ok in same) + (" · life.py 변경 없음" if life_same else " · life.py 바뀜"))
    # 2) main 대비 바뀐 운영 자료 파일
    changed = [x for x in git("diff", "--name-only", "origin/main...HEAD").splitlines()]
    data_changed = [x for x in changed if x.endswith(".json") and not x.startswith(("lab/", '"'))]
    rec("main 대비 바뀐 자료 파일(배포 시 함께 바뀜)", "확인", ", ".join(data_changed))
    must_same = ["livable-score.json", "livable-score-bj.json", "life-all.json", "life-all-bj.json", "stores-count.json", "data.json", "ai-context.json"]
    bad = [f for f in must_same if f in changed]
    rec("운영 지수·생활권·상가 수·허가 자료는 그대로", not bad, "바뀜: " + ", ".join(bad) if bad else ", ".join(must_same))
    # 3) 땅따먹기 자료 형식
    try:
        a = json.loads(git("show", "origin/main:stores-count.json"))
        b = json.load(open(os.path.join(HERE, "stores-count.json")))
        rec("땅따먹기 stores-count.json 형식 동일", sorted(a.keys()) == sorted(b.keys()), "키: " + ", ".join(sorted(b.keys()))[:200])
    except Exception as e:  # noqa: BLE001
        rec("땅따먹기 stores-count.json 형식 동일", False, str(e))
    # 4) 키 노출 검사(추적 중인 파일 전부)
    pat = re.compile(r"(serviceKey=[A-Za-z0-9%+/=]{20,}|[A-Za-z0-9%]{60,}==|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})")
    hits = []
    for f in git("ls-files").splitlines():
        p = os.path.join(HERE, f)
        if not os.path.isfile(p) or os.path.getsize(p) > 30e6 or f.endswith((".png", ".jpg", ".gz", ".webp", ".mp4")):
            continue
        try:
            t = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for m in pat.finditer(t):
            hits.append(f + ": " + m.group(0)[:12] + "…")
    rec("키·비밀번호 노출 없음(추적 파일 전체)", not hits, "; ".join(hits[:5]) if hits else "패턴 0건")
    # 5) 첫 화면 무게
    sizes = {f: os.path.getsize(os.path.join(HERE, f)) for f in ["index.html", "growth.json", "fit.json", "동네/places.json", "동네/summary.json"] if os.path.exists(os.path.join(HERE, f))}
    gz = {f: len(gzip.compress(open(os.path.join(HERE, f), "rb").read())) for f in sizes}
    try:
        old = len(git("show", "origin/main:index.html").encode())
    except Exception:  # noqa: BLE001
        old = 0
    rec("첫 화면 무게", "확인", f"index.html {sizes['index.html']/1e3:.0f}KB(gzip {gz['index.html']/1e3:.0f}KB, main {old/1e3:.0f}KB) · growth.json gzip {gz.get('growth.json',0)/1e3:.0f}KB(홈에서 늦게 불러옴) · fit.json {sizes.get('fit.json',0)/1e6:.1f}MB(맞춤 화면에서만)")
    # 6) 동네 페이지
    import glob
    pages = glob.glob(os.path.join(HERE, "동네", "*", "index.html"))
    real = [p for p in pages if "산정-방법" not in p]
    thin = [p for p in real if len(open(p, encoding="utf-8").read()) < 6000]
    canon = [p for p in real if 'rel="canonical"' not in open(p, encoding="utf-8").read()]
    sm = open(os.path.join(HERE, "sitemap.xml"), encoding="utf-8").read().count("<loc>")
    rec("동네 페이지 84곳·얇은 페이지 없음·canonical", len(real) == 84 and not thin and not canon, f"{len(real)}곳, 6KB 미만 {len(thin)}곳, canonical 없음 {len(canon)}곳, sitemap {sm}개")
    slugs = [os.path.basename(os.path.dirname(p)) for p in pages]
    rec("주소 충돌 없음", len(slugs) == len(set(slugs)), f"{len(slugs)}개 주소")
    json.dump(R, open(os.path.join(OUT, "regress.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
