import datetime
import json
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END

from config.settings import settings
from agent.prompts import (
    QUERY_ANALYZER_PROMPT,
    PLANNER_PROMPT,
    SYNTHESIZER_PROMPT,
    VERIFIER_PROMPT,
    REPORTER_PROMPT
)
from agent.parser import parse_query_analysis, parse_plan, parse_json_markdown
from agent.query_analyzer import query_analyzer
from agent.disambiguation import disambiguation_engine
import tools
from tools.tool_registry import tool_registry


# 1. State Definition
class ResearchState(TypedDict):
    # Inputs
    query: str
    
    # Core state layers
    query_analysis: Dict[str, Any]
    memory_context: List[Any]
    plan: List[Dict[str, Any]]
    plan_revisions: int
    current_step_index: int
    gathered_data: Dict[str, Any]
    tool_calls: List[Dict[str, Any]]
    errors: List[Dict[str, Any]]
    
    # Synthesis & Verification
    conflicts: List[Dict[str, Any]]
    synthesis_notes: str
    draft_report: str
    verification_results: List[Dict[str, Any]]
    
    # Outputs
    final_report: str
    metadata: Dict[str, Any]


# 2. Cognitive Nodes

def query_analyzer_node(state: ResearchState) -> Dict[str, Any]:
    """Analyzes and disambiguates the user's research query before planning."""
    print("[Node: query_analyzer] Analyzing and disambiguating query...")
    query = state["query"]

    # --- Layer 1: Local structural analysis (free, fast, no LLM call) -------
    disambiguation_result = disambiguation_engine.disambiguate(query)
    local_analysis = disambiguation_result["analysis"]
    edge_case_directives = disambiguation_result["edge_case_directives"]
    disambiguation_block = disambiguation_result["disambiguation_block"]

    print(
        f"[Node: query_analyzer] Query type: '{local_analysis['type']}' | "
        f"Ambiguity: {local_analysis['ambiguity']}/2 | "
        f"Complexity: {local_analysis['complexity']}/5"
    )
    if local_analysis["ambiguity"] > 0:
        print(f"[Node: query_analyzer] Ambiguity flags: {local_analysis['ambiguity_flags']}")
        print(f"[Node: query_analyzer] Assumptions: {local_analysis['assumptions']}")

    # --- Layer 2: LLM deep analysis for additional context ------------------
    llm = settings.get_llm()
    prompt = QUERY_ANALYZER_PROMPT.format(query=query)
    try:
        response = llm.invoke(prompt)
        llm_analysis = parse_query_analysis(response.content)
    except Exception as e:
        print(f"[Node: query_analyzer] LLM analysis failed, using local analysis: {e}")
        llm_analysis = {}

    # Merge: local analysis takes precedence for structural fields; LLM enriches
    merged_analysis = {
        **llm_analysis,
        "type": local_analysis["type"],
        "complexity": local_analysis["complexity"],
        "ambiguity": local_analysis["ambiguity"],
        "ambiguity_flags": local_analysis["ambiguity_flags"],
        "assumptions": local_analysis["assumptions"],
        "edge_cases": local_analysis["edge_cases"],
        "sector": local_analysis["sector"],
        # Keep LLM-provided tickers if local found none
        "tickers": local_analysis["tickers"] or llm_analysis.get("tickers", []),
    }

    # Store disambiguation artefacts in metadata for use by reporter
    existing_metadata = state.get("metadata", {})
    updated_metadata = {
        **existing_metadata,
        "disambiguation_block": disambiguation_block,
        "edge_case_directives": edge_case_directives,
        "resolved_query": disambiguation_result["resolved_query"],
    }

    return {"query_analysis": merged_analysis, "metadata": updated_metadata}


def memory_check_node(state: ResearchState) -> Dict[str, Any]:
    """Checks the agent's long-term memory for relevant cached reports."""
    print("[Node: memory_check] Checking long-term memory...")
    query = state["query"]
    try:
        from tools.vector_db import vector_db_search
        search_res = vector_db_search(query=query, top_k=3)
        results = search_res.get("results", [])
        print(f"[Node: memory_check] Found {len(results)} past findings in long-term memory.")
        return {"memory_context": results}
    except Exception as e:
        print(f"[Node: memory_check] Error reading memory: {e}")
        return {"memory_context": []}


def planner_node(state: ResearchState) -> Dict[str, Any]:
    """Formulates a multi-step research plan based on query analysis."""
    print("[Node: planner] Generating research plan...")
    llm = settings.get_llm()
    
    # Get descriptions of all registered tools to inject into planner prompt
    tool_schemas = tool_registry.list_tools()
    tool_desc_list = []
    for name, schema in tool_schemas.items():
        tool_desc_list.append(f"- {name}: {schema.get('description', '')}")
    tool_descriptions = "\n".join(tool_desc_list)
    
    prompt = PLANNER_PROMPT.format(
        query=state["query"],
        query_analysis=json_dump_safe(state.get("query_analysis", {})),
        memory_context=json_dump_safe(state.get("memory_context", [])),
        tool_descriptions=tool_descriptions
    )
    
    response = llm.invoke(prompt)
    plan = parse_plan(response.content)
    
    plan_revisions = state.get("plan_revisions", 0)
    if state.get("plan"):
        plan_revisions += 1 # We are re-planning
        
    return {
        "plan": plan,
        "current_step_index": 0,
        "plan_revisions": plan_revisions
    }


