#!/bin/bash
# Copyright (c) 2026 lachine. AGPL v3 + Commons Clause - see LICENSE.md
# Soak sampler: one JSON line per minute with fleet + process health.
# usage: soak/sample.sh <out.jsonl> <hours>
set -u
OUT=$1; HOURS=${2:-8}; TOK=testtoken123; URL=http://127.0.0.1:8765
END=$(( $(date +%s) + HOURS*3600 ))
while [ "$(date +%s)" -lt "$END" ]; do
  ts=$(date +%s)
  guard=$(pgrep -f 'anarchia-boty --headless' | head -1)
  child=$(pgrep -f 'anarchia-boty --child' | head -1)
  rss=0; thr=0; fds=0
  if [ -n "$child" ]; then
    rss=$(awk '/VmRSS/{print $2}' /proc/$child/status 2>/dev/null || echo 0)
    thr=$(awk '/Threads/{print $2}' /proc/$child/status 2>/dev/null || echo 0)
    fds=$(ls /proc/$child/fd 2>/dev/null | wc -l)
  fi
  st=$(curl -s -m 5 -H "x-token: $TOK" $URL/api/state || echo '{}')
  warp=$(curl -s -m 8 -x socks5h://127.0.0.1:1201 -H 'Host: cloudflare.com' http://1.1.1.1/cdn-cgi/trace 2>/dev/null | grep -c '^ip=')
  echo "$st" | jq -c --argjson ts "$ts" --arg g "${guard:-}" --arg c "${child:-}" \
     --argjson rss "${rss:-0}" --argjson thr "${thr:-0}" --argjson fds "${fds:-0}" --argjson warp "${warp:-0}" '{
    ts:$ts, guard:$g, child:$c, rss_kb:$rss, threads:$thr, fds:$fds, warp_ok:($warp>0),
    api_ok:(.bots!=null), rx:(.sys.rx//null), tx:(.sys.tx//null),
    online:(.totals.online//null), afk:(.totals.afk//null), earned:(.totals.earned//null), keys:(.totals.keys//null),
    bots:[(.bots//[])[]|{n:.name,l:.label,c:.connected,b:.balance,e:.earned,k:.keys,r:(.reason[0:80])}]
  }' >> "$OUT" 2>/dev/null || echo "{\"ts\":$ts,\"api_ok\":false,\"child\":\"${child:-}\"}" >> "$OUT"
  sleep 60
done
echo "{\"ts\":$(date +%s),\"done\":true}" >> "$OUT"
