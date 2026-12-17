#!/bin/bash
# 작업 브랜치에서 api-probe.yml(손 실행)로 새 자료 수집을 돌릴 때 쓰는 진입점. nd-job.txt 한 줄 = 실행할 명령.
# 명령마다 결과를 바로 저장(푸시)해서, 시간 제한에 걸려도 받은 만큼은 남긴다.
set -u
git config user.name "dongne-radar-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
save() {
  for f in migration.json restaurants.json urban-dev.json green.json roadpop.json recap-park.json chungju/recap-park.json newdata-summary.json newapi-probe.json; do
    [ -f "$f" ] && git add "$f"   # 없는 파일이 섞이면 git add 전체가 실패하므로 하나씩
  done
  git diff --cached --quiet && return 0
  git commit -qm "새 공공데이터 중간 저장: $1" || return 0
  for i in 1 2 3 4 5; do git pull -q --rebase -X theirs origin "$GITHUB_REF_NAME" && git push -q origin HEAD:"$GITHUB_REF_NAME" && break; sleep 10; done
}
while IFS= read -r line; do
  [ -z "$line" ] && continue
  case "$line" in \#*) continue;; esac
  echo "▶ $line"
  timeout 1500 bash -c "$line" || echo "  (실패 또는 시간 초과 — 다음으로 넘어감)"
  save "$line"
done < nd-job.txt
