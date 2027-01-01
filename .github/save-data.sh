#!/usr/bin/env bash
# Yig'ilgan jadvallarni repo'ga yozadi. Ma'lumot o'zgarmagan bo'lsa, hech narsa qilmaydi.
set -euo pipefail
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add data
if git diff --cached --quiet; then echo "O'zgarish yo'q"; exit 0; fi
git commit -m "data: $(TZ=Asia/Tashkent date '+%Y-%m-%d %H:%M')"
for attempt in 1 2 3; do
  git pull --rebase origin "$GITHUB_REF_NAME" && git push && exit 0
  sleep $((attempt * 5))
done
exit 1
