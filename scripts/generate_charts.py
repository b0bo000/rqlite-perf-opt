import json
import os
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
RESULTS = os.path.join(BASE, "results")
CHARTS_DIR = os.path.join(BASE, "charts")
ARTIFACT_DIR = r"C:\Users\10443\.gemini\antigravity\brain\a8cd5fe8-1f5c-4c1b-b2a0-bd97f8f70474"
os.makedirs(CHARTS_DIR, exist_ok=True)

# Top-venue VLDB / Nature / DUT Academic Chart Style (300 DPI)
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['axes.edgecolor'] = '#94A3B8'
plt.rcParams['axes.linewidth'] = 0.9
plt.rcParams['axes.facecolor'] = '#FAFCFF'
plt.rcParams['grid.color'] = '#CBD5E1'
plt.rcParams['grid.linestyle'] = '--'
plt.rcParams['grid.linewidth'] = 0.65
plt.rcParams['grid.alpha'] = 0.65

stage_files = {
    "Baseline": "baseline_paired_bench.json",
    "Opt1": "opt1_bench.json",
    "Opt1+2": "opt12_bench.json",
    "Opt1+2+3": "opt123_bench.json",
    "Opt-Full": "opt_full_bench.json",
}
stage_data = {}
for k, fn in stage_files.items():
    with open(os.path.join(RESULTS, fn), "r", encoding="utf-8-sig") as f:
        raw = json.load(f)
        sc_map = {}
        for item in raw.get("scenarios", []):
            name = item.get("scenario") or item.get("name")
            sc_map[name] = item
        stage_data[k] = {"raw": raw, "sc": sc_map}

# Harmonized DUT Academic Palette
COLORS = {
    "Baseline": "#94A3B8",   # Neutral Slate
    "Opt1":     "#38BDF8",   # Sky Cyan
    "Opt1+2":   "#004EA2",   # DUT Royal Blue
    "Opt1+2+3": "#7C3AED",   # Deep Violet
    "Opt-Full": "#059669",   # Emerald Teal
}

def save_fig(fig, filename):
    p1 = os.path.join(CHARTS_DIR, filename)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    fig.savefig(p1, bbox_inches='tight', facecolor='white', pad_inches=0.14)
    shutil.copy2(p1, p2)
    plt.close(fig)
    print(f"Saved 300-DPI chart: {filename}")

def style_ax(ax):
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#64748B')
    ax.spines['bottom'].set_color('#64748B')
    ax.tick_params(colors='#334155', labelsize=9.2)
    ax.set_axisbelow(True)

def get_qps(stage, sc):
    return stage_data[stage]["sc"][sc]["qps"]

def get_lat(stage, sc, field):
    s = stage_data[stage]["sc"][sc]
    return s.get("latency", {}).get(field, 0.0)

def get_sub(st, op, field):
    return stage_data[st]["sc"]["3node_mixed_oltp_c32"]["sub_ops"][op][field]

# ==============================================================================
# FIG 1: Multi-Stage Ablation Throughput Comparison (300 DPI Academic Style)
# ==============================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.4, 5.6))
fig.suptitle("rqlite v10.10.2 四阶段消融实验吞吐量对比（3 节点 Raft 集群，同窗口配对基线）",
             fontsize=13.8, fontweight='bold', color='#0F2540', y=1.02)

stages = ["Baseline", "Opt1", "Opt1+2", "Opt1+2+3", "Opt-Full"]
w = 0.155

write_scs = [
    ("3node_write_c8", "Write\nC=8"),
    ("3node_write_c16", "Write\nC=16"),
    ("3node_write_c32", "Write\nC=32"),
    ("3node_write_c64", "Write\nC=64"),
    ("3node_follower_write_c32", "Follower\nWrite C=32"),
    ("3node_mixed_oltp_c32", "Mixed OLTP\nC=32"),
]
x = np.arange(len(write_scs))
for idx, st in enumerate(stages):
    vals = [get_qps(st, sc) for sc, _ in write_scs]
    ax1.bar(x + (idx - 2) * w, vals, width=w * 0.94, label=st, color=COLORS[st],
            edgecolor='white', linewidth=0.6)
    if st == "Opt-Full":
        for bi, (sc, _) in enumerate(write_scs):
            ratio = vals[bi] / get_qps("Baseline", sc)
            top_v = max(get_qps(s2, sc) for s2 in stages)
            ax1.text(x[bi], top_v + 18, f"Opt-Full {ratio:.2f}×", ha='center', va='bottom',
                     fontsize=8.2, fontweight='bold', color='#065F46',
                     bbox=dict(boxstyle="round,pad=0.20", fc="#ECFDF5", ec="#6EE7B7", lw=0.8))

