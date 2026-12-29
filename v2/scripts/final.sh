#!/bin/bash
# v2 final pass (2026-12-28). Root, on zbench-v2, box otherwise idle. Resumable: every step skips finished ids.
#  A retry:   points lost to the zram EBUSY failures and the series they cut short, in the disk state of the main run
#  B pools:   uniform 96/144 GB: InnoDB 26 GB pool was never run (early stop triggered by a lucky first run at 16 GB)
#  C trim:    same reference points before and after fstrim: does the SSD slowdown (fio 91k -> 37k iops) move the results?
set -eu
cd /root/v2; . ./env.sh
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
D=out/final; mkdir -p $D
have() { grep -q "\"id\": \"$1\".*\"outcome\": \"ok\"" out/results.jsonl; }
load() { [ -d "$V2_BASE/$1-r$2m" ] || python3 run.py load --engine $1 --rows $(($2 * 1000000)); }
pt() { # engine mode mem knob pattern rowsM tag
  local id="$1-$2-$3${4:+-k$4}-$5-r$6m-$7"
  have "$id" || python3 run.py point --engine $1 --mode $2 --mem $3 ${4:+--knob $4} --pattern $5 --rows $(($6 * 1000000)) --tag $7 || echo "FAILED $id"; }
if [ ! -f $D/cleaned ]; then
  cp out/results.jsonl $D/results-before-final.jsonl
  python3 clean_retry.py $D/results-before-final.jsonl out/results.jsonl; touch $D/cleaned
fi
load innodb 29                      # the first missing point is a repeat, which does not load data by itself
python3 sweep.py run plan.json      # A (deletes the pristine copies of a size when its last group is done)
echo "A DONE"
for s in 29 44; do                  # B: rounds, so drift does not line up with a method
  load innodb $s
  for n in 1 2 3; do pt innodb normal 26 "" uniform $s f$n; pt innodb normal 24 "" uniform $s f$n; pt innodb zramdisk 32 64 uniform $s f$n; done
  rm -rf $V2_BASE/innodb-r${s}m
done
echo "B DONE"
load innodb 15; load rocksdb 15
ref() { for n in 1 2; do pt innodb normal 26 "" zipf08 15 $1$n; pt innodb zramdisk 32 32 zipf08 15 $1$n; pt rocksdb normal 16 "" zipf08 15 $1$n; done; }
ref pre
if [ ! -f $D/trimmed ]; then python3 - <<'P'
import run; p=run.cnf("innodb",8); run.stop_server(p)
P
  rm -rf $V2_DATADIR/*; fstrim -v /data | tee $D/trimmed; sleep 300; fi
ref post
echo FINALDONE