def compress_large_output(tool_name: str, result: Any) -> Any:
    """
    If the tool result exceeds 1,000 estimated tokens, compress it into a
    high-density, bulleted markdown summary to manage context window budget.
    """
    try:
        if isinstance(result, (dict, list)):
            text_rep = json.dumps(result, default=str)
        else:
            text_rep = str(result)
            
        words = len(text_rep.split())
        token_est = words * 1.3
        
        if token_est <= 1000:
            return result
            
        print(f"[Rolling Summarizer] Compressing large tool output from '{tool_name}' ({round(token_est)} estimated tokens)...")
        
        llm = settings.get_llm()
        summary_prompt = f"""You are a senior investment analyst summarizing raw financial research data.
The following raw output from the '{tool_name}' tool is too large for the context window.
Compress it into a high-density, bulleted markdown summary containing all critical quantitative findings (numbers, percentages, revenues, dates, margins, SEC filing references).
Do not omit any important metrics, but remove all generic text, boilerplate language, and excessive spacing.

Raw Tool Output:
{text_rep[:25000]}

High-Density Summary:"""

        response = llm.invoke(summary_prompt)
        summarized_text = response.content
        
        return f"[Compressed Summary of {tool_name} output ({round(token_est)} tokens down to {round(len(summarized_text.split()) * 1.3)} tokens)]\n\n{summarized_text}"
    except Exception as e:
        print(f"[Rolling Summarizer Error] Failed to compress large output: {e}")
        return result


def executor_node(state: ResearchState) -> Dict[str, Any]:
    """Executes the current step in the plan using the tool registry with robust error handling."""
    plan = state.get("plan", [])
    current_index = state.get("current_step_index", 0)
    gathered_data = state.get("gathered_data", {})
    tool_calls = state.get("tool_calls", [])
    errors = state.get("errors", [])
    
    if current_index >= len(plan):
        print("[Node: executor] Warning: Executing node but index is out of bounds.")
        return {}
        
    step = plan[current_index]
    step_id = step.get("step_id")
    tool_name = step.get("tool_name")
    tool_args = step.get("tool_args", {})
    
    print(f"[Node: executor] Executing step '{step_id}' using tool '{tool_name}'...")
    
    tool_call_record = {
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "step_id": step_id,
        "tool_name": tool_name,
        "arguments": tool_args
    }
    tool_calls.append(tool_call_record)
    
    try:
        from agent.error_handler import execute_with_error_handling
        
        # Check if the tool is registered in our execution layer
        if tool_name in tool_registry._tools:
            result = execute_with_error_handling(tool_name, **tool_args)
            if isinstance(result, dict) and result.get("fallback_active"):
                tool_call_record["status"] = "fallback"
            else:
                tool_call_record["status"] = "success"
        else:
            # SKELETON Fallback output before real API integration
            result = f"[SKELETON result for tool '{tool_name}' with args {tool_args}]"
            tool_call_record["status"] = "skeleton_fallback"
            
        gathered_data[step_id] = compress_large_output(tool_name, result)
        
    except Exception as e:
        print(f"[Node: executor] Persistent execution error for tool '{tool_name}': {e}")
        error_record = {
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            "step_id": step_id,
            "tool_name": tool_name,
            "error": str(e)
        }
        errors.append(error_record)
        tool_call_record["status"] = "failed"
        tool_call_record["error"] = str(e)
        gathered_data[step_id] = f"Error executing tool '{tool_name}': {e}"
        
    return {
        "gathered_data": gathered_data,
        "tool_calls": tool_calls,
        "errors": errors,
        "current_step_index": current_index + 1
    }


def synthesizer_node(state: ResearchState) -> Dict[str, Any]:
    """Synthesizes gathered raw data and resolves contradictions."""
    print("[Node: synthesizer] Synthesizing gathered results...")
    try:
        from synthesis.engine import SynthesisEngine
        engine = SynthesisEngine()
        res = engine.synthesize(state["query"], state.get("gathered_data", {}))
        return {
            "synthesis_notes": res.get("synthesis_notes", ""),
            "draft_report": res.get("draft_report", ""),
            "conflicts": res.get("conflicts", [])
        }
    except Exception as e:
        print(f"[Node: synthesizer] Error in SynthesisEngine, falling back: {e}")
        llm = settings.get_llm()
        prompt = SYNTHESIZER_PROMPT.format(
            query=state["query"],
            gathered_data=json_dump_safe(state.get("gathered_data", {}))
        )
        response = llm.invoke(prompt)
        return {
            "synthesis_notes": response.content,
            "draft_report": response.content,
            "conflicts": []
        }


