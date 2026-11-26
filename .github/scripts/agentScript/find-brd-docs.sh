#!/usr/bin/env bash
# List recent BRD-like documents in ~/Downloads, ~/Documents and ~/Desktop, newest first.
# Usage: find-brd-docs.sh [max-results]   (default 10)
# Output: one line per file -> "<modified time> | <size> | <absolute path>"
set -euo pipefail

limit="${1:-10}"
dirs=()
for d in "$HOME/Downloads" "$HOME/Documents" "$HOME/Desktop"; do
  [ -d "$d" ] && dirs+=("$d")
done
[ "${#dirs[@]}" -eq 0 ] && exit 0

find "${dirs[@]}" -maxdepth 3 -type f \
  \( -iname '*.docx' -o -iname '*.doc' -o -iname '*.pdf' -o -iname '*.md' \
     -o -iname '*.txt' -o -iname '*.rtf' \) \
  \( -iname '*brd*' -o -iname '*requirement*' -o -iname '*spec*' \) \
  -not -path '*/.git/*' -not -path '*/node_modules/*' -print0 2>/dev/null \
  | xargs -0 stat -f '%m|%Sm|%z|%N' -t '%Y-%m-%d %H:%M' 2>/dev/null \
  | sort -t'|' -k1,1nr \
  | head -n "$limit" \
  | awk -F'|' '{ printf "%s | %d KB | %s\n", $2, ($3 + 1023) / 1024, $4 }'
