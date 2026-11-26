#!/usr/bin/env bash
# List the most recent Apple crash logs (.ips / .crash) in ~/Downloads, newest first.
# Usage: find-crash-logs.sh [max-results]   (default 10)
# Output: one line per file -> "<modified time> | <size> | <absolute path>"
set -euo pipefail

limit="${1:-10}"
downloads="$HOME/Downloads"

if [ ! -d "$downloads" ]; then
  exit 0
fi

find "$downloads" -maxdepth 3 -type f \
  \( -iname '*.ips' -o -iname '*.crash' \) -print0 2>/dev/null \
  | xargs -0 stat -f '%m|%Sm|%z|%N' -t '%Y-%m-%d %H:%M' 2>/dev/null \
  | sort -t'|' -k1,1nr \
  | head -n "$limit" \
  | awk -F'|' '{ printf "%s | %d KB | %s\n", $2, ($3 + 1023) / 1024, $4 }'
