import pytest
from agent.core import app


def test_agent_graph_compilation():
    """Verify that the StateGraph compiles successfully and exposes the entrypoint."""
    assert app is not None
    # Verify Runnable interface properties
    assert hasattr(app, "invoke")
    assert hasattr(app, "stream")


@pytest.mark.asyncio
async def test_agent_loop_execution():
    """Verify a live, simplified execution pass of the compiled graph on Vertex AI."""
    test_query = "Conduct a high-level overview of Apple Inc."
    
    # Run the graph synchronously using invoke
    print("\nRunning live agent loop test...")
    state_input = {
        "query": test_query,
        "plan_revisions": 0,
        "current_step_index": 0,
        "gathered_data": {},
        "tool_calls": [],
        "errors": [],
        "conflicts": [],
        "synthesis_notes": "",
        "draft_report": "",
        "verification_results": [],
        "final_report": "",
        "metadata": {}
    }
    
    final_state = app.invoke(state_input)
    
    # Assert nodes populated the expected state fields
    assert "query_analysis" in final_state
    assert final_state["query_analysis"]["tickers"] is not None
    assert "plan" in final_state
    assert len(final_state["plan"]) > 0
    
    # Assert execution completed and reporter produced an output
    assert "final_report" in final_state
    assert len(final_state["final_report"]) > 0
    
    print("\nLive agent loop test passed!")
    print(f"Plan size generated: {len(final_state['plan'])} steps.")
    print(f"Tool calls recorded: {len(final_state['tool_calls'])} calls.")
    print("Final report preview:")
    print(final_state["final_report"][:200])
