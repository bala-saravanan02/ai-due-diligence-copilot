import re
from pathlib import Path
from datetime import datetime, timezone
import logging
from dotenv import load_dotenv
from reportlab.platypus import NextPageTemplate
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import  TA_CENTER
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, PageBreak, KeepTogether )
from reportlab.platypus.flowables import Flowable
from  typing import TYPE_CHECKING

load_dotenv()

# Logger setup
logger = logging.getLogger("due_diligence_pipeline.pdf_exporter")
logger.setLevel(logging.INFO)

if TYPE_CHECKING:
    from core.assembler import DueDiligenceReport

NAVY = colors.HexColor("#0F172A")        # Dark slate for primary headers and bold titles
BLUE = colors.HexColor("#1E3A8A")        # Deep navy blue for section banners and accents
ACCENT = colors.HexColor("#2563EB")      # Professional vivid blue for callouts
LIGHT_BLUE = colors.HexColor("#F1F5F9")  # Soft ice-blue fallback tint for tables/boxes
WHITE = colors.white                     # Clean page background canvas canvas base
OFF_WHITE = colors.HexColor("#FAFAFA")   # Ultra-light gray tint for alternate rows
DARK_GRAY = colors.HexColor("#1E293B")   # Off-black high-contrast body text (Highly Readable)
MID_GRAY = colors.HexColor("#64748B")    # Cool gray for secondary labels, footnotes, and metadata
LIGHT_GRAY = colors.HexColor("#E2E8F0")  # Soft boundary line border stroke rules
RULE_COLOR = colors.HexColor("#CBD5E1")


VERDICT_PALETTE = {
    "Investable": (colors.HexColor("#0A7E45"), colors.HexColor("#E6F9F0")),
    "Needs More Info": (colors.HexColor("#B7600A"), colors.HexColor("#FFF4E6")),
    "Pass": (colors.HexColor("#A02020"), colors.HexColor("#FFF0F0")),
}

PAGE_W, PAGE_H = A4
L_MARGIN = R_MARGIN = 25 * mm
T_MARGIN = 20 * mm
B_MARGIN = 25 * mm
CONTENT_W = PAGE_W - L_MARGIN - R_MARGIN

# ─────────────────────────────────────────
# Typography - Larger, clearer fonts & leading
# ─────────────────────────────────────────
def _styles():
    base_styles = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle(
            "cover_title", parent=base_styles['Title'],
            fontName="Helvetica-Bold", fontSize=34, leading=40,
            textColor=NAVY, alignment=TA_CENTER, spaceAfter=8,  # Changed from WHITE to NAVY
        ),
        "cover_subtitle": ParagraphStyle(
            "cover_subtitle", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=15, leading=20,
            textColor=BLUE, alignment=TA_CENTER, spaceAfter=6,  # Changed from light blue to BLUE
        ),
        "cover_meta": ParagraphStyle(
            "cover_meta", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=9.5, leading=14,
            textColor=DARK_GRAY, alignment=TA_CENTER,          # Changed from MID_GRAY to DARK_GRAY
        ),
        "disclaimer": ParagraphStyle(
            "disclaimer", parent=base_styles['Normal'],
            fontName="Helvetica-Oblique", fontSize=8, leading=12,
            textColor=MID_GRAY, alignment=TA_CENTER, spaceBefore=8,
        ),
        "section_heading": ParagraphStyle(
            "section_heading", parent=base_styles['Heading2'],
            fontName="Helvetica-Bold", fontSize=13, leading=16,
            textColor=BLUE, spaceBefore=12, spaceAfter=8,
            keepWithNext=True,                                 # Keeps heading linked with its text block
        ),
        "body": ParagraphStyle(
            "body", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=10.5, leading=16,
            textColor=DARK_GRAY, spaceAfter=8,
        ),
        "verdict_label": ParagraphStyle(
            "verdict_label", parent=base_styles['Normal'],
            fontName="Helvetica-Bold", fontSize=11, leading=14,
            textColor=MID_GRAY, alignment=TA_CENTER,
        ),
        "verdict_value": ParagraphStyle(
            "verdict_value", parent=base_styles['Normal'],
            fontName="Helvetica-Bold", fontSize=16, leading=20,
            alignment=TA_CENTER, textColor=DARK_GRAY,
        ),
        "toc_item": ParagraphStyle(
            "toc_item", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=10, leading=15,
            textColor=DARK_GRAY, leftIndent=8,
        ),
        "footer_text": ParagraphStyle(
            "footer_text", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=8, leading=11,
            textColor=MID_GRAY, alignment=TA_CENTER,
        ),
        "transparency_head": ParagraphStyle(
            "transparency_head", parent=base_styles['Normal'],
            fontName="Helvetica-Bold", fontSize=9.5, leading=13,
            textColor=MID_GRAY,
        ),
        "transparency_body": ParagraphStyle(
            "transparency_body", parent=base_styles['Normal'],
            fontName="Helvetica", fontSize=9, leading=13,
            textColor=DARK_GRAY,                               # Changed from MID_GRAY to DARK_GRAY for readability
        ),
    }

