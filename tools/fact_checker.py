from typing import Dict, Any, List
from config.settings import settings
from tools.tool_registry import tool_registry


def fact_checker(claim: str, sources: List[str] = None, **kwargs) -> Dict[str, Any]:
    """
    Cross-references a research claim against multiple source documents to verify its accuracy and confidence score.
    """
    llm = settings.get_llm()

    # 1. Retrieve context if no sources provided
    context = ""
    if not sources:
        try:
            from tools.vector_db import vector_db_search
            search_res = vector_db_search(query=claim, top_k=3)
            results = search_res.get("results", [])
            context = "\n\n".join([r.get("content", "") for r in results if r.get("content")])
        except Exception as e:
            print(f"[Fact Checker Warning] Failed to query semantic database for claim context: {e}")
    else:
        context = "\n\n".join(sources)

    # 2. Query LLM to audit facts
    prompt = f"""You are a senior financial auditor and fact-checking specialist.
Cross-reference the following claim against the provided source documents.

Claim to verify: "{claim}"

Source Documents:
{context or "No source materials supplied. Perform a self-audit based on professional logic."}

Determine:
1. Verification Status ("confirmed" if supported, "contradicted" if conflicting, "unverified" if insufficient information)
2. Confidence Score (from 0.0 to 1.0)
3. Explanation detailing supporting evidence or reasons for discrepancy.
4. List of exact supporting quotes from the documents.

Output your findings in raw JSON format matching this schema:
{{
  "status": "confirmed" | "contradicted" | "unverified",
  "confidence_score": 0.0 - 1.0,
  "explanation": "Detailed description of validation findings",
  "supporting_quotes": ["Quote 1", "Quote 2"]
}}
Output JSON:"""

    try:
        response = llm.invoke(prompt)
        from agent.parser import parse_json_markdown
        parsed = parse_json_markdown(response.content)
        if parsed and "status" in parsed:
            return parsed

        return {
            "status": "unverified",
            "confidence_score": 0.5,
            "explanation": f"Audit raw output: {response.content}",
            "supporting_quotes": []
        }
    except Exception as e:
        return {
            "status": "error",
            "confidence_score": 0.0,
            "explanation": f"Fact verification failed due to model or execution error: {e}",
            "supporting_quotes": []
        }


# Register the tool in the central registry
tool_registry.register_tool("fact_checker", fact_checker)
