from core.agent.state import AgentState
from core.tools import (
    calculate_burn_rate_and_runway,
    web_search_comparables,
    flag_contradictions,
    assess_market_size_claim
)

from core.logger_config import setup_logger
logger = setup_logger("TOOL-EXECUTOR")
"""
    Role:  Recevies the tool name from state object which is been set by the supervisor, followed by
    that invokes the correct tool with right arguments built from extracted_fields, writes the result
    back to the state.
""" 

def tool_executor_node(state: AgentState) -> AgentState:
    """
    Executes whichever tool the supervisor selected.
    Reads current_tool from state.
    Builds the correct arguments from extracted_fields.
    Writes result to the appropriate state field.

    Critical rule: NEVER raises an exception.
    All errors go into state["errors"] so the agent
    loop continues rather than crashing.
    """

    tool_name = state["current_tool"]
    extracted = state["extracted_fields"]

    logger.info(f"Tool executor → executing: '{tool_name}'")

    # Increment counter and record this tool as called
    updated = {
        **state,
        "tool_call_count": state["tool_call_count"] + 1,
        "tools_called":    state["tools_called"] + [tool_name]
    }

    try:

        # ── Tool 1: calculate_burn_rate_and_runway ──
        if tool_name == "calculate_burn_rate_and_runway":
            """
            revenue_figures is now list[RevenueEntry] not list[str].
            We need to extract .figure string from each entry.
            We also separate historical from projected:
            - cash_in_bank: first historical figure (most likely to be cash)
            - monthly_expenses: second historical figure
            - monthly_revenue: first historical revenue if available
            """
            def get_figure(entry) -> str:
                """Safely extract string figure from RevenueEntry or plain string."""
                if hasattr(entry, 'figure'):
                    return entry.figure
                return str(entry)

            historical = [
                e for e in extracted.revenue_figures
                if hasattr(e, 'type') and e.type == "historical"
            ]
            projected = [
                e for e in extracted.revenue_figures
                if hasattr(e, 'type') and e.type == "projected"
            ]

            # Use historical figures for burn rate calculation
            # Projected figures are future guesses — not suitable for burn rate
            cash     = get_figure(historical[0]) if len(historical) > 0 else "0"
            expenses = get_figure(historical[1]) if len(historical) > 1 else "0"
            revenue  = get_figure(historical[2]) if len(historical) > 2 else "0"

            logger.info(
                f"Burn rate inputs — "
                f"cash: {cash}, expenses: {expenses}, revenue: {revenue} "
                f"(from {len(historical)} historical, {len(projected)} projected entries)"
            )

            result = calculate_burn_rate_and_runway.invoke({
                "cash_in_bank":     cash,
                "monthly_expenses": expenses,
                "monthly_revenue":  revenue
            })
            updated["burn_rate_result"] = result
            logger.info(f"burn_rate_result → {result}")

        # ── Tool 2: assess_market_size_claim ──
        elif tool_name == "assess_market_size_claim":
            """
            Take the first market size claim from the list.
            If somehow this is called with no claims
            (supervisor should prevent this but we guard anyway),
            pass empty string — tool handles it gracefully.
            """
            claim = extracted.market_size_claims[0] \
                    if extracted.market_size_claims else ""

            result = assess_market_size_claim.invoke({
                "market_size_claim": claim,
                "sector":            extracted.sector
            })
            updated["market_assessment_result"] = result
            logger.info(f"market_assessment_result → {result}")

        # ── Tool 3: flag_contradictions ──
        elif tool_name == "flag_contradictions":
            """
            Build a rich structured input covering all five contradiction dimensions:
            - Key claims with citations
            - Revenue figures (historical vs projected)
            - Traction metrics
            - Team size (for execution capacity check)
            - Market claims
            """
            # Key claims
            claims_text = "\n".join([
                f"  - {c.text} (page {c.page_number})"
                for c in extracted.key_claims
            ]) or "  No key claims extracted."

            # Revenue — separated by type
            historical_revenue = []
            projected_revenue  = []

            for entry in extracted.revenue_figures:
                if hasattr(entry, 'figure'):
                    if entry.type == "historical":
                        historical_revenue.append(
                            f"  - {entry.figure} ({entry.period or 'period unknown'})"
                        )
                    elif entry.type == "projected":
                        projected_revenue.append(
                            f"  - {entry.figure} ({entry.period or 'period unknown'})"
                        )
                else:
                    historical_revenue.append(f"  - {entry}")

            # Traction
            traction_text = "\n".join([
                f"  - {t}" for t in extracted.traction_metrics
            ]) or "  No traction metrics extracted."

            # Team
            team_text = "\n".join([
                f"  - {t}" for t in extracted.team_details
            ]) or "  No team details extracted."

            # Founder background
            founder_text = "\n".join([
                f"  - {f}" for f in extracted.founder_background
            ]) or "  No founder background extracted."

            # Market
            market_text = "\n".join([
                f"  - {m}" for m in extracted.market_size_claims
            ]) or "  No market claims extracted."

            combined = f"""KEY CLAIMS (with page citations):
        {claims_text}

        HISTORICAL REVENUE (actuals):
        {chr(10).join(historical_revenue) or '  None'}

        PROJECTED REVENUE (forecasts):
        {chr(10).join(projected_revenue) or '  None'}

        TRACTION METRICS:
        {traction_text}

        TEAM DETAILS:
        {team_text}

        FOUNDER BACKGROUND:
        {founder_text}

        MARKET SIZE CLAIMS:
        {market_text}

        RISKS MENTIONED IN DECK:
        {chr(10).join([f"  - {r.text} (page {r.page_number})" for r in extracted.risks_mentioned]) or '  None'}
        """

            result = flag_contradictions.invoke({
                "claims_and_figures": combined
            })
            updated["contradictions_result"] = result
            logger.info(f"contradictions_result → {result}")

        # ── Tool 4: web_search_comparables ──
        elif tool_name == "web_search_comparables":
            """
            Uses the one-line description and sector from extraction
            to find real comparable companies via Tavily web search.
            """
            result = web_search_comparables.invoke({
                "company_description": extracted.one_line_description,
                "sector":              extracted.sector
            })
            updated["comparables_result"] = result
            logger.info(f"comparables_result → {result}")

        # ── Unknown tool — should never happen ──
        else:
            msg = (
                f"Tool executor received unknown tool name: '{tool_name}'. "
                f"Check supervisor routing logic."
            )
            logger.error(msg)
            updated["errors"] = state["errors"] + [msg]

    except Exception as e:
        """
        Unexpected crash inside a tool.
        Log it, record in errors, continue.
        The agent loop must never die from a tool failure.
        """
        msg = f"Tool '{tool_name}' raised an unexpected error: {e}"
        logger.error(msg)
        updated["errors"] = state["errors"] + [msg]

    return updated