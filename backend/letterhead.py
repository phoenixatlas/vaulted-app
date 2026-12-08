"""Reusable letterhead template generator (PDF + DOCX).

Produces two artefacts in the exact visual language of the investor deck
and one-pager:
  * ``build_letterhead_pdf()`` — a print-ready A4 PDF Umar can use as a
    static header (import into Pages / Word / Google Docs as a background,
    or print and type/sign on physical copies).
  * ``build_letterhead_docx()`` — a FULLY EDITABLE Word document with the
    same gold-and-ink header + Companies House footer baked in. Uploads
    cleanly to OneDrive and edits natively in Word Online.

Both outputs are stateless — nothing is read from Mongo, nothing cached.
"""
from __future__ import annotations

from io import BytesIO
from datetime import datetime, timezone

from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors

from brand import COMPANY_LOGO_PATH, draw_company_logo

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.shared import Pt, RGBColor, Mm, Cm
from docx.oxml.ns import qn, nsmap
from docx.oxml import OxmlElement


# ---- Brand palette (mirrors deck.py / onepager.py) ----
GOLD = colors.HexColor("#C9A35B")
GOLD_DEEP = colors.HexColor("#8A6D2E")
INK = colors.HexColor("#0F0B08")
INK_SUBTLE = colors.HexColor("#7A7267")
DIVIDER = colors.HexColor("#E5DDC9")


# ============================================================================
# PDF VERSION — print-ready letterhead on A4
# ============================================================================
def build_letterhead_pdf() -> bytes:
    """Render a single-page A4 letterhead PDF.

    Header: gold V-mark + "Vaulted" wordmark top-left, document type + date
    top-right. Body area intentionally empty for printing / overlaying.
    Footer: Phoenix-Atlas Companies House + registered office + contact.
    """
    buf = BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=A4)
    c.setTitle("Phoenix-Atlas Technologies — Letterhead Template")
    c.setAuthor("Phoenix-Atlas Technologies Ltd")
    c.setSubject("Reusable company letterhead")

    _draw_chrome(c)
    width, height = A4
    y_top = height - 22 * mm
    # ----- Date helper line (subtle grey so it blends in when printed) -----
    y_body = y_top - 30 * mm
    c.setFillColor(INK_SUBTLE)
    c.setFont("Helvetica", 9)
    c.drawRightString(width - 20 * mm, y_body, datetime.now(timezone.utc).strftime("%d %B %Y"))
    c.save()
    return buf.getvalue()


def _draw_chrome(c, doc=None) -> None:
    """Header (logo + address, gold rules) and Companies House footer — every page."""
    c.saveState()
    width, height = A4
    y_top = height - 22 * mm

    # Phoenix-Atlas company logo
    draw_company_logo(c, 18 * mm, y_top - 9 * mm, 19 * mm)

    # Right-aligned contact block
    c.setFillColor(INK)
    c.setFont("Helvetica", 8.5)
    c.drawRightString(width - 20 * mm, y_top + 1 * mm, "128 City Road")
    c.drawRightString(width - 20 * mm, y_top - 3 * mm, "London, EC1V 2NX, United Kingdom")
    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString(width - 20 * mm, y_top - 8 * mm, "umar.sani@phoenix-atlas.com")

    # Gold hairline under the header
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.line(20 * mm, y_top - 14 * mm, width - 20 * mm, y_top - 14 * mm)

    # Subtle secondary hairline
    c.setStrokeColor(DIVIDER)
    c.setLineWidth(0.4)
    c.line(20 * mm, y_top - 15.5 * mm, width - 20 * mm, y_top - 15.5 * mm)

    # ----- Footer -----
    yf = 14 * mm
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.line(20 * mm, yf + 10 * mm, width - 20 * mm, yf + 10 * mm)
    c.setStrokeColor(DIVIDER)
    c.setLineWidth(0.4)
    c.line(20 * mm, yf + 8.5 * mm, width - 20 * mm, yf + 8.5 * mm)

    c.setFillColor(INK_SUBTLE)
    c.setFont("Helvetica", 7)
    c.drawString(
        20 * mm, yf + 4 * mm,
        "Phoenix-Atlas Technologies Ltd  ·  Companies House 17432346  ·  "
        "Registered in England & Wales",
    )
    c.drawString(
        20 * mm, yf + 1 * mm,
        "Registered office: 128 City Road, London, EC1V 2NX, United Kingdom.",
    )

    c.setFillColor(GOLD_DEEP)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawRightString(width - 20 * mm, yf + 4 * mm, "phoenix-atlas.com")
    c.setFillColor(INK_SUBTLE)
    c.setFont("Helvetica", 7)
    c.drawRightString(width - 20 * mm, yf + 1 * mm, "umar.sani@phoenix-atlas.com")
    if doc is not None and doc.page > 1:
        c.setFont("Helvetica", 7)
        c.drawCentredString(width / 2, yf - 4 * mm, f"Page {doc.page}")
    c.restoreState()


