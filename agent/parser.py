import json
import re
from typing import Any, Dict, List, Optional


def parse_json_markdown(text: str) -> Any:
    """
    Cleans up markdown code blocks (e.g. ```json ... ```) and parses the inner JSON string.
    """
    if not text:
        return {}

    # Extract JSON content from code block if present
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if match:
        json_str = match.group(1)
    else:
        # Fallback to scanning for first '{' or '[' and last '}' or ']'
        json_str = text.strip()
        start_dict = json_str.find('{')
        start_list = json_str.find('[')
        
        if start_dict != -1 and (start_list == -1 or start_dict < start_list):
            end_dict = json_str.rfind('}')
            if end_dict != -1:
                json_str = json_str[start_dict:end_dict + 1]
        elif start_list != -1:
            end_list = json_str.rfind(']')
            if end_list != -1:
                json_str = json_str[start_list:end_list + 1]

    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"JSONDecodeError: {e} | Raw string attempted: {json_str}")
        # Return fallback structures on error
        return None


def parse_query_analysis(text: str) -> Dict[str, Any]:
    """Parses the output of the query analyzer LLM."""
    data = parse_json_markdown(text)
    if not isinstance(data, dict):
        return {
            "type": "ambiguous",
            "complexity": 3,
            "tickers": [],
            "ambiguity_flags": ["Could not parse query analysis output"],
            "assumptions": ["Proceed with general search"]
        }
    
    # Fill in defaults if keys are missing
    return {
        "type": data.get("type", "company_profile"),
        "complexity": data.get("complexity", 3),
        "tickers": data.get("tickers", []),
        "ambiguity_flags": data.get("ambiguity_flags", []),
        "assumptions": data.get("assumptions", [])
    }


def parse_plan(text: str) -> List[Dict[str, Any]]:
    """Parses the output of the planner LLM."""
    data = parse_json_markdown(text)
    if not isinstance(data, list):
        # Fallback empty plan
        return []
    
    validated_plan = []
    for step in data:
        if isinstance(step, dict) and "step_id" in step and "tool_name" in step:
            validated_plan.append({
                "step_id": step.get("step_id"),
                "description": step.get("description", ""),
                "tool_name": step.get("tool_name"),
                "tool_args": step.get("tool_args", {})
            })
    return validated_plan
