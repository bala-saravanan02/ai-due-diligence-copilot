import pytest
from core.assembler import assemble_report, DueDiligenceReport, PLACEHOLDER


VALID_SECTIONS = {
    "company_snapshot":          "Acme AI is a Seed-stage Fintech startup.",
    "business_model_assessment": "SaaS model at $99/month per seat.",
    "financial_analysis":        "Early traction. Burn rate unclear.",
    "market_sizing_assessment":  "$2B TAM claim appears realistic.",
    "risk_factors":              "Heavy dependence on single cloud provider.",
    "comparable_companies":      "Visible Alpha, Tegus, AlphaSense.",
    "red_flags":                 "No contradictions found.",
    "final_verdict":             "Needs More Info",
    "verdict_reasoning":         "Promising but insufficient financial detail."
}


class TestAssembleReport:

    def test_valid_input_returns_report(self):
        report = assemble_report("Acme AI", VALID_SECTIONS, [], [])
        assert isinstance(report, DueDiligenceReport)

    def test_company_name_set_correctly(self):
        report = assemble_report("Acme AI", VALID_SECTIONS, [], [])
        assert report.company_name == "Acme AI"

    def test_all_sections_populated(self):
        report = assemble_report("Acme AI", VALID_SECTIONS, [], [])
        assert report.company_snapshot != ""
        assert report.business_model_assessment != ""
        assert report.financial_analysis != ""
        assert report.market_sizing_assessment != ""
        assert report.risk_factors != ""
        assert report.comparable_companies != ""
        assert report.red_flags != ""
        assert report.verdict_reasoning != ""

    def test_valid_verdict_passes_through(self):
        for verdict in ["Investable", "Needs More Info", "Pass"]:
            sections = {**VALID_SECTIONS, "final_verdict": verdict}
            report = assemble_report("Test Co", sections, [], [])
            assert report.final_verdict == verdict

    def test_invalid_verdict_defaults_to_needs_more_info(self):
        sections = {**VALID_SECTIONS, "final_verdict": "Maybe"}
        report = assemble_report("Test Co", sections, [], [])
        assert report.final_verdict == "Needs More Info"

    def test_missing_section_filled_with_placeholder(self):
        sections = {**VALID_SECTIONS}
        del sections["risk_factors"]
        report = assemble_report("Test Co", sections, [], [])
        assert report.risk_factors == PLACEHOLDER

    def test_empty_section_filled_with_placeholder(self):
        sections = {**VALID_SECTIONS, "comparable_companies": "   "}
        report = assemble_report("Test Co", sections, [], [])
        assert report.comparable_companies == PLACEHOLDER

    def test_empty_report_sections_raises_value_error(self):
        with pytest.raises(ValueError) as exc_info:
            assemble_report("Test Co", {}, [], [])
        assert "empty report_sections" in str(exc_info.value).lower()

    def test_tools_used_attached(self):
        tools = ["calculate_burn_rate_and_runway", "web_search_comparables"]
        report = assemble_report("Test Co", VALID_SECTIONS, tools, [])
        assert report.tools_used == tools

    def test_agent_errors_attached_as_notes(self):
        errors = ["Tavily search failed on attempt 3"]
        report = assemble_report("Test Co", VALID_SECTIONS, [], errors)
        assert report.agent_notes == errors

    def test_generated_at_is_utc_timestamp(self):
        report = assemble_report("Test Co", VALID_SECTIONS, [], [])
        assert "UTC" in report.generated_at
        assert len(report.generated_at) > 10

    def test_empty_tools_and_errors_allowed(self):
        report = assemble_report("Test Co", VALID_SECTIONS, [], [])
        assert report.tools_used == []
        assert report.agent_notes == []