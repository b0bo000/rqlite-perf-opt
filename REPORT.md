# 分布式数据库 rqlite 的性能瓶颈分析与优化

- **学校 / 学院**：大连理工大学 软件学院
- **课程名称**：分布式数据库
- **姓名 / 学号**：李从斌 / 22517079（独立完成）
- **实验对象**：`rqlite v10.10.2`（3 节点 Raft 集群）
- **正式报告**：[Word 版](./大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx) | [PDF 版](./大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.pdf)

---

## 摘要

本实验选取开源分布式关系型数据库 `rqlite v10.10.2` 作为研究对象，在本地搭建 1 节点与 3 节点 Raft 集群，围绕“基准压测发现瓶颈、动态追踪定位热点、源码改造优化性能、对比与容灾验证”的思路开展分布式性能优化实践。通过自研 OLTP 压测工具与 Go `pprof`/`runtime/trace` 在线剖析，定位出 SQLite 只读连接池配置缺陷、逐条 Raft 写导致的 BoltDB 频繁落盘、`VerifyLeader` 心跳未合并及集群连接池 watcher 协程开销等四类根因。在不关闭 Raft 日志 `fsync`（`NoSync=false`）且不降低一致性级别的前提下，分四个阶段修改 25 个源码文件（18 个受影响包单元测试全部通过），实测 3 节点高并发写提升 **7.76×**（P99 降 88.3%）、线性一致读提升 **5.01×**、混合负载下线性一致读 P50 从 `221.14 ms` 降至 `0.50 ms`、Follower 转发写提升 **3.28×**，强杀 Leader 容灾测试 0 条数据丢失。

---

## 1. 实验背景与环境搭建

本次实践选择 `rqlite v10.10.2`（Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + bbolt v1.5.1）。实验在本地 Windows 11 物理机（Intel i7-13700KF、15.8 GB RAM、NVMe SSD）完成，本地 3 节点组网（HTTP `14001/14003/14005`、Raft `14002/14004/14006`），完整保留默认磁盘 WAL 与 BoltDB 强制 `fsync`。

使用 Go 编写压测程序 `bench/rqlite_bench.go`，预置 `accounts`（5,000 行）与 `ledger_events`（并发流水写入）两张表，共 18 个测试场景，每次压测后直接对 3 个节点执行 `?level=none` 本地副本校验。

## 2. 基准测试与性能瓶颈发现

基线版本运行 18 个场景后（副本一致性 100% 通过），暴露出四类主要问题：
1. **高并发写入吞吐停滞**：3 节点同步写并发从 8 升至 64 时吞吐停在 `38–50 QPS`（C=64 P99 达 `3.75 s`），而客户端 10 条语句打包写入吞吐立刻提升 4 倍以上，说明服务端缺少跨并发请求的写组提交；
2. **混合 OLTP 读请求被写严重拖慢**：纯线性一致读 P50 仅 `0.50 ms`，混入 30% 写入后 P50 暴涨至 `221.14 ms`（P99 `599.27 ms`），拖垮整体吞吐至 `161.6 QPS`；
3. **高并发读连接池异常抖动**：线性一致读 C=8 后不再扩展（停在 `8.1k–8.3k QPS`），`/status` 显示只读连接池 `max_idle_closed` 单轮高达 `85,066` 次；
4. **Follower 转发写与 Strong 读开销偏高**：Follower 转发写损耗明显，`STRONG` 读仅约 `325 QPS`。

## 3. 动态追踪与源码级热点定位

使用 `bench/run_trace.ps1` 对运行中的 3 节点集群采集在线 `pprof`（CPU、增量 Allocs、Goroutine）及 `runtime/trace`（反演 `sync`/`syscall`/`net`/`sched` 四类阻塞）。采集过程中发现基线 `http/service.go` 漏注册 `/debug/pprof/trace`（返回 404），基线先用 `-trace-profile` 落盘，优化第一阶段顺手补齐该路由。

| 测试负载 | 动态追踪关键数据（基线） | 定位到的源码根因 |
| :--- | :--- | :--- |
| 线性一致读 (C=32) | `SQLiteDriver.Open+Close` 占 CPU 87.1%、syscall 阻塞 94.0%（真实查询仅 2.2%）；14s 关闭 37,598 连接；14 万次 `VerifyLeader` 占调度 31.5% | `db/sources.go` 漏设 `SetMaxIdleConns`（退化为 2）；`db/state.go` 只读 DSN 多拼 `&_journal=WAL`；`store/store.go` 未合并 `VerifyLeader` |
| 并发同步写 (C=32) | Leader/Follower BoltDB 写占墙钟 98.6% / 98.5%；单提交触发 3.69 次 BoltDB 写；syscall 平分 SQLite 单条事务（49.1%）与 BoltDB 刷盘（48.9%） | `Store.Execute` 逐条 `raft.Apply`；未开 `BatchApplyCh`；未实现 `BatchingFSM`；BoltDB 默认同步 freelist |
| 混合 OLTP (C=32) | `VerifyLeader` 阻塞 24.8s；`fsmTarget.Subscribe` 阻塞 46.7s（65.3%）；读唤醒后撞上只读建连争锁（syscall 78.4%） | 单条写堵死 `leaderLoop` 与 FSM，快路径未先原子检查 `fsmIdx`，叠加只读池抖动 |
| Follower 转发写 (C=32) | `Proxy.Execute` 中 99.8% 同步阻塞位于 `tcp/pool.(*idleConn).activate`；`SetReadDeadline` 占调度 16.8% | `tcp/pool/channel.go` 每次归还启 watch 协程、取出即打断并阻塞等待；转发每帧 2 次 Write 且用 `io.ReadAll` |

