#!/bin/bash
# Does deleting and recopying the data set between tests (no trim) cause the slow SSD state, and does it clear under steady load?
# 1) trim once; 2) short points as in the main run, alternating InnoDB and MyRocks, each recopied from the pristine copy, no trim,
#    until InnoDB drops below SLOW tps twice in a row (or MAX cycles); 3) one long InnoDB run on the drive in that state.
set -eu
cd /root/v2; . ./env.sh
SLOW=${SLOW:-5500}; MAX=${MAX:-18}
systemctl is-active -q v2-final v2-steady95 && { echo "another run is active"; exit 1; }
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
for e in innodb rocksdb; do [ -d $V2_BASE/$e-r29m ] || { echo "FAILED no base $e"; exit 1; }; done
systemctl stop fstrim.timer; trap 'systemctl start fstrim.timer; kill $(jobs -p) 2>/dev/null || true' EXIT
smp() { while :; do echo "$(date +%s) $(awk '$3=="nvme0n1"{print $4,$6,$7,$8,$10,$11}' /proc/diskstats) $(smartctl -A /dev/nvme0n1 | awk -F'[:[]' '/Data Units Written/{gsub(/[ ,]/,"",$2);print $2}')"; sleep 60; done; }
tps() { while :; do o=$(timeout 20 /opt/ps97/bin/mysql --defaults-file=$V2_RUN/my.cnf -uroot -N -e "show global status where variable_name in ('Com_commit','Uptime')" 2>/dev/null | awk '{print $2}' | tr '\n' ' ') || true
  [ -z "$o" ] || echo "$(date +%s) $o" >> out/recopy-tps.txt; sleep 60; done; }
python3 -c 'import run; run.stop_server(run.cnf("innodb",8))'
swapoff -a; rm -f /data/v2/swap8.img; rm -rf "${V2_DATADIR:?}"/*; sync; sleep 180; sync; fstrim -v /data; sleep 60
smp > out/recopy-disk.txt & tps &
slow=0
for i in $(seq -w 1 $MAX); do
  id=innodb-normal-26-zipf08-r29m-rc$i
  V2_MEASURE=300 python3 run.py point --engine innodb --mode normal --mem 26 --pattern zipf08 --rows 29000000 --tag rc$i || echo "FAILED rc$i"
  t=$(grep "\"id\": \"$id\"" out/results.jsonl | tail -1 | sed -E 's/.*"tps": ([0-9]+).*/\1/'); 
  if [ "${t:-99999}" -lt $SLOW ]; then slow=$((slow+1)); else slow=0; fi
  echo "cycle $i innodb $t slow-streak $slow"; [ $slow -ge 2 ] && break
  V2_MEASURE=300 python3 run.py point --engine rocksdb --mode normal --mem 4 --pattern zipf08 --rows 29000000 --tag rc$i || echo "FAILED rocksdb rc$i"
done
[ $slow -ge 2 ] || { echo "NOT REPRODUCED in $MAX cycles"; echo FINALDONE; exit 0; }
V2_MEASURE=${STEADY_SECS:-28800} python3 run.py point --engine innodb --mode normal --mem 26 --pattern zipf08 --rows 29000000 --tag steady-dirty || echo "FAILED steady-dirty"
echo FINALDONE
