# tests/integration/test_pipeline.py

"""
End-to-End Pipeline Integration Test
=====================================
Runs the complete AI Due Diligence Copilot pipeline
with a real pitch deck PDF.

Usage:
    uv run pytest tests/integration/test_pipeline.py -v -s

Or run directly:
    uv run python tests/integration/test_pipeline.py

Requirements:
    - A real pitch deck PDF placed at tests/fixtures/real_pitch_deck.pdf
    - GROQ_API_KEY set in .env
    - TAVILY_API_KEY set in .env
"""

import os
import sys
import time
from pathlib import Path
from core.quality_checker import compute_data_quality

# ── Ensure project root is in path ──
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from dotenv import load_dotenv
load_dotenv()

from loguru import logger
from core.parser import parse_pdf
from core.field_extractor import extract_fields
from core.agent import run_agent
from core.assembler import assemble_report
from core.pdf_exporter import export_pdf
from core.quality_checker import compute_data_quality

# ─────────────────────────────────────────
# Logger — integration test gets its own log
# ─────────────────────────────────────────
import logging
logger = logging.getLogger("due_diligence_pipeline.pipeline_testing")


# ─────────────────────────────────────────
# Fixtures Path
# ─────────────────────────────────────────

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
REAL_DECK_PATH = FIXTURES_DIR / "real_pitch_deck.pdf"


# ─────────────────────────────────────────
# Step Runner Helper
# ─────────────────────────────────────────

def run_step(step_number: int, step_name: str, fn, *args, **kwargs):
    """
    Runs a pipeline step with timing, logging, and clean error reporting.
    Stops the entire test immediately on failure.
    """
    print(f"\n{'─'*60}")
    print(f"  Step {step_number}: {step_name}")
    print(f"{'─'*60}")
    logger.info(f"Integration test — Step {step_number}: {step_name}")

    start = time.time()

    try:
        result = fn(*args, **kwargs)
        elapsed = round(time.time() - start, 2)
        print(f"  ✅ PASSED in {elapsed}s")
        logger.info(f"Step {step_number} passed in {elapsed}s")
        return result

    except Exception as e:
        elapsed = round(time.time() - start, 2)
        print(f"  ❌ FAILED in {elapsed}s")
        print(f"  Error: {e}")
        logger.error(f"Step {step_number} failed: {e}")
        raise


# ─────────────────────────────────────────
# Validation Helpers
# ─────────────────────────────────────────

def validate_parsed_document(parsed_doc):
    assert parsed_doc is not None,              "ParsedDocument is None"
    assert parsed_doc.total_pages > 0,          "No pages parsed"
    assert parsed_doc.total_chunks > 0,         "No chunks created"
    assert len(parsed_doc.chunks) > 0,          "Chunks list is empty"
    assert parsed_doc.file_name != "",           "File name missing"
    print(f"  → Pages   : {parsed_doc.total_pages}")
    print(f"  → Chunks  : {parsed_doc.total_chunks}")
    print(f"  → OCR used: {parsed_doc.is_ocr}")
    print(f"  → Warnings: {parsed_doc.warnings}")


def validate_extracted_fields(extracted):
    assert extracted is not None,                        "ExtractedFields is None"
    assert extracted.company_name not in ("", "Not specified"), \
        "Company name not extracted"
    assert extracted.sector != "",                       "Sector not extracted"
    assert extracted.business_model != "",               "Business model not extracted"
    print(f"  → Company    : {extracted.company_name}")
    print(f"  → Sector     : {extracted.sector}")
    print(f"  → Stage      : {extracted.funding_stage}")
    print(f"  → Revenue    : {extracted.revenue_figures}")
    print(f"  → Market     : {extracted.market_size_claims}")
    print(f"  → Key claims : {len(extracted.key_claims)}")
    print(f"  → Risks      : {len(extracted.risks_mentioned)}")
    print(f"  → Traction metrics : {extracted.traction_metrics}")
    print(f"  → Founder background: {extracted.founder_background}")


def validate_agent_result(agent_result):
    assert agent_result is not None,                "Agent result is None"
    assert "report_sections" in agent_result,       "report_sections missing"
    assert "tools_called" in agent_result,          "tools_called missing"
    assert "errors" in agent_result,                "errors missing"
    assert isinstance(agent_result["report_sections"], dict), \
        "report_sections is not a dict"
    print(f"  → Tools called : {agent_result['tools_called']}")
    print(f"  → Agent errors : {agent_result['errors']}")
    print(f"  → Sections     : {list(agent_result['report_sections'].keys())}")


