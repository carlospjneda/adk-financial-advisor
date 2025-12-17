# Copyright 2025 Google LLC
# Licensed under the Apache License, Version 2.0

import re
import json
from google.cloud import bigquery

# If your ADK sample uses Agent like this, keep it.
# If your project imports Agent from a different place, adjust the import.
from google.adk.agents import LlmAgent


# --- CONFIG ---
PROJECT_ID = "ccibt-hack25ww7-754"
DATASET_ID = "report_plans_ds"
TABLE_ID = "tbl_user_plan_mapping"

bq_client = bigquery.Client(project=PROJECT_ID)

USER_LOOKUP_PROMPT = """You are a User Lookup agent.
Your job is to extract the Account Name (company_id) from the intake text and look up
(company_id, user_id, plan) from BigQuery.

Return JSON only (a Python dict), with:
- found (bool)
- company_id
- user_id
- plan
- restricted ("Y" or "N")
- inquiry (the extracted inquiry text)
- error (string or None)
"""

def query_bigquery_data(sql_query: str) -> str:
    """
    Executes a SQL query against BigQuery.
    ALWAYS returns JSON (string).
    """
    try:
        clean_query = sql_query.replace("```sql", "").replace("```", "").strip()
        print("[user_lookup SQL]", clean_query)
        query_job = bq_client.query(clean_query)
        results = query_job.result()
        return json.dumps([dict(row) for row in results])
    except Exception as e:
        return json.dumps({"error": str(e)})

def user_lookup_from_intake(intake_text: str) -> dict:
    """
    intake_text example:
      "Account Name: LUMN-5577 , Inquiry : ..."

    Returns mapping + restricted flag + includes the original inquiry.
    """
    company_match = re.search(r"Account Name:\s*([A-Z0-9\-]+)", intake_text, re.IGNORECASE)
    inquiry_match = re.search(r"Inquiry\s*:\s*(.*)$", intake_text, re.IGNORECASE | re.DOTALL)

    company_id = company_match.group(1).strip() if company_match else None
    inquiry = inquiry_match.group(1).strip() if inquiry_match else ""

    if not company_id:
        return {
            "found": False,
            "error": "Missing Account Name in intake",
            "company_id": None,
            "user_id": None,
            "plan": None,
            "restricted": None,
            "inquiry": inquiry,
        }

    sql = f"""
    SELECT company_id, user_id, plan
    FROM `{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}`
    WHERE company_id = '{company_id}'
    LIMIT 1
    """

    raw = query_bigquery_data(sql)

    rows = []
    error = None
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed.get("error"):
            error = parsed.get("error")
        elif isinstance(parsed, list):
            rows = parsed
    except Exception as e:
        error = f"Failed to parse BigQuery response: {e}"

    if not rows:
        return {
            "found": False,
            "error": error,
            "company_id": company_id,
            "user_id": None,
            "plan": None,
            "restricted": None,
            "inquiry": inquiry,
        }

    row = rows[0]
    plan = row.get("plan")
    restricted = "N" if str(plan).strip().lower() in {"bronze", "silver", "gold"} else "Y"

    return {
        "found": True,
        "error": None,
        "company_id": row.get("company_id"),
        "user_id": row.get("user_id"),
        "plan": plan,
        "restricted": restricted,
        "inquiry": inquiry,
    }

# ✅ THIS is what your main app is trying to import:
user_lookup_agent = LlmAgent(
    name="user_lookup_agent",
    model="gemini-2.5-pro",
    instruction=USER_LOOKUP_PROMPT,
    tools=[user_lookup_from_intake],
)