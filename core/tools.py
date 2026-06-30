import re
from typing import Optional
from langchain_core.tools import tool
from tavily import TavilyClient
import datetime
import time
import os
from core.llm_client import call_llm_with_tools
from config.settings import (TAVILY_MAX_RETRIES,TAVILY_RETRY_DELAY_SECONDS)
from prompts.prompts import (
    CONTRADICTION_SYSTEM_PROMPT,
    get_contradiction_user_prompt,
    MARKET_ASSESSMENT_SYSTEM_PROMPT,
    get_market_assessment_user_prompt
)

from core.logger_config import setup_logger
logger = setup_logger("TOOLS-SETUP")

def _parse_currency_to_number(text: str) -> Optional[float]:
    """
    Parses and normalizes currency strings into standard float values.
    Supports symbols ($), separators (,), and word/shorthand multipliers.
    """
    if not text:
        return None

    # Standardize string formatting: strip whitespace, remove commas/symbols
    cleaned = text.upper().replace(",", "").replace("$", "").strip()

    # Consolidated Regex: Enforces strict start-to-finish matching
    # Group 1 captures the digits. Group 2 captures the unique scale multiplier words/letters.
    pattern = r"^([\d.]+)\s*(K|M|B|THOUSAND|MILLION|BILLION)?$"
    match = re.match(pattern, cleaned)
    
    if not match:
        return None

    number_str, suffix = match.groups()
    
    try:
        number = float(number_str)
    except ValueError:
        return None

    # Direct token mapping lookup dictionary
    multipliers = {
        "K": 1_000, "THOUSAND": 1_000,
        "M": 1_000_000, "MILLION": 1_000_000,
        "B": 1_000_000_000, "BILLION": 1_000_000_000
    }

    if suffix in multipliers:
        number *= multipliers[suffix]

    return number

@tool
def calculate_burn_rate_and_runway(
    cash_in_bank: str, monthly_expenses: str, monthly_revenue: str = "0"
                                   ) -> dict:
    " Calcuate the burn rate and runway in months for a startup"

    cash = _parse_currency_to_number(cash_in_bank)
    expenses = _parse_currency_to_number(monthly_expenses)
    revenue = _parse_currency_to_number(monthly_revenue) or 0

    if cash is None or expenses is None:
        msg = "Insufficent or unparseable financial data to calculate burn rate."
        logger.warning(msg)
        return{"burn_rate": None, "runway_months": None,"status": "insufficient_data","note":msg}
    
    net_burn = expenses - revenue
    if net_burn <=0:
        result = {"burn_rate": net_burn, "runway_months": None,"status": "profitable_or_breakeven","note":"Company is profitable or breakeven - runway is not applicable"}
        logger.info(f"Result: {result}")
        return result
    
    runway_months = round(cash / net_burn , 1)
    result = {"burn_rate": net_burn, "runway_months": runway_months,"status": "calculated", "note":f"At Current burn, the company has approximately {runway_months} months of runway"}
    logger.info(f"Result: {result}")
    return result

#Tool2: WebSearch facility
def _get_tavily_client() -> TavilyClient:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        msg = "TAVILY_API_KEY is not been found ."
        logger.error(msg)
        raise ValueError(msg)
    return TavilyClient(api_key=api_key)
@tool
def web_search_comparables(company_description: str, sector: str) -> dict:
    """Search the web to find comparable competitor companies in a specific sector."""
    try:
        client = _get_tavily_client()
    except ValueError as e:
        return {"Comparables": [] , "status": "error", "note": str(e)}

    current_year = datetime.datetime.now().year
    # With startup-specific query:
    query = (
        f"startups competing with {company_description}"
        f"{sector} venture-backed companies {current_year}"
    )
    competitor_query = f"top {sector} startups similar to {company_description}"

    
    last_error = None

    for attempt in range(1,TAVILY_MAX_RETRIES+1):
        try:
            logger.info(f"Tavily search attempt {attempt}/{TAVILY_MAX_RETRIES}: '{query}'")

            response1 = client.search(query=query, max_results=2, search_depth="basic")
            response2 = client.search(query=competitor_query, max_results=2, search_depth="basic")

            all_results = (
                     response1.get("results", []) +
                     response2.get("results", [])    
            )
            if not all_results:
                msg = "No comparables companies found in the web search."
                logger.warning(msg)
                return {"comparables":[], "status":"no_results", "note": msg}

            comparables = [
                {
                    # CHANGE 're' to 'r' here:
                    "name": r.get("title", "Unknown"),
                    "description": r.get("content", "")[:300],
                    "source_url": r.get("url", "")
                }
                for r in all_results  # This loop variable 'r' must match above!
            ]

            logger.info(f"Tavily search succeeded. Found {len(comparables)} comparables")
            return {
                "comparables": comparables,
                "status":"success",
                "note":f"found{len(comparables)} comparable companies."
            }
        except Exception as e:
            last_error = e
            wait_time = TAVILY_RETRY_DELAY_SECONDS * attempt
            logger.warning(f"Tavily search failed on attempt {attempt}:{e}. Retrying in {wait_time}s..")
            if attempt < TAVILY_MAX_RETRIES:
                time.sleep(wait_time)
            continue
    msg = f"web search failed after {TAVILY_MAX_RETRIES} attempts. Last error: {last_error}"
    logger.error(msg)
    return {"comparables": [], "status": "error", "note": msg}

#Tool3: Reasoning task delegated to llm
# Flag Contradictions
# In core/tools.py — replace flag_contradictions entirely

