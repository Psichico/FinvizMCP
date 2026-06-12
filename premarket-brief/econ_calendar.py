"""Fetch and parse the US economic calendar from Finviz (real prior/forecast data)."""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

CAL_URL = "https://finviz.com/calendar.ashx"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
_OBJ_RE = re.compile(r'\{"calendarId":.*?"nonEmptinessScore":\d+\}')
IMPORTANCE = {3: "High", 2: "Medium", 1: "Low"}


def fetch_economic_calendar(api_key: str = "", timeout: int = 25) -> List[Dict[str, Any]]:
    """Return this week's US economic events parsed from Finviz.

    Each event: {date (ISO), day, time, event, category, importance (High/Medium/Low),
    importance_rank (1-3), period, previous, forecast, actual}.
    """
    params = {"auth": api_key} if api_key else None
    resp = requests.get(CAL_URL, headers={"User-Agent": UA}, params=params,
                        timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    events = _parse(resp.text)
    return _filter_this_week(events)


def _parse(html: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for raw in _OBJ_RE.findall(html):
        try:
            e = json.loads(raw)
        except json.JSONDecodeError:
            continue
        date_str = e.get("date") or ""
        try:
            dt = datetime.fromisoformat(date_str)
        except ValueError:
            continue
        forecast = e.get("forecast") or e.get("teforecast")
        out.append({
            "dt": dt,
            "date": dt.strftime("%Y-%m-%d"),
            "day": dt.strftime("%a"),
            "time": dt.strftime("%I:%M %p").lstrip("0"),
            "event": (e.get("event") or "").strip(),
            "category": e.get("category") or "",
            "importance_rank": int(e.get("importance") or 1),
            "importance": IMPORTANCE.get(int(e.get("importance") or 1), "Low"),
            "period": e.get("reference"),
            "previous": e.get("previous"),
            "forecast": forecast,
            "actual": e.get("actual"),
        })
    return out


def _filter_this_week(events: List[Dict[str, Any]],
                      now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Keep events in the current Mon–Sun week, sorted by datetime."""
    now = now or datetime.now()
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=7)
    wk = [e for e in events if monday <= e["dt"] < sunday]
    wk.sort(key=lambda e: e["dt"])
    return wk


def select_key_events(events: List[Dict[str, Any]], max_low: int = 0) -> List[Dict[str, Any]]:
    """High + Medium events in full; optionally a few Low ones. Drops auction noise."""
    key = [e for e in events if e["importance_rank"] >= 2]
    if max_low:
        lows = [e for e in events if e["importance_rank"] == 1][:max_low]
        key = sorted(key + lows, key=lambda e: e["dt"])
    return key
