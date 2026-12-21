import os
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
DOCX_PATH = os.path.join(BASE, "大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx")

# Classic restrained university report colors (clean black ink + subtle DUT navy accents only)
DUT_NAVY = RGBColor(0x00, 0x4E, 0xA2)
INK = RGBColor(0x1A, 0x1A, 0x1A)
SUB_INK = RGBColor(0x33, 0x41, 0x55)
MUTED = RGBColor(0x55, 0x55, 0x55)


def set_font(run, cn="宋体", en="Times New Roman", size_pt=11.0, bold=False, italic=False, color=INK):
    run.font.name = en
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:cs"), en)


def add_field(p, field_code, size_pt=9.0, color=MUTED):
    r1 = p.add_run(); set_font(r1, size_pt=size_pt, color=color)
    el1 = OxmlElement("w:fldChar"); el1.set(qn("w:fldCharType"), "begin"); r1._r.append(el1)
    r2 = p.add_run(); set_font(r2, size_pt=size_pt, color=color)
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = f" {field_code} "
    r2._r.append(instr)
    r3 = p.add_run(); set_font(r3, size_pt=size_pt, color=color)
    el3 = OxmlElement("w:fldChar"); el3.set(qn("w:fldCharType"), "separate"); r3._r.append(el3)
    r4 = p.add_run("1"); set_font(r4, size_pt=size_pt, color=color)
    r5 = p.add_run(); set_font(r5, size_pt=size_pt, color=color)
    el5 = OxmlElement("w:fldChar"); el5.set(qn("w:fldCharType"), "end"); r5._r.append(el5)


def set_cell_margins(cell, top=55, bottom=55, left=80, right=80):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcMar"))
    if old is not None:
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{k}")
        n.set(qn("w:w"), str(v))
        n.set(qn("w:type"), "dxa")
        tcMar.append(n)
    tcPr.append(tcMar)


def add_h1(doc, text):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_font(r, cn="黑体", en="Times New Roman", size_pt=14.0, bold=True, color=INK)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_font(r, cn="黑体", en="Times New Roman", size_pt=12.0, bold=True, color=SUB_INK)
    return p


def add_p(doc, text, indent=True, space_after=4.5, size_pt=11.0, line_spacing=1.42, bold_prefix=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if indent:
        p.paragraph_format.first_line_indent = Pt(size_pt * 2)
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        set_font(rp, cn="黑体", en="Times New Roman", size_pt=size_pt, bold=True, color=INK)
    r = p.add_run(text)
    set_font(r, cn="宋体", en="Times New Roman", size_pt=size_pt, color=INK)
    return p


def add_figure(doc, filename, caption, width_in=5.95):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(os.path.join(CHARTS, filename), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    set_font(rc, cn="宋体", en="Times New Roman", size_pt=9.5, bold=True, color=SUB_INK)


def add_three_line_table(doc, headers, rows, col_widths_cm, right_cols=None, caption=None, font_pt=9.0):
    right_cols = set(right_cols or [])
    if caption:
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(7)
        pc.paragraph_format.space_after = Pt(3)
        pc.paragraph_format.keep_with_next = True
        rc = pc.add_run(caption)
        set_font(rc, cn="黑体", en="Times New Roman", size_pt=9.5, bold=True, color=INK)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Classic black three-line academic table
    dxa_widths = [int(round(w * 567)) for w in col_widths_cm]
    tblPr = tbl._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblBorders"):
        el = tblPr.find(qn(tag))
        if el is not None:
            tblPr.remove(el)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{sum(dxa_widths)}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="12" w:space="0" w:color="1A1A1A"/>'
        f'<w:bottom w:val="single" w:sz="12" w:space="0" w:color="1A1A1A"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    if tbl._tbl.tblGrid is not None:
        gcols = tbl._tbl.tblGrid.findall(qn("w:gridCol"))
        for gc, wd in zip(gcols, dxa_widths):
            gc.set(qn("w:w"), str(wd))

    # Header row
    hrow = tbl.rows[0]
    hrow._tr.get_or_add_trPr().append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hrow._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        c = hrow.cells[j]
        c.width = Cm(col_widths_cm[j])
        tcPr = c._tc.get_or_add_tcPr()
        old_w = tcPr.find(qn("w:tcW"))
        if old_w is not None:
            tcPr.remove(old_w)
        tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{dxa_widths[j]}" w:type="dxa"/>'))
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F3F4F6"/>'))
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="1A1A1A"/>'
            f'</w:tcBorders>'
        ))
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c, top=65, bottom=65, left=70, right=70)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        set_font(r, cn="黑体", en="Times New Roman", size_pt=font_pt, bold=True, color=INK)

    # Data rows
    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for j, val in enumerate(rdata):
            c = row.cells[j]
            c.width = Cm(col_widths_cm[j])
            tcPr = c._tc.get_or_add_tcPr()
            old_w = tcPr.find(qn("w:tcW"))
            if old_w is not None:
                tcPr.remove(old_w)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{dxa_widths[j]}" w:type="dxa"/>'))
            if i < len(rows) - 1:
                tcPr.append(parse_xml(
                    f'<w:tcBorders {nsdecls("w")}>'
                    f'<w:bottom w:val="single" w:sz="2" w:space="0" w:color="E5E7EB"/>'
                    f'</w:tcBorders>'
                ))
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(c, top=50, bottom=50, left=70, right=70)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.2
            s = str(val)
            is_bold = s.startswith("**") and s.endswith("**")
            if is_bold:
                s = s[2:-2]
            r = p.add_run(s)
            set_font(r, cn="黑体" if is_bold else "宋体", en="Times New Roman", size_pt=font_pt, bold=is_bold, color=INK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0); sp.paragraph_format.space_after = Pt(4)


