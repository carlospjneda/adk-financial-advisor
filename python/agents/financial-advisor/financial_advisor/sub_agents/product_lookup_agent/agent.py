# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""product_lookup_agent for finding information using BigQuery"""

import json
import re
from google.cloud import bigquery
from google.adk import Agent

from . import prompt

# --- 1. CONFIGURATION ---
MODEL = "gemini-2.5-pro"
PROJECT_ID = "ccibt-hack25ww7-754"
DATASET_ID = "report_plans_ds"

# Two tables this agent may query (based on restricted flag)
TABLE_ID_XREF = "tbl_plan_report_xref"
TABLE_ID_REPORT_PLANS = "tbl_report_plans"

# Initialize Client once
bq_client = bigquery.Client(project=PROJECT_ID)

# --- 2. HELPER FUNCTIONS (Schema & Tool) ---

def get_table_schema_string(project: str, dataset: str, table_name: str) -> str:
    """Fetches schema to teach the Agent about the table structure."""
    try:
        table_ref = f"{project}.{dataset}.{table_name}"
        table = bq_client.get_table(table_ref)
        schema_lines = []
        for field in table.schema:
            desc = f": {field.description}" if field.description else ""
            schema_lines.append(f"- {field.name} ({field.field_type}){desc}")
        return "\n".join(schema_lines)
    except Exception as e:
        return f"Error fetching schema: {e}"


def query_bigquery_data(sql_query: str) -> str:
    """
    Executes a SQL query against BigQuery.
    Tool used by the agent to retrieve data.
    ALWAYS returns valid JSON.
    """
    try:
        clean_query = sql_query.replace("```sql", "").replace("```", "").strip()
        print("[product_lookup_agent SQL]", clean_query)
        query_job = bq_client.query(clean_query)
        results = query_job.result()
        return json.dumps([dict(row) for row in results])
    except Exception as e:
        return json.dumps({"error": str(e)})


def clean_product_lookup_output(raw: str) -> str:
    """
    Localized sanitizer for Step 2 output.

    - Strips ``` / ```json fences if the LLM adds them.
    - Ensures the result is strict JSON (parseable).
    - Returns a JSON string (no markdown).

    Use this immediately after reading product_lookup_output from state.
    """
    if raw is None:
        return "{}"

    s = raw.strip()

    # Remove opening ``` or ```json
    s = re.sub(r"^\s*```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    # Remove trailing ```
    s = re.sub(r"\s*```\s*$", "", s)

    s = s.strip()

    # Validate strict JSON
    json.loads(s)
    return s

# --- 3. PROMPT CONSTRUCTION ---

schema_xref = get_table_schema_string(PROJECT_ID, DATASET_ID, TABLE_ID_XREF)
schema_report_plans = get_table_schema_string(PROJECT_ID, DATASET_ID, TABLE_ID_REPORT_PLANS)

ENHANCED_PROMPT = f"""
{prompt.PRODUCT_LOOKUP_PROMPT}

### DATABASE ACCESS
You have access to TWO BigQuery tables:

1) Plan/Report XREF:
{PROJECT_ID}.{DATASET_ID}.{TABLE_ID_XREF}

Schema:
{schema_xref}

2) Report Plans Matrix:
{PROJECT_ID}.{DATASET_ID}.{TABLE_ID_REPORT_PLANS}

Schema:
{schema_report_plans}

### HARD RULES
- Output MUST be raw JSON only (no markdown, no ``` fences).
- Call query_bigquery_data exactly once.
- Always include LIMIT 50 or less.
- Use Google Standard SQL only.
- Only query columns that exist in the schemas above.

### REQUIRED LOGIC
You will receive user_context JSON with keys including:
- plan (string)
- restricted ("Y" or "N")

IF restricted == "Y":
- Treat user_context.plan as a subscription Feature name.
- Query tbl_report_plans where:
  Category = "Product-specific subscriptions"
  AND Feature matches user_context.plan (case-insensitive).
- Return the matched row so downstream agents can see the tier inclusion values.

IF restricted == "N":
- Query tbl_plan_report_xref where plan = user_context.plan.
- Return coverage rows including report_name and status.
"""

# --- 4. AGENT DEFINITION ---

product_lookup_agent = Agent(
    model=MODEL,
    name="product_lookup_agent",
    instruction=ENHANCED_PROMPT,
    output_key="product_lookup_output",
    tools=[query_bigquery_data],
)