ax1.set_title("(a) 分布式同步写入、Follower 转发与混合 OLTP（QPS）", fontsize=11.2, fontweight='bold', color='#0F2540', pad=10)
ax1.set_xticks(x)
ax1.set_xticklabels([lbl for _, lbl in write_scs], fontsize=9.2, fontweight='bold')
ax1.set_ylabel("吞吐量 (QPS)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax1.set_ylim(0, 725)
ax1.grid(axis='y')
style_ax(ax1)

read_scs = [
    ("1node_read_linearizable_c32", "1-Node\nLin C=32"),
    ("3node_read_weak_c32", "3-Node\nWeak C=32"),
    ("3node_read_linearizable_c8", "3-Node\nLin C=8"),
    ("3node_read_linearizable_c32", "3-Node\nLin C=32"),
    ("3node_read_linearizable_c64", "3-Node\nLin C=64"),
]
x2 = np.arange(len(read_scs))
for idx, st in enumerate(stages):
    vals = [get_qps(st, sc) / 1000.0 for sc, _ in read_scs]
    ax2.bar(x2 + (idx - 2) * w, vals, width=w * 0.94, label=st, color=COLORS[st],
            edgecolor='white', linewidth=0.6)
    if st == "Opt-Full":
        for bi, (sc, _) in enumerate(read_scs):
            ratio = vals[bi] / (get_qps("Baseline", sc) / 1000.0)
            top_v = max(get_qps(s2, sc) / 1000.0 for s2 in stages)
            ax2.text(x2[bi], top_v + 1.6, f"Opt-Full {ratio:.2f}×", ha='center', va='bottom',
                     fontsize=8.2, fontweight='bold', color='#065F46',
                     bbox=dict(boxstyle="round,pad=0.20", fc="#ECFDF5", ec="#6EE7B7", lw=0.8))

ax2.set_title("(b) 分布式高并发读负载（Linearizable / Weak，kQPS）", fontsize=11.2, fontweight='bold', color='#0F2540', pad=10)
ax2.set_xticks(x2)
ax2.set_xticklabels([lbl for _, lbl in read_scs], fontsize=9.2, fontweight='bold')
ax2.set_ylabel("吞吐量 (kQPS)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax2.set_ylim(0, 60)
ax2.grid(axis='y')
style_ax(ax2)

handles, labels = ax1.get_legend_handles_labels()
fig.legend(handles, labels, loc='upper center', bbox_to_anchor=(0.5, 0.965), ncol=5,
           frameon=True, facecolor='white', edgecolor='#CBD5E1', fontsize=9.5)
fig.tight_layout(rect=[0, 0, 1, 0.91])
save_fig(fig, "fig1_ablation_throughput.png")

# ==============================================================================
# FIG 2: 3-Node Write Scalability & Tail Latency
# ==============================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 5.3))
fig.suptitle("3 节点 Raft 集群同步写入并发扩展性与尾延迟分析（C = 1 → 64）",
             fontsize=13.8, fontweight='bold', color='#0F2540', y=1.01)

concs = [1, 8, 16, 32, 64]
w_names = [f"3node_write_c{c}" for c in concs]
markers = {"Baseline": "o", "Opt1": "s", "Opt1+2": "^", "Opt-Full": "D"}

q_base = [get_qps("Baseline", sc) for sc in w_names]
q_full = [get_qps("Opt-Full", sc) for sc in w_names]
ax1.fill_between(concs, q_base, q_full, color='#10B981', alpha=0.10, label="_nolegend_")

for st in ["Baseline", "Opt1", "Opt1+2", "Opt-Full"]:
    qps_vals = [get_qps(st, sc) for sc in w_names]
    lw = 2.6 if st in ("Baseline", "Opt-Full") else 1.8
    ls = "--" if st == "Opt1" else "-"
    ax1.plot(concs, qps_vals, marker=markers[st], linewidth=lw, linestyle=ls, markersize=7.2,
             markeredgecolor='white', markeredgewidth=0.8, color=COLORS[st], label=st)

ax1.annotate("Opt-Full: 352.0 QPS\n(7.76× vs Baseline)", xy=(64, 352.0), xytext=(34, 320),
             arrowprops=dict(arrowstyle="->,head_width=0.25", color="#059669", lw=1.6),
             fontsize=9.3, fontweight='bold', color="#065F46",
             bbox=dict(boxstyle="round,pad=0.35", fc="#ECFDF5", ec="#059669", lw=1.1))
ax1.annotate("Baseline 停滞于 38–50 QPS\n(受限于每请求独立 BoltDB fsync)", xy=(64, 45.38), xytext=(22, 92),
             arrowprops=dict(arrowstyle="->,head_width=0.25", color="#64748B", lw=1.4),
             fontsize=8.8, color="#334155",
             bbox=dict(boxstyle="round,pad=0.32", fc="#F1F5F9", ec="#94A3B8", lw=1.0))

ax1.set_title("(a) 同步写入吞吐量随并发度变化趋势", fontsize=11.2, fontweight='bold', color='#0F2540', pad=8)
ax1.set_xlabel("客户端并发度 (Concurrency)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax1.set_ylabel("同步写入吞吐量 (QPS)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax1.set_xticks(concs)
ax1.set_ylim(0, 405)
ax1.grid(True)
ax1.legend(loc='upper left', frameon=True, facecolor='white', edgecolor='#CBD5E1', fontsize=9.2)
style_ax(ax1)

x_c = np.arange(len(concs))
bw = 0.19
b_p50 = [get_lat("Baseline", sc, "p50_ms") for sc in w_names]
b_p99 = [get_lat("Baseline", sc, "p99_ms") for sc in w_names]
o_p50 = [get_lat("Opt-Full", sc, "p50_ms") for sc in w_names]
o_p99 = [get_lat("Opt-Full", sc, "p99_ms") for sc in w_names]

ax2.bar(x_c - 1.5*bw, b_p50, bw*0.92, label="Baseline P50", color="#CBD5E1", edgecolor='white')
ax2.bar(x_c - 0.5*bw, b_p99, bw*0.92, label="Baseline P99", color="#475569", edgecolor='white')
ax2.bar(x_c + 0.5*bw, o_p50, bw*0.92, label="Opt-Full P50", color="#34D399", edgecolor='white')
ax2.bar(x_c + 1.5*bw, o_p99, bw*0.92, label="Opt-Full P99", color="#004EA2", edgecolor='white')

ax2.annotate("C=32: P50 -81.3%\nP99 -68.8%", xy=(3 + 1.1*bw, 480), xytext=(1.65, 1750),
             arrowprops=dict(arrowstyle="->,head_width=0.25", color="#004EA2", lw=1.3),
             fontsize=8.6, fontweight='bold', color="#004EA2",
             bbox=dict(boxstyle="round,pad=0.3", fc="#EFF6FF", ec="#93C5FD", lw=1.0))
ax2.annotate("C=64: P50 -87.5%\nP99 3,749 → 440 ms (-88.3%)", xy=(4 + 1.5*bw, 460), xytext=(2.05, 2850),
             arrowprops=dict(arrowstyle="->,head_width=0.25", color="#059669", lw=1.5),
             fontsize=8.8, fontweight='bold', color="#065F46",
             bbox=dict(boxstyle="round,pad=0.32", fc="#ECFDF5", ec="#059669", lw=1.1))

ax2.set_title("(b) P50 / P99 写入尾延迟对比（ms）", fontsize=11.2, fontweight='bold', color='#0F2540', pad=8)
ax2.set_xlabel("客户端并发度 (Concurrency)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax2.set_ylabel("响应延迟 (ms)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax2.set_xticks(x_c)
ax2.set_xticklabels([f"C={c}" for c in concs], fontsize=9.2, fontweight='bold')
ax2.set_ylim(0, 4200)
ax2.grid(axis='y')
ax2.legend(loc='upper left', frameon=True, facecolor='white', edgecolor='#CBD5E1', fontsize=8.8)
style_ax(ax2)

fig.tight_layout()
save_fig(fig, "fig2_write_scalability_latency.png")

# ==============================================================================
# FIG 3: Mixed OLTP 442x Linearizable Read Breakthrough
# ==============================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 5.3))
fig.suptitle("混合 OLTP 负载（30% 同步写 + 50% 线性一致读 + 20% 弱一致读，C=32）队头阻塞消除实证",
             fontsize=13.5, fontweight='bold', color='#0F2540', y=1.01)

m_stages = ["Baseline", "Opt1", "Opt1+2", "Opt1+2+3", "Opt-Full"]
xm = np.arange(len(m_stages))
bw = 0.24

lin_p50 = [get_sub(s, "read_linearizable", "p50_ms") for s in m_stages]
lin_p99 = [get_sub(s, "read_linearizable", "p99_ms") for s in m_stages]
wr_p50  = [get_sub(s, "write_sync", "p50_ms") for s in m_stages]
wk_p99  = [get_sub(s, "read_weak", "p99_ms") for s in m_stages]

# Subtle sub-millisecond zone shading
ax1.axhspan(0.2, 1.0, color='#ECFDF5', alpha=0.75, zorder=0)
ax1.text(2.45, 0.255, "亚毫秒级响应区 (< 1 ms)", ha='center', fontsize=8.2, fontweight='bold', color='#047857',
         bbox=dict(boxstyle="round,pad=0.18", fc="#ECFDF5", ec="#A7F3D0", lw=0.7), zorder=6)
ax1.axhspan(100, 1250, color='#FEF2F2', alpha=0.45, zorder=0)
ax1.text(1.75, 760, "严重队头阻塞区 (> 100 ms)", ha='center', fontsize=8.2, fontweight='bold', color='#B91C1C',
         bbox=dict(boxstyle="round,pad=0.18", fc="#FEF2F2", ec="#FECACA", lw=0.7), zorder=6)

ax1.bar(xm - bw, lin_p50, bw*0.92, label="Linearizable Read P50", color="#004EA2", edgecolor='white', zorder=3)
ax1.bar(xm,      lin_p99, bw*0.92, label="Linearizable Read P99", color="#60A5FA", edgecolor='white', zorder=3)
ax1.bar(xm + bw, wr_p50,  bw*0.92, label="Sync Write P50",        color="#F59E0B", edgecolor='white', zorder=3)
ax1.plot(xm, wk_p99, marker='o', markersize=6.5, markeredgecolor='white', color="#059669", lw=2.3, label="Weak Read P99", zorder=4)

ax1.set_yscale('log')
ax1.set_ylim(0.2, 1250)
for i, v in enumerate(lin_p50):
    ax1.text(xm[i] - bw, v * 1.18, f"{v:.2f}" if v < 10 else f"{v:.0f}",
             ha='center', va='bottom', fontsize=8.0, fontweight='bold', color="#004EA2", zorder=5)
for i, v in enumerate(lin_p99):
    ax1.text(xm[i], v * 1.14, f"{v:.0f}", ha='center', va='bottom', fontsize=7.8, color="#1D4ED8", zorder=5)

ax1.annotate("线性一致读 P50 骤降 442×\n(221.14 ms → 0.50 ms)", xy=(4 - bw - 0.03, 0.50), xytext=(1.92, 4.2),
             arrowprops=dict(arrowstyle="->,head_width=0.25", color="#004EA2", lw=1.6),
             fontsize=9.0, fontweight='bold', color="#0F2540",
             bbox=dict(boxstyle="round,pad=0.35", fc="#EFF6FF", ec="#004EA2", lw=1.1), zorder=6)

ax1.set_title("(a) 三类子操作延迟演进（对数坐标，ms）", fontsize=11.2, fontweight='bold', color='#0F2540', pad=8)
ax1.set_xticks(xm)
ax1.set_xticklabels(m_stages, fontsize=9.2, fontweight='bold')
ax1.set_ylabel("延迟 (ms，对数刻度)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax1.grid(axis='y', which='major')
ax1.legend(loc='upper right', frameon=True, facecolor='white', edgecolor='#CBD5E1', fontsize=8.4)
style_ax(ax1)

m_qps = [get_qps(s, "3node_mixed_oltp_c32") for s in m_stages]
ax2.axhline(m_qps[0], color='#94A3B8', linestyle=':', linewidth=1.3, zorder=1)
ax2.bar(xm, m_qps, width=0.52, color=[COLORS[s] for s in m_stages], edgecolor='white', linewidth=0.8, zorder=3)
for i, v in enumerate(m_qps):
    ratio = v / m_qps[0]
    ax2.text(xm[i], v + 14, f"{v:.1f}\n({ratio:.2f}×)", ha='center', va='bottom',
             fontsize=9.0, fontweight='bold', color="#0F2540")

ax2.set_title("(b) 混合 OLTP 总吞吐量阶段演进（QPS）", fontsize=11.2, fontweight='bold', color='#0F2540', pad=8)
ax2.set_xticks(xm)
ax2.set_xticklabels(m_stages, fontsize=9.2, fontweight='bold')
ax2.set_ylabel("混合总吞吐量 (QPS)", fontsize=10.2, fontweight='bold', color='#1E293B')
ax2.set_ylim(0, 740)
ax2.grid(axis='y')
style_ax(ax2)

fig.tight_layout()
save_fig(fig, "fig3_mixed_oltp_breakdown.png")

# ==============================================================================
# FIG 4: Dynamic Tracing Before vs After Hotspot Elimination (2x2 Dashboard)
# ==============================================================================
fig, axes = plt.subplots(2, 2, figsize=(15.0, 9.4))
fig.suptitle("在线动态追踪（pprof + runtime/trace）优化前后核心热点消亡实证全景",
             fontsize=14.2, fontweight='bold', color='#0F2540', y=1.005)

CORAL = "#E11D48"
EMERALD = "#059669"
DUT_BLUE = "#004EA2"
AMBER = "#F59E0B"

# (a)
ax = axes[0, 0]
cats = ["SQLiteDriver.Open\nCPU 占比 (%)", "SQLite Open+Close\nSyscall 占比 (%)", "Mid-Run 阻塞于\nOpen 协程占比 (%)"]
b_vals = [80.58, 94.04, 84.38]
o_vals = [0.00, 0.00, 0.00]
xa = np.arange(len(cats))
ax.bar(xa - 0.18, b_vals, 0.34, label="Baseline (基线)", color=CORAL, alpha=0.88, edgecolor='white')
ax.bar(xa + 0.18, o_vals, 0.34, label="Opt-Full (优化版)", color=EMERALD, edgecolor='white')
for i, v in enumerate(b_vals):
    ax.text(xa[i] - 0.18, v + 2.2, f"{v:.1f}%", ha='center', fontsize=9.0, fontweight='bold', color="#9F1239")
    ax.text(xa[i] + 0.18, 4.0, "0.0%\n(-100%)", ha='center', fontsize=8.4, fontweight='bold', color="#065F46",
            bbox=dict(boxstyle="round,pad=0.18", fc="#ECFDF5", ec="#6EE7B7", lw=0.8))
ax.set_title("(a) 线性一致读：SQLite 只读连接池抖动根除（37,598 → 0 次关闭）", fontsize=10.8, fontweight='bold', color='#0F2540')
ax.set_xticks(xa); ax.set_xticklabels(cats, fontsize=8.8, fontweight='bold')
ax.set_ylabel("占比 (%)", fontsize=9.6, fontweight='bold')
ax.set_ylim(0, 112); ax.grid(axis='y'); ax.legend(fontsize=8.8, frameon=True, facecolor='white')
style_ax(ax)

# (b)
ax = axes[0, 1]
cats_b = ["Leader BoltDB\n写次数/提交", "Follower BoltDB\n写次数/提交", "Leader WriteTime\n占墙钟比 (%)", "Follower WriteTime\n占墙钟比 (%)"]
x_l = np.array([0, 1]); x_r = np.array([2, 3])
b_l = [3.694, 3.636]; o_l = [0.293, 0.293]
b_r = [98.6, 98.5];   o_r = [33.6, 40.3]
ax_r = ax.twinx()
ax_r.spines['top'].set_visible(False)
ax.bar(x_l - 0.18, b_l, 0.34, label="Baseline (左轴: 次/tx)", color=CORAL, alpha=0.88, edgecolor='white')
ax.bar(x_l + 0.18, o_l, 0.34, label="Opt-Full (左轴: 次/tx)", color=EMERALD, edgecolor='white')
ax_r.bar(x_r - 0.18, b_r, 0.34, label="Baseline (右轴: %)", color=AMBER, alpha=0.88, edgecolor='white')
ax_r.bar(x_r + 0.18, o_r, 0.34, label="Opt-Full (右轴: %)", color=DUT_BLUE, edgecolor='white')
for i in range(2):
    ax.text(x_l[i] - 0.18, b_l[i] + 0.10, f"{b_l[i]:.2f}", ha='center', fontsize=8.8, fontweight='bold', color="#9F1239")
    ax.text(x_l[i] + 0.18, o_l[i] + 0.12, f"{o_l[i]:.2f}\n(-12.5×)", ha='center', fontsize=8.2, fontweight='bold', color="#065F46")
    ax_r.text(x_r[i] - 0.18, b_r[i] + 2.2, f"{b_r[i]:.1f}%", ha='center', fontsize=8.8, fontweight='bold', color="#B45309")
    ax_r.text(x_r[i] + 0.18, o_r[i] + 2.2, f"{o_r[i]:.1f}%", ha='center', fontsize=8.8, fontweight='bold', color="#004EA2")
ax.set_title("(b) 3 节点并发写：Raft 组提交摊销 BoltDB 落盘（均值 15.96 reqs/批）", fontsize=10.8, fontweight='bold', color='#0F2540')
ax.set_xticks([0, 1, 2, 3]); ax.set_xticklabels(cats_b, fontsize=8.6, fontweight='bold')
ax.set_ylabel("BoltDB 写次数 / 已提交请求", fontsize=9.4, fontweight='bold', color="#9F1239")
ax_r.set_ylabel("BoltDB WriteTime 占墙钟比 (%)", fontsize=9.4, fontweight='bold', color="#004EA2")
ax.set_ylim(0, 4.6); ax_r.set_ylim(0, 120); ax.grid(axis='y')
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax_r.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, loc='upper center', ncol=2, fontsize=7.8, frameon=True, facecolor='white')
style_ax(ax)

# (c)
ax = axes[1, 0]
cats_c = ["waitForLinearizable\n总同步阻塞", "Store.VerifyLeader\n同步阻塞", "fsmTarget.Subscribe\n等待阻塞", "SQLiteDriver.Open\n系统调用"]
b_c = [11912.5, 4130.1, 7782.4, 7943.3]
o_c = [1836.1, 154.9, 0.0, 0.0]
ratios_c = ["-6.49×", "-26.67×", "-100%", "-100%"]
xc = np.arange(len(cats_c))
ax.bar(xc - 0.18, b_c, 0.34, label="Baseline (基线)", color=CORAL, alpha=0.88, edgecolor='white')
ax.bar(xc + 0.18, o_c, 0.34, label="Opt-Full (优化版)", color=EMERALD, edgecolor='white')
for i in range(len(cats_c)):
    ax.text(xc[i] - 0.18, b_c[i] + 240, f"{b_c[i]:.0f}", ha='center', fontsize=8.6, fontweight='bold', color="#9F1239")
    ax.text(xc[i] + 0.18, o_c[i] + 280, f"{o_c[i]:.0f}\n({ratios_c[i]})", ha='center', fontsize=8.3, fontweight='bold', color="#065F46")
ax.set_title("(c) 混合 OLTP：三层同步与系统调用阻塞全链路瓦解（按秒归一化）", fontsize=10.8, fontweight='bold', color='#0F2540')
ax.set_xticks(xc); ax.set_xticklabels(cats_c, fontsize=8.6, fontweight='bold')
ax.set_ylabel("每秒累积阻塞时长 (ms / s)", fontsize=9.5, fontweight='bold')
ax.set_ylim(0, 14300); ax.grid(axis='y'); ax.legend(fontsize=8.8, frameon=True, facecolor='white')
style_ax(ax)

# (d)
ax = axes[1, 1]
cats_d = [
    "SetReadDeadline\n(pool activate 路径)",
    "idleConn.activate\n同步阻塞 (/s)",
    "idleConn.watch\n调度延迟 (/s)",
    "idleConn.watch\n网络阻塞 (/s)",
    "SetReadDeadline\n总调度延迟 (/s)",
]
factors = [42.0, 25.93, 13.74, 6.47, 5.74]
bar_cols = [EMERALD, DUT_BLUE, "#7C3AED", "#0284C7", "#64748B"]
yd = np.arange(len(cats_d))
ax.barh(yd, factors, height=0.55, color=bar_cols, edgecolor='white')
for i, v in enumerate(factors):
    ax.text(v + 0.9, yd[i], f"-{v:.1f}×", va='center', fontsize=9.4, fontweight='bold', color="#0F2540")
ax.set_title("(d) Follower 转发：tcp/pool 抖动与系统调用调度降幅倍数", fontsize=10.8, fontweight='bold', color='#0F2540')
ax.set_yticks(yd); ax.set_yticklabels(cats_d, fontsize=8.8, fontweight='bold')
ax.set_xlabel("每秒开销降低倍数 (Baseline Rate / Opt-Full Rate)", fontsize=9.5, fontweight='bold')
ax.set_xlim(0, 50); ax.invert_yaxis(); ax.grid(axis='x')
style_ax(ax)

fig.tight_layout()
save_fig(fig, "fig4_dynamic_tracing_before_after.png")
print("ALL 4 ACADEMIC 300-DPI DATA PLOTS REGENERATED!")
