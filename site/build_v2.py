#!/usr/bin/env python3
"""Build docs/v2/index.html (interim report) from data/v2-results.jsonl. usage: python3 site/build_v2.py"""
import html, os, re, statistics as st
from v2_data import *
G = groups(); T = groups(r"-t[12]")
css = re.search(r"<style>.*?</style>", open(os.path.join(R, "site", "template.html")).read(), re.S).group(0)
esc = html.escape
n0 = lambda v: f"{v:,.0f}"

def bars(items, top):
    """items: (label, value, tooltip, css colour)"""
    return "".join(f'<div class="row" tabindex="0" data-t="{esc(t)}"><span class="rl">{esc(l)}</span><span class="track">'
                   f'<i style="width:{100 * v / top * .82:.1f}%;background:var({c})"></i><b>{n0(v)}</b></span></div>' for l, v, t, c in items)

panels, table = "", ""
for key, title in (((24, "uniform"), "24 GB, uniform"), ((48, "uniform"), "48 GB, uniform"), ((48, "zipf08"), "48 GB, zipfian 0.8"), ((48, "zipf099"), "48 GB, zipfian 0.99")):
    items, ref = [], best(G[key]["InnoDB"])["med"]
    for _, m in METHODS:
        b = best(G[key][m]); d = 100 * (b["med"] / ref - 1)
        runs = " / ".join(n0(x) for x in b["tps"])
        items.append((m, b["med"], f"{m}: {b['setting']}. Runs: {runs} tps. p95 {b['p95']:.1f} ms. CPU {b['cpu']:.0f}% busy.", "--s1"))
        table += (f"<tr><td>{title}</td><td>{esc(m)}</td><td>{esc(b['setting'])}</td><td>{n0(b['med'])}</td><td>{'' if m == 'InnoDB' else f'{d:+.0f}%'}</td>"
                  f"<td>{runs}</td><td>{b['p95']:.1f}</td></tr>")
    panels += f'<div class="card"><h3>{title}</h3>{bars(items, 12000)}</div>'

k = (96, "zipf08"); trim, trows, ratio = "", "", {}
for m, s, lab in (("InnoDB", "26 GB buffer pool", "InnoDB, 26 GB pool"), ("InnoDB", "16 GB buffer pool", "InnoDB, 16 GB pool"), ("MyRocks lz4", "4 GB block cache", "MyRocks lz4, 4 GB cache"), ("MyRocks lz4", "16 GB block cache", "MyRocks lz4, 16 GB cache")):
    a = next(c for c in G[k][m] if c["setting"] == s); b = next(c for c in T[k][m] if c["setting"] == s)
    ratio[lab] = 100 * (b["med"] / a["med"] - 1); f = lambda c: " / ".join(n0(x) for x in c["tps"])
    trim += f'<div class="grp"><div class="gl">{esc(lab)}</div>' + bars([("slow disk", a["med"], f"{lab}, slowed disk. Runs: {f(a)} tps. p95 {a['p95']:.1f} ms.", "--s1"),
                                                                       ("trimmed before the run", b["med"], f"{lab}, disk trimmed before the run. Runs: {f(b)} tps. p95 {b['p95']:.1f} ms.", "--s2")], 9000) + "</div>"
    trows += f"<tr><td>{esc(lab)}</td><td>{f(a)}</td><td>{f(b)}</td><td>{ratio[lab]:+.0f}%</td></tr>"

i48 = {p: {m: best(G[(48, p)][m])["med"] for _, m in METHODS} for p in ("uniform", "zipf08", "zipf099")}
swapgain = [100 * (i48[p][m] / i48[p]["InnoDB"] - 1) for p in i48 for m in ("InnoDB + zram", "InnoDB + zswap")]
kbs = [100 * (best(G[g]["InnoDB table compression"])["med"] / best(G[g]["InnoDB"])["med"] - 1) for g in ((24, "uniform"), (48, "uniform"), (48, "zipf08"), (48, "zipf099"))]
rk = {p: 100 * (i48[p]["MyRocks lz4"] / i48[p]["InnoDB"] - 1) for p in i48}
ia, ib = (next(c for c in x[k]["InnoDB"] if c["setting"] == "26 GB buffer pool")["med"] for x in (G, T))
ra, rb = (next(c for c in x[k]["MyRocks lz4"] if c["setting"] == "4 GB block cache")["med"] for x in (G, T))

