# rqlite v10.10.2 Distributed Performance Optimization

**学校 / 学院**：大连理工大学 软件学院  
**课程名称**：分布式数据库  
**完成人**：李从斌（学号：`22517079`，独立完成）  
**目标系统**：`rqlite v10.10.2`（Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + bbolt v1.5.1）

本项目面向主流开源分布式关系型数据库 **`rqlite v10.10.2`**，在不削弱 Raft 日志落盘持久性（`NoSync=false`）与严格线性一致性的前提下，完整实施了「**负载建模与瓶颈发现 → 在线动态追踪（`pprof` + `runtime/trace`）定位热点 → 4 阶段保安全性内核优化 → 18 场景同窗口消融与 Leader 硬崩溃容灾验证 → 动态追踪前后闭环**」全链路工程研究。

---

## 核心实证成果（本地 3 节点真实 Raft 集群）

| 核心优化维度 | Baseline（同窗口配对） | Opt-Full（四阶段优化） | 实测提升 |
| :--- | ---: | ---: | ---: |
| **3 节点高并发同步写 (`c=64`)** | 45.38 QPS (P99 3,748.9 ms) | **352.00 QPS (P99 440.1 ms)** | **7.76× QPS / P99 -88.3%** |
| **3 节点线性一致读 (`c=64`)** | 8,097.00 QPS (P99 34.0 ms) | **40,553.40 QPS (P99 6.62 ms)** | **5.01× QPS / P99 -80.5%** |
| **3 节点混合 OLTP (`c=32`, 30%写/50%线性读/20%弱读)** | 161.63 QPS (线性读 P50 221.14 ms) | **513.50 QPS (线性读 P50 0.50 ms)** | **3.18× 总吞吐 / 线性读 P50 降 442×** |
| **3 节点 Follower 转发写 (`c=32`)** | 53.63 QPS (P99 897.7 ms) | **175.88 QPS (P99 289.5 ms)** | **3.28× QPS / P99 -67.7%** |
| **SQLite 只读连接池异常销毁 (`max_idle_closed`)** | 85,066 次 | **0 次** | **-100% 彻底根除** |
| **单提交 BoltDB 写次数 / `fsmTarget` 同步阻塞** | 3.694 次 / 46,694 ms | **0.293 次 / 0.0 ms** | **-12.61× / -100%** |
| **单元测试与 3 节点 Leader 硬崩溃容灾** | — | **18/18 Go 包 PASS · 0 条写入丢失** | **三节点比特级强一致** |

![rqlite 3节点性能优化概览](./charts/simple_fig2_perf_overview.png)

---

## 课程论文与实验报告

- **双栏学术论文版（6 页，中文 CS 期刊规范排版，含中英文摘要、双语图表题与 GB/T 7714 参考文献）**：
  - PDF 提交/打印版：[大连理工大学_分布式数据库课程论文_李从斌_22517079.pdf](./大连理工大学_分布式数据库课程论文_李从斌_22517079.pdf)
  - Word 可编辑版：[大连理工大学_分布式数据库课程论文_李从斌_22517079.docx](./大连理工大学_分布式数据库课程论文_李从斌_22517079.docx)
- **简洁课程实验报告版（9 页，含大工封面）**：
  - PDF 提交/打印版：[大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.pdf](./大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.pdf)
  - Word 可编辑版：[大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx](./大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx)
- **Markdown 在线阅读版**：[REPORT.md](./REPORT.md)

---

## 仓库目录结构

```text
rqlite-perf-opt/
├── 大连理工大学_分布式数据库课程论文_李从斌_22517079.pdf       # 6 页双栏学术论文排版 (PDF)
├── 大连理工大学_分布式数据库课程论文_李从斌_22517079.docx      # 6 页双栏学术论文排版 (Word)
├── 大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx  # 9 页精简课程实验报告 (Word)
├── 大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.pdf   # 9 页精简课程实验报告 (PDF)
├── REPORT.md                         # 精简 Markdown 实验报告
├── README.md                         # 项目总览与一键复现指南
├── rqlite/                           # 优化后的 rqlite v10.10.2 完整源码（25 文件，+2,376/-180 LOC）
├── patches/                          # 4 份分阶段增量补丁 + 1 份总补丁（UTF-8 LF unified diff）
│   ├── 01_storage_ro_pool.patch
│   ├── 02_raft_group_commit.patch
│   ├── 03_linearizable_read_coalesce.patch
│   ├── 04_cluster_rpc_and_marshal.patch
│   └── all_optimizations.patch
├── bench/                            # 纯 Go OLTP 压测工具、18 场景编排、在线追踪与容灾校验脚本
│   ├── rqlite_bench.go
│   ├── run_suite.ps1
│   ├── run_trace.ps1
│   └── run_failover_verify.ps1
├── results/                          # 90 轮基准 JSON/CSV、容灾校验记录与 440 份 pprof/trace 剖析产物
│   ├── ablation_summary.json / .csv
│   ├── failover_verification.json
│   └── tracing/{baseline,optimized,before_after_trace_comparison.json}
├── charts/                           # 实验架构图、容灾示意图与性能对比图
└── scripts/                          # 图表生成与 Word/PDF 报告构建脚本
    ├── generate_clean_charts.py
    ├── build_paper_docx.py
    └── build_human_dut_report.py
```

> 注：本地便携工具链（`.tools/`）、编译产出的 `.exe` 二进制（`bin/`）、压测临时数据目录（`bench/data_run/`）及 40+ MB 原始 `.trace` 二进制流已通过 `.gitignore` 排除，克隆后可直接用 Go（`CGO_ENABLED=1` + GCC）从源码一键重建。

---

## 一键复现命令（Windows PowerShell / Go 1.24+ with CGO）

### 1. 编译优化版 `rqlited` 与压测驱动 `rqlite-bench`
```powershell
$env:CGO_ENABLED = '1'
New-Item -ItemType Directory -Force -Path .\bin | Out-Null
Push-Location .\rqlite; go build -o ..\bin\rqlited-opt-full.exe .\cmd\rqlited; Pop-Location
Push-Location .\bench;  go build -o ..\bin\rqlite-bench.exe .\rqlite_bench.go; Pop-Location
```

### 2. 运行全部 18 个受影响 Go 包单元测试（含并发组提交与线性一致性专项测试）
```powershell
Push-Location .\rqlite
go test -timeout 5m ./tcp/pool/... ./cluster/... ./command/... ./store/... ./db/... ./http/...
Pop-Location
```

### 3. 运行 1 节点 + 3 节点 18 场景分布式基准压测（自动校验跨节点一致性）
```powershell
.\bench\run_suite.ps1 -Binary .\bin\rqlited-opt-full.exe -OutputJson .\results\repro_opt_full.json -Tag repro_opt -BasePort 14001
```

### 4. 运行在线动态追踪（Live `pprof` + `/debug/pprof/trace` 四维反演）与 Leader 硬崩溃容灾校验
```powershell
.\bench\run_trace.ps1           -Binary .\bin\rqlited-opt-full.exe -OutDir .\results\tracing\repro_opt -Tag repro_opt -BasePort 14001
.\bench\run_failover_verify.ps1 -Binary .\bin\rqlited-opt-full.exe -OutputJson .\results\repro_failover.json -BasePort 14001
```

### 5. 重建全套 8 张 300-DPI 图表与大工模板报告
```powershell
python .\scripts\generate_svg_diagrams.py
python .\scripts\generate_charts.py
python .\scripts\build_dut_report.py
```
