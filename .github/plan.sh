#!/usr/bin/env bash
# Jadval bo'yicha uyg'onganda: yig'ish kerakmi? Kerak bo'lsa, 00:01 gacha kutadi.
set -euo pipefail
# Shu ishning boshqa nusxasi allaqachon ishlayotgan yoki kutayotgan bo'lsa, ikkinchisi kerak emas.
others=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/collect.yml/runs?per_page=30" \
  --jq "[.workflow_runs[] | select(.status != \"completed\" and .id < $GITHUB_RUN_ID)] | length")
if [[ "$others" -gt 0 ]]; then
  echo "Boshqa yig'ish ishlayapti, bu nusxa to'xtaydi"; echo "run=false" >> "$GITHUB_OUTPUT"; exit 0
fi
python -m collector plan | tee plan.txt
cat plan.txt >> "$GITHUB_OUTPUT"
sleep "$(sed -n 's/^wait=//p' plan.txt)"