# long runs: half-hour averages, drawn as lines with a crosshair
import csv, json
RUNS = [("low", "mostly empty, trimmed", "--s1"), ("full", "about 70% full", "--s2"), ("95", "95% full", "--s3"), ("dirty", "24% full, old data never trimmed", "--s4")]
LONG = {k: [r for r in csv.DictReader(open(os.path.join(R, "data", "v2-steady.csv"))) if r["run"] == k] for k, _, _ in RUNS}
AVG = {k: next(r for r in rows() if r["id"] == f"innodb-normal-26-zipf08-r29m-steady-{k}") for k, _, _ in RUNS}
X, Y = (lambda h: 46 + h / 11 * 620), (lambda v: 262 - v / 8000 * 240)
svg = "".join(f'<line x1="46" x2="666" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="var(--grid)"/><text x="40" y="{Y(v) + 4:.0f}" text-anchor="end">{v:,}</text>' for v in range(0, 8001, 2000))
svg += "".join(f'<text x="{X(h):.0f}" y="282" text-anchor="middle">{h} h</text>' for h in range(0, 12, 2))
for k, _, c in RUNS:
    svg += f'<polyline fill="none" stroke="var({c})" stroke-width="2" stroke-linejoin="round" points="' + " ".join(f'{X(float(r["hours"]) + .25):.1f},{Y(float(r["tps"])):.1f}' for r in LONG[k]) + '"/>'
svg += f'<text class="lbl" x="674" y="{Y(7161) + 4:.0f}">mostly empty</text><text class="lbl" x="674" y="{Y(6230) + 4:.0f}">70%, 95% full</text><text class="lbl" x="{X(8.1):.0f}" y="{Y(4900) + 4:.0f}">never trimmed</text>'
svg += '<line id="ch" y1="22" y2="262" stroke="var(--text-muted)" stroke-width="1" opacity="0"/>'
tipdata = json.dumps([{"h": i / 2, "v": [[l, next((n0(float(r["tps"])) for r in LONG[k] if float(r["hours"]) == i / 2), None)] for k, l, _ in RUNS]} for i in range(22)])
lrows = ""
for k, l, _ in RUNS:
    a, lat = AVG[k], [float(r["write_latency_ms"]) for r in LONG[k][2:]]
    lrows += (f"<tr><td>{l}</td><td>{n0(a['tps'])}</td><td>{'' if k == 'low' else f'{100 * (a["tps"] / AVG["low"]["tps"] - 1):+.0f}%'}</td><td>{n0(float(LONG[k][1]['tps']))}</td><td>{n0(float(LONG[k][-1]['tps']))}</td>"
              f"<td>{a['p95_ms']:.0f}</td><td>{min(lat):.1f} to {max(lat):.1f}</td></tr>")
fillcost = -100 * (AVG["full"]["tps"] / AVG["low"]["tps"] - 1); dirtycost = -100 * (AVG["dirty"]["tps"] / AVG["low"]["tps"] - 1)

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>zram, zswap and compressing engines for MySQL on NVMe (v2, interim)</title>
<meta name="description" content="Interim results: InnoDB with zram and zswap, InnoDB table compression, MyRocks and TidesDB on an NVMe server, and how the state of the SSD changes the ranking.">
{css}<style>
.panels{{display:grid;grid-template-columns:1fr 1fr;gap:16px}} .panels .card{{margin:0}} @media(max-width:760px){{.panels{{grid-template-columns:1fr}}}}
.row{{display:flex;align-items:center;gap:10px;font-size:13px;padding:4px 0;outline-offset:2px}} .rl{{flex:0 0 156px;color:var(--text-secondary)}}
.track{{flex:1;display:flex;align-items:center;gap:8px;min-width:0}} .track i{{display:block;height:16px;border-radius:0 4px 4px 0;flex:none}} .track b{{font-weight:500;font-variant-numeric:tabular-nums}}
.row:hover i,.row:focus i{{filter:brightness(1.1)}} .grp{{margin:0 0 14px}} .gl{{font-size:14px;font-weight:600;margin-bottom:2px}}
#tip{{white-space:pre-line}} .lw{{overflow-x:auto}} .lw svg{{min-width:620px;display:block}}
table.lt td{{overflow-wrap:anywhere}} table.lt td:first-child{{min-width:92px}}
.status{{border:1px solid var(--s4);border-radius:12px;padding:12px 16px;margin:16px 0;background:var(--surface-1);font-size:15px}}
</style></head><body><main>
<p class="note"><a href="../">Percona Lab · benchmark study</a> · v2 · interim, updated 31 December 2026</p>
<h1>zram, zswap and compressing engines for MySQL on NVMe</h1>
<p class="lede">On a server with a fast NVMe SSD, letting the InnoDB buffer pool grow past RAM with zram or zswap brought almost nothing at 24 and 48 GB. At 96 GB, the state of the SSD decided which engine was faster, most likely because deleted data was never trimmed.</p>
<div class="status"><strong>Interim report.</strong> It covers 24 and 48 GB of tables, plus tests of the SSD at 96 GB. The engines are not compared at 72, 96 and 144 GB yet: those runs used a slowed drive and need repeating.</div>
<div class="disclosure">This study was run and written up by an AI agent (Claude) under the direction of a person. The numbers are measured; the write-up and conclusions are AI-generated and were spot-checked only, so they may contain mistakes. <a href="https://github.com/Percona-Lab/zram-zswap-db-benchmark">Scripts and raw data</a>.</div>

