"""Local test runner. Loads .env and builds+sends one brief immediately.

Usage:
    python run_local.py            # respects weekend skip
    python run_local.py --force    # send even on weekends
    python run_local.py --no-send  # build only, write preview to _preview.html
"""
from __future__ import annotations

import sys

from dotenv import load_dotenv

load_dotenv()

import brief  # noqa: E402  (after load_dotenv)


def main() -> None:
    force = "--force" in sys.argv
    if "--no-send" in sys.argv:
        import os
        from datetime import datetime
        from zoneinfo import ZoneInfo

        import finviz_data
        from watchlist import DEFAULT_WATCHLIST_URL, fetch_watchlist

        key = os.environ.get("FINVIZ_API_KEY", "")
        holdings = fetch_watchlist(os.environ.get("WATCHLIST_URL", DEFAULT_WATCHLIST_URL))
        tickers = [h.ticker for h in holdings]
        quotes = finviz_data.get_quotes(tickers, key)
        tnews = finviz_data.get_ticker_news(tickers, key, days_back=1)
        mnews = finviz_data.get_market_news(key, days_back=1, max_items=8)
        import gemini
        analysis = gemini.generate_analysis(quotes, tnews, mnews, os.environ.get("GEMINI_API_KEY", ""))
        now = datetime.now(ZoneInfo("America/Los_Angeles"))
        html = brief._render_html(now.strftime("%A, %B %d, %Y"), now, holdings, quotes, tnews, mnews, analysis)
        with open("_preview.html", "w", encoding="utf-8") as fh:
            fh.write(html)
        print("Wrote _preview.html (analysis present:", bool(analysis), ")")
        return

    result = brief.build_and_send(force=force)
    print("Result:", result)


if __name__ == "__main__":
    main()
