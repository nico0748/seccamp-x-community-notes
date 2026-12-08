#!/usr/bin/env bash
# X コミュニティノート公開データ（notes, noteStatusHistory）を data/ に取得する。
# 使い方: scripts/download.sh [YYYY/MM/DD]   （省略時は今日から最大14日さかのぼって最新の日付を探す）
# データは X が公開しているもので、このリポジトリでは再配布しない。ratings は大きいので取得しない。
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
BASE=https://ton.twimg.com/birdwatch-public-data
code() { curl -s -o /dev/null -I -w '%{http_code}' "$1"; }
if [ $# -ge 1 ]; then D=$1; else
  for i in $(seq 0 14); do
    D=$(date -v-${i}d +%Y/%m/%d 2>/dev/null || date -d "-${i} day" +%Y/%m/%d)
    [ "$(code "$BASE/$D/notes/notes-00000.zip")" = 200 ] && break
  done
fi
echo "使用する日付: $D"
for kind in notes noteStatusHistory; do
  n=0
  while :; do
    f=$(printf '%s-%05d.zip' "$kind" "$n"); u="$BASE/$D/$kind/$f"
    [ "$(code "$u")" = 200 ] || break
    for t in 1 2 3 4; do curl -sSf -C - -o "data/$f" "$u" && break; sleep $((t*5)); done
    echo "取得: $f"; n=$((n+1))
  done
done
