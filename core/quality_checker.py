# core/quality_checker.py

from dataclasses import dataclass, field
from core.field_extractor import ExtractedFields

from core.logger_config import setup_logger
logger = setup_logger("QUALITY-CHECKER")



@dataclass
class DataQualityReport:
    """
    Honest assessment of extraction quality before the agent runs.
    Attached to the final report so investors know confidence level.
    """
    overall_score:    float          # 0.0 to 1.0
    confidence_level: str            # "High" | "Medium" | "Low"
    issues:           list[str] = field(default_factory=list)
    warnings:         list[str] = field(default_factory=list)


def compute_data_quality(extracted: ExtractedFields) -> DataQualityReport:
    """
    Scores the quality of extracted fields before passing to agent.
    Penalizes missing fields, OCR corruption markers, and suspicious values.
    Returns a DataQualityReport with score, confidence level, and issues.
    """

    issues   = []
    warnings = []
    score    = 1.0
    penalty  = 0.0

    # ── OCR source ──
    if extracted.is_ocr_source:
        warnings.append(
            "Document was processed via OCR. "
            "Numerical figures may be corrupted or inaccurate."
        )
        penalty += 0.15

    # ── Required fields missing ──
    if not extracted.company_name or extracted.company_name == "Not specified":
        issues.append("Company name could not be extracted.")
        penalty += 0.15

    if not extracted.business_model or extracted.business_model == "Not specified":
        issues.append("Business model could not be extracted.")
        penalty += 0.10

    if extracted.funding_stage == "Not specified":
        warnings.append("Funding stage not mentioned in document.")
        penalty += 0.05

    # ── OCR corruption markers in revenue figures ──
    if hasattr(extracted, 'revenue_figures'):
        for entry in extracted.revenue_figures:
            figure = entry.figure if hasattr(entry, 'figure') else str(entry)
            if "OCR_CORRUPTED" in figure:
                issues.append(f"Corrupted financial figure detected: '{figure}'")
                penalty += 0.10
            if "+" in figure and "Million" in figure:
                warnings.append(
                    f"Suspicious revenue figure detected: '{figure}' — "
                    f"may be OCR artifact from chart overlay."
                )
                penalty += 0.05

    # ── Empty critical fields ──
    if not extracted.market_size_claims:
        warnings.append("No market size claims found in document.")
        penalty += 0.05

    if not extracted.team_details:
        warnings.append("No team information found in document.")
        penalty += 0.05

    if not extracted.key_claims:
        warnings.append("No key claims extracted — document may have limited text content.")
        penalty += 0.05

    # ── Compute final score ──
    score = max(0.0, round(1.0 - penalty, 2))

    if score >= 0.75:
        confidence_level = "High"
    elif score >= 0.50:
        confidence_level = "Medium"
    else:
        confidence_level = "Low"

    logger.info(
        f"Data quality check complete. "
        f"Score: {score} | "
        f"Confidence: {confidence_level} | "
        f"Issues: {len(issues)} | "
        f"Warnings: {len(warnings)}"
    )

    if issues:
        logger.warning(f"Quality issues: {issues}")
    if warnings:
        logger.warning(f"Quality warnings: {warnings}")

    return DataQualityReport(
        overall_score=    score,
        confidence_level= confidence_level,
        issues=           issues,
        warnings=         warnings
    )