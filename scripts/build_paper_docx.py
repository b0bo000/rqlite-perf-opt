import os
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
DOCX_PATH = os.path.join(BASE, "大连理工大学_分布式数据库课程论文_李从斌_22517079.docx")

INK = RGBColor(0x11, 0x11, 0x11)
SUB_INK = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x4B, 0x55, 0x63)
NAVY = RGBColor(0x00, 0x4E, 0xA2)


def set_font(run, cn="宋体", en="Times New Roman", size_pt=9.8, bold=False, italic=False, color=INK):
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


def add_field(p, field_code, size_pt=8.8, color=MUTED):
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


def configure_margins(sec):
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.95)
    sec.bottom_margin = Cm(1.85)
    sec.left_margin = Cm(1.8)
    sec.right_margin = Cm(1.8)
    sec.header_distance = Cm(1.05)
    sec.footer_distance = Cm(1.0)


def set_section_columns(sec, num_cols=2, space_dxa=390):
    sectPr = sec._sectPr
    old = sectPr.find(qn("w:cols"))
    if old is not None:
        sectPr.remove(old)
    if num_cols == 1:
        cols = parse_xml(f'<w:cols {nsdecls("w")} w:num="1" w:space="0"/>')
    else:
        cols = parse_xml(f'<w:cols {nsdecls("w")} w:num="{num_cols}" w:space="{space_dxa}" w:equalWidth="1"/>')
    sectPr.append(cols)


def switch_columns(doc, num_cols):
    sec = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_margins(sec)
    sec.header.is_linked_to_previous = True
    sec.footer.is_linked_to_previous = True
    sec.first_page_header.is_linked_to_previous = True
    sec.first_page_footer.is_linked_to_previous = True
    set_section_columns(sec, num_cols=num_cols)
    return sec


def set_cell_margins(cell, top=42, bottom=42, left=65, right=65):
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


def add_p_bottom_rule(p, color="111111", sz="6", space="4"):
    p._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="{sz}" w:space="{space}" w:color="{color}"/></w:pBdr>'
    ))


def add_sec1(doc, text):
    """Journal Level-1 Heading: 黑体 四号 (12pt) 加粗"""
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(9.5)
    p.paragraph_format.space_after = Pt(4.0)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run(text)
    set_font(r, cn="黑体", en="Times New Roman", size_pt=12.0, bold=True, color=INK)
    return p


def add_sec2(doc, text):
    """Journal Level-2 Heading: 黑体 五号 (10.5pt) 加粗"""
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(6.5)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run(text)
    set_font(r, cn="黑体", en="Times New Roman", size_pt=10.5, bold=True, color=SUB_INK)
    return p


def add_body(doc, text, indent=True, space_after=2.6, size_pt=9.5, line_spacing=1.22, bold_prefix=None):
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


def add_figure_full(doc, filename, caption, en_caption=None, width_in=6.25):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(os.path.join(CHARTS, filename), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(1 if en_caption else 5)
    rc = p_cap.add_run(caption)
    set_font(rc, cn="黑体", en="Times New Roman", size_pt=8.8, bold=True, color=INK)

    if en_caption:
        p_ec = doc.add_paragraph()
        p_ec.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_ec.paragraph_format.space_before = Pt(0)
        p_ec.paragraph_format.space_after = Pt(5)
        rec = p_ec.add_run(en_caption)
        set_font(rec, cn="Times New Roman", en="Times New Roman", size_pt=8.4, color=MUTED)


def add_three_line_table_full(doc, headers, rows, col_widths_cm, right_cols=None, caption=None, en_caption=None, font_pt=8.2):
    right_cols = set(right_cols or [])
    if caption:
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(5)
        pc.paragraph_format.space_after = Pt(1 if en_caption else 2.5)
        pc.paragraph_format.keep_with_next = True
        rc = pc.add_run(caption)
        set_font(rc, cn="黑体", en="Times New Roman", size_pt=8.8, bold=True, color=INK)
    if en_caption:
        pec = doc.add_paragraph()
        pec.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pec.paragraph_format.space_before = Pt(0)
        pec.paragraph_format.space_after = Pt(2.5)
        pec.paragraph_format.keep_with_next = True
        rec = pec.add_run(en_caption)
        set_font(rec, cn="Times New Roman", en="Times New Roman", size_pt=8.3, color=MUTED)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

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
        f'<w:top w:val="single" w:sz="12" w:space="0" w:color="111111"/>'
        f'<w:bottom w:val="single" w:sz="12" w:space="0" w:color="111111"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))
    if tbl._tbl.tblGrid is not None:
        for gc, wd in zip(tbl._tbl.tblGrid.findall(qn("w:gridCol")), dxa_widths):
            gc.set(qn("w:w"), str(wd))

    # Header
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
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="111111"/>'
            f'</w:tcBorders>'
        ))
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c, top=48, bottom=48, left=60, right=60)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        set_font(r, cn="黑体", en="Times New Roman", size_pt=font_pt, bold=True, color=INK)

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
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(c, top=32, bottom=32, left=60, right=60)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.13
            if i < len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            s = str(val)
            is_bold = s.startswith("**") and s.endswith("**")
            if is_bold:
                s = s[2:-2]
            r = p.add_run(s)
            set_font(r, cn="黑体" if is_bold else "宋体", en="Times New Roman", size_pt=font_pt, bold=is_bold, color=INK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0); sp.paragraph_format.space_after = Pt(3)


