"""Fetch and parse the watchlist from GitHub (or any raw URL)."""
from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from typing import List, Optional

import requests

logger = logging.getLogger(__name__)

DEFAULT_WATCHLIST_URL = (
    "https://raw.githubusercontent.com/Psichico/FinvizMCP/main/watchlist.csv"
)


@dataclass
class Holding:
    ticker: str
    shares: Optional[float] = None
    note: str = ""


def fetch_watchlist(url: str = DEFAULT_WATCHLIST_URL, timeout: int = 20) -> List[Holding]:
    """Download the watchlist CSV and parse it into Holdings.

    The CSV may have a header row (ticker,shares,note). Lines starting with '#'
    and blank lines are ignored. Only the ticker column is required.
    """
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return parse_watchlist(resp.text)


def parse_watchlist(text: str) -> List[Holding]:
    holdings: List[Holding] = []
    seen = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Skip a header row if present.
        first = line.split(",")[0].strip().lower()
        if first in {"ticker", "symbol"}:
            continue
        row = next(csv.reader([line]))
        ticker = row[0].strip().upper()
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        shares = None
        if len(row) > 1 and row[1].strip():
            try:
                shares = float(row[1].strip().replace(",", ""))
            except ValueError:
                shares = None
        note = row[2].strip() if len(row) > 2 else ""
        holdings.append(Holding(ticker=ticker, shares=shares, note=note))
    logger.info("Parsed %d holdings from watchlist", len(holdings))
    return holdings
