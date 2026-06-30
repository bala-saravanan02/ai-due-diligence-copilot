from typing import Optional, TypedDict
from typing_extensions import TypedDict
from core.field_extractor import ExtractedFields
import logging




"""Role: This is the data structure that flows through every node in the agent graph""" 

from core.logger_config import setup_logger
logger = setup_logger("AGENT-STATE")
class AgentState(TypedDict):

        extracted_fields: ExtractedFields
        
        #tools result
        burn_rate_result:   Optional[dict]
        comparables_result: Optional[dict]
        contradictions_result:  Optional[dict]
        market_assessment_result: Optional[dict]

        #Agent Control
        tools_called: list[str]
        tool_call_count: int
        next_action: str
        current_tool: Optional[str]

        #output
        report_sections: dict
        errors: list[str]

REPORT_SCHEMA = {
        "type": "object",
        "properties": {
                "company_snapshot": {"type":"string"},
                "business_model_assessment": {"type":"string"},
                "financial_analysis": {"type":"string"},
                "market_sizing_assessment": {"type":"string"},
                "risk_factors": {"type":"string"},
                "comparable_companies": {"type":"string"},
                "red_flags": {"type":"string"},
                "final_verdict": {"type":"string", "enum":["Investable", "Needs More Info", "Pass"]},
                "verdict_reasoning": {"type":"string"}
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
