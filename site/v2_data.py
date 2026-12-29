"""v2 results: load, group repeats, pick each method's best setting. Used by build_v2.py and by the OurSQL Pedia export."""
import json, os, re, statistics as st, collections
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GB = {7: 24, 15: 48, 22: 72, 29: 96, 44: 144}                      # million rows per table -> GB of tables
METHODS = [(("innodb", "normal"), "InnoDB"), (("innodb", "zramdisk"), "InnoDB + zram"), (("innodb", "zswapnos"), "InnoDB + zswap"),
           (("innodbz", "normal"), "InnoDB table compression"), (("rocksdb", "normal"), "MyRocks lz4"), (("tidesdb", "normal"), "TidesDB lz4")]
ACCESS = {"uniform": "uniform", "zipf08": "zipfian 0.8", "zipf099": "zipfian 0.99", "zipf099s": "zipfian 0.99, scrambled"}

def rows():
    return [json.loads(l) for l in open(os.path.join(R, "data", "v2-results.jsonl")) if l.strip()]

def setting(r):
    s = f"{r['mem_gb']} GB " + ("buffer pool" if r["engine"].startswith("innodb") else "block cache")
    if r["mode"] == "zramdisk": s += f", {r['knob']} GB zram device"
    if r["mode"] == "zswapnos": s += f", zswap up to {r['knob']}% of RAM"
    return s

def groups(suffix=r"(-r[23])?"):
    """(gb, access) -> method label -> list of configurations: setting, runs (tps), median tps and p95"""
    g = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
    for r in rows():
        m = re.fullmatch(r".*-r\d+m" + suffix, r["id"])
        if m and r["outcome"] == "ok":
            g[(GB[r["rows"] // 10**6], r["pattern"])][dict(METHODS)[(r["engine"], r["mode"])]][setting(r)].append(r)
    out = {}
    for k, ms in g.items():
        out[k] = {m: [dict(setting=s, tps=[x["tps"] for x in v], med=st.median(x["tps"] for x in v), p95=st.median(x["p95_ms"] for x in v),
                           disk=st.median(x["fio"]["iops"] for x in v), cpu=st.median(x["us"] + x["sy"] for x in v), rows=v)
                      for s, v in c.items()] for m, c in ms.items()}
    return out

def best(cfgs):
    """The setting that was repeated (3 runs); ties by median. A single lucky run never wins."""
    return max(cfgs, key=lambda c: (len(c["tps"]) >= 3, c["med"]))