<h2>What we found so far</h2>
<ul class="findings">
<li><strong>zram and zswap: {min(swapgain):+.1f}% to {max(swapgain):+.1f}% at 48 GB</strong> against InnoDB with the best buffer pool that fits in RAM. In <a href="../v1/">v1</a>, on SATA SSDs with less data, zram gave +159%. The servers and versions differ as well, but a much faster disk leaves far less for compressed memory to save.</li>
<li><strong>Pools far beyond RAM were slower.</strong> The best pools with zram or zswap were 24 to 32 GB; at 48 GB throughput fell in every 48 GB workload.</li>
<li><strong>MyRocks lz4 led only with uniform access at 48 GB</strong> ({rk['uniform']:+.0f}% against InnoDB). With skewed access InnoDB was ahead: MyRocks was at {rk['zipf08']:+.0f}% and {rk['zipf099']:+.0f}%.</li>
<li><strong>InnoDB table compression cost {-max(kbs):.0f}% to {-min(kbs):.0f}% of throughput</strong> in all four workloads.</li>
<li><strong>Heavy writing alone did not slow the SSD.</strong> InnoDB ran for 11 hours on a mostly empty drive and wrote 15 TB, about 16 times the drive's capacity, at a steady {n0(AVG['low']['tps'])} tps.</li>
<li><strong>A fuller drive cost {fillcost:.0f}%.</strong> 70% full and 95% full were equally fast, and steady after about an hour.</li>
<li><strong>Deleted data that was never trimmed cost {dirtycost:.0f}%</strong>, still growing after 8 hours. A trim restored the drive's write speed within two minutes.</li>
<li><strong>A slowed SSD can change the winner.</strong> At 96 GB, InnoDB ran {ratio['InnoDB, 26 GB pool']:.0f}% faster when the drive was trimmed before the run; MyRocks changed by {ratio['MyRocks lz4, 4 GB cache']:.0f}%.</li>
</ul>

<h2>Throughput at 24 and 48 GB</h2>
<p>Transactions per second, higher is better. Each bar is the median of three runs of the method's best setting. Hover or focus a bar for the setting, the runs and p95 latency.</p>
<div class="panels">{panels}</div>
<details><summary>Table with settings and every run</summary><div class="tw"><table><thead><tr><th>Workload</th><th>Method</th><th>Best setting</th><th>tps</th><th>vs InnoDB</th><th>Runs</th><th>p95 ms</th></tr></thead><tbody>{table}</tbody></table></div></details>
<p class="note">TidesDB is an early engine, tested through Evgeniy Patlan's experimental port to MySQL 9.7. It is not a supported Percona product. Its throughput was still changing during several measured windows (down by more than 60% at 24 GB), so its bars are rough.</p>

<h2>The state of the SSD can change the winner</h2>
<p>In the main run, the database drive was trimmed only by Ubuntu's weekly job. After a trim it took about 90,000 random 16 KB writes per second; during days of tests with the larger data sets this fell to about 40,000. We repeated four settings at 96 GB (zipfian 0.8) with a trim before every run.</p>
<div class="card"><div class="legend"><span><i class="sq" style="background:var(--s1)"></i>slow disk (main run)</span><span><i class="sq" style="background:var(--s2)"></i>trimmed before the run</span></div>{trim}</div>
<p>On the slow disk MyRocks led InnoDB with a 26 GB pool by {100 * (ra / ia - 1):.0f}%. On the trimmed disk InnoDB led by {100 * (ib / rb - 1):.0f}%. InnoDB writes far more, so it depends on how fast the drive absorbs writes; MyRocks was limited by the CPU in both cases.</p>
<details><summary>Table</summary><div class="tw"><table><thead><tr><th>96 GB, zipfian 0.8</th><th>Slow disk, runs</th><th>Trimmed, runs</th><th>Change</th></tr></thead><tbody>{trows}</tbody></table></div></details>

