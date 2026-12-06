"""Build the Vietnamese course report DOCX from docs/report/bao-cao.md.

Usage:
    python scripts/build_report.py
    python scripts/build_report.py --source docs/report/bao-cao.md \
        --output docs/report/bao-cao.docx

The script is re-runnable. It generates the figures with matplotlib, parses the
small Markdown subset used by the report, applies the university formatting
rules (A4, Times New Roman 13pt, 1.5 spacing, justified, 1 cm first-line
indent), inserts a real Word TOC field plus table/figure lists, and writes the
DOCX with ``w:updateFields`` enabled so Word refreshes the fields on open.
"""

from __future__ import annotations

import argparse
import re
from copy import deepcopy
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_BREAK,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"
BODY_SIZE = Pt(13)
CAPTION_SIZE = Pt(12)
FIGURE_WIDTH = Cm(15.5)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _box(ax, x, y, w, h, text, face="#eef3f8", edge="#2f4f6f"):
    from matplotlib.patches import FancyBboxPatch

    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.02",
        linewidth=1.2, edgecolor=edge, facecolor=face,
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=9, wrap=True)


def _arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", color="#33475b", lw=1.3))


def build_figures(fig_dir: Path) -> None:
    """Draw the report figures. Requires matplotlib."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.family"] = "Arial"
    fig_dir.mkdir(parents=True, exist_ok=True)

    # Figure 3.1 - three-tier architecture
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.axis("off")
    _box(ax, 0.2, 3.3, 2.2, 1.1, "Nguồn\nCSV sinh viên")
    _box(ax, 0.2, 1.6, 2.2, 1.1, "Nguồn\nMySQL thanh toán")
    _box(ax, 3.0, 2.3, 2.2, 2.0, "Landing\n(run_<batch>/\nlanding)")
    _box(ax, 5.8, 2.3, 2.2, 2.0, "Staging\nstg_sinh_vien\nstg_thanh_toan")
    _box(ax, 8.4, 2.3, 1.5, 2.0, "Warehouse\ndim / fact")
    _box(ax, 3.0, 0.3, 5.0, 1.3,
         "Điều khiển: etl_batch · etl_reject · etl_watermark · artifact")
    _arrow(ax, 2.4, 3.85, 3.0, 3.5)
    _arrow(ax, 2.4, 2.15, 3.0, 2.8)
    _arrow(ax, 5.2, 3.3, 5.8, 3.3)
    _arrow(ax, 8.0, 3.3, 8.4, 3.3)
    # Control plane: both links start on a box edge and stay in the gaps
    # below/right of the boxes, so no line begins in empty space.
    _arrow(ax, 4.1, 2.3, 4.1, 1.6)
    ax.text(4.2, 1.95, "ghi nhận batch", ha="left", va="center", fontsize=8)
    ax.plot([8.0, 9.15, 9.15], [1.0, 1.0, 2.1], color="#33475b", lw=1.3,
            solid_capstyle="butt")
    ax.annotate("", xy=(9.15, 2.3), xytext=(9.15, 2.1),
                arrowprops=dict(arrowstyle="->", color="#33475b", lw=1.3))
    ax.text(9.25, 1.45, "watermark", ha="left", va="center", fontsize=8)
    ax.text(5.0, 4.75, "Luồng dữ liệu ETL ba tầng", ha="center",
            fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-3-1.png", dpi=200)
    plt.close(fig)

    # Figure 3.2 - ERD
    fig, ax = plt.subplots(figsize=(9.2, 5.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    _box(ax, 0.2, 3.4, 2.5, 2.0,
         "stg_sinh_vien\nPK stg_id\nbatch_id, row_no\nma_sv_raw ...")
    _box(ax, 0.2, 0.4, 2.5, 2.0,
         "stg_thanh_toan\nPK stg_id\nbatch_id, row_no\nma_giao_dich_raw ...")
    _box(ax, 3.6, 3.2, 2.8, 2.3,
         "dim_sinh_vien\nPK student_sk\nUQ (ma_sv, version)\nvalid_from, valid_to\nis_current, version")
    _box(ax, 3.6, 0.2, 2.8, 2.1,
         "fact_thanh_toan\nPK payment_sk\nUQ ma_giao_dich\nFK student_sk")
    _box(ax, 7.2, 4.0, 2.5, 1.6,
         "etl_batch\nPK batch_id\nstatus, counters")
    _box(ax, 7.2, 2.1, 2.5, 1.6,
         "etl_watermark\nPK source_name\nwatermark_at\nlast_batch_id")
    _box(ax, 7.2, 0.2, 2.5, 1.6,
         "etl_reject\nPK reject_id\nFK batch_id\nrule_code")
    # Only foreign keys that really exist in sql/warehouse/01_schema.sql are
    # drawn. Staging tables feed the warehouse but declare no FK, so they carry
    # no relation arrow.
    # FK fact_thanh_toan -> dim_sinh_vien: short vertical link in the free
    # band between the two boxes, clear of every label inside them.
    _arrow(ax, 5.95, 2.3, 5.95, 3.2)
    ax.text(5.83, 2.75, "FK student_sk", ha="right", va="center",
            fontsize=7.5, color="#33475b")
    # FK etl_reject -> etl_batch (fk_reject_batch): routed up the free
    # channel between the warehouse and control columns, clear of etl_watermark.
    ax.plot([7.2, 6.8, 6.8], [0.9, 0.9, 4.8], color="#33475b", lw=1.3,
            solid_capstyle="butt")
    ax.annotate("", xy=(7.2, 4.8), xytext=(6.8, 4.8),
                arrowprops=dict(arrowstyle="->", color="#33475b", lw=1.3))
    ax.text(6.64, 3.0, "FK batch_id", ha="center", va="center",
            rotation=90, fontsize=7.5, color="#33475b")
    ax.text(5.0, 5.85, "Mô hình bảy bảng", ha="center",
            fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-3-2.png", dpi=200)
    plt.close(fig)

    # Figure 3.3 - batch state machine
    fig, ax = plt.subplots(figsize=(8.6, 2.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2.4)
    ax.axis("off")
    _box(ax, 0.3, 0.7, 2.3, 1.0, "RUNNING", face="#fff4d6")
    _box(ax, 3.7, 0.7, 2.3, 1.0, "SUCCESS", face="#e3f4e6")
    _box(ax, 7.1, 0.7, 2.3, 1.0, "FAILED", face="#fbe3e3")
    _arrow(ax, 2.6, 1.2, 3.7, 1.2)
    # Failure path leaves RUNNING from the bottom edge, runs under the row
    # of boxes and rises into FAILED, so no segment touches a box or label.
    ax.plot([1.45, 1.45, 8.25, 8.25], [0.7, 0.28, 0.28, 0.6],
            color="#33475b", lw=1.3, solid_capstyle="butt")
    ax.annotate("", xy=(8.25, 0.7), xytext=(8.25, 0.5),
                arrowprops=dict(arrowstyle="->", color="#33475b", lw=1.3))
    ax.text(3.15, 1.34, "hoàn tất", ha="center", fontsize=8)
    ax.text(4.85, 0.4, "lỗi không phục hồi", ha="center", va="bottom",
            fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-3-3.png", dpi=200)
    plt.close(fig)

    # Figure 4.1 - SCD2 timeline
    fig, ax = plt.subplots(figsize=(9.2, 2.7))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    ax.plot([0.6, 9.4], [1.2, 1.2], color="#33475b", lw=1.4)
    ax.plot([0.6, 5.4], [1.2, 1.2], color="#2f6f4f", lw=8,
            solid_capstyle="butt")
    ax.plot([5.4, 9.4], [1.2, 1.2], color="#2f4f8f", lw=8,
            solid_capstyle="butt")
    ax.text(3.0, 1.75, "Phiên bản 1 (is_current = 0)", ha="center",
            fontsize=9, color="#2f6f4f")
    ax.text(7.4, 1.75, "Phiên bản 2 (is_current = 1)", ha="center",
            fontsize=9, color="#2f4f8f")
    ax.plot([5.4], [1.2], marker="o", color="#b03030", ms=7)
    ax.text(5.4, 0.55, "2025-07-01 09:00\nvalid_to (v1) = valid_from (v2)",
            ha="center", fontsize=8)
    ax.text(0.6, 0.55, "2025-01-11 08:00\nvalid_from (v1)", ha="center",
            fontsize=8)
    ax.text(9.4, 0.55, "NULL\nvalid_to (v2)", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-4-1.png", dpi=200)
    plt.close(fig)

    # Figure 5.1 - DQ scorecard
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    labels = ["Đầy đủ", "Hợp lệ", "Duy nhất", "Nhất quán", "Kịp thời"]
    values = [0.9150, 0.8167, 0.9667, 0.9833, 0.9833]
    bars = ax.bar(labels, values, color="#3d6b9e", width=0.6)
    ax.set_ylim(0.6, 1.02)
    ax.set_ylabel("Điểm")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.008,
                f"{value:.4f}", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-5-1.png", dpi=200)
    plt.close(fig)

    # Figure 5.2 - benchmark throughput per stage
    fig, ax = plt.subplots(figsize=(9.0, 3.8))
    stages = ["Extract SV", "Extract TT", "Transform SV", "Transform TT", "Load"]
    rates = [10275, 18270, 15560, 27455, 8967]
    bars = ax.barh(stages, rates, color="#6b8e6b", height=0.55)
    ax.set_xlabel("dòng/giây")
    ax.set_xlim(0, 32000)
    ax.grid(axis="x", linestyle=":", alpha=0.5)
    for bar, rate in zip(bars, rates):
        ax.text(rate + 350, bar.get_y() + bar.get_height() / 2,
                f"{rate:,}".replace(",", "."), va="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig-5-2.png", dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------------------
# OOXML helpers
# ---------------------------------------------------------------------------

def set_run_font(run, name=BODY_FONT, size=None, bold=None, italic=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)
    if size is not None:
        run.font.size = size
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_field(paragraph, instruction, placeholder="", hidden=False):
    run = paragraph.add_run()
    if hidden:
        run.font.hidden = True
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    if placeholder:
        text_run = paragraph.add_run(placeholder)
        set_run_font(text_run, size=BODY_SIZE)
    end_run = paragraph.add_run()
    end_run._r.append(fld_end)


def add_page_field(paragraph):
    add_field(paragraph, " PAGE ")


def set_page_number_format(section, fmt=None, start=None):
    sect_pr = section._sectPr
    pg = sect_pr.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sect_pr.append(pg)
    if fmt:
        pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))


def shade_paragraph(paragraph, fill="F2F2F2"):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_cell_margins(table, top=20, bottom=20, left=70, right=70):
    tbl_pr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, value in (("top", top), ("left", left),
                        ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tbl_pr.append(mar)


# ---------------------------------------------------------------------------
# Markdown parsing
# ---------------------------------------------------------------------------

@dataclass
class Block:
    kind: str
    text: str = ""
    rows: list[list[str]] | None = None
    caption: str = ""
    path: str = ""


SPECIAL = re.compile(
    r"^(#\s|##\s|###\s|```|\||!\[|- |\d+\. |> |\[\[PAGEBREAK\]\]|"
    r"\[\[TOC\]\]|\[\[TOT\]\]|\[\[TOF\]\]|<div class=\"cover\">)"
)
IMAGE_RE = re.compile(r"^!\[(.*?)\]\((.*?)\)\s*$")
CAPTION_RE = re.compile(r"^\*\*(Bảng [0-9]+(?:\.[0-9]+)?:.*)\*\*$")
LIST_RE = re.compile(r"^(- |\d+\. )")


def parse_markdown(text: str) -> list[Block]:
    lines = text.splitlines()
    blocks: list[Block] = []
    i = 0
    pending_caption = ""
    paragraph: list[str] = []

    def flush_paragraph():
        nonlocal paragraph
        if paragraph:
            blocks.append(Block("paragraph", " ".join(x.strip() for x in paragraph)))
            paragraph = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("<div class=\"cover\">"):
            flush_paragraph()
            cover_lines = []
            i += 1
            while i < len(lines) and lines[i].strip() != "</div>":
                cover_lines.append(lines[i].rstrip())
                i += 1
            blocks.append(Block("cover", "\n".join(cover_lines)))
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        if stripped in ("[[PAGEBREAK]]", "[[TOC]]", "[[TOT]]", "[[TOF]]"):
            flush_paragraph()
            blocks.append(Block(stripped.strip("[]").lower()))
            i += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            blocks.append(Block("code", "\n".join(code_lines)))
            i += 1
            continue

        if stripped.startswith("#"):
            flush_paragraph()
            match = re.match(r"^(#{1,3})\s+(.*)$", stripped)
            level = len(match.group(1))
            blocks.append(Block(f"h{level}", match.group(2).strip()))
            i += 1
            continue

        if CAPTION_RE.match(stripped):
            flush_paragraph()
            pending_caption = CAPTION_RE.match(stripped).group(1)
            i += 1
            continue

        if stripped.startswith("|"):
            flush_paragraph()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                raw = lines[i].strip().strip("|")
                cells = [c.strip() for c in raw.split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            blocks.append(Block("table", rows=rows, caption=pending_caption))
            pending_caption = ""
            continue

        image = IMAGE_RE.match(stripped)
        if image:
            flush_paragraph()
            blocks.append(Block("image", text=image.group(1), path=image.group(2)))
            i += 1
            continue

        if stripped.startswith("> "):
            flush_paragraph()
            blocks.append(Block("quote", stripped[2:].strip()))
            i += 1
            continue

        if LIST_RE.match(stripped):
            flush_paragraph()
            blocks.append(Block("list", stripped))
            i += 1
            continue

        # A plain paragraph line. Lines starting with '**Hình' are redundant
        # because the image alt text carries the caption.
        if re.match(r"^\*\*Hình [0-9]", stripped):
            i += 1
            continue

        paragraph.append(line)
        i += 1

    flush_paragraph()
    return blocks


# ---------------------------------------------------------------------------
# DOCX writer
# ---------------------------------------------------------------------------

INLINE_RE = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def add_inline(paragraph, text, size=BODY_SIZE, base_bold=False):
    for token in INLINE_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_run_font(run, size=size, bold=True)
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            set_run_font(run, size=size, italic=True, bold=base_bold)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            set_run_font(run, name=CODE_FONT, size=Pt(size.pt - 1),
                         bold=base_bold)
        else:
            run = paragraph.add_run(token)
            set_run_font(run, size=size, bold=base_bold)


class ReportWriter:
    def __init__(self, source: Path, output: Path):
        self.source = source
        self.output = output
        self.doc = Document()
        self.chapter = 0
        self.pending_break = False
        self.just_broke = True
        self.caption_numbers: list[str] = []
        self.caption_entries: list[tuple[str, str, str]] = []
        self.list_anchors: list[tuple[str, object]] = []
        self._bookmark_id = 1000
        self._setup_document()

    # -- setup ---------------------------------------------------------
    def _setup_document(self):
        doc = self.doc
        section = doc.sections[0]
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(3)
        section.bottom_margin = Cm(3)
        section.left_margin = Cm(3)
        section.right_margin = Cm(2)

        normal = doc.styles["Normal"]
        normal.font.name = BODY_FONT
        normal.font.size = BODY_SIZE
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.first_line_indent = Cm(1)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        heading_specs = {
            "Heading 1": (Pt(16), True, WD_ALIGN_PARAGRAPH.CENTER),
            "Heading 2": (Pt(14), True, WD_ALIGN_PARAGRAPH.LEFT),
            "Heading 3": (Pt(14), True, WD_ALIGN_PARAGRAPH.LEFT),
        }
        for name, (size, bold, align) in heading_specs.items():
            style = doc.styles[name]
            style.font.name = BODY_FONT
            style.font.size = size
            style.font.bold = bold
            style.font.italic = name == "Heading 3"
            style.font.color.rgb = RGBColor(0, 0, 0)
            rpr = style.element.get_or_add_rPr()
            rfonts = rpr.find(qn("w:rFonts"))
            if rfonts is None:
                rfonts = OxmlElement("w:rFonts")
                rpr.insert(0, rfonts)
            for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rfonts.set(qn(attr), BODY_FONT)
            style.paragraph_format.alignment = align
            style.paragraph_format.first_line_indent = Cm(0)
            style.paragraph_format.line_spacing = 1.5
            style.paragraph_format.space_before = Pt(6)
            style.paragraph_format.space_after = Pt(3)
            style.paragraph_format.keep_with_next = True

        # Ask Word to refresh TOC / lists of tables and figures on open.
        for toc_name in ("TOC 1", "TOC 2"):
            try:
                toc_style = doc.styles[toc_name]
            except KeyError:
                from docx.enum.style import WD_STYLE_TYPE
                toc_style = doc.styles.add_style(toc_name, WD_STYLE_TYPE.PARAGRAPH)
            toc_style.font.name = BODY_FONT
            toc_style.font.size = Pt(12)
            toc_style.paragraph_format.line_spacing = 1.15
            toc_style.paragraph_format.space_after = Pt(0)

        settings = doc.settings.element
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)

        props = doc.core_properties
        props.title = "Xây dựng quy trình ETL để đồng bộ và chuẩn hóa dữ liệu"
        props.author = "[HỌ TÊN SINH VIÊN]"
        props.subject = "Báo cáo môn học - Chủ đề 02"

    # -- low level -----------------------------------------------------
    def _new_section(self, fmt=None, start=None, page_numbers=False):
        section = self.doc.add_section(WD_SECTION.NEW_PAGE)
        section.page_width = Cm(21)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(3)
        section.bottom_margin = Cm(3)
        section.left_margin = Cm(3)
        section.right_margin = Cm(2)
        set_page_number_format(section, fmt, start)
        footer = section.footer
        footer.is_linked_to_previous = False
        paragraph = footer.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        if page_numbers:
            add_page_field(paragraph)
        self.just_broke = True
        return section

    def _page_break(self):
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.add_run().add_break(WD_BREAK.PAGE)
        self.just_broke = True

    def _consume_break(self):
        if self.pending_break and not self.just_broke:
            self._page_break()
        self.pending_break = False

    def _body_paragraph(self, text, style=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                        indent=True, size=BODY_SIZE, bold=False):
        paragraph = self.doc.add_paragraph(style=style)
        paragraph.alignment = align
        paragraph.paragraph_format.first_line_indent = Cm(1) if indent else Cm(0)
        add_inline(paragraph, text, size=size, base_bold=bold)
        self.just_broke = False
        return paragraph

    def _caption(self, text, kind, above):
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.line_spacing = 1.15
        paragraph.paragraph_format.space_before = Pt(3 if above else 2)
        paragraph.paragraph_format.space_after = Pt(1 if above else 4)
        paragraph.paragraph_format.keep_with_next = above
        self._bookmark_id += 1
        bookmark = f"_Ref{kind}{len(self.caption_entries) + 1}"
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(self._bookmark_id))
        start.set(qn("w:name"), bookmark)
        paragraph._p.append(start)
        add_inline(paragraph, text, size=CAPTION_SIZE, base_bold=True)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(self._bookmark_id))
        paragraph._p.append(end)
        self.caption_entries.append((kind, " ".join(text.split()), bookmark))
        self.caption_numbers.append(text.split(":")[0])
        self.just_broke = False
        return paragraph

    # -- block writers -------------------------------------------------
    def _write_template_cover(self, text, first, template_path):
        """Fill a cover-only DOCX while preserving its native drawing layout."""
        template = Document(template_path)
        fields = dict(re.findall(r"^\*\*(.+?):\*\*\s*(.+)$", text, re.MULTILINE))
        title = re.search(r"^#{1,3}\s+(.+)$", text, re.MULTILINE)
        if title is None:
            raise ValueError("Cover requires a project title heading")
        values = {
            "TOPIC": title.group(1),
            "COURSE": fields["Môn học"].upper(),
            "CLASS": fields["Lớp"],
            "LECTURER": fields["Giảng viên hướng dẫn"],
            "DATE": fields["Địa điểm và ngày"],
        }
        for number in range(1, 4):
            name, student_id = fields[f"Sinh viên {number}"].rsplit(", ", 1)
            values[f"STUDENT_{number}"] = name
            values[f"ID_{number}"] = student_id

        if first:
            section, reference = self.doc.sections[0], template.sections[0]
            for attribute in ("page_width", "page_height", "top_margin",
                              "bottom_margin", "left_margin", "right_margin"):
                setattr(section, attribute, getattr(reference, attribute))
            self.doc.core_properties.author = "; ".join(
                values[f"STUDENT_{number}"] for number in range(1, 4)
            )

        self.pending_break = False
        drawing_id = self.doc.part.next_id
        elements = list(template._element.body)[:-1]  # Exclude its section properties.
        for index, element in enumerate(elements):
            clone = deepcopy(element)
            for node in clone.xpath(".//w:t"):
                node.text = re.sub(
                    r"\{\{([A-Z_0-9]+)\}\}",
                    lambda match: values[match.group(1)],
                    node.text or "",
                )
            for blip in clone.xpath(".//a:blip"):
                relation = blip.get(qn("r:embed"))
                if relation:
                    part = template.part.related_parts[relation]
                    new_relation, _ = self.doc.part.get_or_add_image(BytesIO(part.blob))
                    blip.set(qn("r:embed"), new_relation)
            for drawing in clone.xpath(".//wp:docPr"):
                drawing.set("id", str(drawing_id))
                drawing_id += 1
            if index == 0 and not first:
                before = OxmlElement("w:pageBreakBefore")
                clone.get_or_add_pPr().append(before)
            self.doc._element.body.insert(len(self.doc._element.body) - 1, clone)
        self.just_broke = False

    def write_cover(self, text, first):
        template = self.source.parent / "templates" / "cover.docx"
        if template.exists():
            self._write_template_cover(text, first, template)
            return
        if first:
            for _ in range(3):
                self.doc.add_paragraph()
        else:
            if self.pending_break:
                self.pending_break = False
            self._page_break()

        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line in ("&nbsp;", "&nbsp;"):
                self.doc.add_paragraph()
                continue
            line = re.sub(r"^#{1,3}\s+", "", line)
            paragraph = self.doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.space_after = Pt(6)
            if line.startswith("**") and line.endswith("**"):
                content = line[2:-2]
                run = paragraph.add_run(content)
                set_run_font(run, size=Pt(15), bold=True)
            elif raw.lstrip().startswith("#"):
                run = paragraph.add_run(line)
                set_run_font(run, size=Pt(20), bold=True)
            else:
                add_inline(paragraph, line, size=BODY_SIZE)
        self.just_broke = False

    def write_heading(self, level, text):
        is_body_start = level == 1 and (
            text.startswith("Chương ") or text.startswith("TÀI LIỆU")
            or text.startswith("PHỤ LỤC")
        )
        if level == 1 and text.startswith("LỜI NÓI ĐẦU"):
            # Start Roman-numbered front matter.
            self.pending_break = False
            self._new_section(fmt="lowerRoman", start=1, page_numbers=True)
        elif is_body_start and self.chapter == 0:
            self.pending_break = False
            self._new_section(fmt="decimal", start=1, page_numbers=True)

        if is_body_start and self.chapter > 0:
            if not self.just_broke:
                self._page_break()
        elif self.pending_break and not self.just_broke:
            self._page_break()
        self.pending_break = False

        chapter_match = re.match(r"^Chương (\d+)\.", text)
        if chapter_match:
            self.chapter = int(chapter_match.group(1))

        paragraph = self.doc.add_heading(level=level)
        paragraph.paragraph_format.first_line_indent = Cm(0)
        if level == 1 and text == "PHÂN CÔNG CÔNG VIỆC":
            paragraph.paragraph_format.page_break_before = True
        size = Pt(16) if level == 1 else Pt(14)
        add_inline(paragraph, text, size=size, base_bold=True)
        if level == 3:
            for run in paragraph.runs:
                run.italic = True
        self.just_broke = False

    def write_paragraph(self, text, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        self._consume_break()
        self._body_paragraph(text, align=align)

    def write_list(self, text):
        self._consume_break()
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.left_indent = Cm(1.2)
        paragraph.paragraph_format.first_line_indent = Cm(-0.6)
        paragraph.paragraph_format.space_after = Pt(3)
        add_inline(paragraph, text)
        self.just_broke = False

    def write_quote(self, text):
        self._consume_break()
        paragraph = self._body_paragraph(text)
        paragraph.paragraph_format.left_indent = Cm(1)
        paragraph.paragraph_format.right_indent = Cm(0.5)
        paragraph.paragraph_format.first_line_indent = Cm(0)
        for run in paragraph.runs:
            run.italic = True

    def write_code(self, text):
        self._consume_break()
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.left_indent = Cm(0.8)
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.space_after = Pt(6)
        shade_paragraph(paragraph)
        run = paragraph.add_run(text)
        set_run_font(run, name=CODE_FONT, size=Pt(9))
        self.just_broke = False

    def write_table(self, rows, caption):
        if caption:
            self._caption(caption, "B", above=True)
        if not rows:
            return
        columns = max(len(r) for r in rows)
        table = self.doc.add_table(rows=len(rows), cols=columns)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        set_cell_margins(table)
        size = Pt(12) if columns <= 4 else Pt(11) if columns <= 6 else Pt(10)
        for r_idx, row in enumerate(rows):
            row_properties = table.rows[r_idx]._tr.get_or_add_trPr()
            row_properties.append(OxmlElement("w:cantSplit"))
            for c_idx in range(columns):
                cell = table.cell(r_idx, c_idx)
                cell.text = ""
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.first_line_indent = Cm(0)
                paragraph.paragraph_format.line_spacing = 1.15
                paragraph.paragraph_format.space_before = Pt(1)
                paragraph.paragraph_format.space_after = Pt(1)
                paragraph.paragraph_format.keep_with_next = r_idx == 0
                paragraph.alignment = (
                    WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0
                    else WD_ALIGN_PARAGRAPH.LEFT
                )
                value = row[c_idx] if c_idx < len(row) else ""
                add_inline(paragraph, value, size=size, base_bold=(r_idx == 0))
        repeat_table_header(table.rows[0])
        self.just_broke = False

    def write_image(self, caption, path):
        self._consume_break()
        image_path = (self.source.parent / path).resolve()
        if not image_path.exists():
            raise FileNotFoundError(
                f"Figure not found: {image_path}. Run build_figures() first."
            )
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_before = Pt(4)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.keep_with_next = True
        run = paragraph.add_run()
        run.add_picture(str(image_path), width=FIGURE_WIDTH)
        if caption:
            self._caption(caption, "H", above=False)
        self.just_broke = False

    def write_toc(self):
        self._consume_break()
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        add_field(
            paragraph,
            ' TOC \\o "1-2" \\h \\z \\u ',
            placeholder="Mục lục sẽ được cập nhật khi mở tệp bằng Microsoft Word (F9).",
        )
        self.just_broke = False

    def write_list_of(self, kind):
        self._consume_break()
        paragraph = self.doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_after = Pt(0)
        self.list_anchors.append((kind, paragraph))
        self.just_broke = False

    def _fill_lists(self):
        usable_width = self.doc.sections[-1].page_width - Cm(5)
        for kind, anchor in self.list_anchors:
            cursor = anchor._p
            for entry_kind, text, bookmark in self.caption_entries:
                if entry_kind != kind:
                    continue
                paragraph = self.doc.add_paragraph()
                paragraph.paragraph_format.first_line_indent = Cm(0)
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.15
                paragraph.paragraph_format.tab_stops.add_tab_stop(
                    usable_width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
                )
                run = paragraph.add_run(text.replace("`", ""))
                set_run_font(run, size=BODY_SIZE)
                paragraph.add_run("	")
                instruction = f" PAGEREF {bookmark} " + chr(92) + "h "
                add_field(paragraph, instruction, placeholder="1")
                cursor.addnext(paragraph._p)
                cursor = paragraph._p
            anchor._p.getparent().remove(anchor._p)

    # -- driver --------------------------------------------------------
    def build(self):
        blocks = parse_markdown(self.source.read_text(encoding="utf-8"))
        cover_count = 0
        in_references = False
        for block in blocks:
            if block.kind == "cover":
                self.write_cover(block.text, first=(cover_count == 0))
                cover_count += 1
            elif block.kind == "pagebreak":
                self.pending_break = True
            elif block.kind == "toc":
                self.write_toc()
            elif block.kind == "tot":
                self.write_list_of("B")
            elif block.kind == "tof":
                self.write_list_of("H")
            elif block.kind == "h1":
                in_references = block.text == "TÀI LIỆU THAM KHẢO"
                self.write_heading(1, block.text)
            elif block.kind == "h2":
                self.write_heading(2, block.text)
            elif block.kind == "h3":
                self.write_heading(3, block.text)
            elif block.kind == "paragraph":
                self.write_paragraph(
                    block.text,
                    align=(WD_ALIGN_PARAGRAPH.LEFT if in_references
                           else WD_ALIGN_PARAGRAPH.JUSTIFY),
                )
            elif block.kind == "list":
                self.write_list(block.text)
            elif block.kind == "quote":
                self.write_quote(block.text)
            elif block.kind == "code":
                self.write_code(block.text)
            elif block.kind == "table":
                self.write_table(block.rows or [], block.caption)
            elif block.kind == "image":
                self.write_image(block.text, block.path)

        duplicates = {
            number for number in self.caption_numbers
            if self.caption_numbers.count(number) > 1
        }
        if duplicates:
            print(f"WARNING duplicate caption numbers: {sorted(duplicates)}")

        self._fill_lists()

        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(self.output)
        print(f"Wrote {self.output}")
        print(f"Captions: {len(self.caption_numbers)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="docs/report/bao-cao.md")
    parser.add_argument("--output", default="docs/report/bao-cao.docx")
    parser.add_argument("--figures", default="docs/report/figures")
    parser.add_argument("--skip-figures", action="store_true")
    args = parser.parse_args()

    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    figures = Path(args.figures).resolve()

    if not args.skip_figures:
        build_figures(figures)

    writer = ReportWriter(source, output)
    writer.build()


if __name__ == "__main__":
    main()
