#!/usr/bin/env bash
# List recent customer-issue inputs (tickets, emails, logs, archives) in
# ~/Downloads, ~/Documents and ~/Desktop, newest first (last 30 days).
# Usage: find-customer-inputs.sh [max-results]   (default 10)
# Output: one line per file -> "<modified time> | <size> | <absolute path>"
set -euo pipefail

limit="${1:-10}"
dirs=()
for d in "$HOME/Downloads" "$HOME/Documents" "$HOME/Desktop"; do
  [ -d "$d" ] && dirs+=("$d")
done
[ "${#dirs[@]}" -eq 0 ] && exit 0

find "${dirs[@]}" -maxdepth 3 -type f -mtime -30 \
  \( -iname '*.txt' -o -iname '*.log' -o -iname '*.md' -o -iname '*.json' \
     -o -iname '*.docx' -o -iname '*.doc' -o -iname '*.pdf' -o -iname '*.rtf' \
     -o -iname '*.eml' -o -iname '*.csv' -o -iname '*.zip' -o -iname '*.ips' \
     -o -iname '*.crash' -o -iname '*.har' -o -iname '*.xml' \) \
  -not -path '*/.git/*' -not -path '*/node_modules/*' -not -path '*/.idea/*' \
  -not -path '*/issue-analysis/*' -print0 2>/dev/null \
  | xargs -0 stat -f '%m|%Sm|%z|%N' -t '%Y-%m-%d %H:%M' 2>/dev/null \
  | sort -t'|' -k1,1nr \
  | head -n "$limit" \
  | awk -F'|' '{ printf "%s | %d KB | %s\n", $2, ($3 + 1023) / 1024, $4 }'
