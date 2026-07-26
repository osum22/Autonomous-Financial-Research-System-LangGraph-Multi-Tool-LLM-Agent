import time
from typing import Dict, Any, Callable


class CircuitBreakerOpenException(Exception):
    """Exception raised when a tool call is blocked by an active Open circuit breaker."""
    pass


class ToolCircuitBreaker:
    """
    Manages the circuit breaker state for a specific tool.
    States:
      - CLOSED: Tool is operating normally.
      - OPEN: Tool has failed repeatedly; requests are blocked.
      - HALF_OPEN: Cooldown expired; testing tool with a single request.
    """
    def __init__(self, failure_threshold: int = 3, recovery_cooldown: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_cooldown = recovery_cooldown
        
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
        self.failure_count = 0
        self.last_failure_time = 0.0

    def check_state(self) -> str:
        """Evaluates and transitions state based on elapsed cooldown."""
        if self.state == "OPEN":
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.recovery_cooldown:
                self.state = "HALF_OPEN"
                print(f"[Circuit Breaker] Transitioned to HALF_OPEN state.")
        return self.state

    def record_success(self):
        """Records a successful tool execution and resets counts."""
        self.state = "CLOSED"
        self.failure_count = 0
        self.last_failure_time = 0.0

    def record_failure(self):
        """Records a tool failure and opens circuit if threshold reached."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            print(f"[Circuit Breaker] Failure threshold reached ({self.failure_count}). TRIP OPEN.")


class CircuitBreakerManager:
    """
    Registry for managing tool circuit breakers across the entire ARA-1 system.
    """
    def __init__(self, failure_threshold: int = 3, recovery_cooldown: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_cooldown = recovery_cooldown
        self.breakers: Dict[str, ToolCircuitBreaker] = {}

    def _get_breaker(self, tool_name: str) -> ToolCircuitBreaker:
        if tool_name not in self.breakers:
            self.breakers[tool_name] = ToolCircuitBreaker(
                failure_threshold=self.failure_threshold,
                recovery_cooldown=self.recovery_cooldown
            )
        return self.breakers[tool_name]

    def execute(self, tool_name: str, func: Callable, *args, **kwargs) -> Any:
        """
        Executes a function wrapped in the circuit breaker checks.
        Raises CircuitBreakerOpenException if the circuit is currently OPEN.
        """
        breaker = self._get_breaker(tool_name)
        state = breaker.check_state()

        if state == "OPEN":
            raise CircuitBreakerOpenException(
                f"Tool '{tool_name}' execution blocked: Circuit breaker is OPEN. Cooldown active."
            )

        try:
            result = func(*args, **kwargs)
            # If function executes without exceptions, count as success
            breaker.record_success()
            return result
        except Exception as e:
            breaker.record_failure()
            raise e


# Shared global instance of the circuit breaker manager
circuit_breaker_manager = CircuitBreakerManager()
