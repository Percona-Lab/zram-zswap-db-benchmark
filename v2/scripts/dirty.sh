#!/bin/bash
# Direct test of "deleted but never trimmed" data: fill the file system to ~95%, overwrite the filler at random (16K, one file size),
# delete it WITHOUT trim, then one 8 h InnoDB run. The file system is mostly empty, but the SSD still holds stale data everywhere.
# Waits for v2-recopy to finish cycle 10 (no slowdown so far), then stops that unit.
set -eu
cd /root/v2; . ./env.sh
while systemctl is-active -q v2-recopy; do
  if grep -q '"id": "rocksdb-normal-4-zipf08-r29m-rc10"' out/results.jsonl; then systemctl stop v2-recopy; fi
  if grep -q 'slow-streak 2' out/recopy.log; then while systemctl is-active -q v2-recopy; do sleep 60; done; fi   # reproduced after all: let it finish
  sleep 20
done
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
S=""; T=""; FILL=/data/v2/filler.bin
systemctl stop fstrim.timer; trap 'systemctl start fstrim.timer; kill $S $T 2>/dev/null || true; rm -f $FILL' EXIT
for i in $(seq 60); do pgrep -x mysqld >/dev/null || break; sleep 5; done; pgrep -x mysqld && { echo "FAILED mysqld still running"; exit 1; }
rm -f $V2_RUN/mysqld.pid; swapoff -a; rm -rf "${V2_DATADIR:?}"/*; sync; sleep 180; sync
G=$((1<<30)); size=$(df -B1 --output=size /data | tail -1); used=$(df -B1 --output=used /data | tail -1)
fill=$(( (size*95/100 - used) / G )); echo "size $((size/G)) used $((used/G)) -> filler $fill GiB"
[ $fill -gt 500 ] || { echo "FAILED filler size looks wrong"; exit 1; }
fio --name=fill --filename=$FILL --size=${fill}G --rw=write --bs=1M --direct=1 --ioengine=libaio --iodepth=8 --refill_buffers --minimal > /dev/null
echo "$(date -u +%FT%T) filled"
fio --name=scramble --filename=$FILL --size=${fill}G --io_size=${fill}G --rw=randwrite --norandommap --randrepeat=0 --bs=16k --direct=1 --ioengine=libaio --iodepth=32 --refill_buffers --output-format=json > out/dirty-scramble.json
python3 -c 'import json;j=json.load(open("out/dirty-scramble.json"))["jobs"][0]["write"];print("scramble iops",round(j["iops"]),"s",j["runtime"]//1000)'
rm -f $FILL; sync; sleep 180; sync; df -h /data | tail -1
smp() { while :; do echo "$(date +%s) $(awk '$3=="nvme0n1"{print $4,$6,$7,$8,$10,$11}' /proc/diskstats) $(smartctl -A /dev/nvme0n1 | awk -F'[:[]' '/Data Units Written/{gsub(/[ ,]/,"",$2);print $2}')"; sleep 60; done; }
tps() { while :; do o=$(timeout 20 /opt/ps97/bin/mysql --defaults-file=$V2_RUN/my.cnf -uroot -N -e "show global status where variable_name in ('Com_commit','Uptime')" 2>/dev/null | awk '{print $2}' | tr '\n' ' ') || true
  [ -z "$o" ] || echo "$(date +%s) $o" >> out/dirty-tps.txt; sleep 60; done; }
smp > out/steady-dirty-disk.txt & S=$!
tps & T=$!
V2_MEASURE=${STEADY_SECS:-28800} python3 run.py point --engine innodb --mode normal --mem 26 --pattern zipf08 --rows 29000000 --tag steady-dirty || echo "FAILED steady-dirty"
python3 -c 'import run;run.stop_server(run.cnf("innodb",26));print("fio after",run.fio_check())'
echo FINALDONE
