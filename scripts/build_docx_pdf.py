import os
import re
import docx
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
DOCX_PATH = os.path.join(BASE, "rqlite分布式数据库性能优化实验报告.docx")

NAVY = RGBColor(0x1E, 0x3A, 0x5F)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
GREEN = RGBColor(0x04, 0x78, 0x57)
DARK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x64, 0x74, 0x8B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def set_run_font(run, east_asia="宋体", latin="Calibri", size_pt=10.5, bold=False, italic=False, color=DARK):
    run.font.name = latin
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:eastAsia"), east_asia)
    rFonts.set(qn("w:cs"), latin)


def set_cell_shading(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=65, bottom=65, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, border_color="CBD5E1"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="10" w:space="0" w:color="1E3A5F"/>'
        f'<w:bottom w:val="single" w:sz="10" w:space="0" w:color="1E3A5F"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_field(p, field_str, size_pt=9, color=MUTED, east_asia="宋体"):
    run = p.add_run()
    set_run_font(run, east_asia=east_asia, latin="Calibri", size_pt=size_pt, color=color)
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w'))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls('w'), field_str))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w'))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w'))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def add_p_bottom_border(p, color="1E3A5F", sz="12"):
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def add_callout(doc, title, paragraphs, accent_hex="059669", bg_hex="ECFDF5", title_rgb=GREEN):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, bg_hex)
    set_cell_margins(cell, top=110, bottom=110, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{accent_hex}"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="D1FAE5"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="D1FAE5"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D1FAE5"/>'
        f'</w:tcBorders>'
    ))
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(4)
    p0.paragraph_format.line_spacing = 1.25
    r0 = p0.add_run(title)
    set_run_font(r0, east_asia="微软雅黑", latin="Calibri", size_pt=10.5, bold=True, color=title_rgb)

    for idx, item in enumerate(paragraphs):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(1.5 if idx < len(paragraphs) - 1 else 0)
        p.paragraph_format.line_spacing = 1.25
        if isinstance(item, tuple):
            lead, rest = item
            rl = p.add_run(lead)
            set_run_font(rl, east_asia="微软雅黑", latin="Calibri", size_pt=9.5, bold=True, color=DARK)
            rr = p.add_run(rest)
            set_run_font(rr, east_asia="宋体", latin="Calibri", size_pt=9.5, color=DARK)
        else:
            r = p.add_run(item)
            set_run_font(r, east_asia="宋体", latin="Calibri", size_pt=9.5, color=DARK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_code_box(doc, title, code_text):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, "F8FAFC")
    set_cell_margins(cell, top=90, bottom=90, left=140, right=120)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="16" w:space="0" w:color="3B82F6"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'</w:tcBorders>'
    ))
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(3)
    r0 = p0.add_run(title)
    set_run_font(r0, east_asia="微软雅黑", latin="Consolas", size_pt=9.2, bold=True, color=NAVY)

    p1 = cell.add_paragraph()
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    p1.paragraph_format.line_spacing = 1.15
    r1 = p1.add_run(code_text.strip())
    set_run_font(r1, east_asia="宋体", latin="Consolas", size_pt=8.4, color=DARK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_h1(doc, text):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, east_asia="微软雅黑", latin="Calibri", size_pt=14.5, bold=True, color=NAVY)
    add_p_bottom_border(p, color="1E3A5F", sz="8")
    return p


def add_h2(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, east_asia="微软雅黑", latin="Calibri", size_pt=12, bold=True, color=BLUE)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph(style="Heading 3")
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, east_asia="微软雅黑", latin="Calibri", size_pt=10.8, bold=True, color=DARK)
    return p


