from typing import Any
from tenacity import retry, stop_after_attempt, wait_exponential

from agent.circuit_breaker import circuit_breaker_manager
from agent.fallback_chains import FallbackManager
from tools.tool_registry import tool_registry


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    reraise=True
)
def _invoke_tool_with_retry(tool_name: str, **kwargs) -> Any:
    """Invokes the raw tool from registry with exponential backoff retries."""
    func = tool_registry.get_tool_func(tool_name)
    return func(**kwargs)


def execute_with_error_handling(tool_name: str, **kwargs) -> Any:
    """
    Unified entrypoint for tool execution.
    Features:
      1. Circuit breaker validation.
      2. Tenacity retry loop (3 attempts, exponential backoff).
      3. Automatic routing to FallbackManager upon persistent failure.
    """
    try:
        # Run through the circuit breaker, which calls retry runner
        result = circuit_breaker_manager.execute(
            tool_name,
            _invoke_tool_with_retry,
            tool_name,
            **kwargs
        )
        return result
    except Exception as e:
        error_msg = str(e)
        print(f"[Error Handler] Execution of primary tool '{tool_name}' failed: {error_msg}")

        # Execute fallback strategy
        try:
            fallback_result = FallbackManager.execute_fallback(
                tool_name,
                error_msg,
                **kwargs
            )
            return fallback_result
        except Exception as fe:
            print(f"[Error Handler] Critical: Fallback strategy for '{tool_name}' also failed: {fe}")
            return {
                "error": f"Primary tool '{tool_name}' failed: {error_msg}. Fallback also failed: {fe}",
                "status": "failed",
                "fallback_active": False
            }