# ============================================================================
# COMPOSED LETTER — admin types the letter, we render it on the letterhead
# ============================================================================
LETTER_DEFAULTS = {
    "signoff": "Yours sincerely,", "signer_name": "Umar Sani",
    "signer_title": "Founder & CEO, Phoenix-Atlas Technologies Ltd",
}


def _letter(fields: dict) -> dict:
    f = {**LETTER_DEFAULTS, **{k: (v or "").strip() for k, v in fields.items() if isinstance(v, str)}}
    for k, v in LETTER_DEFAULTS.items():
        f[k] = f.get(k) or v
    f["date"] = f.get("date") or datetime.now(timezone.utc).strftime("%d %B %Y")
    f["paragraphs"] = [p.strip() for p in (f.get("body") or "").replace("\r\n", "\n").split("\n\n") if p.strip()]
    f["recipient_lines"] = [l for l in (f.get("recipient") or "").splitlines() if l.strip()]
    return f


def build_letter_pdf(fields: dict) -> bytes:
    """Multi-page A4 letter on the Phoenix-Atlas letterhead (header/footer on every page)."""
    from xml.sax.saxutils import escape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    f = _letter(fields)
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=46 * mm, bottomMargin=32 * mm,
                            title=f.get("subject") or "Letter", author="Phoenix-Atlas Technologies Ltd")
    base = ParagraphStyle("b", fontName="Helvetica", fontSize=10.5, leading=15, textColor=INK)
    right = ParagraphStyle("r", parent=base, alignment=2, textColor=INK_SUBTLE, fontSize=9.5)
    subj = ParagraphStyle("s", parent=base, fontName="Helvetica-Bold")
    sub = ParagraphStyle("t", parent=base, textColor=INK_SUBTLE, fontSize=9.5)
    e = lambda t: escape(t).replace("\n", "<br/>")  # noqa: E731

    story = [Paragraph(e(f["date"]), right), Spacer(1, 6 * mm)]
    for line in f["recipient_lines"]:
        story.append(Paragraph(e(line), base))
    if f["recipient_lines"]:
        story.append(Spacer(1, 6 * mm))
    if f.get("subject"):
        story += [Paragraph("Re: " + e(f["subject"]), subj), Spacer(1, 4 * mm)]
    if f.get("salutation"):
        story += [Paragraph(e(f["salutation"]), base), Spacer(1, 3 * mm)]
    for para in f["paragraphs"]:
        story += [Paragraph(e(para), base), Spacer(1, 3.5 * mm)]
    story += [Spacer(1, 4 * mm), Paragraph(e(f["signoff"]), base), Spacer(1, 14 * mm),
              Paragraph(f"<b>{e(f['signer_name'])}</b>", base), Paragraph(e(f["signer_title"]), sub)]
    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buf.getvalue()


