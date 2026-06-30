import os
import time
import tempfile
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from config.settings import TEMP_DIR
from core.parser import parse_pdf
from core.field_extractor import extract_fields
from core.quality_checker import compute_data_quality
from core.agent import run_agent
from core.assembler import assemble_report
from core.pdf_exporter import export_pdf

load_dotenv()


# ─────────────────────────────────────────
# Page Config
# ─────────────────────────────────────────

st.set_page_config(
    page_title="Due Diligence Copilot",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ─────────────────────────────────────────
# Custom CSS — Dark Intelligence Terminal
# ─────────────────────────────────────────

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@300;400;500&display=swap');

    /* ── Root & Body ── */
    :root {
        --bg-base:      #070b12;
        --bg-panel:     #0d1520;
        --bg-card:      #111c2e;
        --bg-hover:     #172438;
        --border:       #1e3050;
        --border-lit:   #2a4a7a;
        --cyan:         #00d4ff;
        --cyan-dim:     #0099bb;
        --gold:         #f0b429;
        --gold-dim:     #b07a10;
        --green:        #00e676;
        --red:          #ff4444;
        --amber:        #ffaa00;
        --text-primary: #e8f0fe;
        --text-secondary: #7a9cbf;
        --text-muted:   #3d5a7a;
        --font-display: 'Space Grotesk', sans-serif;
        --font-mono:    'JetBrains Mono', monospace;
    }

    html, body, [class*="css"] {
        font-family: var(--font-display) !important;
        background-color: var(--bg-base) !important;
        color: var(--text-primary) !important;
    }

    /* ── Hide Streamlit Chrome ── */
    #MainMenu, footer, header { visibility: hidden; }
    .block-container {
        padding: 1.5rem 2.5rem 2rem 2.5rem !important;
        max-width: 1400px !important;
    }

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {
        background: var(--bg-panel) !important;
        border-right: 1px solid var(--border) !important;
    }
    [data-testid="stSidebar"] > div:first-child {
        padding: 1.5rem 1.2rem !important;
    }

    /* ── Hero Header ── */
    .hero-wrapper {
        position: relative;
        padding: 2.8rem 0 2rem 0;
        overflow: hidden;
    }
    .hero-eyebrow {
        font-family: var(--font-mono);
        font-size: 11px;
        font-weight: 400;
        letter-spacing: 0.25em;
        color: var(--cyan);
        text-transform: uppercase;
        margin-bottom: 0.7rem;
    }
    .hero-title {
        font-family: var(--font-display);
        font-size: 2.8rem;
        font-weight: 700;
        line-height: 1.1;
        color: var(--text-primary);
        letter-spacing: -0.02em;
        margin: 0 0 0.5rem 0;
    }
    .hero-title span {
        background: linear-gradient(135deg, var(--cyan) 0%, var(--gold) 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .hero-sub {
        font-size: 0.95rem;
        color: var(--text-secondary);
        max-width: 600px;
        line-height: 1.6;
    }
    .hero-grid-accent {
        position: absolute;
        right: -20px;
        top: 0;
        width: 340px;
        height: 180px;
        background-image:
            linear-gradient(rgba(0,212,255,0.06) 1px, transparent 1px),
            linear-gradient(90deg, rgba(0,212,255,0.06) 1px, transparent 1px);
        background-size: 28px 28px;
        mask-image: radial-gradient(ellipse 80% 100% at 80% 50%, black 40%, transparent 100%);
        pointer-events: none;
    }

    /* ── Sidebar Brand ── */
    .sb-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 1.4rem;
    }
    .sb-brand-icon {
        width: 36px;
        height: 36px;
        background: linear-gradient(135deg, var(--cyan) 0%, #0066ff 100%);
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 17px;
        flex-shrink: 0;
    }
    .sb-brand-name {
        font-size: 0.95rem;
        font-weight: 600;
        color: var(--text-primary);
        line-height: 1.1;
    }
    .sb-brand-tag {
        font-family: var(--font-mono);
        font-size: 9px;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.1em;
    }

    /* ── Upload Zone ── */
    .upload-label {
        font-family: var(--font-mono);
        font-size: 10px;
        letter-spacing: 0.15em;
        text-transform: uppercase;
        color: var(--text-muted);
        margin-bottom: 6px;
    }
    [data-testid="stFileUploader"] {
        border: 1px dashed var(--border-lit) !important;
        border-radius: 10px !important;
        background: var(--bg-card) !important;
        transition: border-color 0.2s !important;
    }
    [data-testid="stFileUploader"]:hover {
        border-color: var(--cyan-dim) !important;
    }

    /* ── Primary Button ── */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #005fa3 0%, #003d75 100%) !important;
        border: 1px solid var(--cyan-dim) !important;
        border-radius: 8px !important;
        color: var(--text-primary) !important;
        font-family: var(--font-display) !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        letter-spacing: 0.02em !important;
        padding: 0.65rem 1rem !important;
        transition: all 0.2s ease !important;
        box-shadow: 0 0 20px rgba(0,100,200,0.2) !important;
    }
    .stButton > button[kind="primary"]:hover:not(:disabled) {
        background: linear-gradient(135deg, #007acc 0%, #0055aa 100%) !important;
        box-shadow: 0 0 30px rgba(0,180,255,0.25) !important;
        border-color: var(--cyan) !important;
    }
    .stButton > button[kind="primary"]:disabled {
        opacity: 0.35 !important;
        cursor: not-allowed !important;
    }

    /* ── Download Button ── */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #0d3b1f 0%, #051a0a 100%) !important;
        border: 1px solid #00aa44 !important;
        border-radius: 8px !important;
        color: var(--green) !important;
        font-family: var(--font-display) !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        width: 100% !important;
        padding: 0.7rem 1rem !important;
        transition: all 0.2s ease !important;
    }
    .stDownloadButton > button:hover {
        background: linear-gradient(135deg, #145227 0%, #082212 100%) !important;
        box-shadow: 0 0 24px rgba(0,200,80,0.2) !important;
    }

    /* ── Verdict Badges ── */
    .verdict-badge {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 14px 20px;
        border-radius: 10px;
        font-family: var(--font-display);
        font-weight: 700;
        font-size: 1.05rem;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        margin: 4px 0 8px 0;
    }
    .verdict-badge .v-dot {
        width: 10px; height: 10px;
        border-radius: 50%;
        animation: pulse-dot 2s infinite;
        flex-shrink: 0;
    }
    @keyframes pulse-dot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50%       { opacity: 0.5; transform: scale(0.75); }
    }
    .verdict-investable {
        background: linear-gradient(135deg, rgba(0,40,20,0.9), rgba(0,20,10,0.9));
        border: 1px solid #00884a;
        color: var(--green);
        box-shadow: 0 0 30px rgba(0,200,80,0.12);
    }
    .verdict-investable .v-dot { background: var(--green); }
    .verdict-needs-more-info {
        background: linear-gradient(135deg, rgba(40,28,0,0.9), rgba(20,14,0,0.9));
        border: 1px solid #cc8800;
        color: var(--amber);
        box-shadow: 0 0 30px rgba(200,140,0,0.12);
    }
    .verdict-needs-more-info .v-dot { background: var(--amber); }
    .verdict-pass {
        background: linear-gradient(135deg, rgba(40,0,0,0.9), rgba(20,0,0,0.9));
        border: 1px solid #aa0000;
        color: var(--red);
        box-shadow: 0 0 30px rgba(200,0,0,0.12);
    }
    .verdict-pass .v-dot { background: var(--red); }

    /* ── Stat Cards ── */
    .stat-row {
        display: flex;
        gap: 12px;
        margin: 1rem 0 1.5rem 0;
        flex-wrap: wrap;
    }
    .stat-card {
        flex: 1;
        min-width: 140px;
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 14px 16px;
        position: relative;
        overflow: hidden;
    }
    .stat-card::before {
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 2px;
        background: linear-gradient(90deg, var(--cyan), transparent);
    }
    .stat-card-label {
        font-family: var(--font-mono);
        font-size: 9px;
        text-transform: uppercase;
        letter-spacing: 0.18em;
        color: var(--text-muted);
        margin-bottom: 6px;
    }
    .stat-card-value {
        font-family: var(--font-display);
        font-size: 1.1rem;
        font-weight: 600;
        color: var(--text-primary);
    }
    .stat-card-value.cyan { color: var(--cyan); }

    /* ── Section Content ── */
    .section-content {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 20px 22px;
        font-size: 14px;
        line-height: 1.75;
        color: #c8d8ee;
        position: relative;
    }
    .section-content::before {
        content: '';
        position: absolute;
        left: 0; top: 10%; bottom: 10%;
        width: 3px;
        background: linear-gradient(180deg, var(--cyan), transparent);
        border-radius: 2px;
    }

    /* ── Tabs ── */
    [data-testid="stTabs"] [role="tablist"] {
        gap: 4px !important;
        background: var(--bg-panel) !important;
        border-radius: 10px !important;
        padding: 5px !important;
        border: 1px solid var(--border) !important;
    }
    [data-testid="stTabs"] [role="tab"] {
        font-family: var(--font-mono) !important;
        font-size: 11px !important;
        font-weight: 500 !important;
        color: var(--text-secondary) !important;
        border-radius: 7px !important;
        padding: 6px 12px !important;
        border: none !important;
        letter-spacing: 0.03em !important;
        transition: all 0.15s ease !important;
    }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
        background: var(--bg-card) !important;
        color: var(--cyan) !important;
        border: 1px solid var(--border-lit) !important;
    }

    /* ── Progress Bar ── */
    [data-testid="stProgress"] > div > div {
        background: linear-gradient(90deg, var(--cyan), #0055ff) !important;
        border-radius: 4px !important;
    }
    [data-testid="stProgress"] > div {
        background: var(--bg-card) !important;
        border-radius: 4px !important;
        border: 1px solid var(--border) !important;
    }

    /* ── Quality Bar ── */
    .quality-panel {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 14px 16px;
        margin: 12px 0;
    }
    .quality-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }
    .quality-label {
        font-family: var(--font-mono);
        font-size: 10px;
        text-transform: uppercase;
        letter-spacing: 0.15em;
        color: var(--text-muted);
    }
    .quality-score-val {
        font-family: var(--font-mono);
        font-size: 13px;
        font-weight: 500;
    }
    .quality-bar-track {
        height: 5px;
        background: var(--bg-base);
        border-radius: 3px;
        overflow: hidden;
    }
    .quality-bar-fill {
        height: 100%;
        border-radius: 3px;
        transition: width 0.5s ease;
    }

    /* ── Divider ── */
    [data-testid="stMarkdownContainer"] hr {
        border: none !important;
        border-top: 1px solid var(--border) !important;
        margin: 1.5rem 0 !important;
    }

    /* ── Alert / Info boxes ── */
    [data-testid="stAlert"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border-lit) !important;
        border-radius: 8px !important;
        color: var(--text-secondary) !important;
    }

    /* ── Metric ── */
    [data-testid="stMetric"] {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 12px 16px;
    }
    [data-testid="stMetricLabel"] {
        font-family: var(--font-mono) !important;
        font-size: 10px !important;
        letter-spacing: 0.12em !important;
        text-transform: uppercase !important;
        color: var(--text-muted) !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 1rem !important;
        font-weight: 600 !important;
        color: var(--text-primary) !important;
    }

    /* ── Warning / Error ── */
    .ocr-warning {
        background: rgba(255,170,0,0.08);
        border: 1px solid rgba(255,170,0,0.3);
        border-radius: 8px;
        padding: 11px 16px;
        color: var(--amber);
        font-size: 13px;
        font-family: var(--font-mono);
        margin: 8px 0;
    }
    .error-box {
        background: rgba(255,40,40,0.07);
        border: 1px solid rgba(255,40,40,0.25);
        border-radius: 8px;
        padding: 14px 18px;
        color: #ff7070;
        font-size: 13.5px;
        margin: 8px 0;
    }

    /* ── File Upload Success Chip ── */
    .file-chip {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(0,212,255,0.06);
        border: 1px solid rgba(0,212,255,0.2);
        border-radius: 20px;
        padding: 6px 14px;
        font-family: var(--font-mono);
        font-size: 12px;
        color: var(--cyan);
        margin: 8px 0;
    }

    /* ── Pipeline step indicator ── */
    .pipeline-step {
        display: flex;
        align-items: flex-start;
        gap: 12px;
        padding: 10px 14px;
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 8px;
        margin-bottom: 8px;
        font-size: 13.5px;
    }
    .pipeline-step .step-icon { flex-shrink: 0; font-size: 15px; }
    .pipeline-step .step-text { color: var(--text-secondary); line-height: 1.5; }
    .pipeline-step .step-text strong { color: var(--text-primary); }

    /* ── Feature grid on landing ── */
    .features-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 12px;
        margin-top: 1.5rem;
    }
    .feature-cell {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 16px;
        transition: border-color 0.2s, box-shadow 0.2s;
    }
    .feature-cell:hover {
        border-color: var(--border-lit);
        box-shadow: 0 0 20px rgba(0,212,255,0.05);
    }
    .feature-cell .fc-icon {
        font-size: 22px;
        margin-bottom: 8px;
        display: block;
    }
    .feature-cell .fc-title {
        font-weight: 600;
        font-size: 13px;
        color: var(--text-primary);
        margin-bottom: 4px;
    }
    .feature-cell .fc-desc {
        font-family: var(--font-mono);
        font-size: 11px;
        color: var(--text-muted);
        line-height: 1.5;
    }

    /* ── Sidebar divider ── */
    .sb-divider {
        border: none;
        border-top: 1px solid var(--border);
        margin: 14px 0;
    }
    .sb-footer {
        font-family: var(--font-mono);
        font-size: 10px;
        color: var(--text-muted);
        text-align: center;
        line-height: 1.8;
        margin-top: 8px;
    }
    .sb-footer a { color: var(--cyan-dim); text-decoration: none; }

    /* ── Expander ── */
    [data-testid="stExpander"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
    }
    [data-testid="stExpander"] summary {
        color: var(--text-secondary) !important;
        font-family: var(--font-mono) !important;
        font-size: 12px !important;
    }

    /* ── Caption ── */
    [data-testid="stCaptionContainer"] {
        font-family: var(--font-mono) !important;
        font-size: 11px !important;
        color: var(--text-muted) !important;
    }

    /* ── Section heading chip ── */
    .section-chip {
        display: inline-block;
        font-family: var(--font-mono);
        font-size: 10px;
        letter-spacing: 0.15em;
        text-transform: uppercase;
        color: var(--cyan);
        background: rgba(0,212,255,0.07);
        border: 1px solid rgba(0,212,255,0.18);
        border-radius: 4px;
        padding: 3px 9px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────
# Helper: Verdict Badge
# ─────────────────────────────────────────

def render_verdict_badge(verdict: str) -> None:
    css_class = {
        "Investable":      "verdict-investable",
        "Needs More Info": "verdict-needs-more-info",
        "Pass":            "verdict-pass"
    }.get(verdict, "verdict-needs-more-info")

    icons = {
        "Investable":      "✦",
        "Needs More Info": "◈",
        "Pass":            "✕"
    }
    icon = icons.get(verdict, "◈")

    st.markdown(
        f'<div class="verdict-badge {css_class}">'
        f'<span class="v-dot"></span>'
        f'{icon} VERDICT — {verdict.upper()}'
        f'</div>',
        unsafe_allow_html=True
    )


# ─────────────────────────────────────────
# Helper: Quality Score
# ─────────────────────────────────────────

def render_quality_score(quality) -> None:
    score     = quality.overall_score
    level     = quality.confidence_level
    pct       = int(score * 100)
    color_map = {"High": "#00e676", "Medium": "#ffaa00", "Low": "#ff4444"}
    color     = color_map.get(level, "#7a9cbf")

    st.sidebar.markdown(f"""
<div class="quality-panel">
  <div class="quality-header">
    <span class="quality-label">Data Quality</span>
    <span class="quality-score-val" style="color:{color}">{pct}% · {level}</span>
  </div>
  <div class="quality-bar-track">
    <div class="quality-bar-fill" style="width:{pct}%; background:{color};"></div>
  </div>
</div>
""", unsafe_allow_html=True)

    if quality.issues:
        for issue in quality.issues:
            st.sidebar.markdown(
                f'<div style="font-family:var(--font-mono);font-size:11px;'
                f'color:#ff7070;padding:3px 0;">✕ {issue}</div>',
                unsafe_allow_html=True
            )
    if quality.warnings:
        for warning in quality.warnings:
            st.sidebar.markdown(
                f'<div style="font-family:var(--font-mono);font-size:11px;'
                f'color:#ffaa00;padding:3px 0;">⚠ {warning}</div>',
                unsafe_allow_html=True
            )


# ─────────────────────────────────────────
# Helper: Render Tabs
# ─────────────────────────────────────────

def render_report_tabs(report) -> None:
    tab_labels = [
        "Snapshot",
        "Business",
        "Financials",
        "Market",
        "Risks",
        "Comps",
        "Red Flags",
        "Verdict"
    ]
    tabs = st.tabs(tab_labels)

    sections = [
        report.company_snapshot,
        report.business_model_assessment,
        report.financial_analysis,
        report.market_sizing_assessment,
        report.risk_factors,
        report.comparable_companies,
        report.red_flags,
        report.verdict_reasoning
    ]

    for tab, content in zip(tabs, sections):
        with tab:
            st.markdown(
                f'<div class="section-content">{content}</div>',
                unsafe_allow_html=True
            )


# ─────────────────────────────────────────
# Helper: Pipeline with Progress
# ─────────────────────────────────────────

def run_pipeline(uploaded_file):
    progress = st.progress(0, text="Initializing...")
    status   = st.empty()
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".pdf", dir=str(TEMP_DIR)
        )as tmp:
            tmp.write(uploaded_file.getbuffer())
            temp_path = tmp.name

        # Step 1
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">📄</span>'
            '<span class="step-text"><strong>Step 1 / 5</strong> — Parsing PDF document...</span></div>',
            unsafe_allow_html=True
        )
        progress.progress(10, text="Parsing PDF...")
        parsed_doc = parse_pdf(temp_path)

        if parsed_doc.is_ocr:
            st.markdown(
                '<div class="ocr-warning">⚠ Scanned PDF detected — OCR extraction active. '
                'Numerical figures may have reduced accuracy.</div>',
                unsafe_allow_html=True
            )

        progress.progress(25, text="PDF parsed.")
        status.markdown(
            f'<div class="pipeline-step"><span class="step-icon">✅</span>'
            f'<span class="step-text"><strong>Step 1 complete</strong> — '
            f'{parsed_doc.total_pages} pages · {parsed_doc.total_chunks} chunks</span></div>',
            unsafe_allow_html=True
        )

        # Step 2
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">🔍</span>'
            '<span class="step-text"><strong>Step 2 / 5</strong> — Extracting structured fields via LLM...</span></div>',
            unsafe_allow_html=True
        )
        progress.progress(35, text="Extracting fields...")
        extracted = extract_fields(parsed_doc)
        quality   = compute_data_quality(extracted)
        progress.progress(50, text="Fields extracted.")
        status.markdown(
            f'<div class="pipeline-step"><span class="step-icon">✅</span>'
            f'<span class="step-text"><strong>Step 2 complete</strong> — '
            f'{extracted.company_name} · {extracted.sector}</span></div>',
            unsafe_allow_html=True
        )

        render_quality_score(quality)

        # Step 3
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">🤖</span>'
            '<span class="step-text"><strong>Step 3 / 5</strong> — Running agentic due diligence pipeline...</span></div>',
            unsafe_allow_html=True
        )
        progress.progress(60, text="Agent running...")
        agent_result = run_agent(extracted)
        progress.progress(75, text="Agent complete.")
        status.markdown(
            f'<div class="pipeline-step"><span class="step-icon">✅</span>'
            f'<span class="step-text"><strong>Step 3 complete</strong> — '
            f'Tools: {", ".join(agent_result["tools_called"])}</span></div>',
            unsafe_allow_html=True
        )

        # Step 4
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">📝</span>'
            '<span class="step-text"><strong>Step 4 / 5</strong> — Assembling report sections...</span></div>',
            unsafe_allow_html=True
        )
        progress.progress(85, text="Assembling report...")
        report = assemble_report(
            company_name=    extracted.company_name,
            report_sections= agent_result["report_sections"],
            tools_used=      agent_result["tools_called"],
            agent_errors=    agent_result["errors"],
            quality=         quality
        )
        progress.progress(92, text="Report assembled.")

        # Step 5
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">📄</span>'
            '<span class="step-text"><strong>Step 5 / 5</strong> — Rendering PDF report...</span></div>',
            unsafe_allow_html=True
        )
        progress.progress(96, text="Generating PDF...")
        pdf_path = export_pdf(report)
        progress.progress(100, text="Complete.")
        status.markdown(
            '<div class="pipeline-step"><span class="step-icon">✅</span>'
            '<span class="step-text"><strong>Analysis complete</strong> — Report ready</span></div>',
            unsafe_allow_html=True
        )

        return report, quality, pdf_path

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# ─────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────

