from core.agent.state import AgentState
from core.llm_client import call_llm_with_tools
from config.settings import EARLY_STAGE_KEYWORDS, GROWTH_STAGE_KEYWORDS, GROQ_MODEL_LIGHT
from prompts.prompts import get_report_system_prompt
"""
Role: This functionality takes all the collected tool results from the state,
builds the synthesis prompt calls the LLM once and writes the structured report sections
back to the state.
"""
from core.logger_config import setup_logger
logger = setup_logger("REPORT-GENERATOR")

from core.llm_client import call_llm_with_tools




# ─────────────────────────────────────────
# Report Schema
# ─────────────────────────────────────────

REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "company_snapshot": {
            "type": "string",
            "description": "2-3 sentence summary: what the company does, stage, sector"
        },
        "business_model_assessment": {
            "type": "string",
            "description": "Assessment of revenue model clarity, scalability, moat"
        },
        "financial_analysis": {
            "type": "string",
            "description": "Key financial figures, burn rate, runway, revenue trajectory"
        },
        "market_sizing_assessment": {
            "type": "string",
            "description": "Assessment of TAM/SAM/SOM claims — realistic or inflated?"
        },
        "risk_factors": {
            "type": "string",
            "description": "Competitive, regulatory, execution, and team risks"
        },
        "comparable_companies": {
            "type": "string",
            "description": "2-3 real comparable companies with brief context"
        },
        "red_flags": {
            "type": "string",
            "description": "Contradictions, missing data, or suspicious claims found"
        },
        "final_verdict": {
            "type": "string",
            "enum": ["Investable", "Needs More Info", "Pass"]
        },
        "verdict_reasoning": {
            "type": "string",
            "description": "One paragraph explaining the final verdict"
        }
    },
    "required": [
        "company_snapshot",
        "business_model_assessment",
        "financial_analysis",
        "market_sizing_assessment",
        "risk_factors",
        "comparable_companies",
        "red_flags",
        "final_verdict",
        "verdict_reasoning"
    ]
}


# ─────────────────────────────────────────
# Helper: Build Synthesis Prompt
# ─────────────────────────────────────────

def _format_contradiction_result(contradiction_result: dict | None) -> str:
    if not contradiction_result:
        return "Not checked."

    if contradiction_result.get("status") == "error":
        return f"Check failed: {contradiction_result.get('note', 'Unknown error')}"

    contras  = contradiction_result.get("contradictions", [])
    growth   = contradiction_result.get("growth_sanity_check", {})
    critical = [c for c in contras if c.get("severity") == "critical"]
    moderate = [c for c in contras if c.get("severity") == "moderate"]
    minor    = [c for c in contras if c.get("severity") == "minor"]

    critical_text = "\n".join([
        f"    [{c.get('type', 'unknown')}] {c.get('explanation', '')}"
        for c in critical
    ]) or "    None"

    moderate_text = "\n".join([
        f"    [{c.get('type', 'unknown')}] {c.get('explanation', '')}"
        for c in moderate
    ]) or "    None"

    minor_text = "\n".join([
        f"    [{c.get('type', 'unknown')}] {c.get('explanation', '')}"
        for c in minor
    ]) or "    None"

    growth_assessment = growth.get("assessment", "insufficient_data")
    growth_reasoning  = growth.get("reasoning", "No reasoning provided.")
    growth_current    = growth.get("current_arr", "Not found")
    growth_projected  = growth.get("projected_arr", "Not found")
    growth_rate       = growth.get("implied_growth_rate", "Not calculated")

    return f"""
  Total contradictions: {len(contras)} ({len(critical)} critical, {len(moderate)} moderate, {len(minor)} minor)

  CRITICAL ISSUES:
{critical_text}

  MODERATE ISSUES:
{moderate_text}

  MINOR ISSUES:
{minor_text}

  GROWTH SANITY CHECK:
    Current ARR:          {growth_current}
    Projected ARR:        {growth_projected}
    Implied Growth Rate:  {growth_rate}
    Assessment:           {growth_assessment.upper()}
    Reasoning:            {growth_reasoning}"""