def validate_assembled_report(report):
    assert report is not None,              "Report is None"
    assert report.company_name != "",       "Company name missing"
    assert report.final_verdict in (
        "Investable", "Needs More Info", "Pass"
    ),                                      f"Invalid verdict: {report.final_verdict}"
    assert report.company_snapshot != "",   "Company snapshot empty"
    assert report.verdict_reasoning != "",  "Verdict reasoning empty"
    assert "UTC" in report.generated_at,    "Timestamp missing UTC"
    print(f"  → Verdict    : {report.final_verdict}")
    print(f"  → Snapshot   : {report.company_snapshot[:100]}...")
    print(f"  → Reasoning  : {report.verdict_reasoning[:100]}...")
    print(f"  → Tools used : {report.tools_used}")
    print(f"  → Notes      : {report.agent_notes}")


def validate_pdf_output(pdf_path):
    assert pdf_path is not None,            "PDF path is None"
    assert pdf_path.endswith(".pdf"),       "Output is not a PDF"
    assert Path(pdf_path).exists(),         "PDF file does not exist on disk"
    size_kb = Path(pdf_path).stat().st_size / 1024
    assert size_kb > 1,                     "PDF file is suspiciously small"
    print(f"  → PDF path : {pdf_path}")
    print(f"  → PDF size : {size_kb:.1f} KB")


# ─────────────────────────────────────────
# MAIN INTEGRATION TEST
# ─────────────────────────────────────────

def run_integration_test():
    """
    Runs the full pipeline end to end.
    Prints step-by-step results with timing.
    """

    print("\n" + "="*60)
    print("  AI Due Diligence Copilot — Integration Test")
    print("="*60)

    total_start = time.time()

    # ── Pre-flight checks ──
    print("\n📋 Pre-flight checks:")

    if not REAL_DECK_PATH.exists():
        print(f"  ❌ Missing: {REAL_DECK_PATH}")
        print(f"  Please place a real pitch deck PDF at:")
        print(f"  {REAL_DECK_PATH}")
        sys.exit(1)
    print(f"  ✅ Pitch deck found: {REAL_DECK_PATH.name}")

    if not os.getenv("GROQ_API_KEY"):
        print("  ❌ GROQ_API_KEY not set in .env")
        sys.exit(1)
    print("  ✅ GROQ_API_KEY present")

    if not os.getenv("TAVILY_API_KEY"):
        print("  ❌ TAVILY_API_KEY not set in .env")
        sys.exit(1)
    print("  ✅ TAVILY_API_KEY present")

    # ─────────────────────────────────────
    # Step 1 — PDF Parser
    # ─────────────────────────────────────
    parsed_doc = run_step(
        1, "PDF Parser — parse_pdf()",
        parse_pdf, str(REAL_DECK_PATH)
    )
    validate_parsed_document(parsed_doc)

    # ─────────────────────────────────────
    # Step 2 — Field Extractor
    # ─────────────────────────────────────
    extracted_fields = run_step(
        2, "Field Extractor — extract_fields()",
        extract_fields, parsed_doc
    )
    validate_extracted_fields(extracted_fields)

    quality = compute_data_quality(extracted_fields)
    print(f"  → Quality score    : {quality.overall_score}")
    print(f"  → Confidence level : {quality.confidence_level}")
    print(f"  → Issues           : {quality.issues}")
    print(f"  → Warnings         : {quality.warnings}")
    # ─────────────────────────────────────
    # Step 3 — Agent
    # ─────────────────────────────────────
    agent_result = run_step(
        3, "Agent — run_agent()",
        run_agent, extracted_fields
    )
    validate_agent_result(agent_result)

    # ─────────────────────────────────────
    # Step 4 — Assembler
    # ─────────────────────────────────────
    report = run_step(
        4, "Assembler — assemble_report()",
        assemble_report,
        extracted_fields.company_name,
        agent_result["report_sections"],
        agent_result["tools_called"],
        agent_result["errors"]
    )
    validate_assembled_report(report)

    # ─────────────────────────────────────
    # Step 5 — PDF Exporter
    # ─────────────────────────────────────
    pdf_path = run_step(
        5, "PDF Exporter — export_pdf()",
        export_pdf, report
    )
    validate_pdf_output(pdf_path)

    # ─────────────────────────────────────
    # Final Summary
    # ─────────────────────────────────────
    total_elapsed = round(time.time() - total_start, 2)

    print("\n" + "="*60)
    print("  ✅ ALL STEPS PASSED")
    print(f"  Total time   : {total_elapsed}s")
    print(f"  Company      : {report.company_name}")
    print(f"  Verdict      : {report.final_verdict}")
    print(f"  PDF location : {pdf_path}")
    print("="*60)
    print("\n👉 Open the PDF and visually verify the report quality.")
    print(f"   Path: {pdf_path}\n")

    logger.info(
        f"Integration test complete. "
        f"Company: {report.company_name} | "
        f"Verdict: {report.final_verdict} | "
        f"Total time: {total_elapsed}s | "
        f"PDF: {pdf_path}"
    )

    return report, pdf_path


# ─────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────

if __name__ == "__main__":
    run_integration_test()