# one line per 10% of each long stage; the five tracker passes count together; state survives a restart
D1=/d/mmuav_work/data/cache/progress.json; D2=/d/mmuav_work/outputs/20261224-1715_compare_121/progress.json; L=/d/mmuav_work/notes/run121.log; K=/d/mmuav_work/notes/watch121.key; touch $K
while true; do
  if [ -f $D2 ]; then D=$D2; else D=$D1; fi
  s=$(tr -d '\n' < $D 2>/dev/null | sed -E 's/ +/ /g'); st=$(sed -E 's/.*"stage": "([^"]+)".*/\1/' <<<"$s"); p=$(sed -E 's/.*"percent": ([0-9]+).*/\1/' <<<"$s")
  case "$st" in mmasort) i=0;; botsort) i=1;; ocsort) i=2;; botsort_shipped) i=3;; ocsort_030) i=4;; *) i="";; esac
  if [ -n "$i" ] && [ -n "$p" ]; then p=$(( (i*100+p)/5 )); k="trackers $((p/10))"; else k="$st $((${p:-0}/10))"; fi
  if [ -n "$s" ] && [ "$k" != "$(cat $K)" ]; then echo "$k" > $K; echo "$k""0% | $s"; fi
  if grep -aqE "ALL STAGES|STOPPED|FAILED" $L 2>/dev/null; then grep -aE "ALL STAGES|STOPPED|FAILED" $L | head -3; break; fi
  if [ -f $D ] && [ $(( $(date +%s) - $(stat -c %Y $D) )) -gt 300 ]; then echo "no progress for 5 minutes"; tail -n 2 $L; break; fi
  sleep 10
done
