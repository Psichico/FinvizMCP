"""Pull premarket quote data and news for the watchlist via the repo's Finviz client."""
from __future__ import annotations

import logging
from typing import Any, Dict, List

from src.finviz_client.base import FinvizClient
from src.finviz_client.news import FinvizNewsClient

logger = logging.getLogger(__name__)


def _num(value: Any) -> Any:
    """Best-effort numeric coercion; returns None if not parseable."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    s = str(value).strip().replace("%", "").replace(",", "")
    if s in ("", "-", "N/A", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def get_quotes(tickers: List[str], api_key: str) -> Dict[str, Dict[str, Any]]:
    """Return a dict keyed by ticker with the fields we care about for the brief.

    Run near US premarket (e.g. 6am PT / 9am ET), Finviz's `change`/`price`
    reflect the latest premarket print for liquid names.
    """
    client = FinvizClient(api_key=api_key)
    rows = client.get_multiple_stocks_fundamentals([t.upper() for t in tickers])
    quotes: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        t = (r.get("ticker") or "").upper()
        if not t:
            continue
        quotes[t] = {
            "ticker": t,
            "company": r.get("company"),
            "sector": r.get("sector"),
            "industry": r.get("industry"),
            "price": _num(r.get("price")),
            "change_pct": _num(r.get("change")),
            "prev_close": _num(r.get("prev_close")),
            "open": _num(r.get("open")),
            "gap": _num(r.get("gap")),
            "change_from_open": _num(r.get("change_from_open")),
            "volume": _num(r.get("volume")),
            "relative_volume": _num(r.get("relative_volume")),
            "avg_volume": _num(r.get("average_volume")),
            "target_price": _num(r.get("target_price")),
            "after_hours_change": _num(r.get("after_hours_change")),
            "perf_week": _num(r.get("performance_week")),
            "perf_month": _num(r.get("performance_month")),
            "perf_ytd": _num(r.get("performance_ytd")),
        }
    # Preserve any tickers Finviz didn't return so they're visible in the brief.
    for t in tickers:
        quotes.setdefault(t.upper(), {"ticker": t.upper(), "missing": True})
    return quotes


# Header-bar macro proxies: label -> ETF/proxy ticker Finviz returns.
MACRO_PROXIES = [
    ("S&P 500", "SPY"),
    ("Nasdaq 100", "QQQ"),
    ("Brent (BNO)", "BNO"),
    ("Gold (GLD)", "GLD"),
    ("VIX (VIXY)", "VIXY"),
]


def get_macro_snapshot(api_key: str) -> List[Dict[str, Any]]:
    """Return the header-bar quotes for the macro proxies (label, price, change_pct)."""
    client = FinvizClient(api_key=api_key)
    tickers = [t for _, t in MACRO_PROXIES]
    rows = {(r.get("ticker") or "").upper(): r for r in
            client.get_multiple_stocks_fundamentals(tickers)}
    out: List[Dict[str, Any]] = []
    for label, t in MACRO_PROXIES:
        r = rows.get(t.upper(), {})
        out.append({
            "label": label,
            "ticker": t,
            "price": _num(r.get("price")),
            "change_pct": _num(r.get("change")),
        })
    return out


def get_ticker_news(tickers: List[str], api_key: str, days_back: int = 1,
                    per_ticker: int = 3) -> Dict[str, List[Dict[str, Any]]]:
    """Return recent news headlines per ticker."""
    # Finviz's multi-ticker news export tags every headline with the combined
    # ticker string, so attribution is lost. Fetch per ticker for correctness.
    client = FinvizNewsClient(api_key=api_key)
    out: Dict[str, List[Dict[str, Any]]] = {}
    for ticker in tickers:
        t = ticker.upper()
        out[t] = []
        try:
            items = client.get_stock_news(t, days_back=days_back, news_type="all")
        except Exception as exc:  # noqa: BLE001 - news is best-effort, per ticker
            logger.warning("News fetch failed for %s: %s", t, exc)
            continue
        for n in items[:per_ticker]:
            out[t].append({
                "title": getattr(n, "title", ""),
                "source": getattr(n, "source", ""),
                "date": getattr(n, "date", None),
                "url": getattr(n, "url", ""),
                "category": getattr(n, "category", ""),
            })
    return out


def get_market_news(api_key: str, days_back: int = 1, max_items: int = 8) -> List[Dict[str, Any]]:
    client = FinvizNewsClient(api_key=api_key)
    try:
        items = client.get_market_news(days_back=days_back, max_items=max_items)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Market news fetch failed: %s", exc)
        return []
    return [{
        "title": getattr(n, "title", ""),
        "source": getattr(n, "source", ""),
        "date": getattr(n, "date", None),
        "url": getattr(n, "url", ""),
        "category": getattr(n, "category", ""),
    } for n in items[:max_items]]