# ─────────────────────────────────────────
# Custom Flowables
# ─────────────────────────────────────────
class ColorRect(Flowable):
    """Solid filled rectangle."""
    def __init__(self, width, height, fill_color, radius=4):
        super().__init__()
        self.width = width
        self.height = height
        self.fill = fill_color
        self.radius = radius

    def draw(self):
        self.canv.setFillColor(self.fill)
        self.canv.roundRect(0, 0, self.width, self.height, self.radius, stroke=0, fill=1)


class VerdictBadge(Flowable):
    """Improved verdict badge with better contrast."""
    def __init__(self, verdict: str, width: float):
        super().__init__()
        self.verdict = verdict
        self.width = width
        self.height = 26 * mm
        fg, bg = VERDICT_PALETTE.get(verdict, (BLUE, LIGHT_BLUE))
        self.fg = fg
        self.bg = bg

    def draw(self):
        c = self.canv
        # Background
        c.setFillColor(self.bg)
        c.roundRect(0, 0, self.width, self.height, 8, stroke=0, fill=1)
        # Border
        c.setStrokeColor(self.fg)
        c.setLineWidth(1.8)
        c.roundRect(0, 0, self.width, self.height, 8, stroke=1, fill=0)
        # Text
        c.setFillColor(self.fg)
        c.setFont("Helvetica-Bold", 14.5)
        label = f"VERDICT: {self.verdict.upper()}"
        c.drawCentredString(self.width / 2, self.height / 2 - 5, label)


# ─────────────────────────────────────────
# Page backgrounds
# ─────────────────────────────────────────
def _cover_background(canvas, doc):
    """Draws a clean corporate light theme cover page background."""
    canvas.saveState()
    
    # 1. Base Layer: Force the entire cover background to be crisp WHITE
    canvas.setFillColor(WHITE)
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    
    # 2. Top Header Accent: Draw a clean, professional soft light-blue banner 
    # instead of a massive pitch-black navy box.
    canvas.setFillColor(LIGHT_BLUE)
    canvas.rect(0, PAGE_H - 75 * mm, PAGE_W, 75 * mm, stroke=0, fill=1)
    
    # 3. Accent Divider: Draw a solid accent line under the light header block
    canvas.setStrokeColor(ACCENT)
    canvas.setLineWidth(2.5)
    canvas.line(L_MARGIN, PAGE_H - 75 * mm, PAGE_W - R_MARGIN, PAGE_H - 75 * mm)
    
    canvas.restoreState()


def _body_background(canvas, doc):
    """Draws clear institutional backgrounds, headers, and footers for internal pages."""
    canvas.saveState()
    
    # Base Layer: White pages
    canvas.setFillColor(WHITE)
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)

    # 4. Professional Header Banner: Shifted from thick solid NAVY to an elegant 
    # and soft OFF_WHITE row with a subtle bottom rule.
    canvas.setFillColor(OFF_WHITE)
    canvas.rect(0, PAGE_H - 16 * mm, PAGE_W, 16 * mm, stroke=0, fill=1)
    
    canvas.setStrokeColor(RULE_COLOR)
    canvas.setLineWidth(0.6)
    canvas.line(0, PAGE_H - 16 * mm, PAGE_W, PAGE_H - 16 * mm)
    
    # 5. Header Text Typography: Swapped from white to dark slate (DARK_GRAY) 
    # so it reads perfectly on the new light header bar.
    canvas.setFillColor(DARK_GRAY)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawString(L_MARGIN, PAGE_H - 10.5 * mm, "AI DUE DILIGENCE REPORT — CONFIDENTIAL")
    
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(PAGE_W - R_MARGIN, PAGE_H - 10.5 * mm, f"Page {doc.page}")

    # Footer rule + disclaimer (Clean and un-cluttered)
    canvas.setStrokeColor(RULE_COLOR)
    canvas.setLineWidth(0.6)
    canvas.line(L_MARGIN, 18 * mm, PAGE_W - R_MARGIN, 18 * mm)
    
    canvas.setFillColor(MID_GRAY)
    canvas.setFont("Helvetica-Oblique", 7.5)
    canvas.drawCentredString(
        PAGE_W / 2, 10 * mm,
        "This AI-generated report is for informational purposes only. "
        "Not financial or investment advice."
    )
    canvas.restoreState()

