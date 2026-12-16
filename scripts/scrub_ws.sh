#!/usr/bin/env bash
# Remove the login name and host names from files copied back from the shared workstation
# (top/uptime snapshots list user names). Name list from $WS_SCRUB (not stored here).
set -euo pipefail
cd "$(dirname "$0")/.."
: "${WS_SCRUB:?space-separated names to remove}"
# Snapshot directories: every results/env/* and the workstation run outputs. top shows a
# login longer than 8 characters cut to 7 plus "+", so that form is removed as well.
dirs="results/workstation results/env"
for n in $WS_SCRUB; do
  grep -rlF "$n" $dirs 2>/dev/null | xargs -r sed -i "s/$n/anon/g" || true
  [ ${#n} -gt 8 ] && { grep -rlF "${n:0:7}+" $dirs 2>/dev/null | xargs -r sed -i "s/${n:0:7}+/anon    /g" || true; }
done
# Other people's logins in top's USER column (process lines: PID, user, priority): all but root.
grep -rlE '^ *[0-9]+ +[a-z][a-z0-9_.-]*\+? +(rt|-?[0-9]+) ' $dirs 2>/dev/null \
  | xargs -r sed -i -E '/^ *[0-9]+ +(root|user) /!s/^( *[0-9]+ +)[a-z][a-z0-9_.-]*\+?( +(rt|-?[0-9]+) )/\1user    \2/' || true
grep -rlE "csie|ws[0-9]+\." $dirs 2>/dev/null \
  | xargs -r sed -i -E 's/[a-z0-9.-]*csie[a-z0-9.-]*/HOST/g; s/\bws[0-9]+\b/HOST/g' || true
left=$(for n in $WS_SCRUB; do grep -rlF -e "$n" -e "${n:0:7}+" $dirs; done 2>/dev/null | sort -u | wc -l || true)
echo "scrubbed; files still matching: $left"
