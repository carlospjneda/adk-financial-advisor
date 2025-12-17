from typing import Any, Dict, List
import json
import re

from google.adk.agents import LlmAgent
from google.cloud import bigquery

from .prompt import REPORT_IDENTIFIER_PROMPT

MODEL = "gemini-2.5-pro"

PROJECT_ID = "ccibt-hack25ww7-754"
DATASET = "report_plans_ds"
TABLE = "tbl_sample_enquiry_data"

bq = bigquery.Client(project=PROJECT_ID)


def bq_find_candidate_enquiries(keyword: str, limit: int = 25) -> Dict[str, Any]:
    """
    Keyword retrieval over enquiry_summary and request_details in tbl_sample_enquiry_data.
    Returns rows for the LLM to select from.
    """
    sql = f"""
    SELECT
      case_id,
      product,
      enquiry_summary,
      data_plan,
      opportunity_category,
      request_details
    FROM `{PROJECT_ID}.{DATASET}.{TABLE}`
    WHERE
      LOWER(enquiry_summary) LIKE CONCAT('%', LOWER(@kw), '%')
      OR LOWER(request_details) LIKE CONCAT('%', LOWER(@kw), '%')
      OR LOWER(product) LIKE CONCAT('%', LOWER(@kw), '%')
    LIMIT @limit
    """
    job = bq.query(
        sql,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("kw", "STRING", keyword),
                bigquery.ScalarQueryParameter("limit", "INT64", limit),
            ]
        ),
    )
    rows = [dict(r) for r in job.result()]
    return {"rows": rows}


def normalize_plan_tier(plan: str) -> str:
    """
    Map plan string to tier: Bronze/Silver/Gold/UNKNOWN.
    """
    if not plan:
        return "UNKNOWN"
    p = str(plan).strip().lower()
    if p == "bronze":
        return "Bronze"
    if p == "silver":
        return "Silver"
    if p == "gold":
        return "Gold"
    return "UNKNOWN"


report_identifier_agent = LlmAgent(
    name="report_identifier",
    model=MODEL,
    description=(
        "Identifies the requested product/report from the sample enquiry table and "
        "evaluates whether the user's plan tier can access it."
    ),
    instruction=REPORT_IDENTIFIER_PROMPT,
    tools=[bq_find_candidate_enquiries, normalize_plan_tier],
    output_key="report_identifier_output",
)
