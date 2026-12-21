import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
os.makedirs(CHARTS, exist_ok=True)

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['figure.dpi'] = 200
plt.rcParams['savefig.dpi'] = 200

def draw_box(ax, x, y, w, h, title, body, edge, bg, title_size=9.5, body_size=8.3):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                         facecolor=bg, edgecolor=edge, linewidth=1.8, transform=ax.transAxes)
    ax.add_patch(box)
    ax.text(x + w/2, y + h*0.74, title, transform=ax.transAxes, ha='center', va='center',
            fontsize=title_size, fontweight='bold', color=edge)
    ax.text(x + w/2, y + h*0.33, body, transform=ax.transAxes, ha='center', va='center',
            fontsize=body_size, color="#1E293B", linespacing=1.38)

def arrow(ax, x1, y1, x2, y2, color="#475569", rad=0.0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), xycoords=ax.transAxes, textcoords=ax.transAxes,
                arrowprops=dict(arrowstyle="->,head_width=0.28,head_length=0.32",
                                color=color, lw=1.8, connectionstyle=f"arc3,rad={rad}"))

# ============================================================
# FIG 0A: Multi-Expert Collaborative Methodology
# ============================================================
fig, ax = plt.subplots(figsize=(13.8, 5.2))
ax.axis('off')
fig.suptitle("多专家协同性能优化工程闭环架构（rqlite v10.10.2）", fontsize=13.5, fontweight='bold', y=0.97)

# Top Row: 4 Domain Experts
draw_box(ax, 0.02, 0.56, 0.21, 0.32, "① 分布式数据库内核专家\n(dist_db_architect)",
         "• 读写/共识/转发源码审计\n• 识别 5 大架构瓶颈\n• 形式化证明线性一致性与安全边界",
         "#1D4ED8", "#EFF6FF")
draw_box(ax, 0.27, 0.56, 0.21, 0.32, "② 压测与性能工程专家\n(perf_bench_engineer)",
         "• 构建 1 节点 & 3 节点 Raft 集群\n• 18 场景 OLTP 基准与消融实验\n• Leader 硬崩溃容灾与副本强一致校验",
         "#047857", "#ECFDF5")
draw_box(ax, 0.52, 0.56, 0.21, 0.32, "③ 动态追踪与热点专家\n(dynamic_tracing_specialist)",
         "• 在线 pprof (CPU / Allocs / Goroutine)\n• runtime/trace 四维阻塞反演\n• 优化前后 436 份追踪证据闭环",
         "#7C3AED", "#F5F3FF")
draw_box(ax, 0.77, 0.56, 0.21, 0.32, "④ 源码优化与验证专家\n(opt_dev_verifier)",
         "• 4 阶段递增源码实现 (+2,376 LOC)\n• 18/18 官方与新增 Go 单测全过\n• 产出 5 份标准补丁与里程碑程序",
         "#B45309", "#FFFBEB")

# Bottom Row: Closed-Loop Pipeline
stages = [
    ("阶段 1：基线建障", "及格达标\n发现 5 大性能瓶颈", "#475569", "#F8FAFC", 0.02),
    ("阶段 2：动态追踪", "良好达标\n锁定 94% syscall & 98% fsync", "#7C3AED", "#F5F3FF", 0.218),
    ("阶段 3：四阶段改造", "优秀核心\n组提交 + ReadIndex + 连接池", "#B45309", "#FFFBEB", 0.416),
    ("阶段 4：消融与容灾", "7.76x 写 / 5.01x 读\n强杀 Leader 0 丢失", "#047857", "#ECFDF5", 0.614),
    ("阶段 5：二次追踪闭环", "证实核心热点归零\n指明 5 项残余演进方向", "#0284C7", "#F0F9FF", 0.812),
]
for idx, (t, b, e, bg, x0) in enumerate(stages):
    draw_box(ax, x0, 0.08, 0.155, 0.28, t, b, e, bg, title_size=8.8, body_size=7.9)
    if idx < len(stages) - 1:
        arrow(ax, x0 + 0.165, 0.22, x0 + 0.188, 0.22)

# Vertical connections from experts to stages
arrow(ax, 0.125, 0.55, 0.49, 0.37, color="#1D4ED8")
arrow(ax, 0.375, 0.55, 0.11, 0.37, color="#047857")
arrow(ax, 0.375, 0.55, 0.68, 0.37, color="#047857")
arrow(ax, 0.625, 0.55, 0.30, 0.37, color="#7C3AED")
arrow(ax, 0.625, 0.55, 0.87, 0.37, color="#7C3AED")
arrow(ax, 0.875, 0.55, 0.49, 0.37, color="#B45309")

p0a = os.path.join(CHARTS, "fig0a_multi_expert_workflow.png")
fig.savefig(p0a, bbox_inches='tight', facecolor='white')
plt.close(fig)
print("Saved:", p0a)

# ============================================================
# FIG 0B: Optimized Distributed Write & Linearizable Read Architecture
# ============================================================
fig, ax = plt.subplots(figsize=(14.0, 6.4))
ax.axis('off')
fig.suptitle("优化后 rqlite v10.10.2 分布式写入与线性一致读核心架构（Opt-Full）", fontsize=13.5, fontweight='bold', y=0.98)