<h2>What slowed the drive</h2>
<p>To find out what a long-running server would see, we ran InnoDB without interruption for 8 to 11 hours in four drive states: 96 GB of tables, zipfian 0.8, 26 GB buffer pool. Each point is a half-hour average.</p>
<div class="card"><div class="legend">{"".join(f'<span><i class="sq" style="background:var({c})"></i>{l}</span>' for _, l, c in RUNS)}</div>
<div class="lw"><svg id="long" viewBox="0 0 770 290" width="100%" role="img" aria-label="Transactions per second over time in four drive states. The values are in the table below.">{svg}</svg></div></div>
<div class="tw"><table><thead><tr><th>Drive state</th><th>Mean tps</th><th>Change</th><th>After ½ h</th><th>At the end</th><th>p95 ms</th><th>Write latency, ms</th></tr></thead><tbody>{lrows}</tbody></table></div>
<p class="note">Change is against the mostly empty drive. After ½ h and at the end are half-hour averages. Write latency is the range after the first hour.</p>
<ul class="findings">
<li><strong>Fill level.</strong> The drive was filled with files that were written once and then left alone. Going from mostly empty to 70% full raised write latency by about 60%; going on to 95% changed nothing measurable.</li>
<li><strong>Copying the same data again did not slow it.</strong> Ten rounds of deleting the tables, restoring them and testing InnoDB and MyRocks in turn, about 5½ hours without a trim, left the drive at about 90,000 writes per second.</li>
<li><strong>Old data all over the drive did.</strong> We wrote a 636 GB file, overwrote it at random and deleted it without a trim. The file system was 24% full, but until a trim an SSD still treats deleted blocks as data to keep. Throughput was {n0(float(LONG['dirty'][1]['tps']))} tps after half an hour and {n0(float(LONG['dirty'][-1]['tps']))} at the end. The drive did not recover: it took 49,000 writes per second before the run and 41,000 after it.</li>
<li><strong>InnoDB fell behind on cleanup.</strong> In that run the undo logs grew from 32 MB to 127 GB in about 8 hours, because old row versions were not purged as fast as they were created. So this state was not steady, and part of the later decline may come from the undo logs.</li>
<li><strong>A trim fixed it.</strong> After an hour without load the drive took 57,000 writes per second. 90 seconds after a trim it took 91,600.</li>
</ul>
<p>This is the most likely reason for the slow drive in the main run, where several engines, table sizes and a swap file used the same drive for days. The test reached the same write speed, about 41,000 per second, but we did not replay the main run itself.</p>
<p><strong>For your server:</strong> check that trim runs (<code>systemctl status fstrim.timer</code> on Ubuntu) and reaches the drive, and test with the drive as full as it will be in production. The 24 and 48 GB results above come from a mostly empty drive, so on a fuller one InnoDB may be slower.</p>
<p class="note">Each state was tested once, on one drive model, with one engine. Within each run half hours differed by a few percent at most, apart from the decline described above. MyRocks and TidesDB were not tested on a filled drive.</p>

