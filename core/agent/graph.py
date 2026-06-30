from langgraph.graph import StateGraph,END
from core.agent.state import AgentState
from core.agent.supervisor import supervisor_node, route_after_supervisor
from core.agent.tool_executor import tool_executor_node
from core.agent.report_generator import report_generator_node
from core.field_extractor import ExtractedFields

from core.logger_config import setup_logger
logger = setup_logger("GRAPH")

def build_agent_graph() -> StateGraph:

    graph = StateGraph(AgentState)

    #adding nodes
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("tool_executor", tool_executor_node)
    graph.add_node("report_generator", report_generator_node)

    #set entry point to the graph
    graph.set_entry_point("supervisor")

    #conditional edge from supervisor
    graph.add_conditional_edges("supervisor",route_after_supervisor,
                                {
                                    "tool_executor": "tool_executor",
                                    "report_generator": "report_generator",
                                    END: END
                                })
    #After the exec of the tool, go back to the supervisor
    graph.add_edge("tool_executor","supervisor")

    #After the report generation , go to the end state
    graph.add_edge("report_generator",END)

    compiled = graph.compile()
    logger.info(f"Agent graph is been compiled successfully")
    return compiled

agent_graph = build_agent_graph()


def run_agent(extracted_fields: ExtractedFields) -> dict:
    """
    Main entry point called by assembler.py (next layer).

    Args:
        extracted_fields: ExtractedFields from field_extractor.py

    Returns:
        dict with keys:
            report_sections — structured report ready for assembler
            errors          — non-fatal errors collected during run
            tools_called    — list of tools that ran this session

    Never raises — always returns a dict the assembler can work with.
    """

    logger.info(f"{'='*50}")
    logger.info(f"Agent run started for: '{extracted_fields.company_name}'")
    logger.info(f"{'='*50}")

    initial_state: AgentState = {
        "extracted_fields":         extracted_fields,
        "burn_rate_result":         None,
        "comparables_result":       None,
        "contradictions_result":    None,
        "market_assessment_result": None,
        "tools_called":             [],
        "tool_call_count":          0,
        "next_action":              "call_tool",
        "current_tool":             None,
        "report_sections":          {},
        "errors":                   []
    }

    final_state = agent_graph.invoke(initial_state)

    logger.info(
        f"Agent run complete. "
        f"Tools used: {final_state['tools_called']} | "
        f"Errors: {final_state['errors']} | "
        f"Sections: {list(final_state['report_sections'].keys())}"
    )
    logger.info(f"{'='*50}")

    return {
        "report_sections": final_state["report_sections"],
        "errors":          final_state["errors"],
        "tools_called":    final_state["tools_called"]
    }