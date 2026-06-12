"""Generate the four-section newsletter content with Gemini (returns structured JSON).

Gemini writes ONLY the analysis/prose. Hard facts (calendar numbers, macro quotes)
are rendered from Finviz data in brief.py, so the LLM cannot corrupt them.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_INSTRUCTION = (
    "You are a markets strategist writing a weekly pre-market newsletter for a retail "
    "investor. You are given this week's REAL US economic calendar (with actual/prior/"
    "forecast numbers), a macro snapshot, top market news, and the user's watchlist. "
    "Write concise, specific, honest analysis. Reference the real numbers you are given; "
    "never invent calendar figures. You MAY draw on your knowledge of history for the "
    "'what happened last time' parallels, but only cite parallels you are reasonably "
    "confident about, and keep them directional. Do not give reckless or guaranteed-"
    "return advice; portfolio guidance should be balanced and risk-aware. "
    "Return ONLY valid JSON matching the requested schema."
)

SCHEMA_HINT = """\
Return JSON with exactly these keys:
{
  "headline": "<=12-word punchy headline summarizing the week's setup",
  "event_notes": { "<event id>": "one sentence on why this event matters" },
  "section2": [   // top 3 highest-impact events
     {"event": "<event name>",
      "hot": "If it comes in HOT (above consensus): which sectors/indices fall, by how much historically, who benefits.",
      "cool": "If it comes in COOL (below consensus): which sectors rally, Fed implications, bond-market reaction."}
  ],
  "section3": [ "2-3 dated historical parallels, each with a specific date, % move, and tickers/indices" ],
  "section4": {
     "trim": ["specific things to consider trimming - name sectors or ETF types"],
     "add":  ["specific things to consider adding - name sectors, ETFs, or stocks"],
     "watch": "the single key thing to watch this week before acting"
  }
}
Provide event_notes for every event id given. Keep each string tight."""


def generate_newsletter(context: Dict[str, Any], api_key: str,
                        model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    """Return the structured content dict, or {} if Gemini is unavailable."""
    if not api_key:
        logger.info("No GEMINI_API_KEY; rendering data-only newsletter.")
        return {}
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        logger.warning("google-genai not installed; data-only newsletter.")
        return {}

    prompt = (
        SCHEMA_HINT
        + "\n\nHere is today's context as JSON:\n```json\n"
        + json.dumps(context, default=str, indent=2)
        + "\n```"
    )
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.4,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(resp.text or "{}")
        if not isinstance(data, dict):
            return {}
        return data
    except Exception as exc:  # noqa: BLE001 - never let analysis break the email
        logger.warning("Gemini newsletter generation failed: %s", exc)
        return {}