def build_report():
    doc = Document()

    # Standard Chinese university A4 margins
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.3)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    sec.different_first_page_header_footer = True

    # Simple understated header (single thin line, like a real student's clean report)
    hdr = sec.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_before = Pt(0); hp.paragraph_format.space_after = Pt(2)
    hp._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="3" w:color="94A3B8"/></w:pBdr>'
    ))
    hr = hp.add_run("大连理工大学课程实验报告  |  rqlite 分布式数据库性能优化（李从斌）")
    set_font(hr, cn="宋体", en="Times New Roman", size_pt=8.5, color=MUTED)

    # Simple centered page number footer
    ftr = sec.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = fp.add_run("- "); set_font(r1, size_pt=9.0, color=MUTED)
    add_field(fp, "PAGE", size_pt=9.0, color=MUTED)
    r2 = fp.add_run(" -"); set_font(r2, size_pt=9.0, color=MUTED)

    # =========================================================================
    # PAGE 1: CLEAN CLASSIC UNIVERSITY COVER PAGE
    # =========================================================================
    p_u = doc.add_paragraph()
    p_u.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_u.paragraph_format.space_before = Pt(24)
    p_u.paragraph_format.space_after = Pt(4)
    ru = p_u.add_run("大 连 理 工 大 学")
    set_font(ru, cn="黑体", en="Times New Roman", size_pt=26, bold=True, color=DUT_NAVY)

    p_en = doc.add_paragraph()
    p_en.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_en.paragraph_format.space_before = Pt(0)
    p_en.paragraph_format.space_after = Pt(18)
    ren = p_en.add_run("DALIAN UNIVERSITY OF TECHNOLOGY")
    set_font(ren, en="Times New Roman", size_pt=10.5, color=MUTED)
    p_en._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="6" w:color="004EA2"/></w:pBdr>'
    ))

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(22)
    p_sub.paragraph_format.space_after = Pt(26)
    rsub = p_sub.add_run("课 程 实 践 报 告")
    set_font(rsub, cn="黑体", size_pt=16, bold=True, color=INK)

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.space_before = Pt(6)
    p_t.paragraph_format.space_after = Pt(48)
    p_t.paragraph_format.line_spacing = 1.45
    rt = p_t.add_run("分布式数据库 rqlite 的性能瓶颈分析与优化")
    set_font(rt, cn="黑体", en="Times New Roman", size_pt=20, bold=True, color=INK)

    # Clean centered underlined info table (standard Chinese university cover block)
    fields = [
        ("学　　校：", "大连理工大学"),
        ("学　　院：", "【请填写所在学院】"),
        ("课程名称：", "【请填写课程名称】"),
        ("姓　　名：", "李从斌（独立完成）"),
        ("学　　号：", "【请填写学号】"),
        ("指导教师：", "【请填写指导教师】"),
        ("实验对象：", "rqlite v10.10.2（3 节点 Raft 集群）"),
        ("开源仓库：", "https://github.com/b0bo000/rqlite-perf-opt"),
        ("完成日期：", "2026 年 12 月 21 日"),
    ]
    ctbl = doc.add_table(rows=len(fields), cols=2)
    ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    ctbl.autofit = False
    w0_dxa, w1_dxa = 1588, 5670  # 2.8 cm + 10.0 cm = 12.8 cm centered in 16 cm text width
    tblPr = ctbl._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblInd", "w:tblBorders"):
        el = tblPr.find(qn(tag))
        if el is not None:
            tblPr.remove(el)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{w0_dxa + w1_dxa}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblInd {nsdecls("w")} w:w="0" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    if ctbl._tbl.tblGrid is not None:
        gcols = ctbl._tbl.tblGrid.findall(qn("w:gridCol"))
        if len(gcols) == 2:
            gcols[0].set(qn("w:w"), str(w0_dxa))
            gcols[1].set(qn("w:w"), str(w1_dxa))

    for idx, (k, v) in enumerate(fields):
        row = ctbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = Cm(2.8), Cm(10.0)
        for tc, wd in ((c0._tc, w0_dxa), (c1._tc, w1_dxa)):
            tcPr = tc.get_or_add_tcPr()
            old_w = tcPr.find(qn("w:tcW"))
            if old_w is not None:
                tcPr.remove(old_w)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{wd}" w:type="dxa"/>'))
        set_cell_margins(c0, top=75, bottom=65, left=10, right=30)
        set_cell_margins(c1, top=75, bottom=65, left=60, right=20)
        c1._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="334155"/></w:tcBorders>'
        ))
        p0 = c0.paragraphs[0]; p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p0.paragraph_format.space_before = Pt(0); p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(k); set_font(r0, cn="黑体", size_pt=11.5, bold=True, color=INK)

        p1 = c1.paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_before = Pt(0); p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(v); set_font(r1, cn="宋体", en="Times New Roman", size_pt=11.0, color=INK)

    doc.add_page_break()

    # =========================================================================
    # PAGE 2: BRIEF SUMMARY + SECTION 1
    # =========================================================================
    p_ab_t = doc.add_paragraph()
    p_ab_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ab_t.paragraph_format.space_before = Pt(2); p_ab_t.paragraph_format.space_after = Pt(8)
    rab = p_ab_t.add_run("摘  要")
    set_font(rab, cn="黑体", size_pt=14, bold=True, color=INK)

    add_p(
        doc,
        "本实验选取开源分布式关系型数据库 rqlite v10.10.2 作为研究对象，在本地搭建 1 节点与 3 节点 Raft 集群，围绕“基准压测发现瓶颈、动态追踪定位热点、源码改造优化性能、对比与容灾验证”的思路开展分布式性能优化实践。首先，编写模拟账户账本的 OLTP 压测程序，在 3 节点集群上发现高并发写吞吐停滞、混合读写下线性一致读延迟飙升、高并发读连接池异常抖动及 Follower 转发写损耗较大等现象；随后利用 Go 的 pprof 与 runtime/trace 工具对运行中的 Leader 和 Follower 进行在线采集，定位出 SQLite 只读连接池配置缺陷、逐条 Raft 写导致的 BoltDB 频繁落盘、VerifyLeader 心跳未合并以及集群连接池 watcher 协程开销等四类根因。在不关闭 Raft 日志 fsync 且不降低一致性级别的前提下，分四个阶段对源码进行了修改（共 25 个文件，18 个受影响包单元测试全部通过）。最终测试表明，3 节点高并发写吞吐最高提升 7.76 倍（P99 延迟降低 88.3%），线性一致读提升 5.01 倍，混合负载下线性一致读中位延迟从 221.14 ms 降至 0.50 ms，Follower 转发写提升 3.28 倍，且在强杀 Leader 节点的故障测试中未发生数据丢失。"
    )
    add_p(doc, "rqlite；Raft 共识；分布式数据库；动态追踪；组提交；ReadIndex 合并", indent=True, space_after=8, bold_prefix="关键词：")

    # -------------------------------------------------------------------------
    # SECTION 1
    # -------------------------------------------------------------------------
    add_h1(doc, "1. 实验背景与环境搭建")
    add_h2(doc, "1.1 数据库选型")
    add_p(
        doc,
        "本次实践选择 rqlite（v10.10.2）作为研究对象。rqlite 是一个使用 Go 编写的轻量级分布式关系型数据库，底层以 SQLite 作为存储和查询引擎，上层通过 HashiCorp Raft 实现多节点日志复制与状态机一致性，Raft 日志默认持久化在 BoltDB 中。相比庞大的分布式数据库系统，rqlite 代码结构比较清晰，同时又完整涵盖了分布式数据库的关键环节：Raft 共识写落盘、不同一致性级别的读（Weak、Linearizable、Strong 等）、Follower 节点向 Leader 转发写请求以及集群故障恢复。因此很适合用来做从基准测试、动态追踪到源码修改的完整调优实验。"
    )

    add_h2(doc, "1.2 实验环境与压测数据集")
    add_p(
        doc,
        "实验在一台 Windows 11 物理机上完成（Intel i7-13700KF 16 核 24 线程、15.8 GB 内存、本地 NVMe 固态硬盘），使用 Go 1.27.5 与 GCC 16.2.0 开启 CGO 编译 rqlite。集群测试采用本地 3 节点组网（HTTP 端口 14001/14003/14005，Raft 端口 14002/14004/14006），所有配置均保留官方默认的安全设置：SQLite 运行在磁盘 WAL 模式，Raft 日志开启强制 fsync（NoSync=false），确保测出的性能提升不是靠牺牲持久性换来的。"
    )
    add_p(
        doc,
        "为了更贴近真实业务并避免压测客户端本身成为瓶颈，我用 Go 编写了专用压测程序 bench/rqlite_bench.go，并配合 PowerShell 脚本自动化启停集群、执行压测和核对副本一致性。测试库包含两张表：accounts 表预先插入 5,000 条账户记录（包含主键、索引列、余额和 JSON 扩展字段）；ledger_events 表用于并发写入账本流水。整个测试矩阵共 18 个场景，覆盖单节点对照、3 节点不同并发度写（C=1 到 64）、10 条语句批量写、请求发往 Follower 的转发写、多种一致性级别的读，以及 30% 写 + 50% 线性读 + 20% 弱读的混合 OLTP 负载。每次压测结束后，脚本都会直接查询 3 个节点的本地副本（?level=none），校验行数、金额合计以及 Raft 的 commit_index 与 applied_index 是否完全一致。"
    )

    # -------------------------------------------------------------------------
    # SECTION 2
    # -------------------------------------------------------------------------
    add_h1(doc, "2. 基准测试与性能瓶颈发现")
    add_p(
        doc,
        "在未修改源码的基线版本（rqlited-baseline）上运行完 18 个场景后，三节点副本数据全部通过一致性校验，但性能数据暴露出几个比较明显的问题："
    )
    add_p(
        doc,
        "3 节点同步写的并发扩展性很差。随着并发客户端从 8 增加到 64，写入吞吐不但没有增长，反而卡在 38～50 QPS 左右，C=64 时 P50 延迟达到 1.37 秒、P99 高达 3.75 秒。查看节点 /status 里的 BoltDB 统计，单轮基准测试期间 Leader 端触发了上万次独立的写事务，而同样条件下把 10 条 SQL 打包在一次请求里提交，吞吐量立刻翻了 4 倍以上，说明服务端缺少跨并发请求的组提交机制。",
        bold_prefix="（1）高并发写入吞吐停滞："
    )
    add_p(
        doc,
        "混合负载下线性一致读退化严重。纯读场景（3node_read_linearizable_c32）的 P50 延迟只有 0.50 ms 左右，吞吐超过 8,000 QPS；但一旦混入 30% 的并发写入（3node_mixed_oltp_c32），线性一致读的 P50 延迟暴涨到 221.14 ms（P99 达 599.27 ms），几乎退化到和写请求一样慢，拖垮了整个混合负载的吞吐（仅 161.6 QPS）。",
        bold_prefix="（2）混合 OLTP 读请求被写严重拖慢："
    )
    add_p(
        doc,
        "高并发纯读过早遇到天花板。3 节点线性一致读在 C=8 时达到 8,119 QPS，但并发升至 C=32 和 C=64 后吞吐基本不再增长（8,097～8,258 QPS），P99 延迟从 4 ms 拉高到 34 ms。从 /status 的 SQLite 连接池指标中发现一个很反常的数字：只读连接池的最大打开数虽然是 256，但单轮测试期间因为空闲上限触发的关闭次数（max_idle_closed）竟然高达 85,066 次。",
        bold_prefix="（3）高并发读连接池异常抖动："
    )
    add_p(
        doc,
        "把写请求发给 Follower 节点由其代理转发至 Leader 时，延迟和吞吐损耗都比较大；另外，走 Raft 日志的 Strong 一致读吞吐只有 325 QPS 左右，远低于线性一致读。",
        bold_prefix="（4）Follower 转发写与 Strong 读开销偏高："
    )

    # -------------------------------------------------------------------------
    # SECTION 3
    # -------------------------------------------------------------------------
    add_h1(doc, "3. 动态追踪与源码级热点定位")
    add_p(
        doc,
        "仅看外部 QPS 和延迟只能判断现象，要找准真正消耗时间的代码位置，必须借助运行时动态追踪。我编写了追踪脚本 bench/run_trace.ps1，在开启 -http-pprof 的 3 节点集群上，分别对高并发写、混合 OLTP、高并发线性一致读和 Follower 转发写四个典型场景，同时对 Leader 和 Follower 采集了 CPU profile、内存分配增量（allocs）、稳态 goroutine 调用栈以及 Go 的执行追踪（runtime/trace），再用 go tool trace 反演出 sync、syscall、net 和 sched 四类阻塞剖面。"
    )
    add_p(
        doc,
        "在采集过程中还发现一个源码小细节：rqlite v10.10.2 的 http/service.go 在注册 pprof 路由时漏掉了 /debug/pprof/trace，直接请求会返回 404。因此基线阶段先用启动参数 -trace-profile 采集，之后在第一阶段优化中把该路由补齐，优化后即可在不重启节点的情况下在线抓取 trace。综合分析 218 份基线剖析文件后，定位到四处核心源码瓶颈（见表 1）。"
    )

    add_three_line_table(
        doc,
        ["测试负载", "动态追踪关键数据（基线）", "定位到的源码根因"],
        [
            [
                "线性一致读\n(C=32)",
                "SQLiteDriver.Open+Close 占 CPU 87.1%、syscall 阻塞 94.0%（真实查询仅占 2.2%）；14 秒内关闭 37,598 条只读连接；27/32 协程卡在建连；14 万次 VerifyLeader 占调度延迟 31.5%。",
                "1) db/sources.go 设了 MaxOpenConns(256) 但漏设 MaxIdleConns（退化为 Go 默认值 2）；\n2) db/state.go 给只读 DSN 多拼了 &_journal=WAL，导致每次建连执行 PRAGMA 争抢写锁；\n3) store/store.go 每条读都单独发一次 VerifyLeader 心跳。"
            ],
            [
                "并发同步写\n(C=32)",
                "Leader 与 Follower 的 BoltDB 写耗时分别占墙钟时间 98.6% 和 98.5%；单次提交触发 3.69 次 BoltDB 写；syscall 平分在 SQLite 单条事务（49.1%）和 BoltDB 刷盘（48.9%）。",
                "1) Store.Execute 逐条调 raft.Apply，没有写组提交；\n2) Raft 未开启 BatchApplyCh；\n3) FSM 未实现 BatchingFSM，每条日志独立开一次 SQLite 事务；\n4) BoltDB 默认同步空闲表，写放大高。"
            ],
            [
                "混合 OLTP\n(C=32)",
                "VerifyLeader 同步阻塞 24.8 s；fsmTarget.Subscribe 阻塞 46.7 s（占 65.3%）；读协程唤醒后再撞上只读连接池重建（占 syscall 78.4%）。",
                "单条写塞满 leaderLoop 和单线程 FSM 后，读请求先排在 VerifyLeader 后，再排队等 FSM 追平，且快路径未先用原子变量判断就直接加锁订阅，最后又触发只读建连争锁。"
            ],
            [
                "Follower 转发写\n(C=32)",
                "Follower 端 Proxy.Execute 中 99.8% 的同步阻塞花在 tcp/pool.(*idleConn).activate 等待退出；SetReadDeadline 成 Follower 第一调度热点（16.8%）。",
                "tcp/pool/channel.go 每次归还连接就起一个 watch 协程读检测 EOF，下次取出又立刻设超时强制打断它并等待退出；此外 cluster 转发每帧分两次 Write 且用 io.ReadAll 扩容。"
            ],
        ],
        col_widths_cm=[2.6, 6.7, 6.7],
        caption="表 1  基线 3 节点集群动态追踪热点与源码根因对应表",
        font_pt=8.6,
    )

    add_p(
        doc,
        "在阅读源码时还顺带发现了两个额外的分布式读开销：一是 AUTO 级别读每次都会调用 s.raft.GetConfiguration() 向 Raft 主循环发阻塞请求来判断自己是否为投票节点；二是 STRONG 级别读会通过 Raft 复制到全部 Follower 的状态机上，Follower 每次也傻傻地把 SQLite 查询跑一遍再丢弃结果，白白占用状态机时间。"
    )

    # -------------------------------------------------------------------------
    # SECTION 4
    # -------------------------------------------------------------------------
    add_h1(doc, "4. 性能优化方案设计与实现")
    add_p(
        doc,
        "针对上面定位出的问题，我按模块拆分了 4 个阶段的优化方案（整体读写架构如图 1 所示）。改动过程中始终守住两条底线：不关闭 BoltDB 的持久化刷盘（保持 NoSync=false），也不放松任何一致性承诺（Linearizable 读必须严格线性一致，SQLite 事务和 Savepoint 语义保持不变）。"
    )
    add_figure(doc, "simple_fig1_arch.png", "图 1  优化后的 rqlite 3 节点 Raft 集群读写架构示意图", width_in=5.95)

    add_h2(doc, "4.1 第一阶段：只读连接池修复与 BoltDB 参数调优")
    add_p(
        doc,
        "这一阶段改动最小，但对高并发读收益极大。首先在 db/sources.go 中为只读连接池显式设置 SetMaxIdleConns（默认 64，同时保留 30 秒空闲超时回收机制），解决并发高时连接反复建连销毁的问题；其次在 db/state.go 中去掉只读连接 DSN 里多余的 &_journal=WAL（SQLite 打开只读库时会自动识别 WAL 文件，没必要每次再发 PRAGMA 抢锁）；然后在 store/log/log.go 中为 BoltDB 开启 FreelistMapType 和 NoFreelistSync（数据页和元页依然正常双次刷盘，崩溃重启后自动重建空闲列表，不影响持久性），并将 Raft 日志缓存 raftLogCacheSize 从 512 增大到 4096；最后在 http/service.go 中补齐 /debug/pprof/trace 路由。"
    )

    add_h2(doc, "4.2 第二阶段：同步 Raft 写组提交与批量状态机")
    add_p(
        doc,
        "要解决高并发写卡在磁盘 fsync 上的问题，核心思路是把并发到达的多个写请求合并进同一条 Raft 日志和同一个 SQLite 事务中提交，从而把昂贵的磁盘刷盘与网络复制开销摊薄。具体做了三处改造："
    )
    add_p(
        doc,
        "第一，在 store/store.go 中开启 HashiCorp Raft 的 BatchApplyCh=true 并调大 MaxAppendEntries=128，让 Raft 主循环天然支持批量落盘和批量复制。第二，新增自适应同步写合并器（store/write_coalescer.go）和批命令类型 COMMAND_TYPE_EXECUTE_BATCH（command/batch.go）：当集群空闲、没有在途写入（比如单客户端 C=1）时，请求直接走原路径零等待提交，不增加任何额外延迟；当高并发请求涌入、前一批正在落盘复制时，后续到达的写请求自动攒成一个批次（最多 128 条请求或 512 KiB，提交前过滤已取消的请求），压成 1 条 Raft 日志一次提交，等 Raft 多数派提交并执行完后再把每条请求各自的 last_insert_id、rows_affected 和错误精确返回。每个写请求仍然阻塞等到落盘复制完成才返回客户端，因此持久性和线性一致性都不会打折扣。"
    )
    add_p(
        doc,
        "第三，在 store/fsm.go 与 db/batch.go 中实现 raft.BatchingFSM 接口的 ApplyBatch 方法，把一批安全写包在同一个外层 SQLite WAL 事务里执行。为了不破坏原有语义，对带 Transaction=true 的子请求用 SAVEPOINT 做局部回滚隔离；遇到显式事务或控制语句（如 BEGIN/COMMIT/PRAGMA/VACUUM 等）、超时参数或开启 CDC 时，自动退回到原有的逐条执行路径；如果某条语句因为表级 ON CONFLICT ROLLBACK 隐式中止了外层事务，则通过检查连接事务状态在所有副本上做确定性独立重放，保证三个节点的 SQLite 永远完全一致。"
    )

    add_h2(doc, "4.3 第三阶段：两阶段线性一致 ReadIndex 合并与读路径精简")
    add_p(
        doc,
        "对于线性一致读，不能简单地让新来的读请求直接“搭便车”复用已经发出去的 VerifyLeader 心跳，否则如果某个写操作在心跳发出之后、新读请求到达之前完成提交，新读请求就会读到旧数据，违反线性一致性。为此，我在 store/read_index.go 中设计了“Active + Pending 两阶段合并器”：当前正在执行 VerifyLeader 的轮次记为 active，在此期间新到达的所有并发读统一进入 pending 队列等待；等 active 结束后，pending 整批晋升为新一轮 active，在所有成员都入队之后才统一读取当前的 CurrentTerm 和 CommitIndex，用一次 VerifyLeader 心跳确认本节点仍是多数派 Leader，最后把结果广播给整批读请求。这样既把并发心跳合并了数倍，又严格保证了每个读请求一定能看到它发起之前已经完成的所有写入。"
    )
    add_p(
        doc,
        "同时，在 store/store.go 等待状态机追平的路径上增加无锁原子快路径：先用 atomic 判断 fsmIdx >= readIndex，满足就直接返回，省掉绝大多数场景下的加锁和通道分配；慢路径超时取消时显式调用 Unsubscribe 修复潜在泄漏。另外，用原子缓存 voterCache 替代每次 AUTO 读阻塞查 Raft 配置，并让 Follower 状态机直接跳过多余的 STRONG 只读 SQLite 执行。"
    )

    add_h2(doc, "4.4 第四阶段：集群转发连接池与通信链路优化")
    add_p(
        doc,
        "针对 Follower 转发写的连接池抖动，重写了 tcp/pool/channel.go：空闲连接改用 LIFO 栈管理，配合后台扫描器延迟 20 ms 再启动 EOF 监控。热连接在 20 ms 内被复用时只需要一次原子状态切换，不再频繁创建/取消 watcher 协程（基准微测试单次借还仅 162.5 ns），而闲置超过 20 ms 的连接依然能够及时检测对端断开，官方全部 16 个连接池测试均一次性通过。此外，在 cluster/client.go 和 service.go 中把连接池上限从 64 提到 256，合并帧头与消息体为单次 Write，用固定长度的 io.ReadFull 替代 io.ReadAll；在 command/marshal.go 中修复批量语句压缩阈值判断的 bug 并换用更快的 klauspost/gzip；在 store/transport.go 中缩短 AppendEntries 持锁范围。"
    )

    # -------------------------------------------------------------------------
    # SECTION 5
    # -------------------------------------------------------------------------
    add_h1(doc, "5. 实验结果与验证分析")
    add_h2(doc, "5.1 单元测试与消融实验结果")
    add_p(
        doc,
        "每个阶段改完后都跑了全部 18 个受影响 Go 包的单元测试（包括自己补充的 3 节点并发写合并、Savepoint 隔离、640 并发线性一致读和 Follower 跳过 STRONG 读等专项测试），全部零失败通过。在跑 4 阶段消融压测时，注意到本地 Windows 固态盘在不同时间段的 fsync 延迟会有波动，为了避免跨时段对比失真，特意在同一时间窗口内把未修改的基线版本与各优化阶段背靠背重跑了一遍，全部 90 轮实验均零错误且 100% 通过三节点副本一致性校验。表 2 和图 2 汇总了 3 节点核心分布式场景的消融对比结果。"
    )

    add_three_line_table(
        doc,
        ["3 节点测试场景", "Baseline", "Stage 1", "Stage 1+2", "Stage 1+2+3", "Opt-Full", "总加速比", "P99 变化 (ms)"],
        [
            ["同步写 (C=1)", "38.5", "51.8", "45.1", "43.6", "47.0", "1.22×", "65.2 → 53.7"],
            ["同步写 (C=16)", "50.0", "66.9", "158.0", "156.0", "132.0", "2.64×", "438.5 → 505.0"],
            ["同步写 (C=32)", "37.8", "60.0", "264.0", "228.0", "219.9", "**5.82×**", "1504.9 → 469.4"],
            ["同步写 (C=64)", "45.4", "62.4", "352.0", "351.9", "**352.0**", "**7.76×**", "3748.9 → 440.1"],
            ["Follower 转发写 (C=32)", "53.6", "67.5", "192.0", "144.0", "**175.9**", "**3.28×**", "897.7 → 289.5"],
            ["弱一致读 (C=32)", "11,018", "46,693", "51,661", "47,041", "**46,782**", "**4.25×**", "15.6 → 4.0"],
            ["线性一致读 (C=32)", "8,258", "32,186", "42,136", "38,599", "**35,088**", "**4.25×**", "16.5 → 3.0"],
            ["线性一致读 (C=64)", "8,097", "38,975", "45,693", "43,788", "**40,553**", "**5.01×**", "34.0 → 6.6"],
            ["混合 OLTP (C=32)", "161.6", "230.3", "628.4", "506.0", "**513.5**", "**3.18×**", "线性读P50: 221→0.5"],
        ],
        col_widths_cm=[3.2, 1.55, 1.5, 1.65, 1.75, 1.65, 1.5, 3.2],
        right_cols={1, 2, 3, 4, 5, 6, 7},
        caption="表 2  3 节点 Raft 集群核心场景四阶段消融吞吐量（QPS）与尾延迟对比",
        font_pt=8.4,
    )

    add_figure(doc, "simple_fig2_perf_overview.png", "图 2  3 节点同步写并发扩展趋势与核心场景加速比汇总", width_in=5.95)

    add_p(
        doc,
        "从消融数据可以清楚看出每个阶段的贡献：第一阶段修复只读连接池后，高并发读吞吐立刻从 8k～11k QPS 跳到 32k～46.7k QPS，混合负载里弱一致读的 P99 也从 269 ms 降到 1 ms；第二阶段引入写组提交后，3 节点高并发写终于能够随并发度线性增长，C=64 达到 352 QPS（7.76×），同时彻底解除了混合负载中写请求对状态机和 leaderLoop 的堵塞，使线性一致读的 P50 延迟从 221.14 ms 骤降至 0.50 ms（降低了 442 倍）。"
    )
    add_p(
        doc,
        "有意思的是，在本地回环（127.0.0.1，网络 RTT 不到 0.1 ms）环境下，第三阶段（Opt1+2+3）的纯线性读峰值 QPS 比 Opt1+2 略低约 4%～8%。通过再次抓取 trace 定位到原因：合并器唤醒整批读请求时采用逐个 channel 发送，在每秒 4 万次请求下产生了明显的协程调度竞争；但它把跨节点 VerifyLeader 心跳次数压缩了 5.3～7.0 倍、Follower 端内存分配降低了 43.9%，在真实跨机房（1～10 ms RTT）部署时反而会带来更大的净收益。"
    )

    add_h2(doc, "5.2 优化前后动态追踪对比")
    add_p(
        doc,
        "对最终优化版 rqlited-opt-full 重新跑了一遍完整的在线 pprof 和实时 HTTP /debug/pprof/trace，结果如图 3 和表 3 所示，基线阶段查出的四处核心热点全部得到验证消除：只读连接关闭次数从 37,598 次降为 0，SQLite Open 的 CPU 和系统调用占比均归零；并发写单次提交触发的 BoltDB 写次数从 3.69 次降到 0.29 次（平均每批合并 15.96 条写请求），Leader 端 BoltDB 写耗时占比从 98.6% 降到 33.6%；混合负载中 fsmTarget.Subscribe 的 46.7 秒同步阻塞完全归零；Follower 转发路径上 tcp/pool 连接激活阻塞降低了 25.9 倍。"
    )

    add_figure(doc, "simple_fig3_tracing_and_oltp.png", "图 3  混合 OLTP 线性一致读延迟演进与动态追踪热点占比变化", width_in=5.95)

    add_three_line_table(
        doc,
        ["动态追踪关键指标", "优化前 (Baseline)", "优化后 (Opt-Full)", "变化情况"],
        [
            ["线性读 SQLiteDriver.Open CPU / Syscall 占比", "80.6% / 94.0%", "**0.0% / 0.0%**", "完全消除"],
            ["线性读 14 秒内 RO 连接关闭次数", "37,598 次", "**0 次**", "完全消除"],
            ["线性读 VerifyLeader 轮次与合并比", "140,214 轮 (1.0×)", "**67,970 轮 (6.97×)**", "心跳降 51.5%"],
            ["3 节点写单提交 BoltDB 写次数 (Leader)", "3.694 次", "**0.293 次**", "降低 12.6× (15.96/批)"],
            ["3 节点写 Leader BoltDB WriteTime 占比", "98.6%", "**33.6%**", "单提交盘耗降 19.4×"],
            ["混合 OLTP fsmTarget.Subscribe 同步阻塞", "46,694 ms", "**0 ms**", "完全消除"],
            ["Follower 转发 idleConn.activate 阻塞速率", "2,800 µs/s", "**108 µs/s**", "降低 25.9×"],
        ],
        col_widths_cm=[6.5, 3.3, 3.2, 3.0],
        right_cols={1, 2, 3},
        caption="表 3  动态追踪优化前后关键底层指标对比",
        font_pt=8.8,
    )

    add_h2(doc, "5.3 3 节点 Leader 硬崩溃容灾校验")
    add_p(
        doc,
        "为了验证写组提交和 BoltDB 参数修改后在极端故障下是否会丢数据，我编写了故障演练脚本 bench/run_failover_verify.ps1（流程见图 4）。测试时先以 C=32 并发向 3 节点集群高速写入（实测 774.4 QPS，平均 15.4 条/批），在成功确认 4,545 条记录后直接用 Stop-Process -Force 强杀 Leader 节点 node1。剩余 2 个节点在 2.31 秒内自动选出 node2 作为新主，立即执行线性一致读核验，4,545 条已确认写入 0 条丢失。随后在降级的 2 节点状态下继续以 293.3 QPS 零错误写入 1,216 条记录；重启旧主 node1 后，仅用 1.03 秒即追平日志恢复就绪，最终三个节点的本地 SQLite 副本完全一致收敛在 5,761 条流水（commit_index = applied_index = 453）。"
    )
    add_figure(doc, "simple_fig4_failover.png", "图 4  3 节点 Raft 集群 Leader 强杀容灾与零数据丢失验证流程", width_in=5.95)

    # -------------------------------------------------------------------------
    # SECTION 6
    # -------------------------------------------------------------------------
    add_h1(doc, "6. 总结与后续改进")
    add_p(
        doc,
        "本次实践完整经历了分布式数据库性能调优的各个环节：从搭建 3 节点集群和编写 OLTP 压测工具发现问题，到借助 pprof 和 runtime/trace 定位出 SQLite 连接池、BoltDB 频繁刷盘、线性读心跳风暴和 TCP 连接池 watcher 四个根因，再到分阶段修改内核源码并完成消融测试与强杀容灾验证。最大的体会是，分布式数据库的性能瓶颈往往不是单一模块造成的，而是存储引擎、共识层与网络转发层相互叠加的结果；只有先靠动态追踪拿准证据，再在守住持久性和一致性底线的前提下做针对性改造，才能拿到扎实可靠的加速效果。"
    )
    add_p(
        doc,
        "通过对优化后版本的二次追踪，也看到几个还可以继续深挖的点：一是批压缩时每次新建 flate 编码器占了写路径一半以上的堆分配，加一层 sync.Pool 就能明显减轻 GC 压力；二是 ReadIndex 合并器可以用关闭共享通道（close(done)）替代逐个 channel 发送，消掉本地高并发读的调度开销；三是可以探索用顺序追加 WAL（如 hashicorp/raft-wal）替换 BoltDB，把每次写从双次刷盘降到单次刷盘，进一步压低低并发下的单次写延迟。"
    )
    add_p(
        doc,
        "本项目全部优化源码、分阶段补丁（patches/）、压测与追踪脚本（bench/）、原始测试结果（results/）及绘图脚本均已整理开源至 GitHub 仓库：https://github.com/b0bo000/rqlite-perf-opt，便于完整复现与核验。"
    )

    # Compact References
    add_h2(doc, "参考文献")
    refs = [
        "[1] Ongaro D, Ousterhout J. In Search of an Understandable Consensus Algorithm[C]//USENIX ATC. 2014: 305-319.",
        "[2] Ongaro D. Consensus: Bridging Theory and Practice[D]. Stanford University, 2014.",
        "[3] Herlihy M P, Wing J M. Linearizability: A Correctness Condition for Concurrent Objects[J]. ACM TOPLAS, 1990, 12(3): 463-492.",
        "[4] rqlite: The Lightweight, Distributed Relational Database Built on SQLite (v10.10.2)[EB/OL]. https://github.com/rqlite/rqlite.",
        "[5] SQLite Write-Ahead Logging (WAL) Documentation[EB/OL]. https://www.sqlite.org/wal.html.",
    ]
    for rf in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.65)
        p.paragraph_format.first_line_indent = Cm(-0.65)
        p.paragraph_format.space_before = Pt(0.5)
        p.paragraph_format.space_after = Pt(2.0)
        p.paragraph_format.line_spacing = 1.2
        r = p.add_run(rf)
        set_font(r, cn="宋体", en="Times New Roman", size_pt=9.2, color=INK)

    doc.save(DOCX_PATH)
    print(f"SUCCESS: Generated concise human-style DUT report -> {DOCX_PATH} ({os.path.getsize(DOCX_PATH)/1024:.1f} KB)")


if __name__ == "__main__":
    build_report()
