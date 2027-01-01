#!/usr/bin/env bash
# Berilgan platformalarni yig'adi. "Run workflow" oynasida platforma tanlangan bo'lsa, faqat o'shani.
set -euo pipefail
chosen=()
for name in "$@"; do
  if [[ -z "$PLATFORMS" || ",${PLATFORMS// /}," == *",$name,"* ]]; then chosen+=("$name"); fi
done
if [[ ${#chosen[@]} -eq 0 ]]; then echo "Bu bosqichda tanlangan platforma yo'q"; exit 0; fi
args=(--platforms "$(IFS=,; echo "${chosen[*]}")")
if [[ -n "$LOOKBACK_DAYS" ]]; then args+=(--lookback-days "$LOOKBACK_DAYS"); fi
if [[ "$ONLY_MISSING" == "true" ]]; then args+=(--only-missing); fi
python -m collector collect "${args[@]}"
