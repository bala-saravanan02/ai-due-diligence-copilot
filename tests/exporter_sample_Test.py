from pathlib import Path
from core.assembler import DueDiligenceReport
from core.pdf_exporter import export_pdf
import core
# Hardcoded for local test isolation
OUTPUT_DIR = Path(r"C:\AI-due-diligence-copilot\outputs")

def test_pdf_exporter():
    core.pdf_exporter.OUTPUT_DIR = OUTPUT_DIR 
    # 1. Arrange: Create test fixture data
    report = DueDiligenceReport(
        company_name='Acme AI',
        company_snapshot='Acme AI is a Seed-stage Fintech startup building AI tools for financial analysts.',
        # FIXED: Removed backslash from \$99 to prevent SyntaxWarning
        business_model_assessment='SaaS model at $99/month per seat. Scalable with low marginal cost.',
        financial_analysis='Early traction visible. Burn rate and runway need clarification from founders.',
        market_sizing_assessment='$2B TAM claim appears realistic for financial analytics software segment.',
        risk_factors='Heavy dependence on single cloud provider. Competitive market with established players.',
       comparable_companies='Visible Alpha, Tegus, AlphaSense - all operating in financial intelligence space.',
        red_flags='No contradictions found. Team background not fully detailed in the pitch deck.',
        final_verdict='Needs More Info',
        verdict_reasoning='Promising concept with early traction but insufficient financial detail to make a confident investment decision at this stage.',
        tools_used=['calculate_burn_rate_and_runway', 'web_search_comparables', 'flag_contradictions'],
        agent_notes=[],
        generated_at='2026-06-26 09:30:00 UTC'
    )

    # 2. Act: Execute the PDF generation process
    generated_path = export_pdf(report)
    print(f'\nPDF generated at: {generated_path}')

    # 3. Assert: Verify the file actually exists on your computer
    assert generated_path is not None
    assert Path(generated_path).exists(), f"Expected PDF file to be created at {generated_path}, but it is missing."
