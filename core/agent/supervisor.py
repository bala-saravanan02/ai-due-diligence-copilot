
from langgraph.graph import StateGraph, END
from core.agent.state import AgentState
from config.settings import MAX_AGENT_ITERATIONS

""" Role: This performs the routing logic ; this looks at the current state and decides what to do next, writes back the 
next_action and  current_tool back to the state."""

from core.logger_config import setup_logger
logger = setup_logger("SUPERVISOR")

def supervisor_node(state: AgentState) -> AgentState:
    """
        Routing Priority:
            calculate_burn_rate_and_runway,
            assess_market_size_claim,
            flag_contradictions,
            web_search_comparables,
            generate_report,
            end
    """
    tools_called = state["tools_called"]
    tool_call_count = state["tool_call_count"]
    extracted = state["extracted_fields"]

    logger.info(f"Supervisor node. "
                f"Tools Called: {tools_called}"
                f"Iteration: {tool_call_count} / {MAX_AGENT_ITERATIONS}")
    
    if tool_call_count >= MAX_AGENT_ITERATIONS:
        logger.warning(f"MAX iterations ( {MAX_AGENT_ITERATIONS} ) reached. "
                       f"Forcing report generation."
        )
        return {**state, "next_action": "generate_report", "current_tool": None}
    
    has_financial_data = (
    len(extracted.revenue_figures) >= 1
    and any(
        hasattr(entry, 'figure') and any(
            keyword in entry.figure.lower()
            for keyword in ["$", "k", "m", "arr", "mrr", "revenue", "raised", "burn", "cash", "runway"]
        )
        for entry in extracted.revenue_figures
    )
    )
    
    if "calculate_burn_rate_and_runway" not in tools_called and has_financial_data:
        logger.info("Supervisor decision -> calculate_burn_rate_and_runway")
        return {
            **state,
            "next_action": "call_tool",
            "current_tool": "calculate_burn_rate_and_runway"
        }
    
    #market size assessment - only if claims exist
    has_market_claims = bool(extracted.market_size_claims)
    if "assess_market_size_claim" not in tools_called and has_market_claims:
        logger.info("Supervisor decision -> assess_market_size_claim")
        return {
            **state,
            "next_action": "call_tool",
            "current_tool": "assess_market_size_claim"
        }

    #contradiction check - only if claims or figures exists
    has_claims = bool(extracted.key_claims or extracted. revenue_figures)
    if "flag_contradictions" not in tools_called and has_claims:
        logger.info("Supervisor decision -> flag_contradictions")
        return {
            **state,
            "next_action": "call_tool",
            "current_tool": "flag_contradictions"
        }

    #web search
    if "web_search_comparables" not in tools_called:
         logger.info("Supervisor decision -> web_search_comparables")
         return {
            **state,
            "next_action": "call_tool",
            "current_tool": "web_search_comparables"
        }
    
    #generate report
    logger.info("Supervisor decision -> all tools complete -> generate report")
    return {**state, "next_action": "generate_report", "current_tool": None}
    
def route_after_supervisor(state: AgentState) -> str:

    """
    LangGraph conditional edge function that has been called after the supervisor node runs.
    returns the name of the next node as a string.

    Langgraph uses this return value to determine which node to execute next.
    """
    next_action = state["next_action"]
    if next_action == "call_tool":
        logger.debug(f"Routing -> tool_executor (tool: {state['current_tool']})")
        return "tool_executor"

    elif next_action == "generate_report":
        logger.debug(f"Routing -> report_generator")
        return "report_generator"
    
    else:
        logger.debug("Routing -> END")
        return END
    