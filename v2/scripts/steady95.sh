#!/bin/bash
# Third steady-state run: file system 95% full. Waits for steady.sh (unit v2-final) to finish. Same workload and length.
# The 160 GB swap file is preallocated but never written, so it would count as used while the SSD sees it as free:
# it is replaced by an 8 GB one here (plain InnoDB barely swaps). run.py recreates the 160 GB file when next needed.
set -eu
cd /root/v2; . ./env.sh
while systemctl is-active -q v2-final; do sleep 30; done
grep -q 'zipf08-r29m-steady-95".*"outcome": "ok"' out/results.jsonl && { echo FINALDONE; exit 0; }
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
[ -d $V2_BASE/innodb-r29m ] || python3 run.py load --engine innodb --rows 29000000
BIG=$V2_SWAPFILE; FILL=/data/v2/filler.bin
export V2_MEASURE=${STEADY_SECS:-39600} V2_SWAPFILE=/data/v2/swap8.img V2_SWAP_GB=8
S=""; systemctl stop fstrim.timer
trap 'systemctl start fstrim.timer; [ -z "$S" ] || kill $S 2>/dev/null || true; rm -f $FILL' EXIT
python3 -c 'import run; run.stop_server(run.cnf("innodb",8))'
swapoff -a; rm -f "$BIG" "$FILL"; rm -rf "${V2_DATADIR:?}"/*; sync; sleep 180; sync   # XFS frees deleted files in the background: measure and trim after that
fstrim -v /data
G=$((1<<30)); size=$(df -B1 --output=size /data | tail -1); used=$(df -B1 --output=used /data | tail -1)
data=$(du -sB1 $V2_BASE/innodb-r29m | cut -f1)
fill=$(( (size*95/100 - used - data - 8*G - 2*G) / G ))      # 8 GB swap, ~2 GB binary logs and run files
echo "size $((size/G)) used $((used/G)) data $((data/G)) -> filler $fill GiB"
[ $fill -gt 400 ] || { echo "FAILED filler size looks wrong"; exit 1; }
fio --name=fill --filename=$FILL --size=${fill}G --rw=write --bs=1M --direct=1 --ioengine=libaio --iodepth=8 --refill_buffers --minimal > /dev/null
sleep 60
smp() { while :; do echo "$(date +%s) $(awk '$3=="nvme0n1"{print $4,$6,$7,$8,$10,$11}' /proc/diskstats) $(smartctl -A /dev/nvme0n1 | awk -F'[:[]' '/Data Units Written/{gsub(/[ ,]/,"",$2);print $2}')"; [ $(( n++ % 10 )) -ne 0 ] || echo "$(date +%s) $(df --output=pcent /data | tail -1)" >> out/steady-95-df.txt; sleep 60; done; }
n=0; smp > out/steady-95-disk.txt & S=$!
python3 run.py point --engine innodb --mode normal --mem 26 --pattern zipf08 --rows 29000000 --tag steady-95 || echo "FAILED steady-95"
df -h /data | tail -1
echo FINALDONE