## 4. 性能优化方案设计与实现

![优化后的 rqlite 3 节点 Raft 集群读写架构示意图](./charts/simple_fig1_arch.png)

1. **第一阶段（`patches/01_storage_ro_pool.patch`）**：在 `db/sources.go` 显式配置 `SetMaxIdleConns`（默认 64，保留 30s 空闲回收）；在 `db/state.go` 移除只读 DSN 冗余 `&_journal=WAL`；为 BoltDB 启用 `FreelistMapType` 与 `NoFreelistSync`（保持 `NoSync=false`）、`raftLogCacheSize` 扩至 4096；在 `http/service.go` 补齐 `/debug/pprof/trace`。
2. **第二阶段（`patches/02_raft_group_commit.patch`）**：开启 `BatchApplyCh=true` 与 `MaxAppendEntries=128`；实现自适应同步写合并器（`store/write_coalescer.go`、`COMMAND_TYPE_EXECUTE_BATCH`），空闲时零等待直发，并发繁忙时自动合并为单条 Raft 日志并精准返回每条结果；实现 `raft.BatchingFSM`（`store/fsm.go`、`db/batch.go`），在单外层 SQLite WAL 事务内以 `SAVEPOINT` 隔离 `Transaction=true` 请求，并对显式事务/控制语句与隐式回滚执行确定性回退重放。
3. **第三阶段（`patches/03_linearizable_read_coalesce.patch`）**：在 `store/read_index.go` 实现“Active + Pending 两阶段 ReadIndex 合并器”，禁止新读搭便车复用已在途心跳，等全体入队后统一采样 `CurrentTerm` 与 `CommitIndex` 并发起单次 `VerifyLeader`，严格保证线性一致性；增加无锁原子 `fsmIdx >= readIndex` 快路径并修复慢路径 `Unsubscribe` 泄漏；用原子 `voterCache` 消除 AUTO 读查配置阻塞，并让 Follower 跳过冗余 `STRONG` 只读 SQLite 执行。
4. **第四阶段（`patches/04_cluster_rpc_and_marshal.patch`）**：重写 `tcp/pool/channel.go` 为 LIFO 栈 + 20 ms 延迟 watcher 扫描器（热连接单次借还 162.5 ns，16/16 官方测试全过）；转发连接池扩至 256，合并单次写帧并以 `io.ReadFull` 替换 `io.ReadAll`；修复 `command/marshal.go` 累积压缩阈值并换用 `klauspost/gzip`；收窄 `store/transport.go` 锁区间。

## 5. 实验结果与验证分析

全部 18 个受影响 Go 包单元测试 100% 通过。同时间窗口内背靠背跑完 90 轮消融压测（0 错误、100% 三节点副本强一致）：

| 3 节点测试场景 | Baseline | Stage 1 | Stage 1+2 | Stage 1+2+3 | Opt-Full | 总加速比 | P99 变化 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 同步写 (C=1) | 38.5 | 51.8 | 45.1 | 43.6 | 47.0 | 1.22× | 65.2 → 53.7 |
| 同步写 (C=32) | 37.8 | 60.0 | 264.0 | 228.0 | 219.9 | **5.82×** | 1504.9 → 469.4 |
| 同步写 (C=64) | 45.4 | 62.4 | 352.0 | 351.9 | **352.0** | **7.76×** | 3748.9 → 440.1 |
| Follower 转发写 (C=32) | 53.6 | 67.5 | 192.0 | 144.0 | **175.9** | **3.28×** | 897.7 → 289.5 |
| 弱一致读 (C=32) | 11,018 | 46,693 | 51,661 | 47,041 | **46,782** | **4.25×** | 15.6 → 4.0 |
| 线性一致读 (C=64) | 8,097 | 38,975 | 45,693 | 43,788 | **40,553** | **5.01×** | 34.0 → 6.6 |
| 混合 OLTP (C=32) | 161.6 | 230.3 | 628.4 | 506.0 | **513.5** | **3.18×** | 线性读 P50: 221 → 0.5 |

![3节点同步写并发扩展趋势与核心场景加速比汇总](./charts/simple_fig2_perf_overview.png)

![混合OLTP线性一致读延迟演进与动态追踪热点占比变化](./charts/simple_fig3_tracing_and_oltp.png)

### Leader 硬崩溃容灾校验

通过 `bench/run_failover_verify.ps1` 在 C=32 组提交（`774.4 QPS`、15.4 条/批）确认写入 `4,545` 行后强杀 Leader `node1`：剩余 2 节点于 `2.31 s` 选出 `node2` 为新主，线性一致读核验 `4,545 / 4,545` 行零丢失；2 节点继续写入 `+1,216` 行后重启 `node1`，`1.03 s` 追平就绪，三节点本地 SQLite 比特级一致收敛在 `5,761` 行（`commit_index = applied_index = 453`）。

![3节点Raft集群Leader强杀容灾与零数据丢失验证流程](./charts/simple_fig4_failover.png)

## 6. 总结与后续改进

二次动态追踪显示，后续可从三处继续深挖：① 池化批压缩的 `klauspost/flate` 编码器（目前占写路径堆分配 53.6%）；② ReadIndex 合并器用共享 `close(done)` 替代逐协程 `chansend1` 广播以消除本地高并发调度开销；③ 探索用顺序追加 WAL（`hashicorp/raft-wal`）替代 BoltDB 以将单次写从双次刷盘降为单次刷盘。
