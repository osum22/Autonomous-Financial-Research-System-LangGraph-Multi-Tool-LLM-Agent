from setuptools import setup, find_packages

setup(
    name="autonomous-financial-research-system",
    version="0.1.0",
    description="Autonomous Financial Research System – LangGraph & Multi-Tool LLM Agent",
    author="Soham Khedekar",
    packages=find_packages(include=["agent", "agent.*", "tools", "tools.*", "memory", "memory.*", "synthesis", "synthesis.*", "evaluation", "evaluation.*", "config", "config.*"]),
    python_requires=">=3.9",
)
