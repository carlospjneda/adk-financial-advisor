from google.adk.agents import LlmAgent
from google.adk.tools.agent_tool import AgentTool

from financial_advisor.sub_agents.user_lookup_agent.agent import user_lookup_agent
from financial_advisor.sub_agents.product_lookup_agent.agent import product_lookup_agent
from financial_advisor.sub_agents.report_identifier.agent import report_identifier_agent
from financial_advisor.sub_agents.recommendation_analyst.agent import recommendation_analyst_agent

MODEL = "gemini-2.5-pro"

MAIN_FINANCIAL_ADVISOR_PROMPT = """<PASTE THE PROMPT FROM SECTION 2 HERE>"""

financial_advisor_agent = LlmAgent(
    name="financial_advisor",
    model=MODEL,
    description="Orchestrates user lookup, product lookup, report identification, and upsell recommendation.",
    instruction=MAIN_FINANCIAL_ADVISOR_PROMPT,
    tools=[
        AgentTool(agent=user_lookup_agent),
        AgentTool(agent=product_lookup_agent),
        AgentTool(agent=report_identifier_agent),
        AgentTool(agent=recommendation_analyst_agent),
    ],
)
root_agent = financial_advisor_agent