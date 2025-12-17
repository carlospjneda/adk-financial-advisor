import json
import re
import uuid
import asyncio

from financial_advisor.sub_agents.user_lookup_agent.agent import user_lookup_from_intake
from financial_advisor.sub_agents.product_lookup_agent.agent import product_lookup_agent
from financial_advisor.sub_agents.report_identifier.agent import report_identifier_agent
from financial_advisor.sub_agents.recommendation_analyst.agent import recommendation_analyst_agent

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


def _strip_fences(s: str) -> str:
    """Remove ``` / ```json fences if present."""
    if not isinstance(s, str):
        return s
    t = s.strip()
    t = re.sub(r"^\s*```(?:json)?\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*```\s*$", "", t)
    return t.strip()


def _get_state_json(last_event, key: str) -> dict:
    """Pull JSON from event.actions.state_delta[key] and parse it."""
    if not last_event or not last_event.actions or not last_event.actions.state_delta:
        raise RuntimeError(f"Missing state_delta; cannot read {key}")

    raw = last_event.actions.state_delta.get(key, "")
    clean = _strip_fences(raw)

    if not clean:
        raise RuntimeError(f"{key} was empty")

    try:
        return json.loads(clean)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse {key} as JSON. Raw:\n{clean}\n\nError: {e}")


def _run_agent(session_service, user_id: str, session_id: str, agent, msg_text: str):
    """Run an ADK agent with a single user message; return last_event."""
    runner = Runner(app_name="agents", agent=agent, session_service=session_service)
    new_message = types.Content(role="user", parts=[types.Part(text=msg_text)])

    last_event = None
    for event in runner.run(user_id=user_id, session_id=session_id, new_message=new_message):
        last_event = event

    return last_event


def main():
    # STEP 1 (pure python)
    intake = "Account Name: NOVA-7788 , Inquiry : I want the June 2025 statement in CSV"
    user_context = user_lookup_from_intake(intake)

    print("STEP 1 output:")
    print(json.dumps(user_context, indent=2))

    # session
    session_service = InMemorySessionService()
    user_id = "devstar"
    session_id = f"pipeline-smoke-{uuid.uuid4()}"
    asyncio.run(session_service.create_session(app_name="agents", user_id=user_id, session_id=session_id))

    # -----------------------
    # STEP 2 (product lookup)
    # -----------------------
    msg2 = "user_context=" + json.dumps(user_context)
    print("\nSTEP 2 input message:")
    print(msg2)

    last_event2 = _run_agent(session_service, user_id, session_id, product_lookup_agent, msg2)
    print("\nSTEP 2 last event (raw):")
    print(last_event2)

    product_lookup = _get_state_json(last_event2, "product_lookup_output")
    print("\nSTEP 2 cleaned JSON:")
    print(json.dumps(product_lookup, indent=2))

    # ------------------------
    # STEP 3 (report identify)
    # ------------------------
    msg3 = (
        "user_context=" + json.dumps(user_context) + "\n" +
        "product_lookup=" + json.dumps(product_lookup)
    )
    print("\nSTEP 3 input message:")
    print(msg3)

    last_event3 = _run_agent(session_service, user_id, session_id, report_identifier_agent, msg3)
    print("\nSTEP 3 last event (raw):")
    print(last_event3)

    report_identifier = _get_state_json(last_event3, "report_identifier_output")
    print("\nSTEP 3 cleaned JSON:")
    print(json.dumps(report_identifier, indent=2))

    # ------------------------
    # GATE (do we run step 4?)
    # ------------------------
    should_upsell = bool(report_identifier.get("should_upsell", False))

    if not should_upsell:
        req = report_identifier.get("request_details") or report_identifier.get("product") or "your requested report"
        print("\nGATE RESULT: NO UPSELL — pipeline ends after Step 3.")
        print(f'USER MESSAGE: "You\'re all set — here is your report: {req}."')
        return

    print("\nGATE RESULT: UPSELL ALLOWED — continuing to Step 4...")

    # ------------------------
    # STEP 4 (recommendation)
    # ------------------------
    # IMPORTANT: do NOT rely on ADK instruction template injection.
    # Pass everything explicitly in the message.
    msg4 = (
        "user_context=" + json.dumps(user_context) + "\n" +
        "product_lookup=" + json.dumps(product_lookup) + "\n" +
        "report_identifier=" + json.dumps(report_identifier)
    )

    print("\nSTEP 4 input message:")
    print(msg4)

    last_event4 = _run_agent(session_service, user_id, session_id, recommendation_analyst_agent, msg4)
    print("\nSTEP 4 last event (raw):")
    print(last_event4)

    if last_event4 and last_event4.actions and last_event4.actions.state_delta:
        out = last_event4.actions.state_delta.get("recommendation_analyst_output")
        if out:
            print("\nSTEP 4 output (state_delta.recommendation_analyst_output):")
            print(_strip_fences(out))
        else:
            print("\nSTEP 4 output: (no recommendation_analyst_output key in state_delta)")
    else:
        print("\nSTEP 4 output: (no event/actions/state_delta)")


if __name__ == "__main__":
    main()