<h2>How it was tested</h2>
<div class="tw"><table class="lt"><tbody>
<tr><td>Server</td><td>Bare metal, AMD EPYC 4245P (6 cores, 12 threads), 32 GB RAM, 2 × Samsung PM9A3 960 GB NVMe: one for the database, one for the system and clean data copies. Ubuntu 26.04, kernel 7.0.</td></tr>
<tr><td>Database</td><td>Percona Server 9.7.2-3 built from source with MyRocks, plus TidesDB 10.2.1 through tidesdb-mysql 0.6.1.</td></tr>
<tr><td>Workload</td><td>sysbench 1.0.20 <code>oltp_read_write</code>, 64 threads on the same server, 16 tables, data that compresses about 3× with lz4 (<a href="https://github.com/Percona-Lab/sysbench-compressible">sysbench-compressible</a>, <code>--data-random-pct=10</code>).</td></tr>
<tr><td>Each run</td><td>Clean copy of the data, 10 to 20 minutes of warm-up, 10 minutes measured. Every method was tried with several memory sizes; the best setting was run three times.</td></tr>
<tr><td>Long runs</td><td>Trimmed drive at the start (except the untrimmed state), 10 to 14 minutes of warm-up, then 11 hours measured, 8 for the untrimmed state. No restart, restore or trim in between.</td></tr>
<tr><td>Server settings</td><td><code>innodb_redo_log_capacity=8G</code>, <code>innodb_io_capacity=2000</code>, <code>innodb_io_capacity_max=4000</code>, <code>innodb_buffer_pool_instances=8</code>, binary log on with <code>sync_binlog=0</code>, <code>binlog_expire_logs_seconds=60</code>, <code>max_binlog_size=256M</code>. MyRocks: lz4 on all levels. TidesDB: <code>tidesdb_max_open_sstables=16384</code>. MyRocks and TidesDB runs used a 1 GB InnoDB buffer pool.</td></tr>
<tr><td>zram</td><td>lz4, 32 or 64 GB device, priority 100, with a swap file on the database drive behind it. <code>vm.swappiness=180</code>.</td></tr>
<tr><td>zswap</td><td>lz4, up to 50% or 80% of RAM, shrinker off, same swap file. <code>vm.swappiness=100</code>.</td></tr>
<tr><td>zram and zswap</td><td><code>vm.page-cluster=0</code>, <code>vm.watermark_boost_factor=0</code>, <code>vm.watermark_scale_factor=125</code>.</td></tr>
<tr><td>Table compression</td><td><code>ROW_FORMAT=COMPRESSED KEY_BLOCK_SIZE=8</code> (zlib).</td></tr>
</tbody></table></div>
<p><a href="https://github.com/Percona-Lab/zram-zswap-db-benchmark/blob/main/data/v2-results.jsonl">All v2 results</a>, including the larger sizes, and the <a href="https://github.com/Percona-Lab/zram-zswap-db-benchmark/blob/main/data/v2-steady.csv">half-hour averages of the long runs</a> are in the repository. Read the larger sizes with the disk check stored in each row (<code>fio</code>).</p>
<footer>Percona Lab · <a href="../">all versions of this study</a> · <a href="https://github.com/Percona-Lab/zram-zswap-db-benchmark/issues">report a mistake</a></footer>
</main><div class="tip" id="tip"></div><script>
const tip=document.getElementById('tip');
document.querySelectorAll('.row').forEach(r=>{{const show=(x,y)=>{{tip.textContent=r.dataset.t;tip.style.opacity=1;const w=tip.offsetWidth,h=tip.offsetHeight;
tip.style.left=Math.max(8,Math.min(x+14,innerWidth-w-8))+'px';tip.style.top=(y+h+24>innerHeight?y-h-12:y+14)+'px'}};
r.onmousemove=e=>show(e.clientX,e.clientY);r.onmouseleave=r.onblur=()=>tip.style.opacity=0;r.onfocus=()=>{{const b=r.getBoundingClientRect();show(b.left+160,b.top)}}}});
const L={tipdata},sv=document.getElementById('long'),ch=document.getElementById('ch');
sv.onmousemove=e=>{{const b=sv.getBoundingClientRect(),x=(e.clientX-b.left)/b.width*770,i=Math.max(0,Math.min(21,Math.floor((x-46)/620*22))),d=L[i];
const cx=46+(d.h+.25)/11*620;ch.setAttribute('x1',cx);ch.setAttribute('x2',cx);ch.setAttribute('opacity',1);
tip.textContent=d.h+' to '+(d.h+.5)+' h, tps\\n'+d.v.filter(v=>v[1]).map(v=>v[1]+'  '+v[0]).join('\\n');tip.style.opacity=1;
tip.style.left=Math.max(8,Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8))+'px';tip.style.top=(e.clientY+14)+'px'}};
sv.onmouseleave=()=>{{tip.style.opacity=0;ch.setAttribute('opacity',0)}};
</script></body></html>"""
os.makedirs(os.path.join(R, "docs", "v2"), exist_ok=True)
open(os.path.join(R, "docs", "v2", "index.html"), "w").write(page)
print("wrote docs/v2/index.html"); print("zram/zswap", [round(x, 1) for x in swapgain], "kbs", [round(x) for x in kbs], "rocks", rk, "trim", ratio, "slow lead", 100 * (ra / ia - 1), "fast lead", 100 * (ib / rb - 1))