def get_report_user_prompt(state: AgentState) -> str:
    extracted = state["extracted_fields"]

    ocr_warning = ""
    if getattr(extracted, "is_ocr_source", False):
        ocr_warning = """
⚠️ OCR WARNING: This document was processed via OCR. Source data may be corrupted.
Treat all numerical figures with lower confidence. Flag this explicitly in your report.
Any field marked 'OCR_CORRUPTED' should be noted as unverifiable in the report.
"""

    key_claims_text = "\n".join([
        f"  - {c.text} (page {c.page_number})"
        for c in extracted.key_claims[:5]
    ]) or "  None extracted."

    risks_text = "\n".join([
        f"  - {r.text} (page {r.page_number})"
        for r in extracted.risks_mentioned[:5]
    ]) or "  None extracted."

    traction_text = "\n".join([
        f"  - {t}" for t in extracted.traction_metrics
    ]) if hasattr(extracted, "traction_metrics") else "  Not extracted."

    founder_text = "\n".join([
        f"  - {f}" for f in extracted.founder_background
    ]) if hasattr(extracted, "founder_background") else "  Not extracted."

    revenue_summary = []
    for entry in extracted.revenue_figures:
        if hasattr(entry, 'figure'):
            revenue_summary.append(
                f"  - {entry.figure} "
                f"[{entry.type}] "
                f"({entry.period or 'period unknown'})"
            )
        else:
            revenue_summary.append(f"  - {entry}")

    revenue_text = "\n".join(revenue_summary) or "  None"

    return f"""
{ocr_warning}
EXTRACTED PITCH DECK DATA:
  Company:        {extracted.company_name}
  Description:    {extracted.one_line_description}
  Sector:         {extracted.sector}
  Funding Stage:  {extracted.funding_stage}
  Business Model: {extracted.business_model}

REVENUE FIGURES (historical vs projected):
{revenue_text}

TRACTION METRICS:
{traction_text}

FOUNDER BACKGROUND:
{founder_text}

MARKET CLAIMS:
  {extracted.market_size_claims or 'None'}

KEY CLAIMS:
{key_claims_text}

RISKS MENTIONED:
{risks_text}

FINANCIAL ANALYSIS RESULT:
  {state.get('burn_rate_result') or 'Not calculated — insufficient financial data.'}

MARKET SIZE ASSESSMENT:
  {state.get('market_assessment_result') or 'Not assessed — no market size claim found.'}

CONTRADICTION CHECK:
  {_format_contradiction_result(state.get('contradictions_result'))}

COMPARABLE COMPANIES:
  {state.get('comparables_result') or 'Not found.'}

AGENT ERRORS (non-fatal, logged for transparency):
  {state['errors'] if state['errors'] else 'None'}

Generate a complete due diligence report using the report_sections tool.
"""

# ─────────────────────────────────────────
# Report Generator Node
# ─────────────────────────────────────────

def report_generator_node(state: AgentState) -> AgentState:
    """
    Synthesizes all tool results into a structured due diligence report.
    Uses stage-calibrated system prompt for accurate verdict generation.
    """

    logger.info("Report generator node started.")

    extracted = state["extracted_fields"]

    # ── Detect stage and select calibrated prompt ──
    stage = _detect_stage(extracted.funding_stage)
    system_prompt = get_report_system_prompt(stage)

    logger.info(f"Stage detected: '{stage}' (funding_stage: '{extracted.funding_stage}')")

    user_prompt = get_report_user_prompt(state)

    try:
        result = call_llm_with_tools(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            tool_schema=REPORT_SCHEMA,
            tool_name="report_sections",
            model_override=GROQ_MODEL_LIGHT
        )

        logger.info(
            f"Report generation complete. "
            f"Stage: {stage} | "
            f"Sections: {list(result.keys())}"
        )

        return {
            **state,
            "report_sections": result,
            "next_action":     "end"
        }

    except (RuntimeError, ValueError) as e:
        msg = f"Report generation failed: {e}"
        logger.error(msg)
        return {
            **state,
            "report_sections": {},
            "errors":          state["errors"] + [msg],
            "next_action":     "end"
        }
    
def _detect_stage(funding_stage: str) -> str:
    """
    Classifies funding stage into one of three buckets:
    'early'  — Seed, Angel, Pre-seed, Not specified
    'growth' — Series A, B, C
    'unknown' — anything else

    Why 'not specified' maps to 'early':
    If a deck doesn't mention funding stage, it's almost
    always an early-stage company. Growth-stage companies
    always prominently feature their raise history.
    """
    stage_lower = funding_stage.lower().strip()

    if any(keyword in stage_lower for keyword in EARLY_STAGE_KEYWORDS):
        return "early"
    elif any(keyword in stage_lower for keyword in GROWTH_STAGE_KEYWORDS):
        return "growth"
    else:
        return "early" 