def verifier_node(state: ResearchState) -> Dict[str, Any]:
    """Audits the draft report against raw inputs for hallucinations."""
    print("[Node: verifier] Verifying facts & claims...")
    llm = settings.get_llm()
    prompt = VERIFIER_PROMPT.format(
        draft_report=state.get("draft_report", ""),
        gathered_data=json_dump_safe(state.get("gathered_data", {}))
    )
    response = llm.invoke(prompt)
    
    # Parse verification results if JSON, or keep as text list
    parsed_results = parse_json_markdown(response.content)
    if not parsed_results:
        parsed_results = [{"raw_verification": response.content}]
        
    return {"verification_results": parsed_results}


def reporter_node(state: ResearchState) -> Dict[str, Any]:
    """Compiles and formats final publication-grade investment report."""
    print("[Node: reporter] Compiling final investment report...")
    llm = settings.get_llm()
    prompt = REPORTER_PROMPT.format(
        query=state["query"],
        findings=state.get("synthesis_notes", ""),
        verification_results=json_dump_safe(state.get("verification_results", []))
    )
    response = llm.invoke(prompt)
    report_body = response.content

    # Prepend disambiguation block if the query was ambiguous
    disambiguation_block = state.get("metadata", {}).get("disambiguation_block", "")
    if disambiguation_block:
        final_report = (
            "## Query Disambiguation\n\n"
            + disambiguation_block
            + "\n\n---\n\n"
            + report_body
        )
    else:
        final_report = report_body

    return {"final_report": final_report}


def memory_store_node(state: ResearchState) -> Dict[str, Any]:
    """Stores the finished report and episodic logs in long-term memory."""
    print("[Node: memory_store] Storing research in long-term database...")
    
    report_content = state.get("final_report", "") or state.get("draft_report", "")
    if not report_content:
        print("[Node: memory_store] Warning: No report content found to store.")
        return {}

    # Extract ticker from query analysis if available
    tickers = state.get("query_analysis", {}).get("tickers", [])
    ticker = tickers[0] if tickers else "N/A"

    import datetime
    metadata = {
        "ticker": ticker,
        "source_type": "report",
        "date": datetime.date.today().isoformat()
    }

    try:
        # 1. Store final report in long-term vector DB
        from tools.vector_db import vector_db_store
        store_res = vector_db_store(content=report_content, metadata=metadata)
        print(f"[Node: memory_store] Report stored in vector DB: {store_res}")

        # 2. Log execution cycle to episodic memory strategy journal
        from memory.episodic import EpisodicMemoryTracker
        tracker = EpisodicMemoryTracker()
        success = len(state.get("errors", [])) == 0
        episode_id = tracker.log_episode(
            query=state["query"],
            plan=state.get("plan", []),
            tool_calls=state.get("tool_calls", []),
            errors=state.get("errors", []),
            success=success,
            final_report=report_content
        )
        print(f"[Node: memory_store] Episode logged successfully with ID: {episode_id}")
    except Exception as e:
        print(f"[Node: memory_store] Error in memory store: {e}")

    return {}


# 3. Transitions & Routing Edges

def should_continue(state: ResearchState) -> str:
    """Controls the routing loop between planning, execution, and synthesis."""
    plan = state.get("plan", [])
    current_index = state.get("current_step_index", 0)
    tool_calls = state.get("tool_calls", [])
    
    # Enforce hard safety ceiling of 20 tool calls to prevent runaway loops (AB-1)
    if len(tool_calls) >= 20:
        print("[Edge: should_continue] SAFETY CEILING REACHED (20 tool calls). Forcing synthesis.")
        return "synthesizer"
        
    # Check if there are more steps to execute
    if current_index < len(plan):
        return "executor"
        
    return "synthesizer"


# 4. Compile Workflow Graph

workflow = StateGraph(ResearchState)

# Register nodes
workflow.add_node("query_analyzer", query_analyzer_node)
workflow.add_node("memory_check", memory_check_node)
workflow.add_node("planner", planner_node)
workflow.add_node("executor", executor_node)
workflow.add_node("synthesizer", synthesizer_node)
workflow.add_node("verifier", verifier_node)
workflow.add_node("reporter", reporter_node)
workflow.add_node("memory_store", memory_store_node)

# Set workflow layout
workflow.set_entry_point("query_analyzer")
workflow.add_edge("query_analyzer", "memory_check")
workflow.add_edge("memory_check", "planner")
workflow.add_edge("planner", "executor")

# Route conditional transitions from executor
workflow.add_conditional_edges(
    "executor",
    should_continue,
    {
        "executor": "executor",
        "synthesizer": "synthesizer"
    }
)

workflow.add_edge("synthesizer", "verifier")
workflow.add_edge("verifier", "reporter")
workflow.add_edge("reporter", "memory_store")
workflow.add_edge("memory_store", END)

# Compile into executable Runnable
app = workflow.compile()


# Helper Utilities
def json_dump_safe(obj: Any) -> str:
    try:
        return json.dumps(obj, indent=2)
    except Exception:
        return str(obj)
import json
