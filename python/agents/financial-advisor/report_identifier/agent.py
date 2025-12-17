# Wrapper agent so ADK Web can run report_identifier directly

from financial_advisor.sub_agents.report_identifier import report_identifier_agent

root_agent = report_identifier_agent