CONTRADICTION_SCHEMA = {
    "type": "object",
    "properties": {
        "contradictions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": [
                            "numerical_mismatch",
                            "growth_sanity",
                            "execution_capacity",
                            "unverifiable_claim",
                            "credibility_gap"
                        ]
                    },
                    "claim_a":     {"type": "string"},
                    "claim_b":     {"type": "string"},
                    "explanation": {"type": "string"},
                    "severity":    {"type": "string", "enum": ["critical", "moderate", "minor"]}
                },
                "required": ["type", "claim_a", "claim_b", "explanation", "severity"]
            }
        },
        "growth_sanity_check": {
            "type": "object",
            "properties": {
                "current_arr":        {"type": "string"},
                "projected_arr":      {"type": "string"},
                "implied_growth_rate": {"type": "string"},
                "assessment":         {
                    "type": "string",
                    "enum": ["realistic", "aggressive", "unrealistic", "insufficient_data"]
                },
                "reasoning": {"type": "string"}
            },
            "required": ["assessment", "reasoning"]
        }
    },
    "required": ["contradictions", "growth_sanity_check"]
}


@tool
def flag_contradictions(claims_and_figures: str) -> dict:
    """
    Perform deep contradiction analysis on pitch deck claims and figures.

    Checks five contradiction types:
    1. numerical_mismatch   — same metric stated differently in two places
    2. growth_sanity        — are projections mathematically realistic?
    3. execution_capacity   — can the team size support claimed growth?
    4. unverifiable_claim   — bold claim with zero supporting data
    5. credibility_gap      — status claim conflicts with actual stage

    Also performs a dedicated growth sanity check:
    cross-checks current ARR vs Year 3 projections to flag
    unrealistic hockey-stick assumptions.

    Args:
        claims_and_figures: Structured text with claims, figures, team size, projections

    Returns:
        dict with contradictions list + growth_sanity_check assessment
    """
    logger.info("flag_contradictions (enhanced) called.")

    system_prompt = CONTRADICTION_SYSTEM_PROMPT
    user_prompt   = get_contradiction_user_prompt(claims_and_figures)

    try:
        result = call_llm_with_tools(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            tool_schema=CONTRADICTION_SCHEMA,
            tool_name="report_contradictions",
        )

        contradictions    = result.get("contradictions", [])
        growth_check      = result.get("growth_sanity_check", {})

        critical_count  = sum(1 for c in contradictions if c.get("severity") == "critical")
        moderate_count  = sum(1 for c in contradictions if c.get("severity") == "moderate")

        logger.info(
            f"Contradiction check complete. "
            f"Total: {len(contradictions)} | "
            f"Critical: {critical_count} | "
            f"Moderate: {moderate_count} | "
            f"Growth assessment: {growth_check.get('assessment', 'N/A')}"
        )

        return {
            "contradictions":      contradictions,
            "growth_sanity_check": growth_check,
            "status":              "success",
            "note": (
                f"Found {len(contradictions)} contradiction(s) "
                f"({critical_count} critical, {moderate_count} moderate). "
                f"Growth assessment: {growth_check.get('assessment', 'N/A')}"
            )
        }

    except (RuntimeError, ValueError) as e:
        msg = f"Contradiction check failed: {e}"
        logger.error(msg)
        return {
            "contradictions":      [],
            "growth_sanity_check": {"assessment": "insufficient_data", "reasoning": msg},
            "status":              "error",
            "note":                msg
        }

#Tool4: Reasoning task - delegated to llm
# Assess Market Size Claim
MARKET_ASSESSMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "assessment": {"type": "string", "enum": ["realistic", "optimistic", "inflated", "not_assessable"]},
        "reasoning": {"type": "string"}
    },
    "required": ["assessment", "reasoning"]
}


@tool
def assess_market_size_claim(market_size_claim: str, sector: str) -> dict:
    """
    Sanity-check whether a startup's TAM/SAM/SOM market size claim
    seems realistic for its stated sector.

    Use this tool when the pitch deck contains a market size claim
    that needs independent assessment.

    Args:
        market_size_claim: The market size claim as stated, e.g. "$50B TAM"
        sector: The industry/sector the claim is made in

    Returns:
        dict with keys: assessment, reasoning, status
    """
    logger.info(f"assess_market_size_claim called: claim='{market_size_claim}', sector='{sector}'")

    if not market_size_claim or market_size_claim.strip().lower() in ("", "not specified", "none"):
        msg = "No market size claim was provided to assess."
        logger.warning(msg)
        return {"assessment": "not_assessable", "reasoning": msg, "status": "skipped"}

    
    system_prompt = MARKET_ASSESSMENT_SYSTEM_PROMPT
    user_prompt   = get_market_assessment_user_prompt(market_size_claim, sector)

    try:
        result = call_llm_with_tools(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            tool_schema=MARKET_ASSESSMENT_SCHEMA,
            tool_name="assess_market_size"
        )

        logger.info(f"Market size assessment: {result}")
        return {
            "assessment": result["assessment"],
            "reasoning": result["reasoning"],
            "status": "success"
        }

    except (RuntimeError, ValueError) as e:
        msg = f"Market size assessment failed: {e}"
        logger.error(msg)
        return {"assessment": "not_assessable", "reasoning": msg, "status": "error"}


ALL_TOOLS = [
    calculate_burn_rate_and_runway,
    web_search_comparables,
    flag_contradictions,
    assess_market_size_claim
]


    

