#!/bin/bash
# Does SSD state change the ranking? 96 GB, zipfian 0.8: main-run points repeated with the data disk trimmed before every run
# (main run: only the weekly fstrim; fio 16K randwrite fell 87k -> 37k iops between trims). Resumable.
set -eu
cd /root/v2; . ./env.sh
[ -z "$(docker ps -q 2>/dev/null)" ] || { echo "containers are running: box is in use"; exit 1; }
load() { [ -d "$V2_BASE/$1-r29m" ] || python3 run.py load --engine $1 --rows 29000000; }
trim() { python3 -c 'import run; run.stop_server(run.cnf("innodb",8))'; rm -rf "${V2_DATADIR:?}"/*; sync; fstrim -v /data; sleep 60; }
pt() { local id="$1-$2-$3${4:+-k$4}-zipf08-r29m-$5"
  grep -q "\"id\": \"$id\".*\"outcome\": \"ok\"" out/results.jsonl && return 0
  trim; python3 run.py point --engine $1 --mode $2 --mem $3 ${4:+--knob $4} --pattern zipf08 --rows 29000000 --tag $5 || echo "FAILED $id"; }
load innodb
pt innodb normal 26 "" t1; pt innodb zramdisk 32 64 t1; pt innodb normal 16 "" t1
load rocksdb
pt rocksdb normal 4 "" t1; pt rocksdb normal 16 "" t1
pt innodb normal 26 "" t2; pt rocksdb normal 4 "" t2
echo FINALDONE
