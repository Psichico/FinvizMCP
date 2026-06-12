"""Generate the narrative portfolio-impact analysis with the free Gemini API."""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_INSTRUCTION = (
    "You are a concise equity markets analyst writing a pre-market brief for a "
    "retail investor. You are given structured pre-market quote data and news "
    "headlines for the user's watchlist plus general market news. Write a tight, "
    "skimmable brief. Be specific and reference the actual numbers and headlines "
    "provided. Do NOT invent data you were not given. Do NOT give buy/sell "
    "recommendations or personalized financial advice; describe what is happening "
    "and why it may matter for the listed names. End with a one-line 'Watch today' "
    "note. Keep it under ~350 words. Output plain text with short paragraphs and "
    "simple dashes for bullets (no markdown headers)."
)


def generate_analysis(
    quotes: Dict[str, Dict[str, Any]],
    ticker_news: Dict[str, List[Dict[str, Any]]],
    market_news: List[Dict[str, Any]],
    api_key: str,
    model: str = DEFAULT_MODEL,
) -> str:
    """Return Gemini's narrative analysis, or '' if unavailable."""
    if not api_key:
        logger.info("No GEMINI_API_KEY set; skipping AI analysis.")
        return ""
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        logger.warning("google-genai not installed; skipping AI analysis.")
        return ""

    payload = {
        "watchlist_quotes": quotes,
        "watchlist_news": _trim_news(ticker_news),
        "market_news": [n.get("title") for n in market_news],
    }
    prompt = (
        "Here is today's pre-market data as JSON. Numbers like change_pct are "
        "percent change vs previous close (pre-market for liquid names at run "
        "time). Write the brief.\n\n```json\n"
        + json.dumps(payload, default=str, indent=2)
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
            ),
        )
        return (resp.text or "").strip()
    except Exception as exc:  # noqa: BLE001 - never let analysis break the email
        logger.warning("Gemini analysis failed: %s", exc)
        return ""


def _trim_news(ticker_news: Dict[str, List[Dict[str, Any]]]) -> Dict[str, List[str]]:
    return {
        t: [n.get("title", "") for n in items]
        for t, items in ticker_news.items()
        if items
    }
