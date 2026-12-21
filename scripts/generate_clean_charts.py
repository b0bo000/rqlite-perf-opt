import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
RESULTS = os.path.join(BASE, "results")
CHARTS = os.path.join(BASE, "charts")
os.makedirs(CHARTS, exist_ok=True)

# Clean academic matplotlib style (minimalist, like real university thesis/course report plots)
plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linestyle": "--",
    "grid.linewidth": 0.7,
    "grid.alpha": 0.85,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9.2,
    "ytick.labelsize": 9.2,
    "legend.fontsize": 9.0,
    "legend.frameon": True,
    "legend.facecolor": "#FFFFFF",
    "legend.edgecolor": "#CBD5E1",
})

stage_files = {
    "baseline_paired": "baseline_paired_bench.json",
    "opt1": "opt1_bench.json",
    "opt12": "opt12_bench.json",
    "opt123": "opt123_bench.json",
    "opt_full": "opt_full_bench.json",
}
stage_data = {}
for k, fn in stage_files.items():
    with open(os.path.join(RESULTS, fn), "r", encoding="utf-8-sig") as f:
        raw = json.load(f)
        stage_data[k] = {(item.get("scenario") or item.get("name")): item for item in raw.get("scenarios", [])}

def qps(stage, scen):
    return float(stage_data[stage][scen]["qps"])

def mixed_lat(stage, op, key):
    return float(stage_data[stage]["3node_mixed_oltp_c32"]["sub_ops"][op][key])

# =====================================================================
# Figure 2: Clean 2-panel performance overview (Write scaling + Core speedup)
# =====================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3), gridspec_kw={"width_ratios": [1.08, 1.0]})
fig.patch.set_facecolor("white")

# (a) 3-node write concurrency scaling
concs = [1, 8, 16, 32, 64]
scens = ["3node_write_c1", "3node_write_c8", "3node_write_c16", "3node_write_c32", "3node_write_c64"]

y_base = [qps("baseline_paired", s) for s in scens]
y_opt1 = [qps("opt1", s) for s in scens]
y_opt12 = [qps("opt12", s) for s in scens]
y_full = [qps("opt_full", s) for s in scens]

ax1.plot(concs, y_base, marker="o", lw=1.8, ms=5.5, color="#94A3B8", linestyle="--", label="Baseline（优化前）")
ax1.plot(concs, y_opt1, marker="s", lw=1.6, ms=5.0, color="#60A5FA", linestyle="-.", label="Stage 1（连接池与BoltDB）")
ax1.plot(concs, y_opt12, marker="^", lw=1.8, ms=5.5, color="#2563EB", linestyle="-", label="Stage 1+2（+Raft组提交）")
ax1.plot(concs, y_full, marker="D", lw=2.1, ms=5.5, color="#0F766E", linestyle="-", label="Opt-Full（全阶段优化）")

ax1.annotate("352.0 QPS (7.76×)", xy=(64, y_full[-1]), xytext=(40, 232),
             fontsize=8.8, fontweight="bold", color="#0F766E",
             arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0))
ax1.annotate("45.4 QPS", xy=(64, y_base[-1]), xytext=(49, 86),
             fontsize=8.5, color="#64748B",
             arrowprops=dict(arrowstyle="->", color="#94A3B8", lw=0.9))

ax1.set_xticks(concs)
ax1.set_xlabel("客户端并发度 (Concurrency)")
ax1.set_ylabel("写入吞吐量 (QPS)")
ax1.set_ylim(0, 405)
ax1.set_title("(a) 3 节点同步写入并发扩展趋势", pad=10, fontweight="bold", color="#0F172A")
ax1.legend(loc="upper left")

# (b) Core 3-node speedup comparison (clean horizontal bar of speedup factors + absolute values)
labels = [
    "3节点写 (C=64)",
    "线性一致读 (C=64)",
    "弱一致读 (C=32)",
    "Follower转发写 (C=32)",
    "混合OLTP (C=32)",
]
skeys = [
    "3node_write_c64",
    "3node_read_linearizable_c64",
    "3node_read_weak_c32",
    "3node_follower_write_c32",
    "3node_mixed_oltp_c32",
]
base_vals = [qps("baseline_paired", k) for k in skeys]
opt_vals = [qps("opt_full", k) for k in skeys]
speedups = [o / b for o, b in zip(opt_vals, base_vals)]

y_pos = np.arange(len(labels))
colors = ["#1D4ED8", "#0F766E", "#0284C7", "#4F46E5", "#2563EB"]
bars = ax2.barh(y_pos, speedups, height=0.56, color=colors, alpha=0.88, edgecolor="none")
ax2.axvline(1.0, color="#94A3B8", linestyle=":", lw=1.1)