def add_body(doc, text, indent=True, space_after=4.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.32
    if indent:
        p.paragraph_format.first_line_indent = Pt(21)
    r = p.add_run(text)
    set_run_font(r, east_asia="宋体", latin="Calibri", size_pt=10.5, color=DARK)
    return p


def add_bullet(doc, lead, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.65)
    p.paragraph_format.first_line_indent = Cm(-0.35)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.28
    rb = p.add_run("• ")
    set_run_font(rb, east_asia="微软雅黑", latin="Calibri", size_pt=10, bold=True, color=BLUE)
    if lead:
        rl = p.add_run(lead)
        set_run_font(rl, east_asia="微软雅黑", latin="Calibri", size_pt=10, bold=True, color=DARK)
    rt = p.add_run(text)
    set_run_font(rt, east_asia="宋体", latin="Calibri", size_pt=10, color=DARK)
    return p


def add_figure(doc, filename, caption, width_in=6.35):
    img_path = os.path.join(CHARTS, filename)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    set_run_font(rc, east_asia="微软雅黑", latin="Calibri", size_pt=9.2, bold=True, color=MUTED)


def add_table(doc, headers, rows, col_widths_cm=None, right_align_cols=None, font_pt=8.8, caption=None):
    if caption:
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(6)
        pc.paragraph_format.space_after = Pt(3)
        pc.paragraph_format.keep_with_next = True
        rc = pc.add_run(caption)
        set_run_font(rc, east_asia="微软雅黑", latin="Calibri", size_pt=9.5, bold=True, color=NAVY)

    right_align_cols = set(right_align_cols or [])
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "1E3A5F")
        set_cell_margins(cell, top=65, bottom=65, left=70, right=70)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_align_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        set_run_font(r, east_asia="微软雅黑", latin="Calibri", size_pt=font_pt, bold=True, color=WHITE)

    # Body rows
    for i, row_data in enumerate(rows):
        row = tbl.rows[i + 1]
        r_trPr = row._tr.get_or_add_trPr()
        r_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=46, bottom=46, left=68, right=68)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_align_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            txt = str(val)
            parts = re.split(r'(\*\*.*?\*\*)', txt)
            for part in parts:
                if not part:
                    continue
                if part.startswith("**") and part.endswith("**") and len(part) > 4:
                    seg = part[2:-2]
                    is_metric_hl = any(tok in seg for tok in ("×", "%", "根除", "消除", "PASS")) or seg == "0"
                    color = GREEN if (is_metric_hl and not seg.startswith("SQLite")) else DARK
                    r = p.add_run(seg)
                    set_run_font(r, east_asia="微软雅黑", latin="Calibri", size_pt=font_pt, bold=True, color=color)
                else:
                    r = p.add_run(part)
                    set_run_font(r, east_asia="宋体", latin="Calibri", size_pt=font_pt, bold=False, color=DARK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def build_report():
    doc = Document()

    # Page Setup (A4)
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.3)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    # Running Header & Footer (from page 2)
    hdr = sec.header
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run("面向分布式特性的主流数据库性能优化实证研究 —— 基于 rqlite v10.10.2")
    set_run_font(hr, east_asia="宋体", latin="Calibri", size_pt=8.5, color=MUTED)
    add_p_bottom_border(hp, color="CBD5E1", sz="4")

    ftr = sec.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_pre = fp.add_run("第 ")
    set_run_font(r_pre, east_asia="宋体", size_pt=9, color=MUTED)
    add_field(fp, "PAGE", size_pt=9, color=MUTED)
    r_mid = fp.add_run(" 页 / 共 ")
    set_run_font(r_mid, east_asia="宋体", size_pt=9, color=MUTED)
    add_field(fp, "NUMPAGES", size_pt=9, color=MUTED)
    r_end = fp.add_run(" 页")
    set_run_font(r_end, east_asia="宋体", size_pt=9, color=MUTED)

    # ==========================================================
    # COVER PAGE
    # ==========================================================
    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_top.paragraph_format.space_before = Pt(14)
    p_top.paragraph_format.space_after = Pt(12)
    r_top = p_top.add_run("数据库系统课程综合实践与性能优化实验报告")
    set_run_font(r_top, east_asia="微软雅黑", latin="Calibri", size_pt=14, bold=True, color=BLUE)

    p_line = doc.add_paragraph()
    p_line.paragraph_format.space_before = Pt(0)
    p_line.paragraph_format.space_after = Pt(16)
    add_p_bottom_border(p_line, color="1E3A5F", sz="18")

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(8)
    p_title.paragraph_format.line_spacing = 1.32
    rt = p_title.add_run("面向分布式特性的主流数据库性能优化实证研究\n基于 rqlite v10.10.2 的动态追踪、Raft 组提交\n与线性一致读合并")
    set_run_font(rt, east_asia="微软雅黑", latin="Calibri", size_pt=19, bold=True, color=NAVY)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(22)
    rs = p_sub.add_run("Distributed Performance Optimization of rqlite v10.10.2:\nLive Dynamic Tracing, Synchronous Raft Group Commit, and Two-Phase Linearizable ReadIndex Coalescing")
    set_run_font(rs, east_asia="Calibri", latin="Calibri", size_pt=10.5, italic=True, color=MUTED)

    # Cover Metadata Table (editable by student!)
    meta_rows = [
        ("课程名称", "【请填写课程名称，如：高级数据库系统 / 分布式数据库原理】"),
        ("目标主流数据库", "rqlite v10.10.2（Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + bbolt v1.5.1）"),
        ("选题与达标等级", "方向二：面向分布式特性的性能优化（对标课程要求（1）（2）（3）（5）（6）「优秀」标准）"),
        ("小组成员与排序\n（按贡献递减）", "1. 【成员一姓名 / 学号】—— 源码优化与验证（架构改造、单测与补丁）\n2. 【成员二姓名 / 学号】—— 动态追踪与热点剖析（pprof / runtime/trace 闭环）\n3. 【成员三姓名 / 学号】—— 分布式压测与容灾工程（18 场景消融与 Leader 强杀）\n4. 【成员四姓名 / 学号】—— 分布式内核审计、安全性证明与报告图表统稿"),
        ("指导教师", "【请填写授课/指导教师姓名】"),
        ("实验环境", "Windows 11 / Intel Core i7-13700KF (16C/24T) / 15.8 GB RAM / 本地 1 节点 & 3 节点 Raft 集群"),
        ("提交日期", "2026 年 12 月 20 日"),
    ]
    cov_tbl = doc.add_table(rows=len(meta_rows), cols=2)
    cov_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cov_tbl.autofit = False
    set_table_borders(cov_tbl, border_color="CBD5E1")
    for idx, (k, v) in enumerate(meta_rows):
        row = cov_tbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = Cm(4.2), Cm(11.8)
        set_cell_shading(c0, "F1F5F9")
        set_cell_shading(c1, "FFFFFF")
        set_cell_margins(c0, top=65, bottom=65, left=105, right=85)
        set_cell_margins(c1, top=65, bottom=65, left=105, right=85)
        c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_before = Pt(0); p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(k)
        set_run_font(r0, east_asia="微软雅黑", latin="Calibri", size_pt=10, bold=True, color=NAVY)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_before = Pt(0); p1.paragraph_format.space_after = Pt(0)
        p1.paragraph_format.line_spacing = 1.28
        r1 = p1.add_run(v)
        set_run_font(r1, east_asia="宋体", latin="Calibri", size_pt=9.8, color=DARK)

    p_foot_note = doc.add_paragraph()
    p_foot_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_foot_note.paragraph_format.space_before = Pt(18)
    p_foot_note.paragraph_format.space_after = Pt(0)
    rfn = p_foot_note.add_run("多专家协同实践项目 · 本地真实集群实测 · 源码补丁与原始追踪数据完整可复现")
    set_run_font(rfn, east_asia="微软雅黑", size_pt=9.5, color=MUTED)

    doc.add_page_break()

    # ==========================================================
    # ABSTRACT PAGE (Page 2 - compact so Abstract + Callout fit on 1 page)
    # ==========================================================
    p_abs_t = doc.add_paragraph()
    p_abs_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abs_t.paragraph_format.space_before = Pt(0)
    p_abs_t.paragraph_format.space_after = Pt(6)
    ra = p_abs_t.add_run("摘  要")
    set_run_font(ra, east_asia="微软雅黑", size_pt=13.5, bold=True, color=NAVY)

    def add_abs_body(txt):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.20
        p.paragraph_format.first_line_indent = Pt(19.5)
        r = p.add_run(txt)
        set_run_font(r, east_asia="宋体", latin="Calibri", size_pt=9.8, color=DARK)

    add_abs_body(
        "分布式关系型数据库在提供强一致性与高可用容错能力的同时，往往在共识日志持久化、跨节点读一致性校验、单线程状态机回放以及 Follower 请求转发等分布式关键路径上面临严重的性能瓶颈。本文选取主流开源分布式数据库 rqlite v10.10.2（基于 Go 1.27.5、HashiCorp Raft v1.8.0、SQLite 3.55.0 与 bbolt v1.5.1）作为研究对象，采用多专家协同的系统性能工程方法，完整开展了「基准压测建障 → 在线动态追踪定因 → 保安全性内核改造 → 四阶段消融与容灾验证 → 二次动态追踪闭环」实证研究。"
    )
    add_abs_body(
        "首先，构建了包含 5,000 预置金融账户与并发账本流水表的 18 场景 1 节点/3 节点 OLTP 基准测试框架，量化发现 rqlite 在 3 节点并发写下吞吐坍塌、混合 OLTP 中线性一致读发生 345×–442× 队头阻塞、高并发读过早撞墙以及 Follower 转发写损失 44.2% 吞吐等 5 大瓶颈。其次，通过在线 pprof（CPU、增量 Allocs、Goroutine）与 Go Runtime 执行追踪（runtime/trace 四维反演 sync/syscall/net/sched 阻塞剖面），在 Leader 与 Follower 上精确定位到四大源码级根因：（1）db/sources.go 未配置 SetMaxIdleConns 且只读 DSN 误拼 &_journal=WAL，引发每秒 2,686 次 SQLite 只读连接重建，占线性一致读系统调用阻塞的 94.04%；（2）Store.Execute 逐请求独立提交 Raft 且缺少 BatchingFSM，使 Leader 与 Follower 的 BoltDB 双次 FlushFileBuffers 占据 98.5% 墙钟时间；（3）线性一致读未合并 VerifyLeader 心跳且 fsmTarget.Subscribe 在快路径加独占锁，混合负载下与写路径形成三层级联阻塞；（4）tcp/pool/channel.go 每次归还转发连接即创建并销毁 watcher goroutine，占 Follower 同步阻塞的 99.80%。"
    )
    add_abs_body(
        "针对上述根因，本文在不削弱 Raft 落盘持久性（保持 NoSync=false）与严格线性一致性的前提下，设计并实现了 4 阶段递增源码优化（共涉及 25 个文件，+2,376/-180 LOC）：（1）修复 SQLite 只读连接池与只读 DSN、启用 BoltDB NoFreelistSync/FreelistMapType 并补齐 /debug/pprof/trace；（2）开启 BatchApplyCh=true、实现带 SAVEPOINT 隔离与隐式回滚确定性重放的 raft.BatchingFSM，并设计空闲零等待的自适应同步 Raft 写合并器（COMMAND_TYPE_EXECUTE_BATCH）；（3）设计可证明严格线性化的两阶段（Active + Pending）ReadIndex 合并器、无锁 fsmIdx 快路径、IsVoter 原子缓存与 Follower 跳过冗余 STRONG 查询；（4）以延迟 watcher LIFO 连接池与单次写帧改造集群转发链路，升级 klauspost/gzip 并收窄 aeMu 持锁区间。全部 18 个 Go 包单元测试 100% 通过；同窗口配对消融实验表明，完整优化版（Opt-Full）实现 3 节点并发写最高 7.76×、线性一致读最高 5.01×、混合 OLTP 总吞吐 3.18×（线性读 P50 降 442×）与 Follower 转发写 3.28×；3 节点 Leader 硬崩溃容灾实证 0 条写入丢失；优化后动态追踪证实只读连接池抖动与 fsmTarget 阻塞 100% 归零、单提交 BoltDB 写次数降低 12.61×。"
    )

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(3)
    p_kw.paragraph_format.space_after = Pt(8)
    p_kw.paragraph_format.first_line_indent = Pt(19.5)
    r_kw1 = p_kw.add_run("关键词：")
    set_run_font(r_kw1, east_asia="微软雅黑", size_pt=9.8, bold=True, color=NAVY)
    r_kw2 = p_kw.add_run("分布式数据库；rqlite；Raft 共识；动态追踪；pprof / runtime/trace；同步组提交；两阶段 ReadIndex；性能优化")
    set_run_font(r_kw2, east_asia="宋体", size_pt=9.8, color=DARK)

    add_callout(
        doc,
        "核心实证成果速览（全流程真实本地跑通、零数据造假、可一键复现）",
        [
            ("• 分布式同步写吞吐最高 7.76×：", "3 节点 c=64 由 45.38 提升至 352.00 QPS，P50 降 87.5%，P99 降 88.3%（3,749 ms → 440 ms）；BoltDB 写次数/提交降 12.61×；"),
            ("• 高并发线性一致读最高 5.01×：", "3 节点 c=64 由 8,097 提升至 40,553 QPS，P99 降 80.5%；SQLite 只读连接池销毁次数 85,066 → 0（-100%）；VerifyLeader 共识心跳合并比达 5.33×–6.97×；"),
            ("• 混合 OLTP 线性一致读 P50 骤降 442×：", "30% 写 + 50% 线性读 + 20% 弱读场景下，线性一致读 P50 由 221.14 ms 降至 0.50 ms（均值降 97.1%），混合总吞吐提升 3.18×（Opt1+2 达 3.89×）；"),
            ("• 强一致性与硬崩溃容灾零妥协：", "18/18 官方与新增 Go 测试包全通过；3 节点 774.4 QPS 并发组提交中硬杀 Leader，2.31 秒自动选主且 0 条已提交数据丢失，重启追平后三节点 SQLite 比特级一致。"),
        ],
    )

    doc.add_page_break()

    # ==========================================================
    # TOC PAGE (Dedicated clean single page - Page 3)
    # ==========================================================
    p_toc_t = doc.add_paragraph()
    p_toc_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_t.paragraph_format.space_before = Pt(4)
    p_toc_t.paragraph_format.space_after = Pt(10)
    rtoc = p_toc_t.add_run("目  录")
    set_run_font(rtoc, east_asia="微软雅黑", size_pt=14, bold=True, color=NAVY)

    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.space_after = Pt(6)
    add_field(p_toc, 'TOC \\o "1-3" \\h \\z \\u', size_pt=10, color=DARK)

    doc.add_page_break()

    # ==========================================================
    # CHAPTER 1
    # ==========================================================
    add_h1(doc, "一、选题背景、多专家协同架构与课程评价对标")

    add_h2(doc, "1.1 目标主流数据库选型（rqlite v10.10.2）")
    add_body(
        doc,
        "按照课程实践要求（1）与（6），本文选取开源分布式关系型数据库 rqlite 最新稳定版 v10.10.2（发布于 2026 年 12 月，核心技术栈为 Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + rqlite/raft-boltdb/v2 over bbolt v1.5.1）作为优化对象。rqlite 通过将 SQLite 封装为 Raft 复制状态机（Replicated State Machine），天然浓缩了分布式数据库的全部核心机理：多数派共识日志落盘与复制、多级别分布式一致性读（None / Weak / Auto / Linearizable / Strong）、Follower 到 Leader 的跨节点代理转发、日志快照与 WAL 检查点管理。相较于动辄数百万行 C++ 的巨型数据库，rqlite 结构清晰、可观测性极强，特别适合在本地搭建真实的 3 节点 Raft 集群并开展端到端的内核级性能剖析与源码改造。"
    )

    add_h2(doc, "1.2 课程三级达标要求逐项对标")
    add_table(
        doc,
        ["课程考核要求", "对应达标标准", "本项目落地实证与可核验产出"],
        [
            ["要求（1）选取主流数据库", "主流数据库对象", "**rqlite v10.10.2**（Go + Raft + SQLite 分布式关系数据库，完整保留默认磁盘 fsync 与 WAL 配置）"],
            ["要求（5）及格标准", "生成数据发现性能瓶颈", "构建 5,000 行金融账户 + 并发流水 OLTP 数据集与 18 场景 1/3 节点压测套件，量化暴露 5 大分布式瓶颈"],
            ["要求（5）良好标准", "动态追踪收集数据发现热点", "对运行中 3 节点集群（Leader+Follower）实施在线 pprof 与 runtime/trace 四维反演（436 份追踪产物），锁定函数与纳秒级热点"],
            ["要求（5）优秀标准", "设计方案实现性能提升", "4 阶段保安全性源码优化（+2,376/-180 LOC，18/18 单测通过），实测写 **7.76×**、线性读 **5.01×**、混合读 P50 降 **442×**"],
            ["要求（6）分布式鼓励项", "面向分布式特性调优", "聚焦 3 节点 Raft 同步组提交、BatchingFSM、两阶段 ReadIndex 合并、Follower 跳过 STRONG、跨节点转发连接池及 Leader 硬崩溃容灾"],
        ],
        col_widths_cm=[3.6, 3.6, 9.4],
        font_pt=8.7,
        caption="表 1  本项目与课程各项考核指标的逐项对标情况",
    )

    add_h2(doc, "1.3 多专家协同工程闭环与成员贡献排序模板（要求 3）")
    add_body(
        doc,
        "为保证架构严谨性、测量客观性与代码工程质量，本项目构建了由 4 位领域专家分工协作的端到端性能工程闭环（图 1）：分布式数据库内核专家负责源码静态审计与一致性形式化分析；压测与性能工程专家负责 1 节点/3 节点集群编排、OLTP 压测框架、四阶段消融实验及 Leader 硬崩溃校验；动态追踪与热点剖析专家负责在优化前后采集并反演 pprof 与 runtime/trace 剖面；源码优化与验证专家负责 4 阶段递增改造、单元测试与补丁归档。"
    )
    add_figure(doc, "fig0a_multi_expert_workflow.png", "图 1  多专家协同分布式数据库性能优化工程闭环架构", width_in=6.3)

    add_table(
        doc,
        ["排序", "专家角色映射", "承担的核心任务与交付物", "量化工作量与关键产出"],
        [
            ["1", "源码优化与验证专家", "4 阶段内核优化实现（Raft 组提交、BatchingFSM、两阶段 ReadIndex、延迟 watcher 连接池）、单元测试与补丁生成", "25 文件 +2,376/-180 LOC，18/18 测试包 PASS，5 份 .patch 与 4 个里程碑二进制"],
            ["2", "动态追踪与热点剖析专家", "编写在线追踪脚本 run_trace.ps1，完成优化前后 4 核心负载 Leader/Follower 的 pprof + runtime/trace 四维反演", "436 份追踪产物，定位 94.04% syscall 与 98.6% fsync 热点并验证优化后归零"],
            ["3", "压测与性能工程专家", "编写纯 Go OLTP 压测工具与集群编排脚本，执行同窗口配对消融实验与 Leader 强杀容灾验证", "90 轮零错误消融压测、100% 跨节点强一致校验、0 丢失强杀容灾实证"],
            ["4", "分布式数据库内核专家", "深度剖析 rqlite 读写/共识/转发源码，论证 Savepoint/CDC/两阶段 ReadIndex 安全性，绘制图表与撰写报告", "5 大架构瓶颈审计报告、形式化正确性分析、8 张高清实验图与最终 Word/PDF 报告"],
        ],
        col_widths_cm=[1.2, 3.3, 6.6, 5.5],
        font_pt=8.5,
        caption="表 2  按课程要求（3）设计的成员贡献排序与量化分工模板（可直接按实际小组成员人数映射）",
    )

    # ==========================================================
    # CHAPTER 2
    # ==========================================================
    add_h1(doc, "二、基准测试体系搭建与性能瓶颈发现（及格标准）")

    add_h2(doc, "2.1 软硬件环境与默认持久化配置")
    add_body(
        doc,
        "全部实验均在本地 Windows 物理机（Intel Core i7-13700KF 16 核 24 线程、15.8 GB RAM、本地 NVMe SSD）上通过项目内置便携式工具链（Go 1.27.5 + w64devkit GCC 16.2.0，CGO_ENABLED=1）真实编译运行。集群端口采用 14001–14006（node1: HTTP 14001 / Raft 14002；node2: 14003 / 14004；node3: 14005 / 14006），彻底避开宿主机占用端口且强制禁用 HTTP 代理走本地回环。所有测试均 100% 保留 rqlite v10.10.2 默认安全持久化配置：SQLite 运行于盘上 WAL 模式（wal_autocheckpoint=0，db-max-ro-conns=256），Raft 日志持久化于盘上 BoltDB 且强制 fsync（NoSync=false），快照阈值保持默认 8,192 条日志 / 4 MiB WAL，确保绝不通过放松持久性换取虚假加速。"
    )

    add_h2(doc, "2.2 真实 OLTP 数据集生成与 18 场景基准矩阵")
    add_body(
        doc,
        "为防止压测客户端本身成为瓶颈，本文使用纯 Go 标准库编写了专用基准压测驱动 bench/rqlite_bench.go（编译为 bin/rqlite-bench.exe），配置 MaxIdleConns=512 与 MaxIdleConnsPerHost=512 复用长连接，并在 HTTP 200 响应中深度解析 JSON 体以捕获 SQL/Raft 逻辑错误，同时记录 X-RQLITE-SERVED-BY 响应头以验证 Follower 转发行为。每次运行前自动预置贴近金融账本业务的 2 表 OLTP 数据集："
    )
    add_bullet(doc, "accounts 表（预置 5,000 行）：", "包含主键 id、带索引的 user_tag、账户余额 balance（初始总额 74,975,000）与 JSON 扩展字段 payload，避免空表或极简测试带来的失真；")
    add_bullet(doc, "ledger_events 表（并发写入流水）：", "每次写入插入含约 128 B JSON 元数据与变动量 delta 的账本流水记录，并在所有写测试结束后对集群全部 3 个节点独立执行本地只读查询（?level=none），严格校验各节点 accounts 行数、SUM(balance)、ledger_events 行数、SUM(delta)、MIN/MAX(id) 及 Raft commit_index == applied_index 完全一致。")
    add_body(
        doc,
        "自动化集群编排脚本 bench/run_suite.ps1 在单次完整运行中依次执行 18 个核心场景（每场景 2 秒预热 + 8 秒稳态采样），涵盖单节点基准（1node_write_c1/c16/c32、1node_read_linearizable_c32）、3 节点写并发扩展（3node_write_c1/c8/c16/c32/c64 与 10 语句客户端批写 3node_write_batch10_c16）、Follower 转发写（3node_follower_write_c32，100% 请求发往 2 个 Follower）、多级别分布式一致读（Weak / Linearizable c1~c64 / Strong）以及分布式混合 OLTP（3node_mixed_oltp_c32：30% 同步写 + 50% 线性一致读 + 20% 弱一致读，独立拆解三类子操作尾延迟）。"
    )

    add_h2(doc, "2.3 基线压测实证：发现的 5 大核心分布式瓶颈")
    add_body(
        doc,
        "在未修改的基线版本 rqlited-baseline.exe 上运行完整 18 场景套件（初测 t0 保存于 results/baseline_bench.json；消融同窗口配对对照 t1 保存于 results/baseline_paired_bench.json），全部 3 节点本地副本 100% 通过强一致性核验（t0 结束时三节点均精确收敛于 accounts=5,000、ledger_events=27,006、commit_index=applied_index=23,762），实测暴露出 5 大显著瓶颈："
    )
    add_bullet(doc, "瓶颈 1 —— 分布式同步写无组提交，并发扩展性坍塌：", "t0 下 1 节点写从 c=1（500.50 QPS）倒退至 c=32（390.63 QPS），3 节点写在 c=8 达峰 351.25 QPS 后停滞回落至 263.5–278.25 QPS（c=64 平均延迟达 231.37 ms）；t1 慢盘窗口下 3 节点写更停滞于 37.75–50.00 QPS，c=64 的 P99 高达 3,748.86 ms。Leader BoltDB /status 显示单轮套件触发了高达 87,112 次写事务（累计耗时 73.40 s），而客户端 10 条合并写（3node_write_batch10_c16）达 1,090 stmts/s（单条写的 4.14×），证明服务端缺乏同步写组提交。")
    add_bullet(doc, "瓶颈 2 —— 混合 OLTP 场景下线性一致读发生 345×–442× 队头阻塞：", "纯读 3node_read_linearizable_c32 的 P50 仅为 0.50–0.54 ms（吞吐 8,258–10,555 QPS）；但一旦进入含 30% 写入的 3node_mixed_oltp_c32，线性一致读 P50 骤然飙升至 186.23 ms（t0）/ 221.14 ms（t1），P99 恶化至 512.52–599.27 ms，几乎完全被同步写延迟（213.55–254.93 ms）锁死，拖垮整体混合吞吐至 161.63–184.88 QPS，而同场景弱一致读 P50 仍保持 0.50 ms。")
    add_bullet(doc, "瓶颈 3 —— 高并发读吞吐过早撞墙，只读连接池惊现十万级异常销毁：", "3 节点线性读在 c=8 达 11,280 QPS 后，在 c=32/64 反而跌落至 10,555–10,650 QPS 且 P95 暴涨至 11.21–22.97 ms。读取 Leader /status 中 store.sqlite3.conn_pool_stats.ro 惊奇发现：尽管 max_open_connections=256，但 idle 始终为 2，单轮压测竟产生了 max_idle_closed = 111,307（t0）/ 85,066（t1）次高频连接销毁重建！")
    add_bullet(doc, "瓶颈 4 —— Follower 转发写吞吐折损 44.2%：", "t0 下 3node_follower_write_c32 全部 1,243 次写入均经 Follower 转发至 Leader（X-RQLITE-SERVED-BY 100% 指向 node2），吞吐仅 155.38 QPS（均延迟 206.77 ms），较直连 Leader（278.25 QPS / 114.90 ms）骤降 44.2%，且两个 Follower 的 http.cluster.conn_pool_stats 均出现 stale_discarded 抖动。")
    add_bullet(doc, "瓶颈 5 —— STRONG 读开销高昂且伴随快照尾延迟尖峰：", "3node_read_strong_c32 仅 324.88–515.75 QPS（慢于线性一致读约 20 倍），因每条只读查询均写入 Raft 日志并在所有节点 FSM 回放；此外持续写触发 4 MiB WAL 快照与检查点时，基线 P99.9 延迟屡现 400–437 ms 尖峰。")

    # ==========================================================
    # CHAPTER 3
    # ==========================================================
    add_h1(doc, "三、在线动态追踪与函数级热点精确定位（良好标准）")

    add_h2(doc, "3.1 多维动态追踪方法论与 /debug/pprof/trace 路由缺失发现")
    add_body(
        doc,
        "为穿透表层基准指标、获得函数级与纳秒级的因果证据，动态追踪专家开发了可复用的在线追踪流水线 bench/run_trace.ps1。在完全不改动基线二进制 rqlited-baseline.exe 的前提下，启用官方 -http-pprof 标志启动 3 节点集群，针对 4 个核心分布式负载（3node_write_c32、3node_mixed_oltp_c32、3node_read_linearizable_c32、3node_follower_write_c32）在稳态窗口中对 Leader 与 Follower 节点在线采集四类动态遥测："
    )
    add_bullet(doc, "在线 CPU 采样与堆分配增量剖面：", "稳态中段在线抓取 /debug/pprof/profile?seconds=8，并在负载前后抓取双份 /debug/pprof/allocs 快照通过 go tool pprof -base 计算纯净增量分配空间与对象数；")
    add_bullet(doc, "运行时协程栈实时快照：", "稳态峰值抓取 /debug/pprof/goroutine?debug=1，直观捕获并发 worker 协程被锁死的实时调用栈分布；")
    add_bullet(doc, "Go Runtime 执行追踪四维阻塞反演：", "利用 go tool trace -pprof={sync,syscall,net,sched} 将二进制执行追踪精确反演为同步锁/通道阻塞、系统调用阻塞、网络 I/O 阻塞与调度器排队延迟 4 份 pprof 剖面。追踪过程中还发现 rqlite v10.10.2 上游遗漏——http/service.go:1854 的 handlePprof 未注册 /debug/pprof/trace 路由（返回 HTTP 404）；因此基线阶段通过原生 -trace-profile 配合 Win32 CTRL_BREAK 优雅落盘获取完整 trace，而在 Stage 1 补齐该路由后，优化版全程实现了零重启实时 HTTP /debug/pprof/trace 采集。")

    add_h2(doc, "3.2 四大核心分布式负载的动态追踪热点解剖")
    add_table(
        doc,
        ["核心负载", "关键动态追踪量化证据（rqlited-baseline.exe）", "精准源码热点与机制诊断"],
        [
            [
                "3node_read_\nlinearizable_c32\n(高并发线性读)",
                "• **SQLiteDriver.Open + Close 占 CPU/CGo 87.08%**（215.65s / 247.64s），仅 PRAGMA journal_mode=WAL 占 **71.68%**；\n• **占 syscall 阻塞 94.04%**（163.67s / 174.05s），真实 SQL 查询仅占 2.23%；\n• 14s 内 **37,598 次 RO 连接关闭**（2,686/s），稳态中 **27/32 协程（84.4%）**冻结于 sqlite3.go:2142；\n• **140,214 次未合并 VerifyLeader** 占 sched 延迟 **31.48%**（1,302.7 ms），Follower 分配 81.88 MB 应对心跳风暴。",
                "1) db/sources.go:217-229 设置 SetMaxOpenConns(256) 却**漏设 SetMaxIdleConns**，退化为 Go 默认值 2；\n2) db/state.go:298-314 对只读连接误拼 &_journal=WAL，迫使 go-sqlite3 每次建连均执行写锁竞争型 PRAGMA；\n3) store/store.go:2557 每读独立发起 VerifyLeader()。"
            ],
            [
                "3node_write_c32\n(并发同步写)",
                "• Leader / Follower BoltDB WriteTime 占墙钟 **98.6% / 98.5%**（13.80s / 14s），每提交触发 3.69 次 BoltDB 写；\n• Leader syscall 98.4% 平分于单条 SQLite 隐式事务（**49.06%**）与 BoltDB FlushFileBuffers（**48.89%**）；\n• Follower syscall 证实 BoltDB 双次同步落盘：Tx.write（**45.27%**）+ Tx.writeMeta（**28.94%**）= **74.22%**；\n• 32/32 HTTP worker 在 raft.(*deferError).Error 累计 sync 阻塞 **193.30 s**。",
                "1) store/store.go:1539 每请求独立 raft.Apply()，零同步写合并；\n2) raftConfig() 未设 BatchApplyCh=true（无缓冲 applyCh）；\n3) store/fsm.go 未实现 raft.BatchingFSM，每条日志独立竞争 Writer 锁、开启 WAL 事务并调用 fsmTarget.Signal 独占锁；\n4) store/log/log.go 默认 NoFreelistSync=false + 数组空闲表。"
            ],
            [
                "3node_mixed_\noltp_c32\n(混合 OLTP 345× 退化)",
                "动态追踪揭开**三层正反馈级联阻塞**：\n• **Layer 1**：Store.VerifyLeader sync 阻塞 **24.78 s**（排队于 leaderLoop 85% 墙钟的 BoltDB fsync 后）；\n• **Layer 2**：fsmTarget.Subscribe sync 阻塞 **46.69 s**（65.3%），ReadyTarget.Signal 成第 1 调度热点（**23.34%**）；\n• **Layer 3**：读协程唤醒瞬间抢建 RO 连接执行 PRAGMA journal_mode=WAL 与写线程争抢 WAL 锁，占 **syscall 78.41%（47.66s）**与 **CPU 75.68%**！",
                "1) 无写组提交使 leaderLoop 与 runFSM 双双过载；\n2) waitForLinearizableRead 未合并 VerifyLeader 且在 fsmIdx >= readIndex 快路径仍加独占锁、分配 timer 且超时漏 Unsubscribe；\n3) RO 连接池抖动在读协程惊群唤醒时被写锁成倍放大。"
            ],
            [
                "3node_follower_\nwrite_c32\n(Follower 转发写)",
                "• Follower Proxy.Execute 中 **99.80%（16.80 ms）**的 sync 阻塞位于 tcp/pool.(*idleConn).activate() 等待 <-ic.done；\n• **SetReadDeadline 为 Follower 第 1 平坦调度热点（16.82%）**，idleConn.watch 占网络阻塞 10.75%（30.75s）；\n• Follower 同时耗费 **97.5%** 墙钟回放本地 BoltDB + SQLite 副本；Leader 端 ApplyLog 反压阻塞达 **30.02 s**。",
                "1) tcp/pool/channel.go:192-234 每次 put() 创建新 go ic.watch() 协程，每次 Get() 调用 SetReadDeadline(aLongTimeAgo) 取消 Windows IOCP 读并阻塞等其退出；\n2) cluster/client.go 与 service.go 每帧发 2 次未合并 Write 且 service.go:537 用 io.ReadAll 反复扩容；\n3) 转发写逐条提交，缺乏 Leader 侧写合并。"
            ],
        ],
        col_widths_cm=[2.8, 7.6, 6.2],
        font_pt=8.1,
        caption="表 3  基线 3 节点集群 4 大分布式负载的在线 pprof + runtime/trace 实证热点汇总（共解析 218 份基线产物）",
    )

    add_body(
        doc,
        "此外，内核源码静态审计还同时识别出两项隐藏的分布式读路径开销：第一，ConsistencyLevel_AUTO 在每次查询时经 resolveAutoLevel → IsVoter() 调用 s.raft.GetConfiguration()（store/store.go:1138），向单线程 Raft 主循环发送阻塞通道请求并拷贝集群配置切片；第二，ConsistencyLevel_STRONG（COMMAND_TYPE_QUERY）在 CommandProcessor.Process（store/command_processor.go:55-61）中会在全部 Follower 节点的单线程 FSM 上重复执行只读 SQLite 查询，而 HashiCorp Raft 在 Follower 端会直接丢弃 FSM 返回值，白白阻塞副本写日志回放。动态追踪与源码审计的交叉印证，为后续四阶段精准改造奠定了坚实的量化基础。"
    )

    # ==========================================================
    # CHAPTER 4
    # ==========================================================
    add_h1(doc, "四、面向分布式特性的四阶段保安全性优化设计（优秀标准）")

    add_body(
        doc,
        "基于上述动态追踪铁证，专家团队设计了 4 个模块化、可独立验证且层层叠加的源码优化阶段（总体架构见图 2）。全部改造严守四条不可妥协的正确性底线：（1）绝不关闭 BoltDB 日志 fsync（保持 NoSync=false），确保断电/强杀不丢已提交数据；（2）绝不放松任何一致性语义（Linearizable 读必须严格可线性化）；（3）完整保留 SQLite 事务原子性、SAVEPOINT、CDC 钩子与隐式回滚语义；（4）严格保持集群写 RPC 的 retries==0 非重试语义。"
    )
    add_figure(doc, "fig0b_distributed_arch.png", "图 2  优化后 rqlite v10.10.2 分布式同步写入与两阶段线性一致读核心架构（Opt-Full）", width_in=6.35)

    add_h2(doc, "4.1 Stage 1（Opt1）：存储与只读连接池热路径修复（+20 / -4 LOC）")
    add_bullet(doc, "修复 SQLite 只读连接池闲置上限（db/sources.go）：", "引入 defaultMaxIdleReaders = 64，在 openReaderPool 与 (*readerPool).setMaxConns 中同步设置 SetMaxIdleConns（当 maxConns > 0 时与其对齐，否则取 64），同时完整保留 SetConnMaxIdleTime(30s) 以便低峰期自动释放闲置句柄，彻底消除高并发下的连接创建/销毁雪崩。")
    add_bullet(doc, "移除只读 DSN 冗余 _journal=WAL（db/state.go）：", "在 MakeDSN 中当 readOnly && walEnabled 时不再拼接 &_journal=WAL。SQLite 只读连接打开既有 WAL 库文件时会自动依据页头进入 WAL 读取模式，无需也不应尝试执行竞争全局写锁的 PRAGMA journal_mode=WAL。")
    add_bullet(doc, "BoltDB 日志存储加固与缓存扩容（store/log/log.go, store/store.go）：", "配置 FreelistType: bbolt.FreelistMapType（消除快照截断 DeleteRange 时数组型空闲表的 O(N) 停顿）与 NoFreeListSync: true（数据 B+ 树与元页仍双次 fdatasync，崩溃重启自动从 B+ 树重建空闲表，保持 100% 持久性）；将 raftLogCacheSize 由 512 扩增至 4096，降低慢 Follower 复制时的盘读回退。")
    add_bullet(doc, "补齐实时执行追踪端点（http/service.go）：", "在 Service.handlePprof 中补齐 case \"/debug/pprof/trace\": pprof.Trace(w, r)，使运行中集群无需重启即可按窗口抓取实时 Go Runtime 执行追踪。")

    add_h2(doc, "4.2 Stage 2（Opt1+2）：同步 Raft 写组提交与 BatchingFSM（+1,523 / -16 LOC）")
    add_bullet(doc, "开启 Raft 批处理通道与批复制（store/store.go）：", "在 raftConfig() 中设置 config.BatchApplyCh = true 与 config.MaxAppendEntries = 128，使 HashiCorp Raft 的 applyCh 具备 128 槽缓冲，leaderLoop 在单次 BoltDB StoreLogs 事务与单次 AppendEntries RPC 中自然批量提交与复制多条日志。")
    add_bullet(doc, "自适应零等待同步写合并器（store/write_coalescer.go, command/batch.go）：", "新增零 protoc 依赖的长度前缀批命令类型 COMMAND_TYPE_EXECUTE_BATCH = 8。当系统空闲（无在途批次，如 c=1）时，writeCoalescer 直接在调用协程零等待提交 Raft，保证单客户端写入 0 ms 额外延迟；当高并发写入到达且已有批次处于 Raft 落盘/复制在途状态时，新到达请求自动汇聚至下一批次（上限 128 请求 / 512 KiB，支持最多 2 个流水线在途批次，并在派发前过滤已取消 ctx），经单次压缩提交为 1 条 Raft 日志。提交完成后将每个子请求各自的 last_insert_id、rows_affected、raft_index 与错误精准扇出返回。")
    add_bullet(doc, "raft.BatchingFSM 与严格事务隔离（store/fsm.go, db/batch.go）：", "在 store.FSM 上实现 ApplyBatch(logs []*raft.Log) []any，并在 SwappableDB/DB/Conn 中实现 ExecuteBatch：将连续安全写合并进 1 个外层 SQLite WAL 事务（BEGIN..COMMIT），对带 Transaction=true 的子请求使用 SAVEPOINT _rq_sp 实现独立失败回滚；对包含 BEGIN/COMMIT/END/ROLLBACK/SAVEPOINT/RELEASE/VACUUM/PRAGMA/ATTACH/DETACH 关键字、RollbackOnError、DbTimeout>0 或启用 CDC 且 Transaction=true 的请求确定性提交外层事务并回退至独立 Conn.Execute；针对表级 ON CONFLICT ROLLBACK 或延迟外键可能隐式中止外层事务的微妙边界，出错时通过零成本 c.InTransaction() 检测并在所有副本上确定性独立重放该段子请求，确保跨节点比特级一致。批末统一触发一次 fsmTarget.Signal 与 appliedTarget.Signal。同时显式识别 BatchingFSM 收到的 raft.LogConfiguration 条目，避免误作 SQL 命令反序列化。")

    add_callout(
        doc,
        "形式化安全性证明（一）：同步 Raft 写组提交的持久性与线性一致性",
        [
            ("1. 持久性不变式：", "批次 B 中任意写请求 W_i 均阻塞等待其所属 Raft 日志条目在 Leader 及多数派 Follower 上完成 BoltDB fdatasync 落盘、达成 Commit 并在 Leader 状态机执行完毕后才返回客户端，因此任意已确认写入在任意少数派节点硬崩溃（含 Leader 强杀）下绝不丢失。"),
            ("2. 线性一致性不变式：", "对任意非重叠写入 W_1 ≺ W_2（W_1 返回早于 W_2 发起），W_2 必然落入更晚的 Raft 索引 I_2 > I_1；对同属索引 I 的并发写入 R_1,…,R_K，所有副本按相同的批内确定性顺序执行，每个 R_i 的线性化点严格落在其自身调用与响应区间之内，完整保持可线性化语义。"),
        ],
        accent_hex="1D4ED8", bg_hex="EFF6FF", title_rgb=BLUE
    )

    add_h2(doc, "4.3 Stage 3（Opt1+2+3）：两阶段线性一致 ReadIndex 合并与读路径净化（+571 / -29 LOC）")
    add_bullet(doc, "两阶段（Active + Pending）ReadIndex 合并器（store/read_index.go）：", "为彻底消除 VerifyLeader 心跳风暴并严格保证线性一致性，实现双阶段队列 readIndexCoalescer：空闲时零等待直发；当 active 轮次正在执行 VerifyLeader() 时，新到达的并发读严禁搭便车加入 active（否则若某写入 W 在 active 心跳发出后、新读发起前完成提交，新读将违反线性一致性！），而是汇聚于 pending 队列。待 active 完成后，pending 晋升为新一轮 active，在全部成员入队完毕之后统一采样 term := CurrentTerm() 与 readIndex := CommitIndex()，发起单次 VerifyLeader() 并复核 CurrentTerm() == term，最后将验证结果广播至整批读者。")
    add_bullet(doc, "无锁 FSM 追平快路径与泄漏修复（store/store.go）：", "在 waitForLinearizableRead 进入 fsmTarget.Subscribe(readIndex) 前增加原子快路径 if s.fsmIdx.Load() >= readIndex { return nil }，免除 99%+ 场景下的互斥锁、channel 与 timer 分配；慢路径改用 time.NewTimer 并在超时/取消分支显式调用 fsmTarget.Unsubscribe(ch)，彻底根除基线存在的订阅者泄漏缺陷。")
    add_bullet(doc, "IsVoter 原子缓存与 Follower STRONG 查询跳过（store/store.go, store/command_processor.go）：", "引入 3 态原子 voterCache 并在 Bootstrap/Join/Remove/Demote/Promote、LogConfiguration 回放与 LeaderObservation 时保持同步，消除 AUTO 读对 raft.GetConfiguration() 的阻塞调用；引入 pendingStrongQueries 原子计数器（覆盖至 af.Error() 返回，确保 Leader 自身必执行），使所有 Follower 节点在回放 COMMAND_TYPE_QUERY 时直接跳过无用的 SQLite db.Query 执行。")

    add_callout(
        doc,
        "形式化安全性证明（二）：两阶段 ReadIndex 合并为何严格可线性化",
        [
            ("证明要点：", "设读者 R ∈ B_pending 在时刻 t_req(R) 发起线性一致读，且某写操作 W 在 t_ret(W) < t_req(R) 时已成功返回。由于 B_pending 仅在所有成员 R 入队后的时刻 t_sample > t_req(R) > t_ret(W) 才统一采样 term 与 readIndex = CommitIndex()，分两种情形：① 若 W 由本 Leader 在当前 term 提交，则必有 readIndex ≥ index(W)，且 R 阻塞至 fsmIdx ≥ readIndex 才执行 SQLite 查询，故必见 W；② 若 W 由更高任期 T' > term 的新 Leader 提交，则在 t_ret(W) 前已有多数派节点任期升至 ≥ T'，本节点在 t_sample > t_ret(W) 后发出的 VerifyLeader() 心跳不可能再获多数派确认，必以错误/降级终止。因此任意成功返回的合并读均严格满足线性一致性。"),
        ],
        accent_hex="7C3AED", bg_hex="F5F3FF", title_rgb=RGBColor(0x6D, 0x28, 0xD9)
    )

    add_h2(doc, "4.4 Stage 4（Opt-Full）：集群转发连接池重写、帧合并与压缩升级（+267 / -136 LOC）")
    add_bullet(doc, "延迟 Watcher LIFO 连接池（tcp/pool/channel.go, tcp/pool/conn.go）：", "淘汰每次 put() 即启动 go ic.watch() 并在 Get() 强行 SetReadDeadline 唤醒退出的高开销设计，改为 LIFO 空闲栈配合单一后台 watchScanner（idleWatchDelay = 20 ms）。活跃转发连接在 20 ms 内被复用时仅需一次原子 CAS（零 goroutine 创建、零 IOCP 取消风暴，基准 Benchmark_GetClose 达 162.5 ns/op、3 allocs/op）；闲置达到 20 ms 后仍由后台启动监测对端关闭与 TLS close_notify，在持锁状态下安全清理超时并初始化 done 通道避免竞态，官方 16/16 连接池测试 100% 通过。")
    add_bullet(doc, "转发单次写帧与零扩容接收（cluster/client.go, cluster/service.go）：", "将 maxPoolCapacity 从 64 扩至 256，防止 >64 并发转发退化为短连接重建；利用 sync.Pool 将 8 字节长度前缀与 Protobuf 负载合并为单次 conn.Write（RPC 系统调用减半）；将 Leader 端 io.ReadAll(io.LimitReader) 改为精确尺寸 io.ReadFull（带 64 MiB 安全上限），并移除无谓的 slices.Clone。")
    add_bullet(doc, "压缩修复与锁收窄（command/marshal.go, store/transport.go）：", "修复 RequestMarshaler.Marshal 循环内覆盖单语句长度导致多语句批请求漏压缩的缺陷，将 stdlib compress/gzip 切换为完全 RFC 1952 兼容的 klauspost/compress/gzip（BestSpeed）并以 sync.Pool 复用解压缓冲；在 NodeTransport.AppendEntries 发起网络 RPC 前即释放 n.aeMu.RLock()，避免跨网络 RTT 持锁。")

    # ==========================================================
    # CHAPTER 5
    # ==========================================================
    add_h1(doc, "五、全量消融实验、动态追踪闭环与容灾验证")

    add_h2(doc, "5.1 单元测试与专项并发/线性一致性验证（18/18 包 100% PASS）")
    add_body(
        doc,
        "每个优化阶段完成后均执行全量受影响 Go 包单元测试（go test -timeout 5m ./tcp/pool/... ./cluster/... ./command/... ./store/... ./db/... ./http/...），18 个测试包全部零失败通过。同时新增了 4 个专项测试文件验证分布式正确性边界：command/batch_test.go（编解码与压缩往返）、db/batch_test.go（SAVEPOINT 隔离与 ON CONFLICT ROLLBACK 回退）、store/write_coalescer_test.go（3 节点 320 并发写归并为 20 批 = 16.00 reqs/batch，320 个唯一 last_insert_id 精确路由且三节点完全一致；预取消与失主报错正确传播）、store/read_index_test.go（3 节点 640 并发线性读与并发写交替执行，合并为 134 轮 VerifyLeader = 4.78 reads/round，零线性一致违例；20/20 Follower STRONG 查询 100% 跳过）。"
    )

    add_h2(doc, "5.2 科学对照说明与 18 场景四阶段消融结果")
    add_callout(
        doc,
        "实验控制严谨性说明（宿主机 NVMe fsync 漂移识别与同窗口配对基线）",
        [
            "在初测基线（t0, 00:17，Leader BoltDB 均耗时 0.843 ms/write）与四阶段消融窗口（t1, 01:25–01:42，受 Windows 本地磁盘写缓存回刷影响，BoltDB 均耗时升至 2.52–3.94 ms/write）之间观测到约 3–4× 磁盘 fsync 延迟漂移。为杜绝跨时段磁盘波动干扰，我们在 t1 窗口紧随 Opt-Full 背靠背重跑未修改基线 rqlited-baseline.exe 作为同窗口配对对照（baseline_paired_bench.json），同时在 ablation_summary.json 中完整保留 t0 与 t1 两套数据。下表统一以同窗口配对基线（Baseline t1）计算消融加速比（全部 90 轮实验均 0 错误、100% 三节点副本强一致）。"
        ],
        accent_hex="0284C7", bg_hex="F0F9FF", title_rgb=RGBColor(0x03, 0x69, 0xA1)
    )

    add_figure(doc, "fig1_ablation_throughput.png", "图 3  rqlite v10.10.2 四阶段消融实验吞吐量对比（3 节点 Raft 集群，同窗口配对基线）", width_in=6.05)

    ablation_rows = [
        ["1node_write_c1", "124.13", "118.25", "110.13", "119.50", "106.75", "0.86×", "6.50 / 32.23", "7.04 / 29.50", "+8.5%"],
        ["1node_write_c16", "198.25", "234.63", "255.88", "360.00", "241.88", "**1.22×**", "20.00 / 241.71", "67.23 / 105.99", "**+56.2%**"],
        ["1node_write_c32", "68.50", "78.50", "352.00", "332.00", "**356.00**", "**5.20×**", "462.01 / 558.64", "89.35 / 188.04", "**+66.3%**"],
        ["1node_read_lin_c32", "9,361.75", "42,363.25", "45,399.75", "39,166.00", "**39,958.88**", "**4.27×**", "0.50 / 17.00", "0.50 / 4.50", "**+73.5%**"],
        ["3node_write_c1", "38.50", "51.75", "45.13", "43.63", "**47.00**", "**1.22×**", "22.51 / 65.24", "18.51 / 53.72", "**+17.7%**"],
        ["3node_write_c8", "49.38", "76.75", "119.00", "127.88", "**110.88**", "**2.25×**", "159.10 / 229.23", "64.08 / 247.11", "-7.8%"],
        ["3node_write_c16", "50.00", "66.88", "158.00", "156.00", "**132.00**", "**2.64×**", "309.51 / 438.50", "115.51 / 505.01", "-15.2%"],
        ["3node_write_c32", "37.75", "60.00", "264.00", "228.00", "**219.88**", "**5.82×**", "696.90 / 1,504.9", "130.30 / 469.35", "**+68.8%**"],
        ["**3node_write_c64**", "45.38", "62.38", "352.00", "351.88", "**352.00**", "**7.76×**", "1,365.2 / 3,748.9", "**170.73 / 440.14**", "**+88.3%**"],
        ["3node_write_batch10", "23.50", "24.50", "58.00", "58.00", "**60.00**", "**2.55×**", "667.81 / 905.30", "259.12 / 344.79", "**+61.9%**"],
        ["**3node_follower_w_c32**", "53.63", "67.50", "192.00", "144.00", "**175.88**", "**3.28×**", "590.79 / 897.68", "**186.92 / 289.50**", "**+67.7%**"],
        ["**3node_read_weak_c32**", "11,018.0", "46,692.5", "51,661.3", "47,040.9", "**46,782.0**", "**4.25×**", "0.50 / 15.63", "**0.50 / 4.00**", "**+74.4%**"],
        ["3node_read_lin_c1", "2,347.13", "2,245.75", "2,370.63", "2,170.25", "2,218.38", "0.95×", "0.50 / 1.00", "0.50 / 1.00", "0.0%"],
        ["3node_read_lin_c8", "8,118.88", "14,068.3", "15,079.0", "15,252.4", "**15,270.9**", "**1.88×**", "0.50 / 4.00", "0.50 / 1.50", "**+62.5%**"],
        ["**3node_read_lin_c32**", "8,258.13", "32,185.5", "42,136.0", "38,599.4", "**35,087.9**", "**4.25×**", "avg 3.87 / 16.50", "**avg 0.91 / 3.00**", "**+81.8%**"],
        ["**3node_read_lin_c64**", "8,097.00", "38,974.6", "45,693.4", "43,787.6", "**40,553.4**", "**5.01×**", "avg 7.90 / 34.00", "**avg 1.57 / 6.62**", "**+80.5%**"],
        ["3node_read_strong_c32", "324.88", "411.88", "415.63", "358.75", "**369.25**", "**1.14×**", "102.42 / 154.00", "80.50 / 342.63", "P50 +21.4%"],
        ["**3node_mixed_oltp_c32**", "161.63", "230.25", "628.38", "506.00", "**513.50**", "**3.18×**", "209.12 / 579.41", "**1.00 / 334.44**", "**P50 +99.5%**"],
    ]
    add_table(
        doc,
        ["基准场景", "Base(t1)", "Opt1", "Opt1+2", "Opt1+2+3", "Opt-Full", "加速比", "Base P50/P99", "Opt P50/P99", "P99 降幅"],
        ablation_rows,
        col_widths_cm=[2.85, 1.35, 1.35, 1.35, 1.4, 1.45, 1.15, 2.05, 2.1, 1.55],
        right_align_cols={1, 2, 3, 4, 5, 6, 7, 8, 9},
        font_pt=7.4,
        caption="表 4  全 18 场景四阶段消融实验吞吐量（QPS）与延迟（ms）完整实测对照表（0 错误，100% 副本强一致）",
    )

    add_h2(doc, "5.3 写并发扩展性、混合 OLTP 442× 突破与消融架构权衡分析")
    add_figure(doc, "fig2_write_scalability_latency.png", "图 4  3 节点 Raft 集群同步写入并发扩展性与 P50/P99 尾延迟对比（C = 1 → 64）", width_in=6.3)
    add_figure(doc, "fig3_mixed_oltp_breakdown.png", "图 5  混合 OLTP 场景（C=32）三类子操作延迟对数拆解与混合总吞吐演进", width_in=6.3)

    add_table(
        doc,
        ["阶段配置", "混合总 QPS", "write_sync\navg / P50 / P99 (ms)", "read_linearizable\navg / P50 / P99 (ms)", "read_weak\navg / P50 / P99 (ms)"],
        [
            ["Baseline (t0)", "184.88", "223.46 / 213.55 / 478.64", "209.17 / 186.23 / 512.52", "6.69 / 0.51 / 242.09"],
            ["Baseline (t1)", "161.63", "265.31 / 254.93 / 574.99", "247.39 / 221.14 / 599.27", "8.36 / 0.50 / 269.06"],
            ["Opt1", "230.25", "229.40 / 223.71 / 390.01", "143.15 / 137.19 / 298.39", "0.41 / 0.50 / 1.00"],
            ["Opt1+2", "628.38", "157.55 / 148.32 / 248.29", "5.21 / 0.51 / 28.99", "0.38 / 0.50 / 1.40"],
            ["Opt1+2+3", "506.00", "187.31 / 178.15 / 308.06", "8.86 / 0.50 / 51.07", "0.37 / 0.50 / 1.03"],
            ["**Opt-Full**", "**513.50 (3.18×)**", "**196.04 / 188.78 / 349.92**", "**7.27 / 0.50 (-442×) / 66.39**", "**0.39 / 0.50 / 1.00**"],
        ],
        col_widths_cm=[2.6, 2.5, 3.85, 4.15, 3.5],
        right_align_cols={1, 2, 3, 4},
        font_pt=8.2,
        caption="表 5  3node_mixed_oltp_c32（30% 同步写 + 50% 线性读 + 20% 弱读）子操作延迟各阶段精确拆解",
    )

    add_body(
        doc,
        "消融数据清晰揭示了每一项优化的精确贡献与真实系统权衡：（1）Stage 1（Opt1）独立将高并发读由 8k–11k QPS 推升至 32k–46.7k QPS（3.9×–4.8×），并将混合负载中弱一致读 P99 由 269.06 ms 瞬间压低至 1.00 ms；（2）Stage 2（Opt1+2）是分布式写与混合负载的最大引擎——使 3 节点写从停滞的 37–45 QPS 近线性扩展至 264–352 QPS（最高 7.76×），并直接解除 leaderLoop 与 runFSM 的双堵点，令混合场景线性一致读 P50 骤降 442×（221.14 → 0.50 ms）；（3）Stage 3（Opt1+2+3）在本地回环（0.1 ms 极低 RTT）下虽因两阶段屏障与逐 waiter channel 扇出带来约 4%–8% 极限纯读 QPS 折衷，但将 c=64 线性读 P99 压低至 5.77 ms，并将跨节点 VerifyLeader 心跳削减 5.33×–6.97×、Follower 内存负载降低 43.9%，在跨机房/跨可用区（1–10 ms RTT）真实生产网络中将显著提升吞吐与稳定性，同时彻底跳过 7,360 次 Follower 端冗余 STRONG 查询。"
    )

    add_h2(doc, "5.4 优化前后在线动态追踪闭环证据（热点消亡实证）")
    add_body(
        doc,
        "对最终优化版 rqlited-opt-full.exe 使用完全相同的 bench/run_trace.ps1 重跑全量动态追踪（在线 /debug/pprof/trace 已验证返回 HTTP 200，产出 218 份优化后追踪文件及 results/tracing/before_after_trace_comparison.json），实证所有四大基线核心热点均被精准消除或大幅摊销（图 6、图 7、表 6）："
    )
    add_figure(doc, "fig4_dynamic_tracing_before_after.png", "图 6  在线动态追踪（pprof + runtime/trace）优化前后核心热点消亡量化实证", width_in=6.35)
    add_figure(doc, "fig5_distributed_efficiency_metrics.png", "图 7  分布式内部遥测指标：BoltDB 落盘效率与 Raft 共识合并比", width_in=6.3)

    add_table(
        doc,
        ["动态追踪观测维度", "基线 (rqlited-baseline)", "优化版 (rqlited-opt-full)", "实测改善幅度"],
        [
            ["3node_read_lin_c32 SQLiteDriver.Open CPU / Syscall", "80.58% / 94.04%", "**0.00% / 0.00%**", "**-100% 彻底根除**"],
            ["3node_read_lin_c32 RO 连接关闭数 (14s) / 冻结协程", "37,598 次 / 27 of 32", "**0 次 / 0 of 32**", "**-100% 彻底根除**"],
            ["3node_read_lin_c32 VerifyLeader 轮次 (14s)", "140,214 轮 (140k 读)", "**67,970 轮 (473k 读)**", "**6.97× 合并，心跳 -51.5%**"],
            ["3node_write_c32 追踪稳态 QPS / P50", "64.33 QPS / 487.00 ms", "**392.00 QPS / 55.50 ms**", "**+6.09× / -8.77×**"],
            ["3node_write_c32 Leader / Follower BoltDB 写/提交", "3.694 / 3.636", "**0.293 / 0.293 (15.96/批)**", "**-12.61× / -12.42×**"],
            ["3node_write_c32 Leader BoltDB WriteTime 占墙钟", "98.6% (14.51 ms/tx)", "**33.6% (0.75 ms/tx)**", "**单提交落盘耗时 -19.35×**"],
            ["3node_mixed_oltp_c32 fsmTarget.Subscribe 同步阻塞", "46,694.4 ms", "**0.0 ms**", "**-100% 彻底消除**"],
            ["3node_mixed_oltp_c32 Store.VerifyLeader 阻塞速率", "4,130.1 ms/s", "**154.9 ms/s**", "**-26.67×**"],
            ["3node_follower_w_c32 idleConn.activate 阻塞速率", "2,799.9 µs/s", "**108.0 µs/s**", "**-25.93×**"],
            ["3node_follower_w_c32 SetReadDeadline (activate)", "高频 IOCP 取消热点", "**70.6 µs (3s 窗)**", "**-42.0×**"],
            ["全套基准 3 节点总提交行数 / Leader BoltDB 总耗时", "6,029 行 / 74.07 s", "**18,481 行 / 29.32 s**", "**3.07× 有效提交，0.40× 盘时**"],
        ],
        col_widths_cm=[5.8, 3.6, 3.8, 3.4],
        right_align_cols={1, 2, 3},
        font_pt=8.3,
        caption="表 6  动态追踪优化前后核心底层指标量化闭环对比（基线 218 份 vs 优化版 218 份产物）",
    )

    add_h2(doc, "5.5 3 节点 Leader 硬崩溃故障转移与零数据丢失校验")
    add_body(
        doc,
        "为从工程实战上检验同步写组提交（COMMAND_TYPE_EXECUTE_BATCH）与 BoltDB NoFreelistSync 在极端故障下的持久性与一致性，通过 bench/run_failover_verify.ps1 执行了 3 节点 Leader 硬崩溃容灾测试（完整结果记录于 results/failover_verification.json，过程见图 8）。在 c=32 并发组提交以 774.40 QPS（296 批 / 4,556 请求，平均 15.4 请求/批）成功提交 4,545 行账本流水后，立即以 Stop-Process -Force 强杀 Leader node1 进程；剩余 2 节点于 2,311.2 ms 内自动选举 node2 为新主，线性一致读校验确认 4,545 / 4,545 行全部完整存活（lost_write_count = 0）；随后在降级 2 节点法定人数下继续以 293.33 QPS 零错误写入 +1,216 行；重启崩溃节点 node1 后仅用 1,029.1 ms 即恢复 /readyz 并完成全量追平，三节点本地 SQLite（?level=none）均比特级收敛于 accounts=5,000（sum=74,975,000）、ledger_events=5,761（sum_delta=230）、commit_index=applied_index=453。"
    )
    add_figure(doc, "fig6_failover_durability_timeline.png", "图 8  3 节点 Raft 集群 Leader 硬崩溃容灾与零数据丢失持久性实证时间线", width_in=6.35)

    # ==========================================================
    # CHAPTER 6
    # ==========================================================
    add_h1(doc, "六、优化后残余热点剖析与下一代演进方向")
    add_body(
        doc,
        "消除四大主瓶颈后，对 rqlited-opt-full.exe 的二次在线动态追踪客观揭示了 5 个新浮现的残余性能热点，为后续进一步突破 50k+ QPS 与亚毫秒写延迟提供了完全由实测数据驱动的演进路线："
    )
    add_bullet(doc, "1. 批压缩 klauspost/flate.NewWriter 池化（写路径第 1 分配热点）：", "3node_write_c32 中 tryCompressExecuteBatch → gzCompress 每次批压缩新建约 400 KB flate 编码器，占总分配的 53.64%（102.45 MB / 191 MB）。通过 sync.Pool 复用 *gzip.Writer 可瞬间消除过半写路径内存分配与 GC 压力。")
    add_bullet(doc, "2. 共享广播 close(round.done) 替代 readIndexCoalescer 逐协程 chansend1：", "高并发线性读下 readIndexCoalescer.runLoop 的 runtime.chansend1 占调度延迟的 58.97%（9.56 s），这正是 Opt1+2+3 在本地回环下极限 QPS 较 Opt1+2 略低 4%–8% 的根本原因；改为每轮共享单个 chan struct{} 通过一次 close() 唤醒全部读者，可消除该调度竞争。")
    add_bullet(doc, "3. 暖只读连接 Prepared Statement 缓存修复：", "RO 连接池抖动归零后，SQLiteConn.prepareWithCache → prepare 占读系统调用的 23.92%（2.94 s）；在长驻暖 RO 连接上有效命中预编译缓存预计可使 SQLite CGo 读耗时接近腰斩。")
    add_bullet(doc, "4. 顺序分段 Raft WAL（hashicorp/raft-wal）替代 BoltDB 日志存储：", "BoltDB CoW B+ 树单次提交仍需数据页与元页双次 fdatasync；换用顺序追加分段 WAL 可降至单次 fdatasync，直接将单客户端写延迟（c=1）再降约 45% 并消除写放大。")
    add_bullet(doc, "5. Follower 代理侧转发前轻量写合并：", "当前 Follower 仍逐请求经 TCP 转发至 Leader（Follower 端 net Read 阻塞 46.49 s）再在 Leader 侧合并，将写合并前移至 Follower 代理层可进一步弥合 Follower 转发写与直连 Leader 的吞吐差距。")

    # ==========================================================
    # CHAPTER 7: APPENDIX (CODE & REPRO)
    # ==========================================================
    add_h1(doc, "七、核心代码清单与一键复现附录")
    add_table(
        doc,
        ["阶段 / 产物类型", "文件路径（相对于项目根目录 rqlite-perf-opt/）", "核心内容与作用"],
        [
            ["Stage 1 补丁", "patches/01_storage_ro_pool.patch", "db/sources.go, db/state.go, store/log/log.go, store/store.go, http/service.go (+20/-4 LOC)"],
            ["Stage 2 补丁", "patches/02_raft_group_commit.patch", "store/write_coalescer.go, db/batch.go, store/fsm.go, command/batch.go 等 (+1,523/-16 LOC)"],
            ["Stage 3 补丁", "patches/03_linearizable_read_coalesce.patch", "store/read_index.go, store/store.go, store/command_processor.go (+571/-29 LOC)"],
            ["Stage 4 补丁", "patches/04_cluster_rpc_and_marshal.patch", "tcp/pool/channel.go, cluster/client.go, cluster/service.go, command/marshal.go (+267/-136 LOC)"],
            ["总合并补丁", "patches/all_optimizations.patch", "基于纯净 rqlite-orig/ 的完整 UTF-8 LF unified diff（25 文件，+2,376/-180 LOC）"],
            ["基准与容灾脚本", "bench/rqlite_bench.go, run_suite.ps1, run_failover_verify.ps1", "纯 Go OLTP 压测工具、1/3 节点 18 场景自动化消融编排与 Leader 强杀容灾脚本"],
            ["在线追踪与绘图", "bench/run_trace.ps1, scripts/generate_charts.py", "pprof + runtime/trace 四维自动采集反演脚本与 180-DPI 实验图生成脚本"],
            ["实测原始数据", "results/ablation_summary.json, failover_verification.json, tracing/", "全部 90 轮基准 JSON/CSV、容灾校验记录与优化前后共 436 份追踪剖析产物"],
        ],
        col_widths_cm=[2.8, 6.2, 7.6],
        font_pt=8.1,
        caption="表 7  项目完整可核验工程交付物清单（根目录：C:\\Users\\10443\\.gemini\\antigravity\\scratch\\rqlite-perf-opt）",
    )

    add_code_box(
        doc,
        "附录：Windows PowerShell 一键复现核心命令（使用内置便携 Go 1.27.5 + GCC 16.2.0，零环境污染）",
        """# 1. 激活项目内置 Go + GCC CGO 工具链
$base = 'C:\\Users\\10443\\.gemini\\antigravity\\scratch\\rqlite-perf-opt'
$env:PATH = "$base\\.tools\\go\\bin;$base\\.tools\\w64devkit\\bin;$env:PATH"
$env:CGO_ENABLED = '1'

# 2. 运行全部 18 个受影响 Go 包单元测试（含新增 3 节点并发组提交与线性一致性专项测试）
Set-Location "$base\\rqlite"
go test -timeout 5m ./tcp/pool/... ./cluster/... ./command/... ./store/... ./db/... ./http/...

# 3. 复现基线与完整优化版 1 节点 + 3 节点 18 场景压测（自动检验跨节点强一致并清理进程）
& "$base\\bench\\run_suite.ps1" -Binary "$base\\bin\\rqlited-baseline.exe" -OutputJson "$base\\results\\repro_base.json" -Tag base -BasePort 14001
& "$base\\bench\\run_suite.ps1" -Binary "$base\\bin\\rqlited-opt-full.exe" -OutputJson "$base\\results\\repro_opt.json"  -Tag opt  -BasePort 14001

# 4. 复现在线动态追踪（Live pprof + HTTP /debug/pprof/trace 四维反演）与 Leader 强杀容灾校验
& "$base\\bench\\run_trace.ps1"           -Binary "$base\\bin\\rqlited-opt-full.exe" -OutDir "$base\\results\\tracing\\repro" -Tag opt -BasePort 14001
& "$base\\bench\\run_failover_verify.ps1" -Binary "$base\\bin\\rqlited-opt-full.exe" -OutputJson "$base\\results\\repro_failover.json" -BasePort 14001"""
    )

    doc.save(DOCX_PATH)
    print(f"SUCCESS: Generated {DOCX_PATH} ({os.path.getsize(DOCX_PATH)/1024:.1f} KB)")


if __name__ == "__main__":
    build_report()