def build_paper():
    doc = Document()

    # =========================================================================
    # SECTION 0 (Single Column): Authentic Chinese CS Journal Title & Abstracts
    # =========================================================================
    sec0 = doc.sections[0]
    configure_margins(sec0)
    set_section_columns(sec0, num_cols=1)
    sec0.different_first_page_header_footer = True

    # Running Header (Pages 2+): 2-col borderless table for clean left/right alignment
    hdr = sec0.header
    hp0 = hdr.paragraphs[0]
    hp0.paragraph_format.space_before = Pt(0); hp0.paragraph_format.space_after = Pt(0)
    htbl = hdr.add_table(rows=1, cols=2, width=Cm(17.4))
    htbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    htbl.autofit = False
    htbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="334155"/>'
        f'</w:tblBorders>'
    ))
    hc0, hc1 = htbl.rows[0].cells[0], htbl.rows[0].cells[1]
    hc0.width, hc1.width = Cm(7.6), Cm(9.8)
    for tc, wd in ((hc0._tc, 4309), (hc1._tc, 5556)):
        tcPr = tc.get_or_add_tcPr()
        old = tcPr.find(qn("w:tcW"))
        if old is not None:
            tcPr.remove(old)
        tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{wd}" w:type="dxa"/>'))
    set_cell_margins(hc0, top=0, bottom=28, left=0, right=0)
    set_cell_margins(hc1, top=0, bottom=28, left=0, right=0)
    hpl = hc0.paragraphs[0]; hpl.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hpl.paragraph_format.space_before = Pt(0); hpl.paragraph_format.space_after = Pt(0)
    rl = hpl.add_run("大连理工大学软件学院《分布式数据库》课程论文")
    set_font(rl, cn="宋体", size_pt=8.2, color=MUTED)
    hpr = hc1.paragraphs[0]; hpr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hpr.paragraph_format.space_before = Pt(0); hpr.paragraph_format.space_after = Pt(0)
    rr = hpr.add_run("李从斌：面向分布式关系数据库 rqlite 的性能瓶颈剖析与内核优化")
    set_font(rr, cn="宋体", en="Times New Roman", size_pt=8.2, color=MUTED)

    # First-page header (subtle journal masthead bar)
    fh = sec0.first_page_header
    fhp = fh.paragraphs[0]
    fhp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fhp.paragraph_format.space_before = Pt(0); fhp.paragraph_format.space_after = Pt(0)
    add_p_bottom_rule(fhp, color="94A3B8", sz="4", space="3")
    rfh = fhp.add_run("大连理工大学软件学院  |  《分布式数据库》课程研究论文  |  2026 年 12 月")
    set_font(rfh, cn="宋体", en="Times New Roman", size_pt=8.2, color=MUTED)

    # Footers (centered Arabic page number on both page 1 and pages 2+)
    for ftr in (sec0.first_page_footer, sec0.footer):
        fp = ftr.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.space_before = Pt(0); fp.paragraph_format.space_after = Pt(0)
        add_field(fp, "PAGE", size_pt=8.8, color=MUTED)

    # Chinese Title
    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_before = Pt(2)
    pt.paragraph_format.space_after = Pt(6)
    pt.paragraph_format.line_spacing = 1.25
    rt = pt.add_run("面向分布式关系数据库 rqlite 的性能瓶颈剖析与内核优化")
    set_font(rt, cn="黑体", en="Times New Roman", size_pt=17.5, bold=True, color=INK)

    # Author
    pa = doc.add_paragraph()
    pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pa.paragraph_format.space_before = Pt(0)
    pa.paragraph_format.space_after = Pt(3)
    ra = pa.add_run("李从斌")
    set_font(ra, cn="仿宋", en="Times New Roman", size_pt=11.5, bold=True, color=INK)

    # Affiliation
    paf = doc.add_paragraph()
    paf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paf.paragraph_format.space_before = Pt(0)
    paf.paragraph_format.space_after = Pt(8)
    raf = paf.add_run("（大连理工大学 软件学院，辽宁 大连 116620；学号：22517079；组长：李从斌，组员：无，单人独立完成）")
    set_font(raf, cn="宋体", en="Times New Roman", size_pt=9.0, color=SUB_INK)

    # Chinese Abstract (indented journal abstract style)
    pab = doc.add_paragraph()
    pab.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pab.paragraph_format.left_indent = Cm(0.55)
    pab.paragraph_format.right_indent = Cm(0.55)
    pab.paragraph_format.space_before = Pt(2)
    pab.paragraph_format.space_after = Pt(3)
    pab.paragraph_format.line_spacing = 1.22
    rab1 = pab.add_run("摘  要：")
    set_font(rab1, cn="黑体", size_pt=9.0, bold=True, color=INK)
    rab2 = pab.add_run(
        "分布式关系数据库在通过共识协议提供强一致性与容错能力的同时，常在日志持久化、跨节点读一致性校验、单线程状态机回放及请求转发路径上面临严重的性能退化。本文以开源分布式数据库 rqlite v10.10.2 为研究对象，构建了涵盖 18 个 OLTP 场景的 1 节点与 3 节点 Raft 基准测试套件，并结合 Go 运行时动态追踪工具（pprof 与 runtime/trace）对运行中的 Leader 与 Follower 节点进行函数级剖析，定位出四类源码瓶颈：SQLite 只读连接池空闲上限缺失与冗余 WAL PRAGMA 引发的连接重建雪崩、逐条 Raft 写提交导致的 BoltDB 频繁落盘、线性一致读心跳未合并及混合负载下的状态机追平阻塞、以及集群转发连接池每请求启停 watcher 协程造成的同步开销。在不关闭 Raft 日志 fsync（保持 NoSync=false）且严格保持线性一致性的约束下，本文分四阶段实现了只读连接池修复与 BoltDB 参数调优、自适应同步 Raft 写组提交与 BatchingFSM、两阶段线性一致 ReadIndex 合并器及延迟 watcher LIFO 连接池。全部 18 个受影响 Go 包单元测试均通过；3 节点集群消融实验表明，高并发同步写吞吐最高提升 7.76 倍（P99 延迟降 88.3%），线性一致读提升 5.01 倍，混合 OLTP 下线性一致读 P50 延迟由 221.14 ms 降至 0.50 ms，Follower 转发写提升 3.28 倍，强杀 Leader 容灾测试验证零数据丢失。"
    )
    set_font(rab2, cn="宋体", en="Times New Roman", size_pt=9.0, color=INK)

    pkw = doc.add_paragraph()
    pkw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pkw.paragraph_format.left_indent = Cm(0.55)
    pkw.paragraph_format.right_indent = Cm(0.55)
    pkw.paragraph_format.space_before = Pt(0)
    pkw.paragraph_format.space_after = Pt(3)
    pkw.paragraph_format.line_spacing = 1.2
    rkw1 = pkw.add_run("关键词：")
    set_font(rkw1, cn="黑体", size_pt=9.0, bold=True, color=INK)
    rkw2 = pkw.add_run("分布式数据库；rqlite；Raft 共识；动态追踪；同步写组提交；两阶段 ReadIndex")
    set_font(rkw2, cn="宋体", en="Times New Roman", size_pt=9.0, color=INK)

    pclc = doc.add_paragraph()
    pclc.paragraph_format.left_indent = Cm(0.55)
    pclc.paragraph_format.right_indent = Cm(0.55)
    pclc.paragraph_format.space_before = Pt(0)
    pclc.paragraph_format.space_after = Pt(7)
    rclc1 = pclc.add_run("中图法分类号：")
    set_font(rclc1, cn="黑体", size_pt=8.8, bold=True, color=INK)
    rclc2 = pclc.add_run("TP311.13　　　")
    set_font(rclc2, en="Times New Roman", size_pt=8.8, color=INK)
    rclc3 = pclc.add_run("开源代码仓库：")
    set_font(rclc3, cn="黑体", size_pt=8.8, bold=True, color=INK)
    rclc4 = pclc.add_run("https://github.com/b0bo000/rqlite-perf-opt")
    set_font(rclc4, en="Times New Roman", size_pt=8.8, color=NAVY)

    # English Title + Author + Abstract (classic Chinese CS journal page-1 block)
    pet = doc.add_paragraph()
    pet.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pet.paragraph_format.space_before = Pt(2)
    pet.paragraph_format.space_after = Pt(3)
    pet.paragraph_format.line_spacing = 1.15
    ret = pet.add_run("Performance Bottleneck Analysis and Kernel Optimization of the Distributed Relational Database rqlite")
    set_font(ret, en="Times New Roman", size_pt=12.0, bold=True, color=INK)

    pea = doc.add_paragraph()
    pea.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pea.paragraph_format.space_before = Pt(0)
    pea.paragraph_format.space_after = Pt(2)
    rea = pea.add_run("LI Congbin")
    set_font(rea, en="Times New Roman", size_pt=9.8, color=INK)

    peaf = doc.add_paragraph()
    peaf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    peaf.paragraph_format.space_before = Pt(0)
    peaf.paragraph_format.space_after = Pt(5)
    reaf = peaf.add_run("(School of Software, Dalian University of Technology, Dalian 116620, China)")
    set_font(reaf, en="Times New Roman", size_pt=8.6, italic=True, color=SUB_INK)

    peab = doc.add_paragraph()
    peab.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    peab.paragraph_format.left_indent = Cm(0.55)
    peab.paragraph_format.right_indent = Cm(0.55)
    peab.paragraph_format.space_before = Pt(0)
    peab.paragraph_format.space_after = Pt(3)
    peab.paragraph_format.line_spacing = 1.15
    reab1 = peab.add_run("Abstract: ")
    set_font(reab1, en="Times New Roman", size_pt=8.6, bold=True, color=INK)
    reab2 = peab.add_run(
        "Distributed relational databases backed by consensus protocols often exhibit severe performance degradation across log persistence, quorum read verification, serial state-machine replay, and follower request forwarding. Taking rqlite v10.10.2 as the target system, this paper builds an 18-scenario OLTP benchmark suite on 1-node and 3-node Raft clusters and applies live Go runtime profiling (pprof and runtime/trace) to locate four source-level root causes: SQLite read-only connection pool churn (94.0% syscall delay), unbatched per-request Raft BoltDB fsyncs (98.6% wall time), uncoalesced VerifyLeader heartbeats causing mixed-OLTP head-of-line stalls, and per-RPC tcp/pool watcher churn. Without relaxing Raft durability (NoSync=false) or linearizability, we implement four staged optimizations—RO pool and BoltDB fixes, adaptive synchronous Raft group commit with BatchingFSM, a two-phase linearizable ReadIndex coalescer, and a deferred-watcher LIFO TCP pool. All 18 affected Go packages pass unit tests. On 3-node clusters, peak write throughput improves by 7.76x (-88.3% P99), linearizable read throughput increases by 5.01x, mixed-OLTP linearizable read P50 latency drops from 221.14 ms to 0.50 ms, follower-forwarded writes speed up by 3.28x, and forced Leader crash failover verifies zero lost committed writes."
    )
    set_font(reab2, en="Times New Roman", size_pt=8.6, color=INK)

    pekw = doc.add_paragraph()
    pekw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pekw.paragraph_format.left_indent = Cm(0.55)
    pekw.paragraph_format.right_indent = Cm(0.55)
    pekw.paragraph_format.space_before = Pt(0)
    pekw.paragraph_format.space_after = Pt(6)
    pekw.paragraph_format.line_spacing = 1.15
    add_p_bottom_rule(pekw, color="334155", sz="6", space="5")
    rekw1 = pekw.add_run("Key words: ")
    set_font(rekw1, en="Times New Roman", size_pt=8.6, bold=True, color=INK)
    rekw2 = pekw.add_run("distributed database; rqlite; Raft consensus; dynamic profiling; group commit; two-phase ReadIndex")
    set_font(rekw2, en="Times New Roman", size_pt=8.6, color=INK)

    # =========================================================================
    # SECTION 1 (Two Columns): Main Paper Body — Sections 1, 2, 3
    # =========================================================================
    switch_columns(doc, num_cols=2)

    add_sec1(doc, "1  引  言")
    add_body(
        doc,
        "以 Raft 共识算法[1]为核心的分布式关系数据库在金融账本、元数据管理与边缘集群等场景中得到广泛应用。这类系统通常将共识日志持久化、多数派网络复制、单线程复制状态机回放以及多一致性级别读协议组合在一起，以保证节点故障时的强一致性与高可用性。然而，在真实高并发读写与混合负载下，存储引擎、共识层与节点间 RPC 转发层之间的交互极易形成隐蔽的性能瓶颈，使系统实际吞吐远低于硬件上限。"
    )
    add_body(
        doc,
        "rqlite[4] 是一款采用 Go 语言实现的主流开源分布式关系数据库，底层以 SQLite[6] 作为关系存储与查询引擎，上层基于 HashiCorp Raft 实现多副本日志复制，默认使用 BoltDB 持久化 Raft 日志。rqlite 代码结构清晰，同时完整涵盖了分布式写落盘、Weak/Linearizable/Strong 多级一致性读、Follower 代理转发以及快照恢复等关键机制，是开展分布式数据库性能分析与内核调优的理想研究对象。"
    )
    add_body(
        doc,
        "本文针对 rqlite v10.10.2 在 3 节点集群下的性能退化问题展开系统实证研究，主要工作包括：（1）构建含预置账户表与并发流水表的 18 场景 OLTP 基准套件，系统暴露 3 节点集群在同步写、线性一致读、混合负载及 Follower 转发场景下的四类瓶颈；（2）利用在线 pprof 与 Go 执行追踪（runtime/trace）四维阻塞反演，在 Leader 与 Follower 上精确定位到 4 处源码级根因，并修复了上游遗漏的 /debug/pprof/trace 路由；（3）在不削弱磁盘 fsync 持久性与线性一致性的前提下，分四阶段实现内核改造（25 个文件，+2,376/-180 行代码），通过 18 个 Go 包单元测试、四阶段消融实验、优化前后追踪闭环及 Leader 强杀容灾验证，证实了优化方案的有效性与安全性。"
    )

    add_sec1(doc, "2  基准测试设计与基线瓶颈分析")
    add_sec2(doc, "2.1  实验环境与工作负载设计")
    add_body(
        doc,
        "所有编译、集群部署、基准测试与动态追踪均在本地 Windows 11 物理机完成（Intel Core i7-13700KF 16 核 24 线程、15.8 GB 内存、本地 NVMe SSD），使用 Go 1.27.5 与 GCC 16.2.0（CGO_ENABLED=1）编译 rqlite v10.10.2。3 节点集群端口配置为 HTTP 14001/14003/14005、Raft 14002/14004/14006。实验完整保留官方默认安全配置：SQLite 采用磁盘 WAL 模式（db-max-ro-conns=256），Raft 日志落盘至 BoltDB 并强制 fsync（NoSync=false），避免因牺牲持久性导致评测失真。"
    )
    add_body(
        doc,
        "为消除客户端瓶颈，采用 Go 标准库开发专用压测工具 bench/rqlite_bench.go（启用 512 长连接复用并解析响应体内的 SQL/Raft 逻辑错误）。数据集模拟账本交易包含两张表：accounts 预置 5,000 条账户记录（含主键、索引列、余额与扩展 JSON），ledger_events 承载并发流水写入。测试矩阵涵盖 1 节点（4 场景）与 3 节点（14 场景）共 18 个场景（每场景 2 s 预热 + 8 s 稳态采集），覆盖写并发扩展（C=1～64）、10 语句批写、Follower 转发写、多一致性级别读及混合 OLTP（30% 同步写 + 50% 线性读 + 20% 弱读）。每轮压测结束后自动向全部 3 个节点发送本地只读查询（?level=none），校验行数、余额与增量合计及 commit_index == applied_index 强一致。"
    )

    add_sec2(doc, "2.2  基线性能表现与瓶颈归纳")
    add_body(
        doc,
        "在未修改基线版本（rqlited-baseline）上运行完 18 个场景后，全部三节点副本均通过一致性校验，但性能结果揭示了四类突出瓶颈：（1）3 节点同步写并发扩展性停滞。并发度由 8 升至 64 时吞吐停留在 38～50 QPS，C=64 时 P50 延迟达 1.37 s、P99 达 3.75 s；而客户端将 10 条 SQL 合并在单次请求提交时吞吐立刻升至 4 倍以上，表明服务端缺乏跨并发请求的写组提交。（2）混合 OLTP 下线性一致读严重退化。纯线性一致读（C=32）的 P50 延迟仅为 0.50 ms，但混入 30% 并发写后 P50 暴涨至 221.14 ms（P99 达 599.27 ms），几乎与写延迟耦合，整体混合吞吐跌至 161.6 QPS。（3）高并发纯读过早撞墙。3 节点线性读在 C=8（8,119 QPS）后停止增长，C=64 仍停滞于 8,097 QPS 且 P99 升至 34 ms；/status 指标显示只读连接池虽配置 max_open_connections=256，但单轮测试竟因空闲上限触发 max_idle_closed 高达 85,066 次。（4）Follower 转发写与 Strong 读开销显著。经 Follower 转发至 Leader 的写吞吐损耗明显，走 Raft 日志的 Strong 读吞吐仅约 325 QPS。"
    )

    add_sec1(doc, "3  在线动态追踪与热点根因定位")
    add_sec2(doc, "3.1  动态追踪方法与采集方案")
    add_body(
        doc,
        "为获取函数级因果证据，编写了在线追踪脚本 bench/run_trace.ps1。在启用 -http-pprof 的 3 节点集群上，针对高并发写、混合 OLTP、高并发线性一致读与 Follower 转发写四个代表负载，同步对 Leader 与 Follower 采集在线 CPU 剖面、负载前后增量堆分配（allocs）、稳态 goroutine 调用栈及 Go 运行时执行追踪（runtime/trace），并利用 go tool trace -pprof 反演出 sync、syscall、net 与 sched 四类阻塞视图[7]。"
    )
    add_body(
        doc,
        "追踪实施期间发现 rqlite v10.10.2 上游一处遗漏：http/service.go 在注册 pprof 路由时漏掉了 /debug/pprof/trace（请求返回 404）。基线阶段遂采用原生 -trace-profile 落盘，随后在第一阶段优化中补齐该路由，使优化版支持零重启实时 HTTP 窗口追踪。"
    )

    add_sec2(doc, "3.2  核心热点与源码级根因")
    add_body(
        doc,
        "综合剖析 218 份基线动态追踪产物，四类瓶颈对应的源码根因汇总于表 1。此外，源码审计还识别出两项隐性读开销：AUTO 级别读每次经 IsVoter() 调用 s.raft.GetConfiguration() 向单线程 Raft 主循环发送阻塞请求；STRONG 级别读（COMMAND_TYPE_QUERY）会在全部 Follower 的单线程 FSM 上重复执行 SQLite 查询后丢弃返回值，无谓消耗副本状态机资源。"
    )

    # Full-width Table 1
    switch_columns(doc, num_cols=1)
    add_three_line_table_full(
        doc,
        ["测试负载", "基线动态追踪量化证据（218 份产物）", "源码级根因定位"],
        [
            [
                "线性一致读\n(C=32)",
                "SQLiteDriver.Open+Close 占 CPU 87.1%、syscall 阻塞 94.0%（真实查询仅占 2.2%）；14 s 内关闭 37,598 条只读连接，稳态 27/32 协程卡在建连；140,214 次 VerifyLeader 占调度延迟 31.5%。",
                "1) db/sources.go 设 SetMaxOpenConns(256) 却漏设 SetMaxIdleConns（退化为 Go 默认值 2）；\n2) db/state.go 对只读 DSN 误拼 &_journal=WAL，建连即执行 PRAGMA 争抢写锁；\n3) store/store.go 每条读独立发起 VerifyLeader 心跳。"
            ],
            [
                "并发同步写\n(C=32)",
                "Leader 与 Follower 的 BoltDB 写耗时分别占墙钟 98.6% 与 98.5%；单次提交触发 3.69 次 BoltDB 写；Leader syscall 均分于 SQLite 单条隐式事务（49.1%）与 BoltDB 刷盘（48.9%）。",
                "1) Store.Execute 逐请求调用 raft.Apply，缺少写组提交；\n2) raftConfig() 未开启 BatchApplyCh；\n3) FSM 未实现 BatchingFSM，逐条开闭 SQLite 事务；\n4) BoltDB 默认同步空闲表，写放大显著。"
            ],
            [
                "混合 OLTP\n(C=32)",
                "VerifyLeader 同步阻塞 24.8 s；fsmTarget.Subscribe 阻塞 46.7 s（占 65.3%）；读协程唤醒后再触发只读建连争抢 WAL 锁（占 syscall 78.4%）。",
                "单条写写满 leaderLoop 与单线程 FSM 后形成级联排队；waitForLinearizableRead 在 fsmIdx>=readIndex 快路径仍加独占锁且超时未 Unsubscribe，叠加只读连接池抖动。"
            ],
            [
                "Follower 转发写\n(C=32)",
                "Follower 端 Proxy.Execute 中 99.8% 同步阻塞位于 tcp/pool.(*idleConn).activate 等待退出；SetReadDeadline 为 Follower 第 1 调度热点（16.8%）。",
                "tcp/pool/channel.go 每次归还连接即启动 watch 协程，取出时设超时强行取消 IOCP 读并阻塞等待退出；cluster 转发每帧分两次 Write 且使用 io.ReadAll 扩容。"
            ],
        ],
        col_widths_cm=[2.5, 7.45, 7.45],
        caption="表 1  基线 3 节点集群在线动态追踪热点与源码根因对应表",
        en_caption="Table 1  Live dynamic tracing hotspots and source-level root causes on the baseline 3-node cluster",
        font_pt=8.0,
    )

    # Back to Two Columns — Section 4
    switch_columns(doc, num_cols=2)
    add_sec1(doc, "4  保安全性分布式内核优化方案")
    add_sec2(doc, "4.1  整体优化架构与安全约束")
    add_body(
        doc,
        "基于动态追踪证据，本文将内核改造划分为 4 个模块化阶段（整体读写数据流见图 1），全过程严守三项正确性约束：（1）不关闭 Raft BoltDB 日志刷盘（维持 NoSync=false）；（2）不降低任何一致性级别语义（Linearizable 读严格满足线性一致性[3]）；（3）完整保留 SQLite 事务原子性、SAVEPOINT、CDC 钩子语义及写 RPC 非重试语义。"
    )

    # Full-width Figure 1
    switch_columns(doc, num_cols=1)
    add_figure_full(
        doc,
        "simple_fig1_arch.png",
        "图 1  优化后的 rqlite 3 节点 Raft 集群同步写入与两阶段线性一致读内核架构",
        "Fig. 1  Optimized write group-commit and two-phase linearizable read architecture in rqlite",
        width_in=5.75,
    )

    # Back to Two Columns — Subsections 4.2 - 4.5
    switch_columns(doc, num_cols=2)

    add_sec2(doc, "4.2  只读连接池修复与存储参数调优")
    add_body(
        doc,
        "第一阶段以极小代码改动消除高并发读的核心瓶颈：（1）在 db/sources.go 中引入 defaultMaxIdleReaders=64，在 openReaderPool 与 setMaxConns 中显式配置 SetMaxIdleConns，并保留 30 s 空闲回收机制，彻底消除高并发连接重建抖动；（2）在 db/state.go 的 MakeDSN 中移除只读连接冗余的 &_journal=WAL（SQLite 打开只读文件时自动识别 WAL 头，避免每次建连执行 PRAGMA 争抢写锁）；（3）在 store/log/log.go 中为 BoltDB 开启 FreelistMapType 与 NoFreelistSync（数据 B+ 树与元页仍正常双次刷盘，崩溃重启自动重建空闲列表，不损持久性），并将 raftLogCacheSize 从 512 扩至 4096；（4）在 http/service.go 补齐 /debug/pprof/trace 路由。"
    )

    add_sec2(doc, "4.3  自适应同步写组提交与批量状态机")
    add_body(
        doc,
        "为摊薄每次写入的 BoltDB 双次 fsync 与跨节点复制开销，本阶段从共识层、批合并层与状态机层协同改造：首先在 store/store.go 中开启 HashiCorp Raft 的 BatchApplyCh=true 与 MaxAppendEntries=128，使 leaderLoop 支持批量落盘与复制。其次设计自适应零等待同步写合并器（store/write_coalescer.go）与紧凑批命令 COMMAND_TYPE_EXECUTE_BATCH（command/batch.go）：当无在途批次（如单客户端 C=1）时直接零等待提交，不引入额外攒批延迟；当并发请求到达而前一批正在落盘复制时，自动将待提交请求聚合成单批（上限 128 请求或 512 KiB，派发前剔除已取消的 ctx），经单条 Raft 日志完成多数派持久化与状态机回放后，再把各请求的 last_insert_id、rows_affected 与错误精确扇出返回。由于每个已确认写均等待所属批次完成多数派落盘与执行，任意非重叠写严格落入递增 Raft 索引，持久性与线性一致性均完整保持。"
    )
    add_body(
        doc,
        "最后在 store/fsm.go 与 db/batch.go 中实现 raft.BatchingFSM.ApplyBatch，将连续安全写并入单一外层 SQLite WAL 事务执行：对 Transaction=true 子请求采用 SAVEPOINT _rq_sp 提供局部回滚隔离；对显式事务/控制关键字（BEGIN/COMMIT/PRAGMA/VACUUM 等）、超时参数或启用 CDC 场景确定性回退至独立执行；针对 ON CONFLICT ROLLBACK 等导致的隐式外层事务中止，通过零成本 InTransaction() 探测在全部副本上执行确定性独立重放，确保三节点字节级一致。"
    )

    add_sec2(doc, "4.4  两阶段线性一致 ReadIndex 合并与读优化")
    add_body(
        doc,
        "朴素的 singleflight 读合并允许新到达的读请求搭便车复用已在途的 VerifyLeader 心跳，若某写操作 W 在心跳发出后、新读到达前完成提交，新读将读到旧值从而违背线性一致性[2,3]。为此，本文在 store/read_index.go 中设计了 Active + Pending 两阶段合并器：新到达的线性一致读统一进入 pending 队列，待当前 active 轮次完成后整批晋升为新一轮 active，在全体成员均入队后才统一采样 CurrentTerm() 与 readIndex=CommitIndex()，以单次 VerifyLeader() 确认本节点在当前任期仍居多数派 Leader 并复核任期未变，最终广播结果。对任意早于批成员发起前已完成的写 W，若由本任期提交则必有 readIndex >= index(W)；若由更高任期新主提交，则 VerifyLeader 必失败，从而严格保证线性一致性。"
    )
    add_body(
        doc,
        "此外，在 store/store.go 等待状态机追平时增加无锁原子快路径（atomic fsmIdx >= readIndex 直接返回），并在慢路径超时取消分支显式调用 Unsubscribe 修复泄漏；引入 3 态原子 voterCache 替代 AUTO 读阻塞查询 Raft 配置；通过 pendingStrongQueries 计数器使所有 Follower 状态机跳过冗余的 COMMAND_TYPE_QUERY 查询执行。"
    )

    add_sec2(doc, "4.5  延迟 Watcher 连接池与通信链路优化")
    add_body(
        doc,
        "针对 Follower 转发链路上的连接池抖动，重写 tcp/pool/channel.go 为 LIFO 空闲栈配合后台扫描器（idleWatchDelay=20 ms）：20 ms 内复用的热连接仅需单次原子状态切换（微基准单次借还低至 162.5 ns），免除了高频协程创建与 SetReadDeadline 取消风暴；闲置满 20 ms 后仍主动监测对端 EOF 与 TLS close_notify，官方全部 16 项连接池测试均通过。同时将 cluster 连接池上限扩至 256，使用 sync.Pool 将帧头与消息体合并为单次 Write，以定长 io.ReadFull 替代 io.ReadAll；修复 command/marshal.go 累积压缩阈值缺陷并换用 klauspost/gzip；在 store/transport.go 发起网络 RPC 前提前释放 aeMu 读锁。"
    )

    add_sec1(doc, "5  实验评估与分析")
    add_sec2(doc, "5.1  正确性验证与四阶段消融实验")
    add_body(
        doc,
        "每阶段改造完成后均运行全部 18 个受影响 Go 包单元测试（含新增的 3 节点 320 并发写合并、Savepoint 隔离、640 并发线性读零违例检验与 Follower 20/20 跳过 STRONG 查询等专项测试），全部 100% 通过。考虑到本地 NVMe 固态盘在不同时间窗口可能出现 fsync 写缓存回刷波动，为保证严格同条件消融对比，我们在同一实验窗口内将未修改基线与各阶段版本背靠背完整运行（共 90 轮零错误，100% 通过三节点本地副本强一致校验）。3 节点核心分布式场景消融结果见表 2 与图 2。"
    )

    # Full-width Table 2 + Figure 2 band
    switch_columns(doc, num_cols=1)
    add_three_line_table_full(
        doc,
        ["3 节点测试场景", "Baseline", "Stage 1", "Stage 1+2", "Stage 1+2+3", "Opt-Full", "加速比", "P99 延迟变化 (ms)"],
        [
            ["同步写 (C=1)", "38.5", "51.8", "45.1", "43.6", "47.0", "1.22×", "65.2 → 53.7"],
            ["同步写 (C=16)", "50.0", "66.9", "158.0", "156.0", "132.0", "2.64×", "438.5 → 505.0"],
            ["同步写 (C=32)", "37.8", "60.0", "264.0", "228.0", "219.9", "**5.82×**", "1504.9 → 469.4"],
            ["同步写 (C=64)", "45.4", "62.4", "352.0", "351.9", "**352.0**", "**7.76×**", "3748.9 → 440.1"],
            ["Follower 转发写 (C=32)", "53.6", "67.5", "192.0", "144.0", "**175.9**", "**3.28×**", "897.7 → 289.5"],
            ["弱一致读 (C=32)", "11,018", "46,693", "51,661", "47,041", "**46,782**", "**4.25×**", "15.6 → 4.0"],
            ["线性一致读 (C=32)", "8,258", "32,186", "42,136", "38,599", "**35,088**", "**4.25×**", "16.5 → 3.0"],
            ["线性一致读 (C=64)", "8,097", "38,975", "45,693", "43,788", "**40,553**", "**5.01×**", "34.0 → 6.6"],
            ["混合 OLTP (C=32)", "161.6", "230.3", "628.4", "506.0", "**513.5**", "**3.18×**", "线性读 P50: 221.1 → 0.50"],
        ],
        col_widths_cm=[3.4, 1.65, 1.6, 1.75, 1.85, 1.75, 1.5, 3.9],
        right_cols={1, 2, 3, 4, 5, 6, 7},
        caption="表 2  3 节点 Raft 集群核心场景四阶段消融实验吞吐量（QPS）与延迟对比",
        en_caption="Table 2  Four-stage ablation throughput (QPS) and latency comparison on the 3-node Raft cluster",
        font_pt=8.0,
    )
    add_figure_full(
        doc,
        "simple_fig2_perf_overview.png",
        "图 2  3 节点同步写并发扩展曲线与核心分布式场景吞吐加速比汇总",
        "Fig. 2  3-node synchronous write scaling curve and throughput speedups across core scenarios",
        width_in=5.85,
    )

    # Back to Two Columns — Analysis + 5.2
    switch_columns(doc, num_cols=2)
    add_body(
        doc,
        "消融数据清晰反映了各阶段的独立贡献与架构权衡：Stage 1 单独将高并发读由 8k～11k QPS 拉升至 32k～46.7k QPS，并使混合负载弱读 P99 从 269.1 ms 降至 1.0 ms；Stage 2 释放了分布式写的并发扩展性（C=64 达 352.0 QPS，加速 7.76×，P99 降 88.3%），同时解除了写请求对 leaderLoop 与单线程 FSM 的堵塞，使混合 OLTP 线性一致读 P50 由 221.14 ms 降至 0.50 ms（降幅 442×）。"
    )
    add_body(
        doc,
        "值得注意的是，在本地回环（127.0.0.1，RTT < 0.1 ms）条件下，Stage 3 的纯线性读极限 QPS 较 Stage 1+2 略低约 4%～8%。二次 trace 定位表明，ReadIndex 合并器逐 waiter 发送 channel 唤醒在高并发本地回环下引入了调度竞争；但其将跨节点 VerifyLeader 心跳次数压缩了 5.33×～6.97×，Follower 堆分配降低 43.9%，在真实跨机房（1～10 ms RTT）网络中可带来显著净收益，并 100% 跳过 7,360 次 Follower 冗余 STRONG 查询。"
    )

    add_sec2(doc, "5.2  优化前后在线动态追踪闭环对比")
    add_body(
        doc,
        "对最终优化版 rqlited-opt-full 重跑全套在线 pprof 与实时 HTTP /debug/pprof/trace（返回 HTTP 200，产出 218 份优化后剖析文件），结果如图 3 与表 3 所示：SQLite 只读连接池关闭次数从 37,598 次归零，SQLiteDriver.Open 的 CPU 与系统调用占比均由 80.6%/94.0% 降至 0.0%；并发写单次提交触发的 BoltDB 写次数由 3.694 次降至 0.293 次（均值 15.96 请求/批，降 12.6×），Leader 端 BoltDB WriteTime 占墙钟比例由 98.6% 降至 33.6%；混合负载 fsmTarget.Subscribe 的 46.7 s 同步阻塞完全消除；Follower 端 idleConn.activate 阻塞速率下降 25.9×。"
    )

    # Full-width Figure 3 + Table 3 band
    switch_columns(doc, num_cols=1)
    add_figure_full(
        doc,
        "simple_fig3_tracing_and_oltp.png",
        "图 3  混合 OLTP 线性一致读延迟改善与动态追踪核心热点占比对比",
        "Fig. 3  Mixed-OLTP linearizable read latency reduction and dynamic tracing hotspot comparison",
        width_in=5.8,
    )
    add_three_line_table_full(
        doc,
        ["动态追踪底层指标", "优化前 (Baseline)", "优化后 (Opt-Full)", "实测改善"],
        [
            ["线性读 SQLiteDriver.Open CPU / Syscall 占比", "80.6% / 94.0%", "**0.0% / 0.0%**", "完全消除"],
            ["线性读 14 s 内只读连接关闭次数", "37,598 次", "**0 次**", "完全消除"],
            ["线性读 VerifyLeader 轮次与合并比", "140,214 轮 (1.0×)", "**67,970 轮 (6.97×)**", "心跳降 51.5%"],
            ["3 节点写单提交 BoltDB 写次数 (Leader)", "3.694 次", "**0.293 次**", "降 12.6× (15.96/批)"],
            ["3 节点写 Leader BoltDB WriteTime 占比", "98.6%", "**33.6%**", "单提交盘耗降 19.4×"],
            ["混合 OLTP fsmTarget.Subscribe 同步阻塞", "46,694 ms", "**0 ms**", "完全消除"],
            ["Follower 转发 idleConn.activate 阻塞速率", "2,800 µs/s", "**108 µs/s**", "降 25.9×"],
        ],
        col_widths_cm=[7.0, 3.6, 3.5, 3.3],
        right_cols={1, 2, 3},
        caption="表 3  动态追踪优化前后核心底层指标对比（基线 218 份 vs 优化版 218 份产物）",
        en_caption="Table 3  Before-and-after low-level metrics from live dynamic profiling",
        font_pt=8.0,
    )

    # Back to Two Columns — 5.3 + Figure 4 + Section 6 + References
    switch_columns(doc, num_cols=2)

    add_sec2(doc, "5.3  Leader 强杀故障转移与持久性验证")
    add_body(
        doc,
        "为验证写组提交与 BoltDB NoFreelistSync 在极端硬崩溃下的持久性，运行故障演练脚本 bench/run_failover_verify.ps1（图 4）：先以 C=32 组提交在 3 节点集群高速写入（实测 774.4 QPS，均值 15.4 条/批），成功确认 4,545 行后直接以 Stop-Process -Force 强杀 Leader node1。剩余 2 节点在 2.31 s 内选举 node2 为新主，线性一致读核验 4,545/4,545 行零丢失；随后在降级 2 节点法定人数下继续以 293.3 QPS 零错误写入 +1,216 行；重启旧主 node1 后仅用 1.03 s 追平就绪，最终三节点本地 SQLite 比特级一致收敛于 5,761 行（commit_index=applied_index=453）。"
    )

    # Full-width Figure 4
    switch_columns(doc, num_cols=1)
    add_figure_full(
        doc,
        "simple_fig4_failover.png",
        "图 4  3 节点 Raft 集群 Leader 硬崩溃故障转移与零数据丢失验证流程",
        "Fig. 4  3-node Raft Leader crash failover and zero-data-loss verification workflow",
        width_in=5.35,
    )

    # Final Two Columns — Section 6 + References + Author Bio
    switch_columns(doc, num_cols=2)

    add_sec1(doc, "6  结束语")
    add_body(
        doc,
        "本文围绕分布式关系数据库 rqlite v10.10.2 完成了“基准建障—动态追踪—内核优化—消融与容灾验证”的完整实证研究。实践表明，分布式数据库的性能瓶颈通常源于连接管理、共识持久化、状态机串行回放与跨节点转发四层的耦合放大；以在线动态追踪获取因果证据并在严格保持持久性与线性一致性的前提下进行分层协同改造，能够在 3 节点集群上取得 3.18×～7.76× 的显著吞吐提升与百倍级混合读尾延迟改善。"
    )
    add_body(
        doc,
        "基于优化后二次追踪发现的残余热点，未来仍有三方面改进空间：（1）将批压缩中每次新建的 klauspost/flate 编码器（目前占写路径堆分配 53.6%）纳入 sync.Pool 复用以降低 GC 开销；（2）将 ReadIndex 合并器的逐协程 channel 通知改为共享 close(done) 广播，以消除超高并发本地读的调度竞争；（3）探索采用顺序分段 Raft WAL（如 hashicorp/raft-wal）替代 BoltDB，将单次提交由双次刷盘降至单次刷盘以进一步降低低并发写延迟。本文全部源码补丁、压测与追踪脚本及原始实验数据已公开于 https://github.com/b0bo000/rqlite-perf-opt。"
    )

    # References (GB/T 7714 standard format)
    p_rh = doc.add_paragraph()
    p_rh.paragraph_format.space_before = Pt(5)
    p_rh.paragraph_format.space_after = Pt(2)
    p_rh.paragraph_format.keep_with_next = True
    rrh = p_rh.add_run("参 考 文 献")
    set_font(rrh, cn="黑体", size_pt=10.0, bold=True, color=INK)

    refs = [
        "[1] Ongaro D, Ousterhout J. In Search of an Understandable Consensus Algorithm[C]//Proc. of the 2014 USENIX Annual Technical Conference (USENIX ATC 14). Philadelphia: USENIX Association, 2014: 305-319.",
        "[2] Ongaro D. Consensus: Bridging Theory and Practice[D]. Stanford: Stanford University, 2014.",
        "[3] Herlihy M P, Wing J M. Linearizability: A Correctness Condition for Concurrent Objects[J]. ACM Transactions on Programming Languages and Systems, 1990, 12(3): 463-492.",
        "[4] O'Toole P, et al. rqlite: The Lightweight, Distributed Relational Database Built on SQLite (v10.10.2)[EB/OL]. https://github.com/rqlite/rqlite, 2026.",
        "[5] HashiCorp. Raft: Golang Implementation of the Raft Consensus Protocol (v1.8.0)[EB/OL]. https://github.com/hashicorp/raft, 2026.",
        "[6] Hipp D R, et al. SQLite Write-Ahead Logging (WAL) Architecture[EB/OL]. https://www.sqlite.org/wal.html, 2026.",
        "[7] The Go Team. Go Execution Tracer and Runtime Diagnostics[EB/OL]. https://go.dev/doc/diagnostics, 2026.",
    ]
    for rf in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.52)
        p.paragraph_format.first_line_indent = Cm(-0.52)
        p.paragraph_format.space_before = Pt(0.2)
        p.paragraph_format.space_after = Pt(0.8)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(rf)
        set_font(r, cn="宋体", en="Times New Roman", size_pt=7.8, color=INK)

    # Classic Chinese CS journal author bio note
    pbio = doc.add_paragraph()
    pbio.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pbio.paragraph_format.space_before = Pt(3)
    pbio.paragraph_format.space_after = Pt(0)
    pbio.paragraph_format.line_spacing = 1.1
    rb1 = pbio.add_run("作者简介：")
    set_font(rb1, cn="黑体", size_pt=7.9, bold=True, color=INK)
    rb2 = pbio.add_run("李从斌，大连理工大学软件学院（学号：22517079），本小组共 1 人（组长：李从斌，无其他组员，排序第 1，贡献度 100%），本文为《分布式数据库》课程独立完成研究论文。")
    set_font(rb2, cn="宋体", en="Times New Roman", size_pt=7.9, color=SUB_INK)

    doc.save(DOCX_PATH)
    print(f"SUCCESS: Generated academic paper DOCX -> {DOCX_PATH} ({os.path.getsize(DOCX_PATH)/1024:.1f} KB)")


if __name__ == "__main__":
    build_paper()
