from core.field_extractor import ExtractedFields, CitedClaim
from core.agent import run_agent
def test_run_agent_execution():
    sample = ExtractedFields(
        company_name='Acme AI',
        one_line_description='AI tools for financial analysts',
        sector='Fintech',
        funding_stage='Seed',
        business_model='SaaS at $99/month per seat',
        revenue_figures=['$500K', '$80K', '$20K'],
        market_size_claims=['$2B TAM in financial analytics'],
        team_details=['Jane Doe - ex Goldman Sachs'],
        key_claims=[CitedClaim(text='20% MoM growth for 6 months', page_number=3)],
        risks_mentioned=[CitedClaim(text='Dependent on single cloud provider', page_number=8)]
    )

    result = run_agent(sample)
    print('Tools called:', result['tools_called'])
    print('Errors:', result['errors'])
    print('Verdict:', result['report_sections'].get('final_verdict'))
    print('Reasoning:', result['report_sections'].get('verdict_reasoning'))
