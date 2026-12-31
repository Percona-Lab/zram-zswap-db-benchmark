"""Half-hour averages of the long runs. usage: python3 site/steady_data.py DIR > data/v2-steady.csv
DIR holds sb-innodb-normal-26-zipf08-r29m-steady-*.log (sysbench) and steady-*-disk.txt (minute samples of /proc/diskstats)."""
import re, statistics as st, sys
D = sys.argv[1]; W = 1800
print("run,hours,tps,p95_ms,write_mb_s,write_latency_ms")
for run in ("low", "full", "95", "dirty"):
    b, d = {}, {}
    for m in re.finditer(r"\[ (\d+)s \].*?tps: ([\d.]+).*?lat \(ms,95%\): ([\d.]+)", open(f"{D}/sb-innodb-normal-26-zipf08-r29m-steady-{run}.log").read()):
        b.setdefault((int(m[1]) - 1) // W, []).append((float(m[2]), float(m[3])))
    s = [list(map(int, l.split())) for l in open(f"{D}/steady-{run}-disk.txt") if len(l.split()) == 8]
    t0 = next(x[0] for a, x in zip(s, s[1:]) if x[1] - a[1] > 20000 * 60)     # first minute with heavy reads: sysbench is running
    for a, x in zip(s, s[1:]):
        if x[0] < t0: continue
        ms = (x[6] - a[6]) % 2**32                                                         # this kernel counter is 32 bits wide and wraps
        k = d.setdefault((x[0] - t0) // W, [0, 0, 0, 0]); k[0] += x[4] - a[4]; k[1] += x[5] - a[5]; k[2] += ms; k[3] += x[0] - a[0]
    for k, v in sorted(b.items()):
        if len(v) < 170 or k not in d: continue                                             # full half hours only
        w, sec, ms, dt = d[k]
        print(f"{run},{k * .5:.1f},{st.mean(x[0] for x in v):.0f},{st.median(x[1] for x in v):.1f},{sec * 512 / dt / 1e6:.0f},{ms / w:.1f}")
