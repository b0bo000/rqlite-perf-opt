import os
import shutil
import subprocess
from PIL import Image, ImageChops

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
ARTIFACT_DIR = r"C:\Users\10443\.gemini\antigravity\brain\a8cd5fe8-1f5c-4c1b-b2a0-bd97f8f70474"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
os.makedirs(CHARTS, exist_ok=True)

COMMON_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: #FFFFFF;
  font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
  color: #0F172A;
  -webkit-font-smoothing: antialiased;
}
.canvas {
  width: 1280px;
  padding: 22px 26px 24px 26px;
  background: #FFFFFF;
}
.num {
  font-family: "Times New Roman", "Segoe UI", Georgia, serif;
  font-variant-numeric: tabular-nums;
}
.mono {
  font-family: "Consolas", "Courier New", monospace;
}
.header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 2px solid #004EA2;
  padding-bottom: 10px;
  margin-bottom: 18px;
}
.header-title {
  font-size: 20px;
  font-weight: 700;
  color: #0F2540;
  letter-spacing: 0.3px;
}
.header-badge {
  font-size: 11.5px;
  font-weight: 700;
  color: #004EA2;
  background: #EBF3FB;
  border: 1px solid #BFDBFE;
  padding: 4px 12px;
  border-radius: 999px;
}
"""

def render_html_to_png(name, html, width=1300, height=900):
    tmp_html = os.path.join(BASE, "scripts", f"_tmp_{name}.html")
    out_png = os.path.join(CHARTS, name)
    with open(tmp_html, "w", encoding="utf-8") as f:
        f.write(html)
    url = "file:///" + tmp_html.replace("\\", "/")
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--force-device-scale-factor=3",
        f"--window-size={width},{height}",
        f"--screenshot={out_png}",
        url,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Trim extra whitespace cleanly while preserving uniform crisp margin
    im = Image.open(out_png).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, bg)
    bbox = diff.getbbox()
    if bbox:
        pad = 24
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(im.size[0], bbox[2] + pad)
        y1 = min(im.size[1], bbox[3] + pad)
        im = im.crop((x0, y0, x1, y1))
    im.save(out_png, dpi=(300, 300))
    os.remove(tmp_html)
    shutil.copy2(out_png, os.path.join(ARTIFACT_DIR, name))
    print(f"Rendered {name}: {im.size} @300dpi")

# ==============================================================================
# FIG 0A: Solo-Led 4-Expert Collaborative Engineering Methodology
# ==============================================================================
html_0a = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
{COMMON_CSS}
.lead-banner {{
  background: linear-gradient(90deg, #004EA2 0%, #0E62BD 55%, #0284C7 100%);
  color: #FFFFFF;
  border-radius: 12px;
  padding: 13px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 6px 18px rgba(0, 78, 162, 0.16);
  margin-bottom: 18px;
}}
.lead-left {{ font-size: 15px; font-weight: 700; }}
.lead-sub {{ font-size: 12px; opacity: 0.92; margin-top: 2px; }}
.lead-pills {{ display: flex; gap: 8px; }}
.lead-pill {{
  background: rgba(255,255,255,0.16);
  border: 1px solid rgba(255,255,255,0.32);
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
}}
.experts-grid {{
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-bottom: 14px;
}}
.ecard {{
  border-radius: 12px;
  padding: 14px 15px;
  border: 1.5px solid #E2E8F0;
  background: #FFFFFF;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
  position: relative;
  overflow: hidden;
}}
.ecard::before {{
  content: "";
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 4px;
}}
.ec1::before {{ background: #004EA2; }}
.ec2::before {{ background: #059669; }}
.ec3::before {{ background: #7C3AED; }}
.ec4::before {{ background: #D97706; }}
.ec-head {{
  display: flex; align-items: center; gap: 9px; margin-bottom: 8px;
}}
.ec-icon {{
  width: 30px; height: 30px; border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  font-weight: 800; font-size: 13px; color: #FFFFFF; flex-shrink: 0;
}}
.ec1 .ec-icon {{ background: #004EA2; }}
.ec2 .ec-icon {{ background: #059669; }}
.ec3 .ec-icon {{ background: #7C3AED; }}
.ec4 .ec-icon {{ background: #D97706; }}
.ec-title {{ font-size: 13.5px; font-weight: 700; color: #0F2540; line-height: 1.25; }}
.ec-role {{ font-size: 10.5px; color: #64748B; font-family: "Consolas", monospace; }}
.ec-list {{ list-style: none; font-size: 11.8px; color: #334155; line-height: 1.58; }}
.ec-list li {{ padding-left: 12px; position: relative; }}
.ec-list li::before {{
  content: "▸"; position: absolute; left: 0; color: #94A3B8; font-size: 10px;
}}
.connector-wrap {{
  height: 36px; margin: -4px 0 4px 0;
}}
.pipeline {{
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
  align-items: stretch;
}}
.pstep {{
  border-radius: 10px;
  padding: 12px 13px;
  border: 1.5px solid #CBD5E1;
  background: #F8FAFC;
  position: relative;
}}
.ps-tag {{
  display: inline-block;
  font-size: 10px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  margin-bottom: 6px;
}}
.ps1 {{ border-color: #94A3B8; background: #F8FAFC; }}
.ps1 .ps-tag {{ background: #E2E8F0; color: #334155; }}
.ps2 {{ border-color: #A78BFA; background: #FAF5FF; }}
.ps2 .ps-tag {{ background: #EDE9FE; color: #6D28D9; }}
.ps3 {{ border-color: #FBBF24; background: #FFFBEB; }}
.ps3 .ps-tag {{ background: #FEF3C7; color: #B45309; }}
.ps4 {{ border-color: #34D399; background: #ECFDF5; }}
.ps4 .ps-tag {{ background: #D1FAE5; color: #047857; }}
.ps5 {{ border-color: #38BDF8; background: #F0F9FF; }}
.ps5 .ps-tag {{ background: #E0F2FE; color: #0369A1; }}
.ps-title {{ font-size: 13px; font-weight: 700; color: #0F172A; margin-bottom: 5px; }}
.ps-desc {{ font-size: 11.2px; color: #475569; line-height: 1.48; }}
.ps-arrow {{
  position: absolute; right: -11px; top: 50%; transform: translateY(-50%);
  width: 14px; height: 14px; z-index: 3;
}}
</style></head><body><div class="canvas">
  <div class="header-bar">
    <div class="header-title">四维专家角色协同性能优化工程闭环架构（rqlite v10.10.2）</div>
    <div class="header-badge">大连理工大学 · 李从斌（独立完成）</div>
  </div>

  <div class="lead-banner">
    <div>
      <div class="lead-left">总控架构统筹：单人主导下的多领域专家角色分工与闭环验证流水线</div>
      <div class="lead-sub">所有实验均在本地真实 1 节点 / 3 节点 Raft 集群执行，严格保持 BoltDB fsync 与线性一致性语义</div>
    </div>
    <div class="lead-pills">
      <div class="lead-pill">目标：rqlite v10.10.2</div>
      <div class="lead-pill">18 场景消融</div>
      <div class="lead-pill">436 份追踪产物</div>
      <div class="lead-pill">18/18 单测 PASS</div>
    </div>
  </div>

  <div class="experts-grid">
    <div class="ecard ec1">
      <div class="ec-head">
        <div class="ec-icon">01</div>
        <div>
          <div class="ec-title">分布式内核架构专家</div>
          <div class="ec-role">dist_db_architect</div>
        </div>
      </div>
      <ul class="ec-list">
        <li>全链路审计读写/共识/转发源码</li>
        <li>定位 5 大分布式与存储引擎瓶颈</li>
        <li>形式化论证组提交与两阶段 ReadIndex 安全性</li>
      </ul>
    </div>
    <div class="ecard ec2">
      <div class="ec-head">
        <div class="ec-icon">02</div>
        <div>
          <div class="ec-title">压测与性能工程专家</div>
          <div class="ec-role">perf_bench_engineer</div>
        </div>
      </div>
      <ul class="ec-list">
        <li>构建 5,000 账户 OLTP 与 3 节点集群</li>
        <li>执行 90 轮零错误四阶段配对消融</li>
        <li>实施 Leader 强杀与跨节点一致性校验</li>
      </ul>
    </div>
    <div class="ecard ec3">
      <div class="ec-head">
        <div class="ec-icon">03</div>
        <div>
          <div class="ec-title">动态追踪与热点专家</div>
          <div class="ec-role">dynamic_tracing_specialist</div>
        </div>
      </div>
      <ul class="ec-list">
        <li>在线采集 pprof (CPU / Allocs / Goroutine)</li>
        <li>runtime/trace 四维阻塞反演 (sync/syscall/net/sched)</li>
        <li>构建优化前后热点消亡量化闭环</li>
      </ul>
    </div>
    <div class="ecard ec4">
      <div class="ec-head">
        <div class="ec-icon">04</div>
        <div>
          <div class="ec-title">源码优化与验证专家</div>
          <div class="ec-role">opt_dev_verifier</div>
        </div>
      </div>
      <ul class="ec-list">
        <li>4 阶段递增源码实现 (+2,376/-180 LOC)</li>
        <li>18 个官方与新增 Go 测试包全通过</li>
        <li>归档 5 份标准补丁与 4 个里程碑程序</li>
      </ul>
    </div>
  </div>

  <div class="connector-wrap">
    <svg width="1228" height="36" viewBox="0 0 1228 36">
      <defs>
        <marker id="arB" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#004EA2"/></marker>
        <marker id="arG" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#059669"/></marker>
        <marker id="arP" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#7C3AED"/></marker>
        <marker id="arO" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9 Z" fill="#D97706"/></marker>
      </defs>
      <path d="M150,2 C150,22 614,14 614,32" fill="none" stroke="#004EA2" stroke-width="1.8" stroke-dasharray="4,3" marker-end="url(#arB)"/>
      <path d="M460,2 C460,20 118,16 118,32" fill="none" stroke="#059669" stroke-width="1.8" marker-end="url(#arG)"/>
      <path d="M460,2 C460,22 862,14 862,32" fill="none" stroke="#059669" stroke-width="1.8" marker-end="url(#arG)"/>
      <path d="M770,2 C770,20 366,14 366,32" fill="none" stroke="#7C3AED" stroke-width="1.8" marker-end="url(#arP)"/>
      <path d="M770,2 C770,20 1110,14 1110,32" fill="none" stroke="#7C3AED" stroke-width="1.8" marker-end="url(#arP)"/>
      <path d="M1080,2 C1080,22 614,14 614,32" fill="none" stroke="#D97706" stroke-width="1.8" marker-end="url(#arO)"/>
    </svg>
  </div>

  <div class="pipeline">
    <div class="pstep ps1">
      <div class="ps-tag">STEP 1 · 及格标准</div>
      <div class="ps-title">基线压测建障</div>
      <div class="ps-desc">生成 OLTP 负载运行 18 场景基准，定位写坍塌、混合读 345× 阻塞与连接池抖动</div>
      <svg class="ps-arrow" viewBox="0 0 14 14"><path d="M2,2 L12,7 L2,12 Z" fill="#64748B"/></svg>
    </div>
    <div class="pstep ps2">
      <div class="ps-tag">STEP 2 · 良好标准</div>
      <div class="ps-title">动态追踪定因</div>
      <div class="ps-desc">锁定 SQLite Open 占 94.0% syscall、BoltDB 占 98.6% 墙钟及 pool watcher 抖动</div>
      <svg class="ps-arrow" viewBox="0 0 14 14"><path d="M2,2 L12,7 L2,12 Z" fill="#64748B"/></svg>
    </div>
    <div class="pstep ps3">
      <div class="ps-tag">STEP 3 · 优秀核心</div>
      <div class="ps-title">四阶段内核改造</div>
      <div class="ps-desc">RO 池修复 → Raft 同步写组提交 → 两阶段 ReadIndex 合并 → LIFO 转发池重写</div>
      <svg class="ps-arrow" viewBox="0 0 14 14"><path d="M2,2 L12,7 L2,12 Z" fill="#64748B"/></svg>
    </div>
    <div class="pstep ps4">
      <div class="ps-tag">STEP 4 · 实证加速</div>
      <div class="ps-title">消融与强杀容灾</div>
      <div class="ps-desc">写最高 <b>7.76×</b>、线性读 <b>5.01×</b>、混合 P50 降 <b>442×</b>；强杀 Leader 0 丢失</div>
      <svg class="ps-arrow" viewBox="0 0 14 14"><path d="M2,2 L12,7 L2,12 Z" fill="#64748B"/></svg>
    </div>
    <div class="pstep ps5">
      <div class="ps-tag">STEP 5 · 闭环复验</div>
      <div class="ps-title">二次追踪闭环</div>
      <div class="ps-desc">证实核心热点归零（RO 关闭 37.6k→0），并定位 5 项下一代残余优化热点</div>
    </div>
  </div>
</div></body></html>"""

