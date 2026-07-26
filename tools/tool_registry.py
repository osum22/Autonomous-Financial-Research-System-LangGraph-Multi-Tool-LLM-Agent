import os
import json
from typing import Dict, Any, Callable


class ToolRegistry:
    """
    Central catalog and dispatcher for all Autonomous Financial Research System agent tools.
    Handles loading tool metadata schemas, registering executable python functions,
    and invoking tools dynamically.
    """

    def __init__(self):
        self._tools: Dict[str, Callable] = {}
        self._schemas: Dict[str, Dict[str, Any]] = {}
        self._load_schemas()

    def _load_schemas(self):
        """Loads JSON schemas from the tools/schemas/ directory."""
        schema_dir = os.path.join(os.path.dirname(__file__), "schemas")
        if not os.path.exists(schema_dir):
            return

        for filename in os.listdir(schema_dir):
            if filename.endswith(".json"):
                tool_name = filename[:-5]
                file_path = os.path.join(schema_dir, filename)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        self._schemas[tool_name] = json.load(f)
                except Exception as e:
                    print(f"Error loading schema {filename}: {e}")

    def register_tool(self, name: str, func: Callable):
        """Registers a Python function to execute for a specified tool name."""
        if name not in self._schemas:
            raise ValueError(f"No schema found for tool '{name}'. Create tools/schemas/{name}.json first.")
        self._tools[name] = func

    def get_tool_func(self, name: str) -> Callable:
        """Retrieves the executable function for a registered tool."""
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered to any function.")
        return self._tools[name]

    def get_tool_schema(self, name: str) -> Dict[str, Any]:
        """Retrieves the OpenAI-compatible JSON schema of a tool."""
        if name not in self._schemas:
            raise KeyError(f"No schema found for tool '{name}'.")
        return self._schemas[name]

    def list_tools(self) -> Dict[str, Dict[str, Any]]:
        """Returns the dictionary of loaded tool schemas."""
        return self._schemas

    def invoke_tool(self, name: str, **kwargs) -> Any:
        """Invokes a registered tool by name with arguments."""
        func = self.get_tool_func(name)
        return func(**kwargs)


# Shared global instance of tool registry
tool_registry = ToolRegistry()
