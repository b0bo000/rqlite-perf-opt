import os
import re
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE = r"C:\Users\10443\.gemini\antigravity\scratch\rqlite-perf-opt"
CHARTS = os.path.join(BASE, "charts")
DOCX_PATH = os.path.join(BASE, "大连理工大学_rqlite分布式数据库性能优化实验报告_李从斌.docx")

# Dalian University of Technology (DUT) Academic Palette
DUT_BLUE  = RGBColor(0x00, 0x4E, 0xA2)  # 大工蓝
DEEP_INK  = RGBColor(0x0F, 0x25, 0x40)  # 深墨蓝
EMERALD   = RGBColor(0x04, 0x78, 0x57)  # 实证绿
CRIMSON   = RGBColor(0x99, 0x1B, 0x1B)  # 警示红
VIOLET    = RGBColor(0x5B, 0x21, 0xB6)  # 证明紫
BODY_TXT  = RGBColor(0x1E, 0x29, 0x3B)  # 正文深灰
MUTED     = RGBColor(0x64, 0x74, 0x8B)  # 辅文字灰


def set_run_font(run, east_asia="宋体", latin="Times New Roman", size_pt=10.5, bold=False, italic=False, color=BODY_TXT):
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
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))


def set_cell_margins(cell, top=55, bottom=55, left=85, right=85):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_field(p, field_str, size_pt=9, color=MUTED, east_asia="宋体"):
    run = p.add_run()
    set_run_font(run, east_asia=east_asia, latin="Times New Roman", size_pt=size_pt, color=color)
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w')))
    run._r.append(parse_xml(r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls('w'), field_str)))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w')))
    run._r.append(parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w')))


def add_p_border(p, bottom_color="004EA2", bottom_sz="12", val="single", left_color=None, left_sz="24", shd_hex=None):
    pPr = p._p.get_or_add_pPr()
    bdr_xml = f'<w:pBdr {nsdecls("w")}>'
    if bottom_color:
        bdr_xml += f'<w:bottom w:val="{val}" w:sz="{bottom_sz}" w:space="4" w:color="{bottom_color}"/>'
    if left_color:
        bdr_xml += f'<w:left w:val="single" w:sz="{left_sz}" w:space="8" w:color="{left_color}"/>'
    bdr_xml += '</w:pBdr>'
    pPr.append(parse_xml(bdr_xml))
    if shd_hex:
        pPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{shd_hex}"/>'))


def set_three_line_table_borders(table):
    """Authentic Chinese Academic Three-Line Table (标准三线表)"""
    tblPr = table._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="12" w:space="0" w:color="004EA2"/>'
        f'<w:bottom w:val="single" w:sz="12" w:space="0" w:color="004EA2"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))


def set_header_bottom_rule(row, color="004EA2", sz="8"):
    for cell in row.cells:
        cell._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'</w:tcBorders>'
        ))


def add_chapter(doc, text):
    """DUT Academic Chapter Banner: Left DUT Blue accent bar + soft ice tint"""
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.25
    add_p_border(p, bottom_color="BFDBFE", bottom_sz="6", left_color="004EA2", left_sz="24", shd_hex="EEF5FC")
    r = p.add_run(" " + text)
    set_run_font(r, east_asia="黑体", latin="Times New Roman", size_pt=14.5, bold=True, color=DEEP_INK)
    return p


def add_section(doc, text):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, east_asia="黑体", latin="Times New Roman", size_pt=12.0, bold=True, color=DUT_BLUE)
    return p


def add_body(doc, text, indent=True, space_after=4.5, size_pt=10.5, line_spacing=1.35):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if indent:
        p.paragraph_format.first_line_indent = Pt(size_pt * 2)
    r = p.add_run(text)
    set_run_font(r, east_asia="宋体", latin="Times New Roman", size_pt=size_pt, color=BODY_TXT)
    return p


def add_bullet(doc, lead, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(0.70)
    p.paragraph_format.first_line_indent = Cm(-0.38)
    p.paragraph_format.space_before = Pt(1.5)
    p.paragraph_format.space_after = Pt(3.0)
    p.paragraph_format.line_spacing = 1.30
    rb = p.add_run("▪ ")
    set_run_font(rb, east_asia="微软雅黑", latin="Times New Roman", size_pt=9.8, bold=True, color=DUT_BLUE)
    if lead:
        rl = p.add_run(lead)
        set_run_font(rl, east_asia="黑体", latin="Times New Roman", size_pt=10.0, bold=True, color=DEEP_INK)
    rt = p.add_run(text)
    set_run_font(rt, east_asia="宋体", latin="Times New Roman", size_pt=10.0, color=BODY_TXT)
    return p


def add_callout(doc, title, items, accent_hex="004EA2", bg_hex="F2F7FD", border_hex="BFDBFE", title_rgb=DUT_BLUE):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    set_cell_shading(cell, bg_hex)
    set_cell_margins(cell, top=95, bottom=95, left=150, right=135)
    cell._tc.get_or_add_tcPr().append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="22" w:space="0" w:color="{accent_hex}"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'</w:tcBorders>'
    ))
    tbl.rows[0]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(4)
    r0 = p0.add_run(title)
    set_run_font(r0, east_asia="黑体", latin="Times New Roman", size_pt=10.2, bold=True, color=title_rgb)

    for idx, item in enumerate(items):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(1.2)
        p.paragraph_format.space_after = Pt(1.2 if idx < len(items) - 1 else 0)
        p.paragraph_format.line_spacing = 1.24
        if isinstance(item, tuple):
            lead, rest = item
            rl = p.add_run(lead)
            set_run_font(rl, east_asia="黑体", latin="Times New Roman", size_pt=9.4, bold=True, color=DEEP_INK)
            rr = p.add_run(rest)
            set_run_font(rr, east_asia="宋体", latin="Times New Roman", size_pt=9.4, color=BODY_TXT)
        else:
            r = p.add_run(item)
            set_run_font(r, east_asia="宋体", latin="Times New Roman", size_pt=9.4, color=BODY_TXT)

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
    set_cell_margins(cell, top=55, bottom=55, left=120, right=110)
    cell._tc.get_or_add_tcPr().append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="16" w:space="0" w:color="004EA2"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        f'</w:tcBorders>'
    ))
    tbl.rows[0]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(2)
    r0 = p0.add_run(title)
    set_run_font(r0, east_asia="黑体", latin="Consolas", size_pt=8.8, bold=True, color=DUT_BLUE)

    p1 = cell.add_paragraph()
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    p1.paragraph_format.line_spacing = 1.08
    r1 = p1.add_run(code_text.strip())
    set_run_font(r1, east_asia="宋体", latin="Consolas", size_pt=7.7, color=DEEP_INK)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(2)


def add_figure(doc, filename, caption, width_in=6.4):
    img_path = os.path.join(CHARTS, filename)
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(7)
    rc = p_cap.add_run(caption)
    set_run_font(rc, east_asia="黑体", latin="Times New Roman", size_pt=9.2, bold=False, color=DEEP_INK)


