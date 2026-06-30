
from datetime import datetime, timezone
from loguru import logger
from pydantic import BaseModel, Field, field_validator


from core.logger_config import setup_logger
logger = setup_logger("ASSEMBLER")

VALID_VERDICTS = {"Investable", "Needs More Info", "Pass"}
DEFAULT_VERDICT = "Needs More Info"
SHORT_FIELD_EXCEPTIONS = {"final_verdict"} 
PLACEHOLDER = "Not available — insufficient data in the provided document."
MIN_SECTION_LENGTH = 20

# ─────────────────────────────────────────
# Output Model: DueDiligenceReport
# ─────────────────────────────────────────

class DueDiligenceReport(BaseModel):
    """
    Final structured output of the entire pipeline.
    This is what gets handed to pdf_exporter.py.

    Every field is guaranteed to have a value —
    either from the agent or from a placeholder.
    The PDF exporter never receives None or missing keys.
    """

    company_name:              str
    company_snapshot:          str
    business_model_assessment: str
    financial_analysis:        str
    market_sizing_assessment:  str
    risk_factors:              str
    comparable_companies:      str
    red_flags:                 str
    final_verdict:             str = Field(
        description="One of: Investable | Needs More Info | Pass"
    )
    verdict_reasoning:         str
    tools_used:                list[str] = Field(default_factory=list)
    agent_notes:               list[str] = Field(default_factory=list)
    generated_at:              str
    data_quality_score:    float = Field(default=1.0)
    data_confidence_level: str   = Field(default="High")
    data_quality_issues:   list[str] = Field(default_factory=list)
    data_quality_warnings: list[str] = Field(default_factory=list)
    
    @field_validator("final_verdict")
    @classmethod
    def validate_verdict(cls, v: str) -> str:
        if v not in VALID_VERDICTS:
            logger.warning(
                f"Invalid final_verdict value: '{v}'. "
                f"Defaulting to '{DEFAULT_VERDICT}'."
            )
            return DEFAULT_VERDICT
        return v



def _get_section(report_sections: dict, key: str) -> str:
    value = report_sections.get(key)

    if value is None:
        logger.warning(f"Section '{key}' missing from agent output. Using placeholder.")
        return PLACEHOLDER

    value = str(value).strip()

    if not value:
        logger.warning(f"Section '{key}' is empty. Using placeholder.")
        return PLACEHOLDER

    # Only warn about short sections for non-enum fields
    if len(value) < MIN_SECTION_LENGTH and key not in SHORT_FIELD_EXCEPTIONS:
        logger.warning(
            f"Section '{key}' is suspiciously short ({len(value)} chars). "
            f"May indicate LLM truncation."
        )

    return value

def assemble_report(
    company_name:    str,
    report_sections: dict,
    tools_used:      list[str],
    agent_errors:    list[str],
    quality=None
) -> DueDiligenceReport:
    """
    Assembles the final DueDiligenceReport from agent output.

    Args:
        company_name:    From ExtractedFields.company_name
        report_sections: Raw dict from run_agent()["report_sections"]
        tools_used:      List of tools that ran — from run_agent()["tools_called"]
        agent_errors:    Non-fatal errors from run_agent()["errors"]

    Returns:
        DueDiligenceReport — fully validated, ready for pdf_exporter.py

    Raises:
        ValueError — if report_sections is empty (agent failed entirely)
    """

    logger.info(f"{'='*50}")
    logger.info(f"Assembler started for: '{company_name}'")
    logger.info(f"{'='*50}")

    # ── Guard: empty report sections ──
    if not report_sections:
        msg = (
            f"Cannot assemble report for '{company_name}' — "
            f"agent returned empty report_sections. "
            f"Check agent.log for details."
        )
        logger.error(msg)
        raise ValueError(msg)

    # ── Extract each section safely ──
    company_snapshot          = _get_section(report_sections, "company_snapshot")
    business_model_assessment = _get_section(report_sections, "business_model_assessment")
    financial_analysis        = _get_section(report_sections, "financial_analysis")
    market_sizing_assessment  = _get_section(report_sections, "market_sizing_assessment")
    risk_factors              = _get_section(report_sections, "risk_factors")
    comparable_companies      = _get_section(report_sections, "comparable_companies")
    red_flags                 = _get_section(report_sections, "red_flags")
    final_verdict             = _get_section(report_sections, "final_verdict")
    verdict_reasoning         = _get_section(report_sections, "verdict_reasoning")

    # ── Timestamp ──
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # ── Build report ──
    report = DueDiligenceReport(
        company_name=              company_name,
        company_snapshot=          company_snapshot,
        business_model_assessment= business_model_assessment,
        financial_analysis=        financial_analysis,
        market_sizing_assessment=  market_sizing_assessment,
        risk_factors=              risk_factors,
        comparable_companies=      comparable_companies,
        red_flags=                 red_flags,
        final_verdict=             final_verdict,
        verdict_reasoning=         verdict_reasoning,
        tools_used=                tools_used,
        agent_notes=               agent_errors,
        generated_at=              generated_at

    )

    if quality:
        report = report.model_copy(update={
            "data_quality_score":    quality.overall_score,
            "data_confidence_level": quality.confidence_level,
            "data_quality_issues":   quality.issues,
            "data_quality_warnings": quality.warnings
        })

    logger.info(
        f"Report assembled successfully. "
        f"Verdict: '{report.final_verdict}' | "
        f"Tools used: {tools_used} | "
        f"Agent notes: {len(agent_errors)} | "
        f"Generated at: {generated_at}"
    )
    logger.info(f"{'='*50}")

    return report
