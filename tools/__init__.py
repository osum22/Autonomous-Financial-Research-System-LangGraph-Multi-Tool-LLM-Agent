# Autonomous Financial Research System Tools Package

from tools.tool_registry import tool_registry

# Import tool modules to trigger their registry decorators
import tools.web_search
import tools.news_sentiment
import tools.financial_api
import tools.sec_edgar
import tools.vector_db
import tools.company_profile
import tools.earnings
import tools.peer_comparison
import tools.calculator
import tools.fact_checker
import tools.report_generator