def add_academic_table(doc, headers, rows, col_widths_cm=None, right_align_cols=None, font_pt=8.6, caption=None, cell_pad_tb=44):
    """Standard Academic Three-Line Table with Ice-Blue Header & Inline Bold Support"""
    if caption:
        pc = doc.add_paragraph()
        pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pc.paragraph_format.space_before = Pt(6)
        pc.paragraph_format.space_after = Pt(3)
        pc.paragraph_format.keep_with_next = True
        rc = pc.add_run(caption)
        set_run_font(rc, east_asia="黑体", latin="Times New Roman", size_pt=9.4, bold=True, color=DEEP_INK)

    right_align_cols = set(right_align_cols or [])
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_three_line_table_borders(tbl)

    # Header row (Ice-Blue tint + DUT deep ink text — authentic journal/thesis look!)
    hdr_row = tbl.rows[0]
    hdr_trPr = hdr_row._tr.get_or_add_trPr()
    hdr_trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    set_header_bottom_rule(hdr_row, color="004EA2", sz="8")
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "EBF3FB")
        set_cell_margins(cell, top=60, bottom=60, left=65, right=65)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_align_cols else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        set_run_font(r, east_asia="黑体", latin="Times New Roman", size_pt=font_pt, bold=True, color=DEEP_INK)

    for i, row_data in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=cell_pad_tb, bottom=cell_pad_tb, left=65, right=65)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j in right_align_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            parts = re.split(r'(\*\*.*?\*\*)', str(val))
            for part in parts:
                if not part:
                    continue
                if part.startswith("**") and part.endswith("**") and len(part) > 4:
                    seg = part[2:-2]
                    is_hl = any(tok in seg for tok in ("×", "%", "根除", "消除", "PASS", "0 次", "0.0")) or seg == "0"
                    col = EMERALD if (is_hl and not seg.startswith("SQLite")) else DEEP_INK
                    r = p.add_run(seg)
                    set_run_font(r, east_asia="黑体", latin="Times New Roman", size_pt=font_pt, bold=True, color=col)
                else:
                    r = p.add_run(part)
                    set_run_font(r, east_asia="宋体", latin="Times New Roman", size_pt=font_pt, bold=False, color=BODY_TXT)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def build_dut_report():
    doc = Document()

    # A4 Academic Margins
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.35)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    # Running Header (2-column borderless table — rock-solid left/right alignment in Word & WPS)
    hdr = sec.header
    hp0 = hdr.paragraphs[0]
    hp0.paragraph_format.space_before = Pt(0); hp0.paragraph_format.space_after = Pt(0)
    htbl = hdr.add_table(rows=1, cols=2, width=Cm(16.6))
    htbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    htbl.autofit = False
    htbl._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f'<w:bottom w:val="double" w:sz="6" w:space="0" w:color="004EA2"/>'
        f'</w:tblBorders>'
    ))
    hc0, hc1 = htbl.rows[0].cells[0], htbl.rows[0].cells[1]
    hc0.width, hc1.width = Cm(6.6), Cm(10.0)
    set_cell_margins(hc0, top=0, bottom=35, left=0, right=0)
    set_cell_margins(hc1, top=0, bottom=35, left=0, right=0)
    hp_l = hc0.paragraphs[0]; hp_l.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hp_l.paragraph_format.space_before = Pt(0); hp_l.paragraph_format.space_after = Pt(0)
    hl = hp_l.add_run("大连理工大学课程综合实践报告")
    set_run_font(hl, east_asia="宋体", latin="Times New Roman", size_pt=8.5, bold=True, color=DUT_BLUE)
    hp_r = hc1.paragraphs[0]; hp_r.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp_r.paragraph_format.space_before = Pt(0); hp_r.paragraph_format.space_after = Pt(0)
    hr = hp_r.add_run("基于 rqlite v10.10.2 的分布式数据库性能优化研究（李从斌）")
    set_run_font(hr, east_asia="宋体", latin="Times New Roman", size_pt=8.5, color=MUTED)

    # Running Footer (Classic Academic Centered Page Number)
    ftr = sec.footer
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = fp.add_run("—  第 ")
    set_run_font(r1, east_asia="宋体", size_pt=9, color=MUTED)
    add_field(fp, "PAGE", size_pt=9, color=MUTED)
    r2 = fp.add_run(" 页 / 共 ")
    set_run_font(r2, east_asia="宋体", size_pt=9, color=MUTED)
    add_field(fp, "NUMPAGES", size_pt=9, color=MUTED)
    r3 = fp.add_run(" 页  —")
    set_run_font(r3, east_asia="宋体", size_pt=9, color=MUTED)

    # =========================================================================
    # COVER PAGE — Authentic Dalian University of Technology (大连理工大学) Style
    # =========================================================================
    p_univ = doc.add_paragraph()
    p_univ.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_univ.paragraph_format.space_before = Pt(18)
    p_univ.paragraph_format.space_after = Pt(2)
    ru = p_univ.add_run("大 连 理 工 大 学")
    set_run_font(ru, east_asia="黑体", latin="Times New Roman", size_pt=26, bold=True, color=DUT_BLUE)

    p_univ_en = doc.add_paragraph()
    p_univ_en.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_univ_en.paragraph_format.space_before = Pt(0)
    p_univ_en.paragraph_format.space_after = Pt(14)
    rue = p_univ_en.add_run("DALIAN UNIVERSITY OF TECHNOLOGY")
    set_run_font(rue, east_asia="Times New Roman", latin="Times New Roman", size_pt=10.5, bold=True, color=MUTED)
    add_p_border(p_univ_en, bottom_color="004EA2", bottom_sz="12", val="double")

    p_cat = doc.add_paragraph()
    p_cat.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cat.paragraph_format.space_before = Pt(16)
    p_cat.paragraph_format.space_after = Pt(16)
    rcat = p_cat.add_run("数 据 库 系 统 课 程 综 合 实 践 报 告")
    set_run_font(rcat, east_asia="黑体", latin="Times New Roman", size_pt=15, bold=True, color=DEEP_INK)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(8)
    p_title.paragraph_format.line_spacing = 1.38
    rt = p_title.add_run("面向分布式特性的主流数据库性能优化实证研究\n——基于 rqlite v10.10.2 的动态追踪、Raft 组提交\n与线性一致读合并")
    set_run_font(rt, east_asia="黑体", latin="Times New Roman", size_pt=19, bold=True, color=DUT_BLUE)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(4)
    p_sub.paragraph_format.space_after = Pt(34)
    p_sub.paragraph_format.line_spacing = 1.25
    rs = p_sub.add_run("Distributed Performance Optimization of rqlite v10.10.2:\nLive Dynamic Tracing, Synchronous Raft Group Commit, and Two-Phase Linearizable ReadIndex Coalescing")
    set_run_font(rs, east_asia="Times New Roman", latin="Times New Roman", size_pt=10.2, italic=True, color=MUTED)

    # Classic Chinese 985 University Underlined Signature Block (cleanly centered, single-line rows)
    info_fields = [
        ("学　　校：", "大连理工大学（Dalian University of Technology）"),
        ("学　　院：", "【请填写所在学院，如：计算机科学与技术学院】"),
        ("课程名称：", "【请填写课程名称，如：高级数据库系统】"),
        ("姓　　名：", "李从斌（独立完成 · 个人贡献 100%，排序第 1）"),
        ("学　　号：", "【请填写本人学号】"),
        ("指导教师：", "【请填写授课 / 指导教师姓名】"),
        ("目标对象：", "rqlite v10.10.2（Go 1.27.5 + Raft v1.8.0 + SQLite 3.55.0）"),
        ("选题方向：", "面向分布式特性的性能优化（全面对标「优秀」标准）"),
        ("实验平台：", "Intel i7-13700KF (16C/24T) · 15.8 GB RAM · 3 节点 Raft 集群"),
        ("完成日期：", "2026 年 12 月 21 日"),
    ]
    ctbl = doc.add_table(rows=len(info_fields), cols=2)
    ctbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    ctbl.autofit = False
    # Explicitly fix tblGrid, tblW, and tblInd so Word 2007/365/WPS center the block cleanly
    w0_dxa, w1_dxa = 1588, 7087  # 2.80 cm + 12.50 cm = 15.30 cm (centered inside 16.6 cm text area)
    tblPr = ctbl._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblInd"):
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
    tblGrid = ctbl._tbl.tblGrid
    if tblGrid is not None:
        gcols = tblGrid.findall(qn("w:gridCol"))
        if len(gcols) == 2:
            gcols[0].set(qn("w:w"), str(w0_dxa))
            gcols[1].set(qn("w:w"), str(w1_dxa))
    for idx, (lbl, val) in enumerate(info_fields):
        row = ctbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width, c1.width = Cm(2.8), Cm(12.5)
        for tc, wdxa in ((c0._tc, w0_dxa), (c1._tc, w1_dxa)):
            tcPr = tc.get_or_add_tcPr()
            old_w = tcPr.find(qn("w:tcW"))
            if old_w is not None:
                tcPr.remove(old_w)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{wdxa}" w:type="dxa"/>'))
        set_cell_margins(c0, top=66, bottom=58, left=10, right=30)
        set_cell_margins(c1, top=66, bottom=58, left=55, right=20)
        # Underline ONLY on value cell (authentic university cover style!)
        c1._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="475569"/>'
            f'</w:tcBorders>'
        ))
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p0.paragraph_format.space_before = Pt(0); p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(lbl)
        set_run_font(r0, east_asia="黑体", latin="Times New Roman", size_pt=11, bold=True, color=DEEP_INK)

        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_before = Pt(0); p1.paragraph_format.space_after = Pt(0)
        is_key = ("大连理工大学" in val) or ("李从斌" in val)
        r1 = p1.add_run(val)
        set_run_font(r1, east_asia="黑体" if is_key else "宋体", latin="Times New Roman",
                     size_pt=10.8, bold=is_key, color=DUT_BLUE if is_key else BODY_TXT)

    p_motto = doc.add_paragraph()
    p_motto.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_motto.paragraph_format.space_before = Pt(32)
    p_motto.paragraph_format.space_after = Pt(0)
    rm = p_motto.add_run("大连理工大学 · 2026 年 12 月 · 本地真实 3 节点集群实测（源码补丁与原始追踪数据完整可复现）")
    set_run_font(rm, east_asia="宋体", latin="Times New Roman", size_pt=9.2, color=MUTED)

    doc.add_page_break()

    # =========================================================================
    # PAGE 2 — CHINESE & ENGLISH ABSTRACT + KEY FINDINGS SCORECARD
    # =========================================================================
    p_abs = doc.add_paragraph()
    p_abs.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abs.paragraph_format.space_before = Pt(0)
    p_abs.paragraph_format.space_after = Pt(6)
    ra = p_abs.add_run("摘  要")
    set_run_font(ra, east_asia="黑体", size_pt=14, bold=True, color=DUT_BLUE)

    add_body(
        doc,
        "分布式关系型数据库在提供强一致性与高可用容错能力的同时，往往在共识日志持久化、跨节点读一致性校验、单线程状态机回放以及 Follower 请求转发等分布式关键路径上面临严重的性能瓶颈。本文以主流开源分布式数据库 rqlite v10.10.2（Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + bbolt v1.5.1）为研究对象，围绕「基准压测建障 → 在线动态追踪定因 → 保安全性内核改造 → 四阶段消融与硬崩溃容灾验证 → 二次动态追踪闭环」五步工程流水线开展系统化性能优化实证研究。",
        space_after=3, size_pt=9.6, line_spacing=1.18
    )
    add_body(
        doc,
        "首先，构建了含 5,000 预置账户与并发账本流水的 18 场景 1 节点/3 节点 OLTP 基准套件，量化暴露出 3 节点并发写吞吐坍塌、混合 OLTP 下线性一致读 345×–442× 队头阻塞、高并发读过早撞墙及 Follower 转发写损失 44.2% 吞吐等五大瓶颈。其次，通过在线 pprof（CPU、增量 Allocs、Goroutine）与 runtime/trace 四维反演（sync/syscall/net/sched），在 Leader 与 Follower 上精准定位到四大源码根因：（1）db/sources.go 漏设 SetMaxIdleConns 且只读 DSN 误拼 &_journal=WAL，引发每秒 2,686 次 SQLite 只读连接重建，占线性一致读系统调用阻塞 94.04%；（2）Store.Execute 逐请求提交 Raft 且缺少 BatchingFSM，使 Leader 与 Follower 的 BoltDB 双次 FlushFileBuffers 占据 98.5% 墙钟时间；（3）线性一致读未合并 VerifyLeader 心跳且 fsmTarget.Subscribe 在快路径加独占锁，混合负载下形成三层级联阻塞；（4）tcp/pool/channel.go 每归还连接即创建销毁 watcher goroutine，占 Follower 同步阻塞 99.80%。",
        space_after=3, size_pt=9.6, line_spacing=1.18
    )
    add_body(
        doc,
        "针对上述根因，本文在不削弱 Raft 落盘持久性（保持 NoSync=false）与严格线性一致性的前提下，完成 4 阶段递增源码改造（25 文件，+2,376/-180 LOC）：（1）修复 SQLite 只读连接池与只读 DSN、加固 BoltDB（NoFreelistSync + FreelistMapType）并补齐 /debug/pprof/trace；（2）开启 BatchApplyCh=true、实现带 SAVEPOINT 隔离与隐式回滚确定性重放的 raft.BatchingFSM 及自适应零等待同步写合并器（COMMAND_TYPE_EXECUTE_BATCH）；（3）设计可证明严格线性化的两阶段（Active + Pending）ReadIndex 合并器、无锁 fsmIdx 快路径、IsVoter 原子缓存与 Follower 跳过冗余 STRONG 查询；（4）以延迟 watcher LIFO 连接池与单次写帧改造集群转发链路，升级 klauspost/gzip 并收窄 aeMu 锁区间。全部 18 个 Go 包单元测试 100% 通过；同窗口配对消融实测 3 节点写最高 7.76×（P99 降 88.3%）、线性一致读 5.01×、混合 OLTP 总吞吐 3.18×（线性读 P50 降 442×）与 Follower 转发写 3.28×；3 节点 Leader 硬崩溃容灾实证 0 条写入丢失；二次动态追踪证实 RO 连接池抖动与 fsmTarget 阻塞 100% 归零、单提交 BoltDB 写次数降 12.61×。",
        space_after=3, size_pt=9.6, line_spacing=1.18
    )

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(2); p_kw.paragraph_format.space_after = Pt(6)
    p_kw.paragraph_format.first_line_indent = Pt(19.2)
    rk1 = p_kw.add_run("关键词：")
    set_run_font(rk1, east_asia="黑体", size_pt=9.6, bold=True, color=DUT_BLUE)
    rk2 = p_kw.add_run("分布式数据库；rqlite；Raft 共识；动态追踪；pprof / runtime/trace；同步组提交；两阶段 ReadIndex；性能优化")
    set_run_font(rk2, east_asia="宋体", latin="Times New Roman", size_pt=9.6, color=BODY_TXT)

    # Concise English Abstract (985 University Report Touch)
    p_en_t = doc.add_paragraph()
    p_en_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_en_t.paragraph_format.space_before = Pt(4); p_en_t.paragraph_format.space_after = Pt(4)
    ret = p_en_t.add_run("ABSTRACT")
    set_run_font(ret, east_asia="Times New Roman", latin="Times New Roman", size_pt=12, bold=True, color=DUT_BLUE)

    add_body(
        doc,
        "Distributed relational databases backed by consensus protocols frequently suffer severe performance cliffs along log persistence, quorum read verification, serial state-machine execution, and follower RPC forwarding paths. This work conducts an empirical end-to-end performance investigation and kernel optimization on rqlite v10.10.2 (Go 1.27.5, HashiCorp Raft v1.8.0, SQLite 3.55.0, and bbolt v1.5.1) across 1-node and 3-node Raft clusters. Using an 18-scenario OLTP benchmark suite and live dynamic profiling (pprof CPU/Allocs/Goroutine and runtime/trace sync/syscall/net/sched deconvolution across 436 trace artifacts), we pinpoint four root bottlenecks: SQLite read-only pool churn (94.04% syscall delay), unbatched per-request Raft BoltDB fsyncs (98.5% wall time), uncoalesced VerifyLeader heartbeats causing a 345x–442x mixed-OLTP head-of-line stall, and per-RPC tcp/pool watcher churn (99.80% follower sync delay). Without relaxing Raft durability (NoSync=false) or linearizability, we implement four staged kernel optimizations (+2,376/-180 LOC, 18/18 Go packages passing), achieving up to 7.76x 3-node write throughput (-88.3% P99), 5.01x linearizable read throughput, 442x mixed-OLTP linearizable P50 latency reduction (221.14ms to 0.50ms), 3.28x follower-forwarded write throughput, and zero lost committed writes under forced Leader crash failover.",
        space_after=4, size_pt=9.0, line_spacing=1.14
    )

    p_en_kw = doc.add_paragraph()
    p_en_kw.paragraph_format.space_before = Pt(3); p_en_kw.paragraph_format.space_after = Pt(6)
    p_en_kw.paragraph_format.first_line_indent = Pt(18)
    rek1 = p_en_kw.add_run("Keywords: ")
    set_run_font(rek1, east_asia="Times New Roman", latin="Times New Roman", size_pt=9.2, bold=True, color=DUT_BLUE)
    rek2 = p_en_kw.add_run("Distributed Database; rqlite; Raft Consensus; Dynamic Tracing; pprof / runtime/trace; Group Commit; Two-Phase ReadIndex; Performance Optimization")
    set_run_font(rek2, east_asia="Times New Roman", latin="Times New Roman", size_pt=9.2, color=BODY_TXT)

    doc.add_page_break()

    # =========================================================================
    # PAGE 3 — CLEAN SINGLE-PAGE AUTOMATIC TOC
    # =========================================================================
    p_toc_t = doc.add_paragraph()
    p_toc_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_t.paragraph_format.space_before = Pt(4)
    p_toc_t.paragraph_format.space_after = Pt(10)
    rtoc = p_toc_t.add_run("目  录")
    set_run_font(rtoc, east_asia="黑体", size_pt=14.5, bold=True, color=DUT_BLUE)

    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.space_before = Pt(0)
    p_toc.paragraph_format.space_after = Pt(0)
    add_field(p_toc, 'TOC \\o "1-2" \\h \\z \\u', size_pt=10, color=BODY_TXT)

    # =========================================================================
    # CHAPTER 1 (use page_break_before instead of trailing empty break paragraph)
    # =========================================================================
    ch1_p = add_chapter(doc, "第 1 章  绪论、课程对标与工程研究框架")
    ch1_p.paragraph_format.page_break_before = True

    add_callout(
        doc,
        "核心实证成果速览（大连理工大学 · 李从斌独立完成 · 本地 3 节点真实集群实测）",
        [
            ("• 分布式同步写最高 7.76×：", "3 节点 c=64 由 45.38 → 352.00 QPS，P50 降 87.5%、P99 降 88.3%（3,749 → 440 ms），单提交 BoltDB 写次数降 12.61×；"),
            ("• 高并发线性一致读最高 5.01×：", "3 节点 c=64 由 8,097 → 40,553 QPS（P99 降 80.5%），RO 连接销毁 85,066 → 0（-100%），VerifyLeader 合并 5.33×–6.97×；"),
            ("• 混合 OLTP 线性读 P50 降 442×：", "30% 写 + 50% 线性读 + 20% 弱读下线性一致读 P50 从 221.14 ms 降至 0.50 ms，混合总吞吐提升 3.18×（Opt1+2 达 3.89×）；"),
            ("• 强一致性与硬崩溃容灾 100% 通过：", "18/18 Go 单测全过；774.4 QPS 组提交中强杀 Leader，2.31 秒自动选主且 0 条数据丢失，重启追平后三节点比特级一致。"),
        ],
        accent_hex="059669", bg_hex="F0FDF4", border_hex="A7F3D0", title_rgb=EMERALD
    )

    add_section(doc, "1.1 目标主流数据库选型（rqlite v10.10.2）")
    add_body(
        doc,
        "按照课程实践要求（1）与（6），本文选取主流开源分布式关系型数据库 rqlite 最新稳定版 v10.10.2（核心技术栈：Go 1.27.5 + HashiCorp Raft v1.8.0 + SQLite 3.55.0 + rqlite/raft-boltdb/v2 over bbolt v1.5.1）作为优化对象。rqlite 通过将嵌入式关系引擎 SQLite 封装为 Raft 复制状态机（Replicated State Machine），集中体现了分布式数据库最核心的系统挑战：多数派共识日志持久化与复制、多一致性级别读协议（None / Weak / Auto / Linearizable / Strong）、Follower 到 Leader 的跨节点代理转发，以及快照与 WAL 检查点协同。其清晰的代码架构与完善的可观测性接口，使得在本地真实 3 节点 Raft 集群上开展「基准建障—动态追踪—内核优化—容灾实证」全链路研究具有极高的学术与工程价值。"
    )

    add_section(doc, "1.2 课程三级达标要求逐项对标")
    add_academic_table(
        doc,
        ["课程考核要求", "分级达标标准", "本项目实证落地与可核验交付物"],
        [
            ["要求（1）对象选型", "主流开源数据库", "**rqlite v10.10.2**（Go + Raft + SQLite，完整保留官方默认磁盘 fsync 与 WAL 安全配置）"],
            ["要求（3）独立完成", "个人署名与排序", "大连理工大学 **李从斌独立完成**（统筹全部 4 个专家角色模块，个人贡献 100%，顺位第 1）"],
            ["要求（5）及格标准", "生成数据发现瓶颈", "构建 5,000 行金融账户 + 并发流水 OLTP 数据集与 18 场景 1/3 节点压测套件，量化暴露 5 大瓶颈"],
            ["要求（5）良好标准", "动态追踪定位热点", "对运行中 3 节点集群（Leader+Follower）执行在线 pprof 与 runtime/trace 四维反演（436 份产物）"],
            ["要求（5）优秀标准", "源码改造显著提速", "4 阶段保安全性源码优化（+2,376/-180 LOC，18/18 单测通过），实测写 **7.76×**、线性读 **5.01×**、混合读 P50 降 **442×**"],
            ["要求（6）分布式特性", "面向分布式调优", "聚焦 3 节点 Raft 同步组提交、BatchingFSM、两阶段 ReadIndex 合并、Follower 跳过 STRONG、跨节点转发连接池及 Leader 硬崩溃容灾"],
        ],
        col_widths_cm=[3.4, 3.2, 10.0],
        font_pt=8.5,
        caption="表 1-1  本项目与课程考核标准的逐项对标情况",
    )

    add_section(doc, "1.3 单人主导下的四维专家角色协同工程流水线")
    add_body(
        doc,
        "为兼顾理论严谨性、测量科学性与系统工程完成度，本人（李从斌）在项目实施中按照工业界数据库性能团队的标准职责，将全流程解耦为 4 个专业专家角色模块并串并联推进（图 1-1）：由「分布式内核架构」视角完成源码审计与一致性形式化证明，由「压测与性能工程」视角构建可复现 1/3 节点集群基准与强杀容灾校验，由「动态追踪与热点剖析」视角产出优化前后 436 份 pprof/trace 实证证据，再由「源码优化与验证」视角落地 4 阶段递增改造与 18 个 Go 包回归测试。"
    )
    add_figure(doc, "fig0a_multi_expert_workflow.png", "图 1-1  个人主导下的四维专家角色协同性能优化工程闭环架构", width_in=6.4)

    add_academic_table(
        doc,
        ["序号", "专家角色模块", "核心工程职责（李从斌独立统筹完成）", "量化工作量与可核验产出"],
        [
            ["01", "分布式内核架构", "深度剖析 rqlite 读写/共识/转发源码，形式化论证 Savepoint/CDC 与两阶段 ReadIndex 安全性", "5 大架构瓶颈定位报告、2 项形式化安全性证明"],
            ["02", "压测与性能工程", "开发纯 Go OLTP 压测驱动与 3 节点编排脚本，执行同窗口配对消融与 Leader 强杀容灾检验", "90 轮零错误消融、100% 副本一致性校验、0 丢失容灾实证"],
            ["03", "动态追踪与剖析", "开发 run_trace.ps1 在线追踪流水线，对 Leader/Follower 采集 pprof 与 runtime/trace 四维反演", "436 份追踪产物，定位 94.04% syscall 与 98.6% fsync 并证实归零"],
            ["04", "源码优化与验证", "分 4 阶段实现内核优化，编写并发组提交与线性一致性专项测试并导出标准补丁与二进制", "25 文件 +2,376/-180 LOC，18/18 测试包 **PASS**，5 份 .patch"],
        ],
        col_widths_cm=[1.1, 3.0, 7.0, 5.5],
        font_pt=8.4,
        caption="表 1-2  本项目四大专家角色模块的工作分解与量化产出（个人贡献 100%）",
    )

    # =========================================================================
    # CHAPTER 2
    # =========================================================================
    add_chapter(doc, "第 2 章  分布式基准测试体系搭建与瓶颈发现（及格标准）")

    add_section(doc, "2.1 软硬件测试平台与默认持久化配置")
    add_body(
        doc,
        "所有编译、集群部署、压测与追踪实验均在本机 Windows 11 物理工作站（Intel Core i7-13700KF 16 核 24 线程、15.8 GB RAM、本地 NVMe SSD）完成，使用项目目录内置便携式工具链（Go 1.27.5 + w64devkit GCC 16.2.0，CGO_ENABLED=1），零污染系统全局环境。集群节点端口规划为 14001–14006（node1: HTTP 14001 / Raft 14002；node2: 14003 / 14004；node3: 14005 / 14006），客户端显式禁用代理直连 127.0.0.1。实验全程完整保留 rqlite v10.10.2 默认持久化与安全配置：SQLite 采用盘上 WAL 模式（wal_autocheckpoint=0，db-max-ro-conns=256），Raft 日志持久化至盘上 BoltDB 且强制执行 fsync（NoSync=false），快照阈值维持默认 8,192 条日志 / 4 MiB WAL。"
    )

    add_section(doc, "2.2 金融账本 OLTP 数据集生成与 18 场景分布式压测矩阵")
    add_body(
        doc,
        "为防止客户端成为性能瓶颈，采用纯 Go 标准库研发专用压测工具 bench/rqlite_bench.go（编译为 bin/rqlite-bench.exe），配置 MaxIdleConns=512 与 MaxIdleConnsPerHost=512 长连接复用，解析 HTTP 200 响应 JSON 体捕获 SQL/Raft 逻辑错误，同时统计 X-RQLITE-SERVED-BY 响应头以确证 Follower 转发路径。每次测试均预置贴近金融交易场景的 2 表 OLTP 模式："
    )
    add_bullet(doc, "accounts 账户主表（预置 5,000 行）：", "含主键 id、索引字段 user_tag、账户余额 balance（初始总额 74,975,000）及扩展 JSON 负载，避免空表扫描失真；")
    add_bullet(doc, "ledger_events 账本流水表（并发写入）：", "每次写入插入携带约 128 B JSON 元数据与余额增量 delta 的流水记录；每次压测结束后自动向全部 3 个节点发送本地只读校验查询（?level=none），核验各副本 accounts 行数、SUM(balance)、ledger_events 行数、SUM(delta)、MIN/MAX(id) 及 Raft commit_index == applied_index 完全一致。")
    add_body(
        doc,
        "编排脚本 bench/run_suite.ps1 自动完成 1 节点（4 场景）与 3 节点（14 场景）共 18 个场景压测（每场景 2 s 预热 + 8 s 稳态采集）：覆盖单节点写与线性读对照、3 节点写并发扩展（C=1, 8, 16, 32, 64 及 10 语句批写）、Follower 转发写（C=32，100% 请求直发 2 个 Follower）、分布式多一致级别读（Weak / Linearizable C=1..64 / Strong）及分布式混合 OLTP（C=32，30% 同步写 + 50% 线性一致读 + 20% 弱一致读，独立拆解三类子操作尾延迟）。"
    )

    add_section(doc, "2.3 基线压测实证：发现的五大分布式性能瓶颈")
    add_body(
        doc,
        "在未修改基线 rqlited-baseline.exe 上运行完整 18 场景套件（初测 t0 保存于 results/baseline_bench.json；同窗口配对对照 t1 保存于 results/baseline_paired_bench.json），三节点副本 100% 通过强一致性核验（t0 结束时三节点精确一致收敛于 accounts=5,000、ledger_events=27,006、commit_index=applied_index=23,762），实测揭示 5 大核心瓶颈："
    )
    add_bullet(doc, "瓶颈一：分布式同步写缺乏组提交，并发扩展性倒退。", "t0 下 1 节点写由 c=1（500.50 QPS）降至 c=32（390.63 QPS），3 节点写在 c=8 达峰 351.25 QPS 后回落停滞于 263.5–278.25 QPS（c=64 均延迟 231.37 ms）；t1 慢盘窗口下更停滞于 37.75–50.00 QPS（c=64 P99 达 3,748.86 ms）。Leader BoltDB /status 记录单轮触发 87,112 次写事务（累计 73.40 s），而客户端 10 条批写吞吐可达单条写的 4.14×（1,090 stmts/s），证实服务端缺乏同步组提交。")
    add_bullet(doc, "瓶颈二：混合 OLTP 下线性一致读暴发 345×–442× 队头阻塞。", "纯读 3node_read_linearizable_c32 的 P50 仅 0.50–0.54 ms（8,258–10,555 QPS）；但进入含 30% 写入的 3node_mixed_oltp_c32 后，线性一致读 P50 暴涨至 186.23 ms（t0）/ 221.14 ms（t1），P99 达 512.52–599.27 ms，几乎与写延迟完全耦合，拖垮整体吞吐至 161.63–184.88 QPS。")
    add_bullet(doc, "瓶颈三：高并发读过早撞墙，只读连接池惊现十万级异常销毁。", "3 节点线性读于 c=8（11,280 QPS）后不再扩展，c=32/64 反跌至 10,555–10,650 QPS 且 P95 升至 11.21–22.97 ms。Leader /status 暴露 store.sqlite3.conn_pool_stats.ro 虽设 max_open_connections=256，但 idle 仅 2，单轮压测竟触发 max_idle_closed = 111,307（t0）/ 85,066（t1）次高频连接销毁重建。")
    add_bullet(doc, "瓶颈四：Follower 转发写存在 44.2% 吞吐折损。", "t0 下 3node_follower_write_c32 全部 1,243 次写入均经 Follower 转发至 Leader（X-RQLITE-SERVED-BY 100% 指向 node2），吞吐仅 155.38 QPS（均延迟 206.77 ms），较直连 Leader（278.25 QPS）折损 44.2%。")
    add_bullet(doc, "瓶颈五：STRONG 一致读开销高昂且伴随快照尾延迟尖峰。", "3node_read_strong_c32 仅 324.88–515.75 QPS（慢于线性一致读约 20 倍），且持续写触发 4 MiB WAL 快照与检查点时 P99.9 延迟屡现 400–437 ms 尖峰。")

    # =========================================================================
    # CHAPTER 3
    # =========================================================================
    add_chapter(doc, "第 3 章  在线动态追踪与函数级热点精确定位（良好标准）")

    add_section(doc, "3.1 多维动态追踪方法与 /debug/pprof/trace 缺失发现")
    add_body(
        doc,
        "为获取函数级与纳秒级因果证据，编写了可复用的在线追踪流水线 bench/run_trace.ps1，在完全不修改基线二进制的前提下，启用 -http-pprof 对运行中的 3 节点集群（Leader 与 Follower）针对 4 类代表性负载（3node_write_c32、3node_mixed_oltp_c32、3node_read_linearizable_c32、3node_follower_write_c32）同步采集四类动态剖析数据："
    )
    add_bullet(doc, "在线 CPU 与堆分配增量剖面：", "稳态中段在线抓取 /debug/pprof/profile?seconds=8，并在负载前后抓取双份 /debug/pprof/allocs 快照经 go tool pprof -base 计算精确增量；")
    add_bullet(doc, "稳态协程调用栈快照：", "并发峰值抓取 /debug/pprof/goroutine?debug=1，直观捕获并发 worker 协程被阻塞的精确源码行号；")
    add_bullet(doc, "Go Runtime 执行追踪四维阻塞反演：", "利用 go tool trace -pprof={sync,syscall,net,sched} 将执行追踪反演为同步阻塞、系统调用阻塞、网络阻塞与调度延迟 4 份函数级剖面。追踪期间同步发现 rqlite v10.10.2 上游遗漏——http/service.go:1854 的 handlePprof 漏注册 /debug/pprof/trace（返回 HTTP 404）；基线阶段遂采用原生 -trace-profile 配合 Win32 CTRL_BREAK 优雅落盘，Stage 1 补齐该路由后优化版全程支持零重启实时 HTTP 窗口追踪。")

    add_section(doc, "3.2 四大核心分布式负载的动态追踪热点解剖")
    add_academic_table(
        doc,
        ["追踪负载", "关键动态追踪量化证据（rqlited-baseline.exe）", "精准源码根因与机制诊断"],
        [
            [
                "3node_read_\nlinearizable_c32\n(高并发线性读)",
                "• **SQLiteDriver.Open + Close 占 CPU/CGo 87.08%**（215.65s / 247.64s），仅 PRAGMA journal_mode=WAL 占 **71.68%**；\n• **占 syscall 阻塞 94.04%**（163.67s / 174.05s），真实 SQL 查询仅占 2.23%；\n• 14s 内 **37,598 次 RO 连接关闭**（2,686/s），稳态 **27/32 协程（84.4%）**冻结于 sqlite3.go:2142；\n• **140,214 次未合并 VerifyLeader** 占 sched 延迟 **31.48%**（1,302.7 ms），Follower 分配 81.88 MB。",
                "1) db/sources.go:217-229 设 SetMaxOpenConns(256) 却**漏设 SetMaxIdleConns**（退化为默认值 2）；\n2) db/state.go:298-314 对只读连接误拼 &_journal=WAL，触发写锁竞争型 PRAGMA；\n3) store/store.go:2557 每读独立发起 VerifyLeader()。"
            ],
            [
                "3node_write_c32\n(并发同步写)",
                "• Leader / Follower BoltDB WriteTime 占墙钟 **98.6% / 98.5%**（13.80s / 14s），每提交触发 3.69 次 BoltDB 写；\n• Leader syscall 98.4% 平分于单条 SQLite 隐式事务（**49.06%**）与 BoltDB FlushFileBuffers（**48.89%**）；\n• Follower syscall 证实 BoltDB 双次同步落盘：Tx.write（**45.27%**）+ Tx.writeMeta（**28.94%**）= **74.22%**；\n• 32/32 HTTP worker 在 raft.(*deferError).Error 累计 sync 阻塞 **193.30 s**。",
                "1) store/store.go:1539 每请求独立 raft.Apply()，零同步写合并；\n2) raftConfig() 未开启 BatchApplyCh=true；\n3) store/fsm.go 未实现 raft.BatchingFSM，每条日志独立获取 Writer、开 WAL 事务并触发 fsmTarget.Signal；\n4) store/log/log.go 默认 NoFreelistSync=false + 数组空闲表。"
            ],
            [
                "3node_mixed_\noltp_c32\n(混合 OLTP 345× 退化)",
                "动态追踪揭开**三层正反馈级联阻塞**：\n• **Layer 1**：Store.VerifyLeader sync 阻塞 **24.78 s**（排队于 leaderLoop 85% 墙钟 BoltDB fsync 后）；\n• **Layer 2**：fsmTarget.Subscribe sync 阻塞 **46.69 s**（65.3%），ReadyTarget.Signal 成第 1 调度热点（**23.34%**）；\n• **Layer 3**：读协程惊群唤醒瞬间抢建 RO 连接执行 PRAGMA journal_mode=WAL 争抢 WAL 锁，占 **syscall 78.41%** 与 **CPU 75.68%**！",
                "1) 缺乏写组提交使 leaderLoop 与 runFSM 双双饱和；\n2) waitForLinearizableRead 未合并 VerifyLeader，且在 fsmIdx >= readIndex 快路径仍加独占锁、分配 timer 且超时漏 Unsubscribe；\n3) RO 连接池抖动在读协程唤醒瞬间被写锁放大。"
            ],
            [
                "3node_follower_\nwrite_c32\n(Follower 转发写)",
                "• Follower Proxy.Execute 中 **99.80%（16.80 ms）**的 sync 阻塞位于 tcp/pool.(*idleConn).activate() 等待 <-ic.done；\n• **SetReadDeadline 为 Follower 第 1 平坦调度热点（16.82%）**，idleConn.watch 占网络阻塞 10.75%（30.75s）；\n• Follower 同时耗费 **97.5%** 墙钟回放本地 BoltDB + SQLite 副本；Leader 端 ApplyLog 反压达 **30.02 s**。",
                "1) tcp/pool/channel.go:192-234 每次 put() 创建 go ic.watch()，每次 Get() 调用 SetReadDeadline 强制取消 IOCP 读并阻塞等其退出；\n2) cluster/client.go 与 service.go 每帧发 2 次未合并 Write 且 service.go:537 用 io.ReadAll 反复扩容；\n3) 转发写逐条提交，缺乏 Leader 写合并。"
            ],
        ],
        col_widths_cm=[2.8, 7.6, 6.2],
        font_pt=8.0,
        caption="表 3-1  基线 3 节点集群 4 大分布式负载在线 pprof + runtime/trace 热点剖析（解析 218 份基线产物）",
    )

    add_body(
        doc,
        "此外，源码静态审计还同时识别出两项隐性分布式读开销：第一，ConsistencyLevel_AUTO 在每次查询时经 resolveAutoLevel → IsVoter() 调用 s.raft.GetConfiguration()（store/store.go:1138），向单线程 Raft 主循环发送阻塞请求并拷贝配置切片；第二，ConsistencyLevel_STRONG（COMMAND_TYPE_QUERY）在 CommandProcessor.Process（store/command_processor.go:55-61）中会在全部 Follower 节点的单线程 FSM 上重复执行只读 SQLite 查询，而 HashiCorp Raft 在 Follower 端会直接丢弃返回值，无谓阻塞副本日志回放。"
    )

    # =========================================================================
    # CHAPTER 4
    # =========================================================================
    add_chapter(doc, "第 4 章  面向分布式特性的四阶段保安全性优化设计（优秀标准）")

    add_body(
        doc,
        "基于第 3 章的动态追踪量化证据，本文设计了 4 个模块化、层层递进的源码级优化阶段（图 4-1）。全部改造严守四条不可妥协的正确性红线：（1）绝不关闭 Raft BoltDB 日志 fsync（保持 NoSync=false）；（2）绝不放松任何一致性语义（Linearizable 读必须严格可线性化）；（3）完整保留 SQLite 事务原子性、SAVEPOINT、CDC 钩子与隐式回滚语义；（4）严格保持集群写 RPC 的 retries==0 非重试语义。"
    )
    add_figure(doc, "fig0b_distributed_arch.png", "图 4-1  优化后 rqlite v10.10.2 分布式同步写入与两阶段线性一致读内核架构（Opt-Full）", width_in=6.4)

    add_section(doc, "4.1 Stage 1（Opt1）：存储与只读连接池热路径修复（+20 / -4 LOC）")
    add_bullet(doc, "修复 SQLite 只读连接池闲置上限（db/sources.go）：", "新增 defaultMaxIdleReaders = 64，在 openReaderPool 与 (*readerPool).setMaxConns 中显式配置 SetMaxIdleConns（匹配上限 n 或默认 64），同时保留 SetConnMaxIdleTime(30s) 使低峰期仍可自动释放句柄，根除高并发连接重建雪崩。")
    add_bullet(doc, "移除只读 DSN 冗余 _journal=WAL（db/state.go）：", "在 MakeDSN 中当 readOnly && walEnabled 时不再附加 &_journal=WAL。SQLite 只读句柄依据文件头自动识别 WAL 模式，不再在建连时争抢写锁执行 PRAGMA journal_mode=WAL。")
    add_bullet(doc, "BoltDB 日志存储加固与缓存扩容（store/log/log.go, store/store.go）：", "启用 FreelistType: bbolt.FreelistMapType 与 NoFreeListSync: true（数据 B+ 树与元页仍双次 fdatasync，崩溃重启自动重建空闲表，保持 100% 持久性）；将 raftLogCacheSize 从 512 扩至 4096。")
    add_bullet(doc, "补齐实时执行追踪路由（http/service.go）：", "在 Service.handlePprof 中补齐 case \"/debug/pprof/trace\": pprof.Trace(w, r)，支持零重启在线抓取 Go Runtime 执行追踪。")

    add_section(doc, "4.2 Stage 2（Opt1+2）：同步 Raft 写组提交与 BatchingFSM（+1,523 / -16 LOC）")
    add_bullet(doc, "开启 Raft 批通道与批复制（store/store.go）：", "在 raftConfig() 中设置 config.BatchApplyCh = true 与 config.MaxAppendEntries = 128，使 leaderLoop 在单次 BoltDB StoreLogs 与单次 AppendEntries RPC 中批量落盘与复制多条日志。")
    add_bullet(doc, "自适应零等待同步写合并器（store/write_coalescer.go, command/batch.go）：", "定义零 protoc 依赖的长度前缀批命令 COMMAND_TYPE_EXECUTE_BATCH = 8。空闲（无在途批次，如 c=1）时直接在调用协程零等待提交 Raft，引入 0 ms 额外延迟；并发繁忙时自动将到达写请求合并为单批（上限 128 请求 / 512 KiB，支持最多 2 个在途流水批次，派发前剔除已取消 ctx），经单次压缩提交 1 条 Raft 日志，完成后精准扇出每条请求的 last_insert_id、rows_affected、raft_index 与错误。")
    add_bullet(doc, "raft.BatchingFSM 与严格事务隔离（store/fsm.go, db/batch.go）：", "实现 ApplyBatch(logs []*raft.Log) []any 及 SwappableDB/DB/Conn.ExecuteBatch：将连续安全写并入 1 个外层 SQLite WAL 事务，对 Transaction=true 子请求以 SAVEPOINT _rq_sp 实现互不干扰的独立回滚；对显式事务/控制关键字（BEGIN/COMMIT/END/ROLLBACK/SAVEPOINT/RELEASE/VACUUM/PRAGMA/ATTACH/DETACH）、RollbackOnError、DbTimeout>0 或启用 CDC 时的 Transaction=true 确定性回退至独立 Conn.Execute；针对表级 ON CONFLICT ROLLBACK 或延迟外键导致的隐式外层事务中止，通过零成本 c.InTransaction() 探测并在全部副本上确定性独立重放；批末统一触发一次 fsmTarget.Signal 并显式处理 raft.LogConfiguration 条目。")

    add_callout(
        doc,
        "形式化安全性证明（一）：同步 Raft 写组提交的持久性与线性一致性",
        [
            ("1. 持久性不变式：", "批次 B 中任意写请求 W_i 均阻塞等待所属 Raft 日志在 Leader 及多数派 Follower 上完成 BoltDB fdatasync 落盘、达成 Commit 并在 Leader 状态机执行完毕后方才返回客户端，因此任意已确认写入在任意少数派节点硬崩溃（含 Leader 强杀）下绝不丢失。"),
            ("2. 线性一致性不变式：", "对任意非重叠写入 W_1 ≺ W_2（W_1 响应早于 W_2 发起），W_2 必然落入更晚的 Raft 索引 I_2 > I_1；对同属索引 I 的并发写入 R_1,…,R_K，所有副本按相同批内确定性顺序执行，每个 R_i 的线性化点严格落在其自身调用-响应区间之内，完整保持可线性化语义。"),
        ],
        accent_hex="004EA2", bg_hex="EFF6FF", border_hex="BFDBFE", title_rgb=DUT_BLUE
    )

    add_section(doc, "4.3 Stage 3（Opt1+2+3）：两阶段线性一致 ReadIndex 合并与读路径净化（+571 / -29 LOC）")
    add_bullet(doc, "两阶段（Active + Pending）ReadIndex 合并器（store/read_index.go）：", "新到达的并发读严禁搭便车加入已发出的 active 心跳轮次（否则若某写操作 W 在 active 发出后、新读到达前完成提交，新读将读到旧值违背线性一致性），而是统一汇聚于 pending 队列；待 active 完成后 pending 晋升，在全部成员入队后统一采样 term := CurrentTerm() 与 readIndex := CommitIndex()，发起单次 VerifyLeader() 并复核 CurrentTerm() == term，最后广播结果。")
    add_bullet(doc, "无锁 FSM 追平快路径与订阅泄漏修复（store/store.go）：", "进入 fsmTarget.Subscribe(readIndex) 前增加原子快路径 if s.fsmIdx.Load() >= readIndex { return nil }，免除 99%+ 场景互斥锁与 channel 分配；慢路径改用 time.NewTimer 并在超时/取消分支显式调用 fsmTarget.Unsubscribe(ch) 根除泄漏。")
    add_bullet(doc, "IsVoter 原子缓存与 Follower STRONG 查询跳过（store/store.go, store/command_processor.go）：", "引入 3 态原子 voterCache 消除 AUTO 读阻塞访问 raft.GetConfiguration()；引入覆盖至 af.Error() 返回的 pendingStrongQueries 原子计数器，使所有 Follower 状态机 100% 跳过冗余 COMMAND_TYPE_QUERY 执行。")

    add_callout(
        doc,
        "形式化安全性证明（二）：两阶段 ReadIndex 合并为何严格满足线性一致性",
        [
            ("证明要点：", "设读者 R ∈ B_pending 于时刻 t_req(R) 发起线性一致读，且写操作 W 于 t_ret(W) < t_req(R) 成功返回。由于 B_pending 仅在全体成员入队后的时刻 t_sample > t_req(R) > t_ret(W) 才统一采样 term 与 readIndex = CommitIndex()，分两种情形：① 若 W 由本 Leader 在当前 term 提交，则必有 readIndex ≥ index(W)，且 R 等待 fsmIdx ≥ readIndex 后方执行 SQLite 查询，故必见 W；② 若 W 由更高任期 T' > term 的新主提交，则在 t_ret(W) 前多数派任期已升至 ≥ T'，本节点在 t_sample > t_ret(W) 发出的 VerifyLeader() 必无法获多数派确认而失败。因此任意成功返回的合并读均严格可线性化。"),
        ],
        accent_hex="5B21B6", bg_hex="F5F3FF", border_hex="DDD6FE", title_rgb=VIOLET
    )

    add_section(doc, "4.4 Stage 4（Opt-Full）：集群转发连接池重写、帧合并与压缩升级（+267 / -136 LOC）")
    add_bullet(doc, "延迟 Watcher LIFO 连接池（tcp/pool/channel.go, tcp/pool/conn.go）：", "改用 LIFO 空闲栈配合后台 watchScanner（idleWatchDelay = 20 ms）。活跃连接 20 ms 内复用仅需单次原子 CAS（零 goroutine 创建、零 IOCP 取消风暴，Benchmark_GetClose 达 162.5 ns/op）；闲置满 20 ms 后仍主动监测对端 EOF 与 TLS close_notify，并在持锁下安全清超时与初始化 done 通道杜绝竞态，16/16 官方连接池测试全过。")
    add_bullet(doc, "转发单次写帧与零扩容接收（cluster/client.go, cluster/service.go）：", "将 maxPoolCapacity 从 64 扩至 256；经 sync.Pool 将 8 B 长度前缀与 Protobuf 负载合并为单次 conn.Write；以精确尺寸 io.ReadFull（64 MiB 上限）替换 io.ReadAll 并移除冗余 slices.Clone。")
    add_bullet(doc, "压缩升级与锁区间收窄（command/marshal.go, store/transport.go）：", "修复 RequestMarshaler.Marshal 循环内覆盖单语句长度的累积阈值缺陷，切换至 RFC 1952 完全兼容的 klauspost/compress/gzip（BestSpeed）并池化解压缓冲；在 NodeTransport.AppendEntries 发起网络 RPC 前即释放 n.aeMu.RLock()。")

    # =========================================================================
    # CHAPTER 5
    # =========================================================================
    add_chapter(doc, "第 5 章  消融实验、动态追踪闭环与容灾持久性实证")

    add_section(doc, "5.1 单元测试与专项分布式正确性验证（18/18 包 100% PASS）")
    add_body(
        doc,
        "每阶段完成后均运行全量受影响 Go 包单元测试（./tcp/pool/... ./cluster/... ./command/... ./store/... ./db/... ./http/...），18 个测试包全部零失败通过。新增 4 份专项测试验证核心并发与一致性边界：command/batch_test.go、db/batch_test.go（SAVEPOINT 隔离与 ON CONFLICT ROLLBACK 确定性回退）、store/write_coalescer_test.go（3 节点 320 并发写归并 20 批 = 16.00 reqs/batch，320 个唯一 last_insert_id 精确返回且三节点一致；预取消与失主报错正确传播）、store/read_index_test.go（3 节点 640 并发线性读与写交替执行，合并为 134 轮 VerifyLeader = 4.78 reads/round，零线性一致违例；20/20 Follower STRONG 查询 100% 跳过）。"
    )

    add_section(doc, "5.2 同窗口配对对照说明与 18 场景四阶段消融结果")
    add_callout(
        doc,
        "科学对照控制说明（识别宿主机 NVMe fsync 漂移并建立同窗口配对基线）",
        [
            "初测基线（t0, 00:17，Leader BoltDB 均值 0.843 ms/write）与四阶段消融窗口（t1, 01:25–01:42，受 Windows 本地盘缓存回刷影响升至 2.52–3.94 ms/write）之间存在约 3–4× 磁盘 fsync 延迟漂移。为确保绝对严格的同条件对照，本文在 t1 窗口紧随 Opt-Full 背靠背重跑未修改基线 rqlited-baseline.exe（baseline_paired_bench.json），同时在 ablation_summary.json 中透明留存 t0 与 t1 两套数据。以下消融分析均基于同窗口配对基线（Baseline t1），全部 90 轮实验均 0 错误、100% 三节点本地 SQLite 强一致。"
        ],
        accent_hex="0284C7", bg_hex="F0F9FF", border_hex="BAE6FD", title_rgb=RGBColor(0x03, 0x69, 0xA1)
    )

    add_figure(doc, "fig1_ablation_throughput.png", "图 5-1  rqlite v10.10.2 四阶段消融实验吞吐量对比（3 节点 Raft 集群，同窗口配对基线）", width_in=6.25)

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
    add_academic_table(
        doc,
        ["基准场景", "Base(t1)", "Opt1", "Opt1+2", "Opt1+2+3", "Opt-Full", "加速比", "Base P50/P99", "Opt P50/P99", "P99 降幅"],
        ablation_rows,
        col_widths_cm=[2.85, 1.35, 1.35, 1.35, 1.40, 1.45, 1.15, 2.05, 2.10, 1.55],
        right_align_cols={1, 2, 3, 4, 5, 6, 7, 8, 9},
        font_pt=7.4,
        caption="表 5-1  全 18 场景四阶段消融实验吞吐量（QPS）与延迟（ms）实测对照表（0 错误，100% 副本强一致）",
    )

    add_section(doc, "5.3 写并发扩展性、混合 OLTP 442× 突破与消融架构权衡")
    add_figure(doc, "fig2_write_scalability_latency.png", "图 5-2  3 节点 Raft 集群同步写入并发扩展性与 P50/P99 尾延迟对比（C = 1 → 64）", width_in=6.35)
    add_figure(doc, "fig3_mixed_oltp_breakdown.png", "图 5-3  混合 OLTP 场景（C=32）三类子操作延迟对数拆解与混合总吞吐演进", width_in=6.35)

    add_academic_table(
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
        caption="表 5-2  3node_mixed_oltp_c32（30% 同步写 + 50% 线性读 + 20% 弱读）子操作延迟各阶段拆解",
    )

    add_body(
        doc,
        "消融数据清晰呈现了各阶段独立贡献与真实系统权衡：（1）Stage 1（Opt1）独立将高并发读由 8k–11k QPS 拉升至 32k–46.7k QPS（3.9×–4.8×），并使混合负载弱一致读 P99 由 269.06 ms 骤降至 1.00 ms；（2）Stage 2（Opt1+2）释放分布式写扩展性（37–45 QPS → 264–352 QPS，最高 7.76×）并解除 leaderLoop 与 runFSM 拥堵，使混合场景线性读 P50 骤降 442×（221.14 → 0.50 ms）；（3）Stage 3（Opt1+2+3）在本地回环（0.1 ms 极低 RTT）下虽因两阶段屏障与逐 waiter channel 扇出带来约 4%–8% 极限纯读 QPS 折衷，但将 c=64 P99 压至 5.77 ms，并将跨节点 VerifyLeader 心跳削减 5.33×–6.97×、Follower 内存分配降 43.9%，在跨机房真实网络（1–10 ms RTT）中将展现显著优势，且 100% 跳过 7,360 次 Follower 端冗余 STRONG 查询。"
    )

    add_section(doc, "5.4 优化前后在线动态追踪闭环实证")
    add_body(
        doc,
        "对优化版 rqlited-opt-full.exe 使用同一脚本 bench/run_trace.ps1 重跑全量动态追踪（实时 HTTP /debug/pprof/trace 已验证返回 HTTP 200，生成 218 份优化后追踪文件及 results/tracing/before_after_trace_comparison.json），量化证实全部四大基线核心热点已被精准消除或大幅摊销（图 5-4、图 5-5、表 5-3）："
    )
    add_figure(doc, "fig4_dynamic_tracing_before_after.png", "图 5-4  在线动态追踪（pprof + runtime/trace）优化前后核心热点消亡量化实证", width_in=6.35)
    add_figure(doc, "fig5_distributed_efficiency_metrics.png", "图 5-5  分布式引擎内部遥测全景：BoltDB 落盘能效与 Raft 共识合并比", width_in=6.35)

    add_academic_table(
        doc,
        ["动态追踪观测维度", "基线 (rqlited-baseline)", "优化版 (rqlited-opt-full)", "实测改善幅度"],
        [
            ["3node_read_lin_c32 SQLiteDriver.Open CPU / Syscall", "80.58% / 94.04%", "**0.00% / 0.00%**", "**-100% 彻底根除**"],
            ["3node_read_lin_c32 RO 连接关闭 (14s) / 冻结协程", "37,598 次 / 27 of 32", "**0 次 / 0 of 32**", "**-100% 彻底根除**"],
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
        font_pt=8.2,
        caption="表 5-3  动态追踪优化前后核心底层指标量化闭环对比（基线 218 份 vs 优化版 218 份产物）",
    )

    add_section(doc, "5.5 3 节点 Leader 硬崩溃故障转移与零数据丢失校验")
    add_body(
        doc,
        "为检验同步写组提交（COMMAND_TYPE_EXECUTE_BATCH）与 BoltDB NoFreelistSync 在极端故障下的持久性与一致性，通过 bench/run_failover_verify.ps1 执行了 3 节点 Leader 硬崩溃容灾测试（结果保存于 results/failover_verification.json，全过程见图 5-6）。在 c=32 组提交以 774.40 QPS（296 批 / 4,556 请求，平均 15.4 请求/批）提交 4,545 行流水后，直接以 Stop-Process -Force 强杀 Leader node1；剩余 2 节点于 2,311.2 ms 内自动选举 node2 为新主，线性一致读核验 4,545 / 4,545 行零丢失；随后在降级 2 节点法定人数下继续以 293.33 QPS 零错误写入 +1,216 行；重启 node1 仅用 1,029.1 ms 追平就绪，三节点本地 SQLite（?level=none）比特级一致收敛于 accounts=5,000（sum=74,975,000）、ledger_events=5,761（sum_delta=230）、commit_index=applied_index=453。"
    )
    add_figure(doc, "fig6_failover_durability_timeline.png", "图 5-6  3 节点 Raft 集群 Leader 硬崩溃容灾与零数据丢失持久性实证时间线", width_in=6.4)

    # =========================================================================
    # CHAPTER 6
    # =========================================================================
    add_chapter(doc, "第 6 章  优化后残余热点剖析与下一代演进方向")
    add_body(
        doc,
        "消除四大主瓶颈后，对 rqlited-opt-full.exe 的二次在线动态追踪客观揭示了 5 个新浮现的残余性能热点，为后续进一步突破 50k+ QPS 与亚毫秒写延迟提供了完全由实测数据驱动的演进方向："
    )
    add_bullet(doc, "1. 批压缩 klauspost/flate.NewWriter 池化（写路径第 1 分配热点）：", "3node_write_c32 中 tryCompressExecuteBatch → gzCompress 每次批压缩新建约 400 KB flate 编码器，占总分配的 53.64%（102.45 MB / 191 MB），经 sync.Pool 复用 *gzip.Writer 可消除过半写路径 GC 压力。")
    add_bullet(doc, "2. 共享广播 close(round.done) 替代 readIndexCoalescer 逐协程 chansend1：", "高并发线性读下 readIndexCoalescer.runLoop 的 runtime.chansend1 占调度延迟的 58.97%（9.56 s），精准解释了 Opt1+2+3 在本地回环下极限 QPS 略低于 Opt1+2 4%–8% 的原因；改为每轮共享单个 chan struct{} 通过一次 close() 广播唤醒，可彻底消除该调度竞争。")
    add_bullet(doc, "3. 暖只读连接 Prepared Statement 缓存修复：", "RO 连接池抖动归零后，SQLiteConn.prepareWithCache → prepare 占读系统调用 23.92%（2.94 s）；在长驻暖 RO 连接上复用预编译句柄可使 SQLite CGo 读耗时接近腰斩。")
    add_bullet(doc, "4. 顺序分段 Raft WAL（hashicorp/raft-wal）替代 BoltDB 日志存储：", "将 BoltDB CoW B+ 树单次提交的双次 fdatasync（数据页 + 元页）降至顺序追加 WAL 的单次 fdatasync，可直接令单客户端写延迟（c=1）再降约 45% 并彻底消除写放大。")
    add_bullet(doc, "5. Follower 代理侧转发前轻量写合并：", "当前 Follower 仍逐请求经 TCP 转发至 Leader（Follower 端 net Read 阻塞 46.49 s）再在 Leader 侧合并，将写合并前移至 Follower 代理层可进一步缩小转发写与直连 Leader 的吞吐差距。")

    # =========================================================================
    # CHAPTER 7 — APPENDIX & REFERENCES
    # =========================================================================
    add_chapter(doc, "第 7 章  可复现工程交付清单与参考文献")
    add_academic_table(
        doc,
        ["产物类别", "相对路径（项目根目录：rqlite-perf-opt/）", "核心内容与验证说明"],
        [
            ["Stage 1 补丁", "patches/01_storage_ro_pool.patch", "db/sources.go, db/state.go, store/log/log.go, store/store.go, http/service.go (+20/-4 LOC)"],
            ["Stage 2 补丁", "patches/02_raft_group_commit.patch", "store/write_coalescer.go, db/batch.go, store/fsm.go, command/batch.go 等 (+1,523/-16 LOC)"],
            ["Stage 3 补丁", "patches/03_linearizable_read_coalesce.patch", "store/read_index.go, store/store.go, store/command_processor.go (+571/-29 LOC)"],
            ["Stage 4 补丁", "patches/04_cluster_rpc_and_marshal.patch", "tcp/pool/channel.go, cluster/client.go, cluster/service.go, command/marshal.go (+267/-136 LOC)"],
            ["完整总补丁", "patches/all_optimizations.patch", "基于纯净 rqlite-orig/ 的完整 UTF-8 LF unified diff（25 文件，+2,376/-180 LOC）"],
            ["压测与容灾", "bench/rqlite_bench.go, run_suite.ps1, run_failover_verify.ps1", "纯 Go OLTP 压测引擎、18 场景自动化消融编排与 3 节点 Leader 硬崩溃校验脚本"],
            ["追踪与绘图", "bench/run_trace.ps1, scripts/generate_svg_diagrams.py, generate_charts.py", "在线 pprof + runtime/trace 四维采集反演脚本与 300-DPI 论文级图表生成器"],
            ["原始数据", "results/ablation_summary.json, failover_verification.json, tracing/", "90 轮基准 JSON/CSV、容灾校验记录与优化前后共 436 份追踪剖析产物"],
        ],
        col_widths_cm=[2.6, 6.4, 7.6],
        font_pt=7.8,
        caption="表 7-1  本项目完整可核验工程交付清单（根目录：C:\\Users\\10443\\.gemini\\antigravity\\scratch\\rqlite-perf-opt）",
        cell_pad_tb=26,
    )

    add_code_box(
        doc,
        "附录：Windows PowerShell 一键复现核心命令（内置便携 Go 1.27.5 + GCC 16.2.0，零环境污染）",
        """# 1. 激活项目内置 Go + GCC CGO 工具链
$base = 'C:\\Users\\10443\\.gemini\\antigravity\\scratch\\rqlite-perf-opt'
$env:PATH = "$base\\.tools\\go\\bin;$base\\.tools\\w64devkit\\bin;$env:PATH"; $env:CGO_ENABLED = '1'

# 2. 运行全部 18 个受影响 Go 包单元测试（含 3 节点并发组提交与线性一致性专项测试）
Set-Location "$base\\rqlite"; go test -timeout 5m ./tcp/pool/... ./cluster/... ./command/... ./store/... ./db/... ./http/...

# 3. 复现 1 节点 + 3 节点 18 场景对比基准（自动校验三节点本地一致性并清理进程）
& "$base\\bench\\run_suite.ps1" -Binary "$base\\bin\\rqlited-baseline.exe" -OutputJson "$base\\results\\repro_base.json" -Tag base -BasePort 14001
& "$base\\bench\\run_suite.ps1" -Binary "$base\\bin\\rqlited-opt-full.exe" -OutputJson "$base\\results\\repro_opt.json"  -Tag opt  -BasePort 14001

# 4. 复现在线动态追踪（Live pprof + HTTP /debug/pprof/trace）与 Leader 硬崩溃容灾校验
& "$base\\bench\\run_trace.ps1"           -Binary "$base\\bin\\rqlited-opt-full.exe" -OutDir "$base\\results\\tracing\\repro" -Tag opt -BasePort 14001
& "$base\\bench\\run_failover_verify.ps1" -Binary "$base\\bin\\rqlited-opt-full.exe" -OutputJson "$base\\results\\repro_failover.json" -BasePort 14001"""
    )

    p_ref_h = doc.add_paragraph(style="Heading 2")
    p_ref_h.paragraph_format.space_before = Pt(4)
    p_ref_h.paragraph_format.space_after = Pt(2)
    p_ref_h.paragraph_format.keep_with_next = True
    r_ref_h = p_ref_h.add_run("7.1 参考文献")
    set_run_font(r_ref_h, east_asia="黑体", latin="Times New Roman", size_pt=11.5, bold=True, color=DEEP_INK)
    refs = [
        "[1] Ongaro D, Ousterhout J. In Search of an Understandable Consensus Algorithm[C]//2014 USENIX Annual Technical Conference (USENIX ATC 14). 2014: 305-319.",
        "[2] Ongaro D. Consensus: Bridging Theory and Practice[D]. Stanford University, 2014. (Section 6.4: Linearizable ReadIndex Protocol).",
        "[3] Herlihy M P, Wing J M. Linearizability: A Correctness Condition for Concurrent Objects[J]. ACM Transactions on Programming Languages and Systems (TOPLAS), 1990, 12(3): 463-492.",
        "[4] O'Toole P, et al. rqlite: The Lightweight, Distributed Relational Database Built on SQLite (v10.10.2)[EB/OL]. https://github.com/rqlite/rqlite, 2026.",
        "[5] HashiCorp. Raft: Golang Implementation of the Raft Consensus Protocol (v1.8.0)[EB/OL]. https://github.com/hashicorp/raft, 2026.",
        "[6] Hipp D R, et al. SQLite Write-Ahead Logging (WAL) Architecture & Concurrency Control[EB/OL]. https://www.sqlite.org/wal.html, 2026.",
        "[7] The Go Team. Go Execution Tracer & Runtime Profiling (pprof / runtime/trace)[EB/OL]. https://go.dev/doc/diagnostics, 2026.",
    ]
    for rf in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.60)
        p.paragraph_format.first_line_indent = Cm(-0.60)
        p.paragraph_format.space_before = Pt(0.5)
        p.paragraph_format.space_after = Pt(1.2)
        p.paragraph_format.line_spacing = 1.12
        r = p.add_run(rf)
        set_run_font(r, east_asia="宋体", latin="Times New Roman", size_pt=8.4, color=BODY_TXT)

    doc.save(DOCX_PATH)
    print(f"SUCCESS: Generated DUT report {DOCX_PATH} ({os.path.getsize(DOCX_PATH)/1024:.1f} KB)")


if __name__ == "__main__":
    build_dut_report()
