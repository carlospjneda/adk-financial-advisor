# Copyright 2025 Google LLC
# Licensed under the Apache License, Version 2.0

from google.adk.agents import LlmAgent
from . import prompt

MODEL = "gemini-2.5-pro"

recommendation_analyst_agent = LlmAgent(
    name="recommendation_analyst",
    model=MODEL,
    description=(
        "Final responder. Uses Step 3 output to either fulfill the request or provide an upsell message."
    ),
    instruction=prompt.RECOMMENDATION_ANALYST_PROMPT,
    output_key="recommendation_analyst_output",
)
