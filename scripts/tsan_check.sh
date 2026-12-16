#!/usr/bin/env bash
# ThreadSanitizer check as a queue shard: scripts/tsan_check.sh --out FILE
# Builds build-tsan/, runs the search tests (all formats, PACK64 and combining) and the
# deliberately racy negative control, and writes the warning counts to FILE.
set -uo pipefail
cd "$(dirname "$0")/.."
out=${2:?usage: tsan_check.sh --out FILE}
JOBS=8 TSAN=1 scripts/build.sh > /dev/null 2>&1 || exit 1
./build-tsan/test_search > build-tsan/test_search.log 2>&1; rc=$?
./build-tsan/tsan_negative_control > build-tsan/negative.log 2>&1
{
  echo "test_search exit=$rc warnings=$(grep -c 'WARNING: ThreadSanitizer' build-tsan/test_search.log)"
  tail -1 build-tsan/test_search.log
  echo "negative_control warnings=$(grep -c 'WARNING: ThreadSanitizer' build-tsan/negative.log)"
} > "$out"
