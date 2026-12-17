#!/bin/bash
# 작업 브랜치에서 api-probe.yml(손 실행)로 새 자료 수집을 돌릴 때 쓰는 진입점. nd-job.txt 한 줄 = 실행할 명령
set -u
while IFS= read -r line; do
  [ -z "$line" ] && continue
  case "$line" in \#*) continue;; esac
  echo "▶ $line"
  bash -c "$line" || echo "  (실패 — 다음으로 넘어감)"
done < nd-job.txt