# ============================================================================
# DOCX VERSION — editable Word template for OneDrive
# ============================================================================
# A letterhead in DOCX uses the "header" + "footer" sections of the first
# page. We build those once, then leave a blank "Your letter goes here"
# body paragraph the user can replace. The user can save-as from Word and
# it will keep the branding on every page they type.

_INK_HEX = "0F0B08"
_GOLD_HEX = "C9A35B"
_GOLD_DEEP_HEX = "8A6D2E"
_SUBTLE_HEX = "7A7267"


def _run(paragraph, text: str, *, bold: bool = False, italic: bool = False,
         size: float = 10, color: str = _INK_HEX, font: str = "Calibri"):
    """Add a configured text run to a Word paragraph."""
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = font
    run.font.color.rgb = RGBColor.from_string(color)
    return run


def _set_cell_shading(cell, color_hex: str) -> None:
    """Shade a Word table cell — python-docx doesn't expose this directly."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tc_pr.append(shd)


def _add_horizontal_rule(paragraph, color_hex: str, size: int = 8) -> None:
    """Append a bottom-border rule under a paragraph (used for the gold line)."""
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color_hex)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def build_letterhead_docx(fields: dict | None = None) -> bytes:
    """Render an editable DOCX letterhead template, or a composed letter when ``fields`` is given."""
    doc = Document()

    # --- Page margins ---
    section = doc.sections[0]
    section.top_margin = Mm(22)
    section.bottom_margin = Mm(22)
    section.left_margin = Mm(20)
    section.right_margin = Mm(20)
    section.header_distance = Mm(10)
    section.footer_distance = Mm(10)

    # ========== HEADER ==========
    header = section.header

    # Clear the default blank paragraph so we can lay things out explicitly.
    for p in list(header.paragraphs):
        p.text = ""

    # Two-column header using a 1x2 borderless table so left/right align
    # survive OneDrive / Word Online round-trips (floating text frames
    # don't).
    header_tbl = header.add_table(rows=1, cols=2, width=Mm(170))
    header_tbl.autofit = False
    header_tbl.columns[0].width = Mm(100)
    header_tbl.columns[1].width = Mm(70)

    # Remove table borders (both cells)
    for row in header_tbl.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_borders = OxmlElement("w:tcBorders")
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                b = OxmlElement(f"w:{edge}")
                b.set(qn("w:val"), "nil")
                tc_borders.append(b)
            tc_pr.append(tc_borders)

    left_cell, right_cell = header_tbl.rows[0].cells

    # Left: Phoenix-Atlas company logo
    p1 = left_cell.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p1.add_run().add_picture(str(COMPANY_LOGO_PATH), width=Mm(52))

    # Right: contact block
    r1 = right_cell.paragraphs[0]
    r1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(r1, "128 City Road", size=9, color=_INK_HEX)
    r2 = right_cell.add_paragraph()
    r2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(r2, "London, EC1V 2NX, United Kingdom", size=9, color=_INK_HEX)
    r3 = right_cell.add_paragraph()
    r3.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(r3, "umar.sani@phoenix-atlas.com",
         bold=True, size=9, color=_GOLD_DEEP_HEX)

    # Gold rule below header
    rule_p = header.add_paragraph()
    _add_horizontal_rule(rule_p, _GOLD_HEX, size=12)

    if fields is not None:
        _letter_body_docx(doc, _letter(fields))
    else:
        _placeholder_body_docx(doc)
    _footer_docx(section)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _letter_body_docx(doc, f: dict) -> None:
    date_p = doc.add_paragraph()
    date_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(date_p, f["date"], size=10, color=_SUBTLE_HEX)
    for line in f["recipient_lines"]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        _run(p, line, size=11)
    doc.add_paragraph()
    if f.get("subject"):
        _run(doc.add_paragraph(), "Re: " + f["subject"], bold=True, size=11)
    if f.get("salutation"):
        _run(doc.add_paragraph(), f["salutation"], size=11)
    for para in f["paragraphs"]:
        p = doc.add_paragraph()
        for i, line in enumerate(para.split("\n")):
            if i:
                p.add_run().add_break()
            _run(p, line, size=11)
    doc.add_paragraph()
    _run(doc.add_paragraph(), f["signoff"], size=11)
    doc.add_paragraph()
    doc.add_paragraph()
    _run(doc.add_paragraph(), f["signer_name"], bold=True, size=11)
    _run(doc.add_paragraph(), f["signer_title"], size=10, color=_SUBTLE_HEX)


def _placeholder_body_docx(doc) -> None:
    # ========== BODY — placeholder paragraphs for the user to type over ==========
    date_p = doc.add_paragraph()
    date_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(date_p, datetime.now(timezone.utc).strftime("%d %B %Y"),
         size=10, color=_SUBTLE_HEX)

    doc.add_paragraph()  # spacer

    # Recipient block
    recip = doc.add_paragraph()
    _run(recip, "[Recipient name]", size=11, color=_INK_HEX)
    _run(recip.add_run().add_break() or recip, "", size=11)  # safe break noop

    recip2 = doc.add_paragraph()
    _run(recip2, "[Recipient title / company]", size=11, color=_INK_HEX)
    recip3 = doc.add_paragraph()
    _run(recip3, "[Recipient address, line 1]", size=11, color=_INK_HEX)
    recip4 = doc.add_paragraph()
    _run(recip4, "[Recipient address, line 2]", size=11, color=_INK_HEX)

    doc.add_paragraph()

    salutation = doc.add_paragraph()
    _run(salutation, "Dear [Name],", size=11, color=_INK_HEX)

    doc.add_paragraph()

    body = doc.add_paragraph()
    _run(body,
         "[Type your letter here. This template keeps the Phoenix-Atlas "
         "branding on every page you add — the header and footer "
         "repeat automatically.]",
         italic=True, size=11, color=_SUBTLE_HEX)

    doc.add_paragraph()
    doc.add_paragraph()

    signoff = doc.add_paragraph()
    _run(signoff, "Yours sincerely,", size=11, color=_INK_HEX)
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()

    name = doc.add_paragraph()
    _run(name, "Umar Sani", bold=True, size=11, color=_INK_HEX)
    role = doc.add_paragraph()
    _run(role, "Founder & CEO, Phoenix-Atlas Technologies Ltd",
         size=10, color=_SUBTLE_HEX)


def _footer_docx(section) -> None:
    # ========== FOOTER ==========
    footer = section.footer
    for p in list(footer.paragraphs):
        p.text = ""

    # Gold rule above footer text
    rule_f = footer.paragraphs[0]
    _add_horizontal_rule(rule_f, _GOLD_HEX, size=12)

    footer_tbl = footer.add_table(rows=1, cols=2, width=Mm(170))
    footer_tbl.autofit = False
    footer_tbl.columns[0].width = Mm(120)
    footer_tbl.columns[1].width = Mm(50)
    for row in footer_tbl.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_borders = OxmlElement("w:tcBorders")
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                b = OxmlElement(f"w:{edge}")
                b.set(qn("w:val"), "nil")
                tc_borders.append(b)
            tc_pr.append(tc_borders)

    lf, rf = footer_tbl.rows[0].cells
    fp1 = lf.paragraphs[0]
    _run(fp1, "Phoenix-Atlas Technologies Ltd  ·  Companies House 17432346  "
              "·  Registered in England & Wales",
         size=7.5, color=_SUBTLE_HEX)
    fp2 = lf.add_paragraph()
    _run(fp2, "Registered office: 128 City Road, London, EC1V 2NX, United Kingdom.",
         size=7.5, color=_SUBTLE_HEX)

    rfp1 = rf.paragraphs[0]
    rfp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(rfp1, "phoenix-atlas.com", bold=True, size=8, color=_GOLD_DEEP_HEX)
    rfp2 = rf.add_paragraph()
    rfp2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(rfp2, "umar.sani@phoenix-atlas.com", size=7.5, color=_SUBTLE_HEX)