# Upper Band: Write Path
band_w = FancyBboxPatch((0.015, 0.52), 0.97, 0.41, boxstyle="round,pad=0.01,rounding_size=0.02",
                        facecolor="#F8FAFC", edgecolor="#94A3B8", linewidth=1.2, linestyle='--', transform=ax.transAxes)
ax.add_patch(band_w)
ax.text(0.03, 0.90, "A. 分布式同步写入链路（Opt1 + Opt2 + Opt4）— 保持 100% Raft 落盘持久性与线性一致性",
        transform=ax.transAxes, fontsize=10.2, fontweight='bold', color="#0F172A")

w_nodes = [
    ("并发客户端写入\n(/db/execute)", "直连 Leader 或发往 Follower\n经零抖动 LIFO 连接池\n+ 单次 Write 合并帧转发\n(maxPool: 64 → 256)", "#475569", "#FFFFFF", 0.03),
    ("自适应写合并器\n(writeCoalescer)", "空闲 (C=1): 零等待直发\n繁忙 (C>1): 合并 ≤128 reqs\n打包 COMMAND_TYPE_\nEXECUTE_BATCH (16x)", "#059669", "#ECFDF5", 0.225),
    ("Raft 批量复制层\n(BatchApplyCh)", "BatchApplyCh=true\nMaxAppendEntries=128\nklauspost/gzip 批压缩\n释放 aeMu.RLock 跨 RTT", "#2563EB", "#EFF6FF", 0.42),
    ("BoltDB 持久化\n(Leader + 多数派)", "NoFreelistSync=true\nFreelistMapType\nLogCache: 512 → 4096\nfsync 次数降 12.6×", "#7C3AED", "#F5F3FF", 0.615),
    ("批量状态机应用\n(BatchingFSM)", "单外层 SQLite WAL 事务\nSAVEPOINT 独立回滚隔离\n隐式回滚自动确定性重放\n批量结果精准扇出返回", "#B45309", "#FFFBEB", 0.81),
]
for idx, (t, b, e, bg, x0) in enumerate(w_nodes):
    draw_box(ax, x0, 0.555, 0.162, 0.305, t, b, e, bg, title_size=9.1, body_size=7.9)
    if idx < len(w_nodes) - 1:
        arrow(ax, x0 + 0.167, 0.708, x0 + 0.190, 0.708, color="#059669")

# Lower Band: Read Path
band_r = FancyBboxPatch((0.015, 0.04), 0.97, 0.43, boxstyle="round,pad=0.01,rounding_size=0.02",
                        facecolor="#F8FAFC", edgecolor="#94A3B8", linewidth=1.2, linestyle='--', transform=ax.transAxes)
ax.add_patch(band_r)
ax.text(0.03, 0.435, "B. 分布式一致性读链路（Opt1 + Opt3）— 严格可线性化两阶段 ReadIndex 合并 + 暖只读连接池",
        transform=ax.transAxes, fontsize=10.2, fontweight='bold', color="#0F172A")

r_nodes = [
    ("并发一致性读\n(LINEARIZABLE /\nAUTO / STRONG)", "AUTO: 原子缓存 IsVoter\n跳过 raft.GetConfiguration\nSTRONG: Follower 跳过\n100% 冗余 SQLite 执行", "#475569", "#FFFFFF", 0.03),
    ("两阶段 ReadIndex\n(Active + Pending)", "新读严禁加入已发出 Active\n统一入队 Pending 晋升后\n采样 Term & CommitIndex\n严格可线性化证明", "#2563EB", "#EFF6FF", 0.225),
    ("共识心跳合并\n(VerifyLeader)", "1 轮法定人数心跳服务整批\n实测合并比 5.3×–6.97×\nFollower 心跳分配 -43.9%\n消除 leaderLoop 拥堵", "#7C3AED", "#F5F3FF", 0.42),
    ("无锁 FSM 追平\n(atomic fsmIdx)", "快路径: fsmIdx >= readIndex\n零锁零分配直接放行\n慢路径修复超时订阅泄漏\nfsmTarget 阻塞归零", "#0284C7", "#F0F9FF", 0.615),
    ("暖 SQLite RO 池\n(db/sources.go)", "SetMaxIdleConns 匹配上限\n移除只读 &_journal=WAL\nmax_idle_closed: 85k → 0\nOpen syscall: 94% → 0%", "#059669", "#ECFDF5", 0.81),
]
for idx, (t, b, e, bg, x0) in enumerate(r_nodes):
    draw_box(ax, x0, 0.075, 0.162, 0.315, t, b, e, bg, title_size=9.1, body_size=7.9)
    if idx < len(r_nodes) - 1:
        arrow(ax, x0 + 0.167, 0.232, x0 + 0.190, 0.232, color="#2563EB")

p0b = os.path.join(CHARTS, "fig0b_distributed_arch.png")
fig.savefig(p0b, bbox_inches='tight', facecolor='white')
plt.close(fig)
print("Saved:", p0b)