# ─────────────────────────────────────────
# Cover content
# ─────────────────────────────────────────
def _cover_content(report, styles: dict) -> list:
    S = styles
    story = [Spacer(1, 15 * mm)]  # Reduced to fit perfectly below our light blue header bar

    # 1. Primary Typography Titles
    story.append(Paragraph("INVESTMENT DUE DILIGENCE REPORT", S["cover_subtitle"]))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(_safe(report.company_name), S["cover_title"]))
    story.append(Spacer(1, 10 * mm))
    story.append(HRFlowable(width=70 * mm, thickness=2.5, color=ACCENT, hAlign="CENTER"))
    story.append(Spacer(1, 15 * mm))

    # 2. Centered High-Contrast Status Pill
    story.append(VerdictBadge(report.final_verdict, CONTENT_W))
    story.append(Spacer(1, 20 * mm))

    # 3. FIX: Convert raw text metadata cells to explicit wrapping Paragraph flowables
    tools_str = " • ".join(report.tools_used) if report.tools_used else "—"
    
    # Assign new, clean, wrapping column content structures
    meta_data = [
        [
            Paragraph("GENERATED", S["cover_meta_label"] if "cover_meta_label" in S else S["cover_meta"]), 
            Paragraph("TOOLS USED", S["cover_meta_label"] if "cover_meta_label" in S else S["cover_meta"])
        ],
        [
            Paragraph(_safe(str(report.generated_at)), S["cover_meta_value"] if "cover_meta_value" in S else S["body"]), 
            Paragraph(_safe(tools_str), S["cover_meta_value"] if "cover_meta_value" in S else S["body"])
        ],
    ]
    
    # Allocate a wider 65% boundary box segment to handle long, dynamic tool strings
    meta_table = Table(meta_data, colWidths=[CONTENT_W * 0.35, CONTENT_W * 0.65])
    meta_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),         # Standard clean left-aligned text
        ("VALIGN", (0, 0), (-1, -1), "TOP"),          # Keeps top labels flush with baseline text
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),         # Flushes structural elements to page margin limits
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        # Light theme grid lines: Swapped old dark blue colors for clean slate gray borders
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, RULE_COLOR),
        ("LINEBELOW", (0, 1), (-1, 1), 0.8, RULE_COLOR),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 45 * mm))

    # 4. Standard Footer Layout Boundary
    story.append(HRFlowable(width=CONTENT_W, thickness=0.6, color=RULE_COLOR, hAlign="CENTER"))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(
        "This report was generated by an AI system. It is for informational purposes only "
        "and does not constitute financial, legal, or investment advice. "
        "Always perform independent due diligence.",
        S["disclaimer"]
    ))
    return story

# ─────────────────────────────────────────
# Section cards - Fixed spacing & padding
# ─────────────────────────────────────────
def _section_card(number: str, title: str, content: str, styles: dict, heading_color=None, bg_color=None) -> list:
    S = styles
    # Set standard clean corporate theme colors as defaults
    heading_color = heading_color or BLUE
    bg_color = bg_color or LIGHT_BLUE

    # Clean white number text sitting inside a solid colored background block block
    num_style = ParagraphStyle("num", fontName="Helvetica-Bold", fontSize=10,
                               textColor=WHITE, alignment=TA_CENTER)
    title_style = ParagraphStyle("stitle", fontName="Helvetica-Bold", fontSize=13,
                                 textColor=heading_color, leading=17)

    heading_table = Table(
        [[Paragraph(number, num_style), Paragraph(_safe(title), title_style)]],
        colWidths=[9 * mm, CONTENT_W - 9 * mm],
        rowHeights=[None]
    )
    heading_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), heading_color),  # Solid box for number
        ("BACKGROUND", (1, 0), (1, 0), bg_color),       # Soft tint bar for section title
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (0, 0), 2),            # Centers digit inside its colored bounding cell
        ("RIGHTPADDING", (0, 0), (0, 0), 2),
        ("LEFTPADDING", (1, 0), (1, 0), 12),
        ("RIGHTPADDING", (1, 0), (1, 0), 10),
    ]))

    body_para = Paragraph(_safe(content or "No data available."), S["body"])

    return [
        KeepTogether([
            heading_table,
            Spacer(1, 6 * mm),
            body_para,
            Spacer(1, 6 * mm),
            HRFlowable(width=CONTENT_W, thickness=0.7, color=RULE_COLOR, hAlign="LEFT"),
            Spacer(1, 10 * mm),
        ])
    ]