for i, (bar, sp, bv, ov) in enumerate(zip(bars, speedups, base_vals, opt_vals)):
    if bv >= 1000:
        detail = f" {sp:.2f}×  ({bv/1000:.1f}k → {ov/1000:.1f}k QPS)"
    else:
        detail = f" {sp:.2f}×  ({bv:.0f} → {ov:.0f} QPS)"
    ax2.text(sp + 0.12, bar.get_y() + bar.get_height() / 2, detail,
             va="center", ha="left", fontsize=8.5, color="#1E293B", fontweight="bold" if i in (0, 1) else "normal")

ax2.set_yticks(y_pos)
ax2.set_yticklabels(labels)
ax2.invert_yaxis()
ax2.set_xlim(0, 12.2)
ax2.set_xlabel("吞吐量提升倍数 (Opt-Full / Baseline)")
ax2.set_title("(b) 3 节点核心分布式场景加速比汇总", pad=10, fontweight="bold", color="#0F172A")

plt.tight_layout(w_pad=2.4)
p2 = os.path.join(CHARTS, "simple_fig2_perf_overview.png")
plt.savefig(p2, bbox_inches="tight", facecolor="white")
plt.close()

# =====================================================================
# Figure 3: Clean 2-panel Mixed OLTP latency + Dynamic Tracing Root Causes
# =====================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3), gridspec_kw={"width_ratios": [1.0, 1.08]})
fig.patch.set_facecolor("white")

# (a) Mixed OLTP linearizable read P50 & P99 (log scale)
stages = ["baseline_paired", "opt1", "opt12", "opt123", "opt_full"]
slabels = ["Baseline", "Stage 1", "Stage 1+2", "Stage 1+2+3", "Opt-Full"]
p50s = [mixed_lat(s, "read_linearizable", "p50_ms") for s in stages]
p99s = [mixed_lat(s, "read_linearizable", "p99_ms") for s in stages]

x = np.arange(len(stages))
w = 0.35
b1 = ax1.bar(x - w/2, p50s, width=w, color="#1D4ED8", label="线性一致读 P50 延迟")
b2 = ax1.bar(x + w/2, p99s, width=w, color="#93C5FD", edgecolor="#2563EB", lw=0.6, label="线性一致读 P99 延迟")

ax1.set_yscale("log")
ax1.set_ylim(0.2, 1600)
for bar, v in zip(b1, p50s):
    lbl = f"{v:.2f}" if v < 2 else f"{v:.0f}"
    ax1.text(bar.get_x() + bar.get_width()/2, v * 1.16, lbl, ha="center", va="bottom", fontsize=8.2, color="#1E3A8A", fontweight="bold")
for bar, v in zip(b2, p99s):
    ax1.text(bar.get_x() + bar.get_width()/2, v * 1.15, f"{v:.0f}", ha="center", va="bottom", fontsize=8.0, color="#334155")

ax1.set_xticks(x)
ax1.set_xticklabels(slabels)
ax1.set_ylabel("延迟 (ms，对数坐标)")
ax1.set_title("(a) 混合 OLTP 场景下线性一致读延迟改善", pad=10, fontweight="bold", color="#0F172A")
ax1.legend(loc="upper right")

# (b) Dynamic tracing hotspot share before vs after (all genuine % metrics on 0-100%)
metrics = [
    "SQLite Open\nCPU 占比",
    "SQLite Open\nSyscall 占比",
    "Leader BoltDB\nWriteTime 占比",
    "混合负载\nfsmTarget 阻塞占比",
]
before_pct = [80.58, 94.04, 98.60, 65.30]
after_pct = [0.00, 0.00, 33.60, 0.00]

x2 = np.arange(len(metrics))
w2 = 0.34
r1 = ax2.bar(x2 - w2/2, before_pct, width=w2, color="#DC2626", alpha=0.80, label="Baseline（优化前）")
r2 = ax2.bar(x2 + w2/2, after_pct, width=w2, color="#059669", alpha=0.88, label="Opt-Full（优化后）")

for bar, v in zip(r1, before_pct):
    ax2.text(bar.get_x() + bar.get_width()/2, v + 2.0, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.4, color="#991B1B")
for bar, v in zip(r2, after_pct):
    lbl = "0.0%" if v == 0 else f"{v:.1f}%"
    ax2.text(bar.get_x() + bar.get_width()/2, v + 2.0, lbl, ha="center", va="bottom", fontsize=8.4, color="#065F46", fontweight="bold")

ax2.set_xticks(x2)
ax2.set_xticklabels(metrics)
ax2.set_ylim(0, 115)
ax2.set_ylabel("开销 / 耗时占比 (%)")
ax2.set_title("(b) 动态追踪 (pprof / trace) 核心热点占比变化", pad=10, fontweight="bold", color="#0F172A")
ax2.legend(loc="upper right")

plt.tight_layout(w_pad=2.4)
p3 = os.path.join(CHARTS, "simple_fig3_tracing_and_oltp.png")
plt.savefig(p3, bbox_inches="tight", facecolor="white")
plt.close()

print("GENERATED:", p2, p3)