# ==============================================================================
# FIG 0B: Optimized Distributed Write & Linearizable Read Architecture
# ==============================================================================
html_0b = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
{COMMON_CSS}
.lane {{
  border-radius: 12px;
  padding: 14px 16px 16px 16px;
  margin-bottom: 14px;
  border: 1.5px solid #CBD5E1;
}}
.lane-w {{ background: linear-gradient(180deg, #F8FAFC 0%, #F0FDF4 100%); border-color: #86EFAC; }}
.lane-r {{ background: linear-gradient(180deg, #F8FAFC 0%, #EFF6FF 100%); border-color: #93C5FD; }}
.lane-head {{
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 12px;
}}
.lane-title {{ font-size: 14px; font-weight: 700; color: #0F2540; }}
.lane-pill-w {{ background: #D1FAE5; color: #065F46; font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 999px; }}
.lane-pill-r {{ background: #DBEAFE; color: #1E40AF; font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 999px; }}
.flow {{
  display: flex; align-items: stretch; gap: 0;
}}
.node {{
  flex: 1;
  background: #FFFFFF;
  border-radius: 10px;
  padding: 11px 12px;
  border: 1.5px solid #CBD5E1;
  box-shadow: 0 3px 10px rgba(15,23,42,0.05);
  display: flex; flex-direction: column; justify-content: space-between;
}}
.n-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }}
.n-badge {{
  font-size: 9.5px; font-weight: 700; padding: 1.5px 6px; border-radius: 4px; color: #FFFFFF;
}}
.n-title {{ font-size: 12.8px; font-weight: 700; color: #0F172A; line-height: 1.28; margin-bottom: 5px; }}
.n-file {{ font-size: 10px; font-family: "Consolas", monospace; color: #64748B; margin-bottom: 6px; }}
.n-body {{ font-size: 11px; color: #334155; line-height: 1.50; }}
.n-metric {{
  margin-top: 7px; padding-top: 5px; border-top: 1px dashed #E2E8F0;
  font-size: 10.8px; font-weight: 700;
}}
.arr {{
  width: 24px; display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}}
.safety-bar {{
  background: #0F2540;
  color: #F8FAFC;
  border-radius: 10px;
  padding: 10px 18px;
  display: flex; align-items: center; justify-content: space-between;
  font-size: 11.5px;
}}
.safety-bar b {{ color: #34D399; }}
</style></head><body><div class="canvas">
  <div class="header-bar">
    <div class="header-title">优化后 rqlite v10.10.2 分布式同步写入与两阶段线性一致读内核架构（Opt-Full）</div>
    <div class="header-badge">4 阶段源码协同 · 25 文件 +2,376/-180 LOC</div>
  </div>

  <!-- WRITE LANE -->
  <div class="lane lane-w">
    <div class="lane-head">
      <div class="lane-title">A. 分布式同步写入关键路径（Opt1 + Opt2 + Opt4）</div>
      <div class="lane-pill-w">最高提速 7.76× · P99 降 88.3% · BoltDB 写次数降 12.61×</div>
    </div>
    <div class="flow">
      <div class="node" style="border-color:#0284C7;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#0284C7;">Stage 4</span></div>
          <div class="n-title">客户端 / Follower 零抖动转发</div>
          <div class="n-file">tcp/pool/channel.go · cluster/</div>
          <div class="n-body">• LIFO 空闲栈 + 20ms 延迟 watcher<br>• maxPool: 64 → 256，单次 Write 合并帧<br>• 精确 io.ReadFull 替代 io.ReadAll</div>
        </div>
        <div class="n-metric" style="color:#0369A1;">activate 同步阻塞 -25.9×</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#059669" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#059669;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#059669;">Stage 2</span></div>
          <div class="n-title">自适应同步写合并器</div>
          <div class="n-file">store/write_coalescer.go</div>
          <div class="n-body">• 空闲(C=1): 0ms 直发不攒批<br>• 繁忙(C>1): 合并 ≤128 reqs / 512 KiB<br>• 打包 EXECUTE_BATCH + 预过滤 cancel</div>
        </div>
        <div class="n-metric" style="color:#047857;">实测均值 15.96 reqs / 批</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#059669" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#004EA2;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#004EA2;">Stage 2+4</span></div>
          <div class="n-title">Raft 批量复制与压缩</div>
          <div class="n-file">store/store.go · command/marshal.go</div>
          <div class="n-body">• BatchApplyCh = true (128 槽)<br>• 修复累积阈值 + klauspost/gzip<br>• AppendEntries 跨 RTT 释放 aeMu</div>
        </div>
        <div class="n-metric" style="color:#004EA2;">ApplyLog 反压 30s → 0s</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#059669" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#7C3AED;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#7C3AED;">Stage 1</span></div>
          <div class="n-title">BoltDB 多数派落盘</div>
          <div class="n-file">store/log/log.go (bbolt)</div>
          <div class="n-body">• 保持 NoSync = false 强持久<br>• NoFreelistSync + FreelistMapType<br>• raftLogCacheSize: 512 → 4096</div>
        </div>
        <div class="n-metric" style="color:#6D28D9;">写墙钟 98.6% → 33.6%</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#059669" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#D97706;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#D97706;">Stage 2</span></div>
          <div class="n-title">批量状态机与事务隔离</div>
          <div class="n-file">store/fsm.go · db/batch.go</div>
          <div class="n-body">• 单外层 SQLite WAL 事务 + SAVEPOINT<br>• 隐式回滚自动检测并确定性重放<br>• 批末单次 Signal，结果精准扇出</div>
        </div>
        <div class="n-metric" style="color:#B45309;">3 节点比特级一致</div>
      </div>
    </div>
  </div>

  <!-- READ LANE -->
  <div class="lane lane-r">
    <div class="lane-head">
      <div class="lane-title">B. 分布式一致性读关键路径（Opt1 + Opt3）</div>
      <div class="lane-pill-r">线性一致读 5.01× · 混合 OLTP P50 降 442× · RO 连接销毁 100% 归零</div>
    </div>
    <div class="flow">
      <div class="node" style="border-color:#475569;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#475569;">Stage 3</span></div>
          <div class="n-title">多一致性级别分流优化</div>
          <div class="n-file">store/store.go · command_processor.go</div>
          <div class="n-body">• AUTO: 3 态原子 voterCache 零阻塞<br>• STRONG: pendingStrongQueries 计数<br>• Follower 状态机跳过冗余 SELECT</div>
        </div>
        <div class="n-metric" style="color:#334155;">Follower 跳过 7,360/7,360</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#004EA2" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#004EA2;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#004EA2;">Stage 3</span></div>
          <div class="n-title">两阶段 ReadIndex 合并</div>
          <div class="n-file">store/read_index.go</div>
          <div class="n-body">• Active 在途时新读严禁搭便车<br>• 统一汇聚 Pending 晋升后再采样<br>• 采样 Term &amp; CommitIndex 后验证</div>
        </div>
        <div class="n-metric" style="color:#004EA2;">严格可线性化证明</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#004EA2" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#7C3AED;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#7C3AED;">Stage 3</span></div>
          <div class="n-title">共识心跳批量校验</div>
          <div class="n-file">s.raft.VerifyLeader()</div>
          <div class="n-body">• 单轮法定人数心跳服务整批读者<br>• 复核后置 CurrentTerm == term<br>• 大幅缓解 leaderLoop 与副本负载</div>
        </div>
        <div class="n-metric" style="color:#6D28D9;">合并比 6.97× · 副本分配 -43.9%</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#004EA2" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#0284C7;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#0284C7;">Stage 3</span></div>
          <div class="n-title">无锁 FSM 追平快路径</div>
          <div class="n-file">store/store.go:waitForLinearizableRead</div>
          <div class="n-body">• atomic fsmIdx >= readIndex 直接放行<br>• 跳过 fsmTarget 独占锁与 chan 分配<br>• 慢路径超时调用 Unsubscribe 防泄漏</div>
        </div>
        <div class="n-metric" style="color:#0369A1;">fsmTarget 阻塞 46.7s → 0s</div>
      </div>
      <div class="arr"><svg width="20" height="20" viewBox="0 0 20 20"><path d="M2,10 L15,10 M11,5 L17,10 L11,15" fill="none" stroke="#004EA2" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>

      <div class="node" style="border-color:#059669;">
        <div>
          <div class="n-top"><span class="n-badge" style="background:#059669;">Stage 1</span></div>
          <div class="n-title">常驻暖 SQLite RO 池</div>
          <div class="n-file">db/sources.go · db/state.go</div>
          <div class="n-body">• SetMaxIdleConns 匹配上限 (64–256)<br>• 移除只读 DSN 冗余 &amp;_journal=WAL<br>• 零写锁争抢直接并发执行 SELECT</div>
        </div>
        <div class="n-metric" style="color:#047857;">Open syscall 94.0% → 0.0%</div>
      </div>
    </div>
  </div>

  <div class="safety-bar">
    <span><b>不可妥协的四大安全红线：</b></span>
    <span>① BoltDB 强制 fsync (NoSync=false)</span>
    <span>② 严格可线性化 (严禁弱化一致级别)</span>
    <span>③ SQLite SAVEPOINT / CDC 确定性隔离</span>
    <span>④ 写 RPC retries=0 无重复提交</span>
  </div>
</div></body></html>"""

# ==============================================================================
# FIG 5: Distributed Internal Telemetry & Coalescing Scorecard
# ==============================================================================
html_5 = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
{COMMON_CSS}
.grid2 {{ display: grid; grid-template-columns: 1.12fr 0.88fr; gap: 22px; align-items: stretch; }}
.panel {{
  border: 1.5px solid #E2E8F0; border-radius: 12px; padding: 16px 18px;
  background: #FFFFFF; box-shadow: 0 3px 12px rgba(15,23,42,0.04);
}}
.p-title {{ font-size: 14px; font-weight: 700; color: #0F2540; margin-bottom: 12px; }}
.kpis {{ display: flex; flex-direction: column; gap: 11px; }}
.kpi {{
  border-radius: 10px; padding: 11px 14px; border: 1.5px solid #E2E8F0;
  border-left-width: 5px;
}}
.kpi-top {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; }}
.kpi-name {{ font-size: 13px; font-weight: 700; color: #0F172A; }}
.kpi-val {{ font-size: 15.5px; font-weight: 800; font-family: "Times New Roman", "Microsoft YaHei", serif; }}
.kpi-sub {{ font-size: 11.2px; color: #475569; margin-bottom: 6px; }}
.bar-bg {{ height: 6px; background: #E2E8F0; border-radius: 999px; overflow: hidden; }}
.bar-fg {{ height: 100%; border-radius: 999px; }}
</style></head><body><div class="canvas">
  <div class="header-bar">
    <div class="header-title">分布式引擎内部遥测全景（/status &amp; /debug/vars）：落盘效率与共识合并比</div>
    <div class="header-badge">Opt-Full 全套 18 场景实测遥测</div>
  </div>
  <div class="grid2">
    <div class="panel">
      <div class="p-title">A. 全套基准 3 节点一致提交行数 vs Leader BoltDB 磁盘写入总耗时</div>
      <svg width="625" height="330" viewBox="0 0 625 330">
        <!-- Gridlines -->
        <g stroke="#E2E8F0" stroke-dasharray="4,3" stroke-width="1">
          <line x1="56" y1="270" x2="572" y2="270"/>
          <line x1="56" y1="220" x2="572" y2="220"/>
          <line x1="56" y1="170" x2="572" y2="170"/>
          <line x1="56" y1="120" x2="572" y2="120"/>
          <line x1="56" y1="70"  x2="572" y2="70"/>
        </g>
        <!-- Axes -->
        <line x1="56" y1="50" x2="56" y2="270" stroke="#94A3B8" stroke-width="1.2"/>
        <line x1="572" y1="50" x2="572" y2="270" stroke="#94A3B8" stroke-width="1.2"/>
        <line x1="56" y1="270" x2="572" y2="270" stroke="#64748B" stroke-width="1.4"/>
        <!-- Left Y labels (Rows: 0..22k -> y: 270..50, 10px per 1k) -->
        <g font-size="11" fill="#047857" text-anchor="end" font-family="Times New Roman, serif">
          <text x="48" y="274">0</text>
          <text x="48" y="224">5k</text>
          <text x="48" y="174">10k</text>
          <text x="48" y="124">15k</text>
          <text x="48" y="74">20k</text>
        </g>
        <text x="16" y="160" font-size="11.5" font-weight="700" fill="#047857" transform="rotate(-90 16 160)" text-anchor="middle">一致提交总行数 (千行)</text>
        <!-- Right Y labels (Seconds: 0..88s -> y: 270..50, 2.5px per sec) -->
        <g font-size="11" fill="#B45309" text-anchor="start" font-family="Times New Roman, serif">
          <text x="580" y="274">0s</text>
          <text x="580" y="224">20s</text>
          <text x="580" y="174">40s</text>
          <text x="580" y="124">60s</text>
          <text x="580" y="74">80s</text>
        </g>
        <text x="612" y="160" font-size="11.5" font-weight="700" fill="#B45309" transform="rotate(90 612 160)" text-anchor="middle">BoltDB WriteTime (秒)</text>

        <!-- Legend -->
        <rect x="135" y="14" width="14" height="10" rx="2" fill="#059669"/>
        <text x="155" y="23" font-size="11.5" fill="#1E293B">3 节点一致提交总行数（左轴）</text>
        <rect x="340" y="14" width="14" height="10" rx="2" fill="#F59E0B"/>
        <text x="360" y="23" font-size="11.5" fill="#1E293B">Leader BoltDB 写入总耗时（右轴）</text>

        <!-- 5 Stage Groups: centers at 108, 211, 314, 417, 520 -->
        <!-- Baseline: rows 6.029k (h=60.3), time 74.07s (h=185.2) -->
        <rect x="78" y="209.7" width="28" height="60.3" rx="3" fill="#059669"/>
        <rect x="110" y="84.8" width="28" height="185.2" rx="3" fill="#F59E0B"/>
        <text x="92" y="204" font-size="11" font-weight="700" fill="#047857" text-anchor="middle" font-family="Times New Roman">6.0k</text>
        <text x="124" y="79" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle" font-family="Times New Roman">74.1s</text>
        <text x="108" y="290" font-size="11.5" font-weight="600" fill="#334155" text-anchor="middle">Baseline (t1)</text>

        <!-- Opt1: rows 7.320k (h=73.2), time 74.67s (h=186.7) -->
        <rect x="181" y="196.8" width="28" height="73.2" rx="3" fill="#059669"/>
        <rect x="213" y="83.3" width="28" height="186.7" rx="3" fill="#F59E0B"/>
        <text x="195" y="191" font-size="11" font-weight="700" fill="#047857" text-anchor="middle" font-family="Times New Roman">7.3k</text>
        <text x="227" y="78" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle" font-family="Times New Roman">74.7s</text>
        <text x="211" y="290" font-size="11.5" font-weight="600" fill="#334155" text-anchor="middle">Opt1</text>

        <!-- Opt1+2: rows 19.379k (h=193.8), time 28.30s (h=70.8) -->
        <rect x="284" y="76.2" width="28" height="193.8" rx="3" fill="#059669"/>
        <rect x="316" y="199.2" width="28" height="70.8" rx="3" fill="#F59E0B"/>
        <text x="298" y="71" font-size="11" font-weight="700" fill="#047857" text-anchor="middle" font-family="Times New Roman">19.4k</text>
        <text x="330" y="194" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle" font-family="Times New Roman">28.3s</text>
        <text x="314" y="290" font-size="11.5" font-weight="600" fill="#334155" text-anchor="middle">Opt1+2</text>

        <!-- Opt1+2+3: rows 18.339k (h=183.4), time 30.11s (h=75.3) -->
        <rect x="387" y="86.6" width="28" height="183.4" rx="3" fill="#059669"/>
        <rect x="419" y="194.7" width="28" height="75.3" rx="3" fill="#F59E0B"/>
        <text x="401" y="81" font-size="11" font-weight="700" fill="#047857" text-anchor="middle" font-family="Times New Roman">18.3k</text>
        <text x="433" y="189" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle" font-family="Times New Roman">30.1s</text>
        <text x="417" y="290" font-size="11.5" font-weight="600" fill="#334155" text-anchor="middle">Opt1+2+3</text>

        <!-- Opt-Full: rows 18.481k (h=184.8), time 29.32s (h=73.3) -->
        <rect x="490" y="85.2" width="28" height="184.8" rx="3" fill="#004EA2"/>
        <rect x="522" y="196.7" width="28" height="73.3" rx="3" fill="#F59E0B"/>
        <text x="504" y="80" font-size="11" font-weight="700" fill="#004EA2" text-anchor="middle" font-family="Times New Roman">18.5k</text>
        <text x="536" y="191" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle" font-family="Times New Roman">29.3s</text>
        <text x="520" y="290" font-size="11.5" font-weight="700" fill="#004EA2" text-anchor="middle">Opt-Full</text>

        <!-- Bottom highlight -->
        <rect x="128" y="302" width="380" height="24" rx="12" fill="#ECFDF5" stroke="#6EE7B7"/>
        <text x="318" y="318" font-size="11.2" font-weight="700" fill="#065F46" text-anchor="middle">Opt-Full 以 0.40× 磁盘写耗时完成 3.07× 有效提交（能效比提升 7.7×）</text>
      </svg>
    </div>

    <div class="panel">
      <div class="p-title">B. 分布式共识合并与冗余消除核心指标卡片（Opt-Full 实测）</div>
      <div class="kpis">
        <div class="kpi" style="border-left-color:#059669; background:#F0FDF4;">
          <div class="kpi-top">
            <span class="kpi-name">① 同步写组提交合并比</span>
            <span class="kpi-val" style="color:#047857;">15.96 reqs / Raft 批</span>
          </div>
          <div class="kpi-sub">3node_write_c32：6,273 次同步写归并为 393 条 Raft 日志，fsync 降 12.61×</div>
          <div class="bar-bg"><div class="bar-fg" style="width:92%; background:#059669;"></div></div>
        </div>

        <div class="kpi" style="border-left-color:#004EA2; background:#EFF6FF;">
          <div class="kpi-top">
            <span class="kpi-name">② 两阶段线性读共识合并比</span>
            <span class="kpi-val" style="color:#004EA2;">6.97 reads / VerifyLeader</span>
          </div>
          <div class="kpi-sub">473,444 次线性读仅触发 67,970 轮心跳，Follower 心跳分配降 43.9%</div>
          <div class="bar-bg"><div class="bar-fg" style="width:86%; background:#004EA2;"></div></div>
        </div>

        <div class="kpi" style="border-left-color:#7C3AED; background:#FAF5FF;">
          <div class="kpi-top">
            <span class="kpi-name">③ Follower STRONG 冗余读跳过</span>
            <span class="kpi-val" style="color:#6D28D9;">7,360 / 7,360 (100%)</span>
          </div>
          <div class="kpi-sub">2 个 Follower 状态机彻底免除无用 SELECT 执行（各跳过 3,680 次）</div>
          <div class="bar-bg"><div class="bar-fg" style="width:100%; background:#7C3AED;"></div></div>
        </div>

        <div class="kpi" style="border-left-color:#0284C7; background:#F0F9FF;">
          <div class="kpi-top">
            <span class="kpi-name">④ SQLite 只读连接池销毁消除</span>
            <span class="kpi-val" style="color:#0369A1;">85,066 → 0 (-100%)</span>
          </div>
          <div class="kpi-sub">SetMaxIdleConns + 移除只读 _journal=WAL，彻底消灭连接重建雪崩</div>
          <div class="bar-bg"><div class="bar-fg" style="width:100%; background:#0284C7;"></div></div>
        </div>
      </div>
    </div>
  </div>
</div></body></html>"""

# ==============================================================================
# FIG 6: 3-Node Leader Hard-Crash Failover & Zero-Data-Loss Timeline
# ==============================================================================
html_6 = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
{COMMON_CSS}
.timeline {{
  display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px;
  position: relative; margin-top: 8px; margin-bottom: 16px;
}}
.tcard {{
  border-radius: 12px; padding: 13px 13px 14px 13px;
  border: 1.5px solid #CBD5E1; background: #FFFFFF;
  box-shadow: 0 4px 14px rgba(15,23,42,0.06);
  display: flex; flex-direction: column; justify-content: space-between;
  position: relative;
}}
.tstep {{
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 10.5px; font-weight: 700; padding: 2.5px 9px; border-radius: 999px;
  margin-bottom: 8px; width: fit-content;
}}
.ttitle {{ font-size: 13.5px; font-weight: 700; color: #0F2540; margin-bottom: 8px; line-height: 1.3; }}
.topo {{
  background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px;
  padding: 7px 6px; display: flex; justify-content: space-around; align-items: center;
  margin-bottom: 9px;
}}
.nd {{
  display: flex; flex-direction: column; align-items: center; gap: 2px;
  font-size: 9.5px; font-weight: 700; color: #334155;
}}
.nd-dot {{
  width: 26px; height: 26px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 10px; font-weight: 800; color: #FFFFFF;
}}
.dot-l {{ background: #004EA2; box-shadow: 0 0 0 3px #BFDBFE; }}
.dot-f {{ background: #059669; }}
.dot-x {{ background: #DC2626; opacity: 0.9; }}
.tmetrics {{ font-size: 11.2px; color: #334155; line-height: 1.58; }}
.tmetrics b {{ color: #0F172A; }}
.tfoot {{
  margin-top: 8px; padding-top: 6px; border-top: 1px dashed #E2E8F0;
  font-size: 11px; font-weight: 700; text-align: center;
}}
.tarr {{
  position: absolute; right: -14px; top: 50%; transform: translateY(-50%);
  z-index: 4;
}}
.verdict {{
  background: linear-gradient(90deg, #ECFDF5 0%, #EFF6FF 100%);
  border: 1.5px solid #10B981;
  border-radius: 10px;
  padding: 10px 16px;
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  font-size: 11.4px; color: #065F46; font-weight: 700;
}}
.v-badge {{
  background: #059669; color: #FFFFFF; padding: 4px 12px; border-radius: 999px;
  font-size: 11px; font-family: "Consolas", monospace; white-space: nowrap; flex-shrink: 0;
}}
</style></head><body><div class="canvas">
  <div class="header-bar">
    <div class="header-title">3 节点 Raft 集群 Leader 硬崩溃故障转移与零数据丢失持久性实证时间线</div>
    <div class="header-badge">rqlited-opt-full.exe · failover_verification.json</div>
  </div>

  <div class="timeline">
    <!-- Phase 1 -->
    <div class="tcard" style="border-top:4px solid #059669;">
      <div>
        <div class="tstep" style="background:#D1FAE5; color:#065F46;">STAGE 1 · 稳态组提交</div>
        <div class="ttitle">3 节点并发写组提交</div>
        <div class="topo">
          <div class="nd"><div class="nd-dot dot-l">L</div>node1</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node2</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node3</div>
        </div>
        <div class="tmetrics">
          • 吞吐: <b>774.40 QPS</b> (C=32)<br>
          • 组提交: <b>296 批 / 4,556 请求</b><br>
          • 合并比: <b>15.4 reqs / 批</b><br>
          • 已确认提交: <b>4,545 行</b>
        </div>
      </div>
      <div class="tfoot" style="color:#047857;">commit_index = 299 · 0 错误</div>
      <svg class="tarr" width="16" height="16" viewBox="0 0 16 16"><path d="M2,2 L14,8 L2,14 Z" fill="#64748B"/></svg>
    </div>

    <!-- Phase 2 -->
    <div class="tcard" style="border-top:4px solid #DC2626;">
      <div>
        <div class="tstep" style="background:#FEE2E2; color:#991B1B;">STAGE 2 · 硬崩溃注入</div>
        <div class="ttitle">强杀 Leader 模拟断电</div>
        <div class="topo">
          <div class="nd"><div class="nd-dot dot-x">✕</div>node1</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node2</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node3</div>
        </div>
        <div class="tmetrics">
          • 动作: <span class="mono">Stop-Process -Force</span><br>
          • 无优雅关停、模拟突然宕机<br>
          • 剩余 2 节点触发 Raft 重选<br>
          • 选主耗时: <b>2,311.2 ms</b>
        </div>
      </div>
      <div class="tfoot" style="color:#B91C1C;">node2 自动当选新 Leader</div>
      <svg class="tarr" width="16" height="16" viewBox="0 0 16 16"><path d="M2,2 L14,8 L2,14 Z" fill="#64748B"/></svg>
    </div>

    <!-- Phase 3 -->
    <div class="tcard" style="border-top:4px solid #004EA2;">
      <div>
        <div class="tstep" style="background:#DBEAFE; color:#1E40AF;">STAGE 3 · 持久性核验</div>
        <div class="ttitle">新主零数据丢失校验</div>
        <div class="topo">
          <div class="nd"><div class="nd-dot dot-x">✕</div>node1</div>
          <div class="nd"><div class="nd-dot dot-l">L</div>node2</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node3</div>
        </div>
        <div class="tmetrics">
          • 线性一致读核验新主 node2<br>
          • ledger_events: <b>4,545 / 4,545</b><br>
          • delta_sum: <b>14,060</b>（完全一致）<br>
          • 已提交丢失数: <b style="color:#047857;">0 条!</b>
        </div>
      </div>
      <div class="tfoot" style="color:#004EA2;">zero_lost_writes = True</div>
      <svg class="tarr" width="16" height="16" viewBox="0 0 16 16"><path d="M2,2 L14,8 L2,14 Z" fill="#64748B"/></svg>
    </div>

    <!-- Phase 4 -->
    <div class="tcard" style="border-top:4px solid #7C3AED;">
      <div>
        <div class="tstep" style="background:#EDE9FE; color:#5B21B6;">STAGE 4 · 降级持续写入</div>
        <div class="ttitle">2 节点法定人数续写</div>
        <div class="topo">
          <div class="nd"><div class="nd-dot dot-x">✕</div>node1</div>
          <div class="nd"><div class="nd-dot dot-l">L</div>node2</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node3</div>
        </div>
        <div class="tmetrics">
          • 降级集群持续并发写 (C=16)<br>
          • 吞吐: <b>293.33 QPS</b>（P50 54.5ms）<br>
          • 新增提交: <b>+1,216 行</b><br>
          • 累计行数: <b>5,761 行</b> (0 错误)
        </div>
      </div>
      <div class="tfoot" style="color:#6D28D9;">高可用多数派不中断服务</div>
      <svg class="tarr" width="16" height="16" viewBox="0 0 16 16"><path d="M2,2 L14,8 L2,14 Z" fill="#64748B"/></svg>
    </div>

    <!-- Phase 5 -->
    <div class="tcard" style="border-top:4px solid #0284C7;">
      <div>
        <div class="tstep" style="background:#E0F2FE; color:#075985;">STAGE 5 · 故障节点恢复</div>
        <div class="ttitle">旧主重启追平收敛</div>
        <div class="topo">
          <div class="nd"><div class="nd-dot dot-f">F</div>node1</div>
          <div class="nd"><div class="nd-dot dot-l">L</div>node2</div>
          <div class="nd"><div class="nd-dot dot-f">F</div>node3</div>
        </div>
        <div class="tmetrics">
          • node1 重启 <b>1,029.1 ms</b> 就绪<br>
          • 3 节点 ?level=none 本地校验:<br>
          • <b>5,761 行</b>, delta_sum = <b>230</b><br>
          • index = <b>453 / 453 / 453</b>
        </div>
      </div>
      <div class="tfoot" style="color:#0369A1;">3 节点 SQLite 比特级一致</div>
    </div>
  </div>

  <div class="verdict">
    <span>实证结论：并发 Raft 同步写组提交（COMMAND_TYPE_EXECUTE_BATCH）与 BoltDB NoFreelistSync 在 Leader 突然硬崩溃场景下 100% 保持强持久性与三节点状态机确定性收敛</span>
    <span class="v-badge">PASSED = True · 0 LOST WRITES</span>
  </div>
</div></body></html>"""

render_html_to_png("fig0a_multi_expert_workflow.png", html_0a, width=1320, height=720)
render_html_to_png("fig0b_distributed_arch.png", html_0b, width=1320, height=780)
render_html_to_png("fig5_distributed_efficiency_metrics.png", html_5, width=1320, height=620)
render_html_to_png("fig6_failover_durability_timeline.png", html_6, width=1320, height=580)
print("ALL 4 VECTOR HTML/SVG DIAGRAMS RENDERED @300 DPI!")