# ─────────────────────────────────────────
# Transparency section - Clean Slate Typography
# ─────────────────────────────────────────
def _transparency_section(report, styles: dict) -> list:
    story = [Spacer(1, 6 * mm), HRFlowable(width=CONTENT_W, thickness=1, color=LIGHT_GRAY, hAlign="LEFT"), Spacer(1, 8 * mm)]

    # Dynamic fallback check logic safely remains intact
    tools = ", ".join(report.tools_used) if report.tools_used else "None"
    rows = [["Tools used:", _safe(tools)]]

    if report.agent_notes:
        for i, note in enumerate(report.agent_notes):
            rows.append(["Agent note:" if i == 0 else "", _safe(note)])
    else:
        rows.append(["Agent notes:", "None recorded"])

    # FIX: Wrap text segments inside Paragraph elements to enforce wrapping for long notes
    # Utilizing your text styles dictionary directly ensures high-contrast visibility.
    formatted_rows = []
    for row in rows:
        formatted_rows.append([
            Paragraph(row[0], styles["transparency_head"] if "transparency_head" in styles else styles["body"]),
            Paragraph(row[1], styles["transparency_body"] if "transparency_body" in styles else styles["body"])
        ])

    t = Table(formatted_rows, colWidths=[32 * mm, CONTENT_W - 32 * mm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),          # Flushed to align perfectly with the divider rule above
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t)
    return story


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def _safe(text: str) -> str:
    if not isinstance(text, str):
        text = str(text)
    replacements = {
        "\u2014": "-", "\u2013": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2022": "•", "\u2026": "...",
        "\u20ac": "EUR", "\u00a3": "GBP",
    }
    for char, rep in replacements.items():
        text = text.replace(char, rep)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _sanitize_filename(name: str) -> str:
    s = re.sub(r"[^\w\s-]", "", name)
    s = re.sub(r"\s+", "_", s.strip())
    return s[:60]


# ─────────────────────────────────────────
# MAIN EXPORT FUNCTION
# ─────────────────────────────────────────
def export_pdf(report: "DueDiligenceReport") -> str:
    logger.info("=" * 60)
    logger.info(f"PDF export started for: {report.company_name}")

    safe_name = _sanitize_filename(report.company_name)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{safe_name}_due_diligence_{timestamp}.pdf"
    from config.settings import OUTPUT_DIR
    output_path_dir = Path(OUTPUT_DIR)
    output_path_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_path_dir / filename
    S = _styles()

    doc = BaseDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=L_MARGIN,
        rightMargin=R_MARGIN,
        topMargin=T_MARGIN,
        bottomMargin=B_MARGIN,
    )

    cover_frame = Frame(L_MARGIN, B_MARGIN, CONTENT_W, PAGE_H - T_MARGIN - B_MARGIN - 10 * mm, id="cover", showBoundary=0)
    body_frame = Frame(L_MARGIN, B_MARGIN + 8 * mm, CONTENT_W, PAGE_H - T_MARGIN - B_MARGIN - 35 * mm, id="body", showBoundary=0)

    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[cover_frame], onPage=_cover_background),
        PageTemplate(id="Body", frames=[body_frame], onPage=_body_background),
    ])

    story = _cover_content(report, S)
    
    # FIX: Tell ReportLab what layout is coming NEXT, and THEN trigger the page break split
    story.append(NextPageTemplate("Body"))  
    story.append(PageBreak())

    # Sections with improved readability
    verdict = report.final_verdict
    v_fg, v_bg = VERDICT_PALETTE.get(verdict, (BLUE, LIGHT_BLUE))

    sections = [
        ("1", "Company Snapshot", report.company_snapshot, BLUE, LIGHT_BLUE),
        ("2", "Business Model Assessment", report.business_model_assessment, BLUE, LIGHT_BLUE),
        ("3", "Financial Analysis", report.financial_analysis, BLUE, LIGHT_BLUE),
        ("4", "Market Sizing Assessment", report.market_sizing_assessment, BLUE, LIGHT_BLUE),
        ("5", "Risk Factors", report.risk_factors, colors.HexColor("#7B3F00"), colors.HexColor("#FFF8EF")),
        ("6", "Comparable Companies", report.comparable_companies, BLUE, LIGHT_BLUE),
        ("7", "Red Flags", report.red_flags, colors.HexColor("#8B0000"), colors.HexColor("#FFF0F0")),
        ("8", f"Final Verdict — {verdict}", report.verdict_reasoning, v_fg, v_bg),
    ]

    for num, title, content, hcol, bgcol in sections:
        story.extend(_section_card(num, title, content, S, heading_color=hcol, bg_color=bgcol))

    story.extend(_transparency_section(report, S))

    try:
        doc.build(story)
        logger.info(f"PDF successfully written: {output_path}")
    except Exception as e:
        logger.error(f"PDF build failed: {e}")
        raise

    return str(output_path)
