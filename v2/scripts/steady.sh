#!/bin/bash
# How long until the SSD (Samsung PM9A3 960 GB) reaches steady state under InnoDB? 96 GB of tables, zipfian 0.8, 26 GB pool,
# trimmed drive at the start, then one uninterrupted run (no reset, no trim).
#  low : only the data set on the drive (~13% live data)      full: plus a 500 GB filler (~70% live data)
set -eu
cd /root/v2; . ./env.sh
export V2_MEASURE=${STEADY_SECS:-39600}      # 11 h after the warm-up
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
[ -d $V2_BASE/innodb-r29m ] || python3 run.py load --engine innodb --rows 29000000
FILL=/data/v2/filler.bin
systemctl stop fstrim.timer; trap 'systemctl start fstrim.timer; rm -f $FILL; kill $(jobs -p) 2>/dev/null || true' EXIT
smp() { while :; do echo "$(date +%s) $(awk '$3=="nvme0n1"{print $4,$6,$7,$8,$10,$11}' /proc/diskstats) $(smartctl -A /dev/nvme0n1 | awk -F'[:[]' '/Data Units Written/{gsub(/[ ,]/,"",$2);print $2}')"; sleep 60; done; }
for f in low full; do
  grep -q "zipf08-r29m-steady-$f\".*\"outcome\": \"ok\"" out/results.jsonl && continue
  python3 -c 'import run; run.stop_server(run.cnf("innodb",8))'; rm -rf "${V2_DATADIR:?}"/*; rm -f $FILL; sync; fstrim -v /data
  [ $f = full ] && fio --name=fill --filename=$FILL --size=500G --rw=write --bs=1M --direct=1 --ioengine=libaio --iodepth=8 --refill_buffers --minimal > /dev/null
  df -h /data | tail -1; sleep 60
  # columns: epoch reads sectors_read ms_read writes sectors_written ms_write smart_units_written(512000 B)
  smp > out/steady-$f-disk.txt & S=$!
  python3 run.py point --engine innodb --mode normal --mem 26 --pattern zipf08 --rows 29000000 --tag steady-$f || echo "FAILED steady-$f"
  kill $S || true
done
echo FINALDONE