with st.sidebar:
    st.markdown("""
<div class="sb-brand">
  <div class="sb-brand-icon">⬡</div>
  <div>
    <div class="sb-brand-name">Due Diligence Copilot</div>
    <div class="sb-brand-tag">LangGraph · Groq · Llama 3.3 70B</div>
  </div>
</div>
""", unsafe_allow_html=True)

    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    st.markdown('<div class="upload-label">Upload Pitch Deck</div>', unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        "PDF only, max 10MB",
        type=["pdf"],
        label_visibility="collapsed"
    )

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    analyze_button = st.button(
        "⬡ Run Analysis",
        type="primary",
        disabled=uploaded_file is None,
        use_container_width=True
    )

    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    st.markdown("""
<div class="sb-footer">
  Built by <strong style="color:#7a9cbf">Bala Saravanan</strong><br>
  <a href="https://github.com/bala-saravanan02">github.com/bala-saravanan02</a>
</div>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────

# Hero header (always shown)
st.markdown("""
<div class="hero-wrapper">
  <div class="hero-eyebrow">⬡ Agentic AI · Venture Intelligence</div>
  <h1 class="hero-title">Due Diligence<br><span>Copilot</span></h1>
  <p class="hero-sub">Upload a startup pitch deck and receive a VC-grade due diligence
  report — market sizing, financials, risk factors, red flags, and investment verdict —
  generated in under 90 seconds.</p>
  <div class="hero-grid-accent"></div>
</div>
""", unsafe_allow_html=True)

st.markdown('<hr style="border:none;border-top:1px solid #1e3050;margin:0 0 1.5rem 0">', unsafe_allow_html=True)


# ── No file uploaded ──
if uploaded_file is None:
    st.markdown("""
<div class="features-grid">
  <div class="feature-cell">
    <span class="fc-icon">📋</span>
    <div class="fc-title">Company Snapshot</div>
    <div class="fc-desc">Sector, stage, team, founding year extracted automatically</div>
  </div>
  <div class="feature-cell">
    <span class="fc-icon">💰</span>
    <div class="fc-title">Financial Analysis</div>
    <div class="fc-desc">Revenue, burn rate, runway, unit economics dissected</div>
  </div>
  <div class="feature-cell">
    <span class="fc-icon">📊</span>
    <div class="fc-title">Market Sizing</div>
    <div class="fc-desc">TAM/SAM/SOM claims stress-tested against live data</div>
  </div>
  <div class="feature-cell">
    <span class="fc-icon">🏢</span>
    <div class="fc-title">Comparable Cos</div>
    <div class="fc-desc">Live web search for relevant competitors & benchmarks</div>
  </div>
  <div class="feature-cell">
    <span class="fc-icon">🚩</span>
    <div class="fc-title">Red Flag Detection</div>
    <div class="fc-desc">Contradictions and missing data surfaced automatically</div>
  </div>
  <div class="feature-cell">
    <span class="fc-icon">⚖️</span>
    <div class="fc-title">Investment Verdict</div>
    <div class="fc-desc">Investable / Needs More Info / Pass with full reasoning</div>
  </div>
</div>

<div style="margin-top:2rem; padding:16px 20px; background:#0d1520; border:1px solid #1e3050;
            border-radius:10px; font-family:'JetBrains Mono',monospace; font-size:12px; color:#3d5a7a;">
  <span style="color:#00d4ff">→</span> Upload a pitch deck PDF in the sidebar to begin analysis
</div>
""", unsafe_allow_html=True)
    st.stop()


# ── File uploaded, not yet analyzed ──
if uploaded_file and not analyze_button:
    st.markdown(
        f'<div class="file-chip">📎 {uploaded_file.name} &nbsp;·&nbsp; '
        f'{uploaded_file.size / 1024:.1f} KB</div>',
        unsafe_allow_html=True
    )
    st.markdown(
        '<div style="font-family:\'JetBrains Mono\',monospace;font-size:12px;'
        'color:#3d5a7a;margin-top:6px;">'
        '<span style="color:#00d4ff">→</span> Click <strong style="color:#7a9cbf">Run Analysis</strong> '
        'in the sidebar to start the pipeline</div>',
        unsafe_allow_html=True
    )
    st.stop()


# ── Analysis running ──
if analyze_button:
    st.markdown(
        f'<div class="section-chip">Analyzing</div>'
        f'<div style="font-size:1.1rem;font-weight:600;color:#c8d8ee;margin-bottom:1rem;">'
        f'{uploaded_file.name}</div>',
        unsafe_allow_html=True
    )

    try:
        report, quality, pdf_path = run_pipeline(uploaded_file)

        st.markdown('<hr style="border:none;border-top:1px solid #1e3050;margin:1.5rem 0">', unsafe_allow_html=True)

        # ── Report header ──
        st.markdown('<div class="section-chip">Report</div>', unsafe_allow_html=True)

        col_verdict, col_meta = st.columns([3, 1])

        with col_verdict:
            render_verdict_badge(report.final_verdict)

        with col_meta:
            st.markdown(
                f'<div class="stat-card" style="margin-top:0">'
                f'<div class="stat-card-label">Company</div>'
                f'<div class="stat-card-value cyan">{report.company_name}</div>'
                f'</div>',
                unsafe_allow_html=True
            )

        st.markdown(
            f'<div style="font-family:\'JetBrains Mono\',monospace;font-size:10px;'
            f'color:#3d5a7a;margin:4px 0 1.2rem 2px;">Generated {report.generated_at}</div>',
            unsafe_allow_html=True
        )

        # ── OCR note ──
        if any("OCR" in w for w in report.agent_notes or []):
            st.markdown(
                '<div class="ocr-warning">⚠ Report generated from scanned PDF. '
                'Some figures may have reduced accuracy.</div>',
                unsafe_allow_html=True
            )
            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

        # ── Tabs ──
        render_report_tabs(report)

        st.markdown('<hr style="border:none;border-top:1px solid #1e3050;margin:1.5rem 0">', unsafe_allow_html=True)

        # ── Download ──
        with open(pdf_path, "rb") as pdf_file:
            pdf_bytes = pdf_file.read()

        st.download_button(
            label="⬇ Download PDF Report",
            data=pdf_bytes,
            file_name=Path(pdf_path).name,
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )

        # ── Agent notes ──
        if report.agent_notes:
            st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
            with st.expander("Agent Notes"):
                for note in report.agent_notes:
                    st.markdown(
                        f'<div style="font-family:\'JetBrains Mono\',monospace;'
                        f'font-size:12px;color:#ffaa00;padding:4px 0;">⚠ {note}</div>',
                        unsafe_allow_html=True
                    )

    except PermissionError as e:
        st.markdown(
            f'<div class="error-box">🔒 <strong>Encrypted PDF</strong><br>{e}</div>',
            unsafe_allow_html=True
        )
    except ValueError as e:
        st.markdown(
            f'<div class="error-box">✕ <strong>Processing Error</strong><br>{e}</div>',
            unsafe_allow_html=True
        )
    except RuntimeError as e:
        st.markdown(
            f'<div class="error-box">⚙ <strong>System Error</strong><br>{e}</div>',
            unsafe_allow_html=True
        )
    except Exception as e:
        st.markdown(
            f'<div class="error-box">✕ <strong>Unexpected Error</strong><br>{str(e)}</div>',
            unsafe_allow_html=True
        )