#!/usr/bin/env bash
# Run a command while sampling the current clock of every CPU of this job every 0.2 s
# (from /proc/cpuinfo; the kernel derives it from APERF/MPERF). For the cluster, where
# perf is not permitted. Usage: scripts/with_mhz.sh OUT.mhz CMD...
out=$1; shift
cpus=$(grep Cpus_allowed_list /proc/self/status | cut -f2)
( while :; do echo "$(date +%s.%N) $(awk '/^processor/{p=$3} /^cpu MHz/{printf "%s:%s ", p, $4}' /proc/cpuinfo)"; sleep 0.2; done ) > "$out" &
s=$!
"$@"; rc=$?
kill $s 2>/dev/null
echo "# cpus $cpus" >> "$out"
exit $rc
