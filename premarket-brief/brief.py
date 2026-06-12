"""Build and send the weekly pre-market newsletter (4 sections, email-compliant HTML).

See EMAIL_FORMAT.md for the spec. Facts are rendered from Finviz data here; Gemini
supplies only the written analysis.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from html import escape
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import econ_calendar
import finviz_data
import gemini
from emailer import send_email
from watchlist import DEFAULT_WATCHLIST_URL, Holding, fetch_watchlist

logger = logging.getLogger(__name__)
PACIFIC = ZoneInfo("America/Los_Angeles")

# Palette (see EMAIL_FORMAT.md)
TEXT = "#1a1a1a"
LABEL = "#555555"
TINT = "#f4f4f2"
TRIM_BG, TRIM_TX = "#fce8e6", "#b71c1c"
ADD_BG, ADD_TX = "#e8f5e9", "#1b5e20"
ACCENT = "#d35400"
FONT = "font-family:Arial,Helvetica,sans-serif;"

IMPACT_STYLE = {
    "High": f"background:{TRIM_BG};color:{TRIM_TX};",
    "Medium": f"background:#fdecdc;color:{ACCENT};",
    "Low": f"background:{TINT};color:{LABEL};",
}


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def build_and_send(force: bool = False) -> Dict[str, Any]:
    now_pt = datetime.now(PACIFIC)
    if not force and now_pt.weekday() >= 5:
        logger.info("Weekend (%s) — skipping.", now_pt.strftime("%A"))
        return {"status": "skipped", "reason": "weekend", "date": now_pt.isoformat()}

    finviz_key = os.environ.get("FINVIZ_API_KEY", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    watchlist_url = os.environ.get("WATCHLIST_URL", DEFAULT_WATCHLIST_URL)

    holdings: List[Holding] = fetch_watchlist(watchlist_url)
    tickers = [h.ticker for h in holdings]

    macro = finviz_data.get_macro_snapshot(finviz_key)
    try:
        all_events = econ_calendar.fetch_economic_calendar(finviz_key)
    except Exception as exc:  # noqa: BLE001 - calendar is best-effort
        logger.warning("Economic calendar fetch failed: %s", exc)
        all_events = []
    key_events = econ_calendar.select_key_events(all_events)
    low_count = len([e for e in all_events if e["importance_rank"] == 1])

    market_news = finviz_data.get_market_news(finviz_key, days_back=2, max_items=8)
    quotes = finviz_data.get_quotes(tickers, finviz_key) if tickers else {}
    ticker_news = finviz_data.get_ticker_news(tickers, finviz_key, days_back=2) if tickers else {}

    # Assign ids so Gemini can annotate events without touching the facts.
    for i, e in enumerate(key_events):
        e["id"] = f"e{i}"
    context = {
        "today": now_pt.strftime("%A, %B %d, %Y"),
        "macro": macro,
        "key_events": [
            {"id": e["id"], "date": e["date"], "day": e["day"], "event": e["event"],
             "importance": e["importance"], "period": e["period"],
             "previous": e["previous"], "forecast": e["forecast"], "actual": e["actual"]}
            for e in key_events
        ],
        "top_market_news": [n["title"] for n in market_news],
        "watchlist": {t: {"price": quotes.get(t, {}).get("price"),
                          "change_pct": quotes.get(t, {}).get("change_pct")} for t in tickers},
        "watchlist_news": {t: [n["title"] for n in ticker_news.get(t, [])] for t in tickers},
    }
    content = gemini.generate_newsletter(context, gemini_key)

    date_str = now_pt.strftime("%A, %B %d, %Y")
    headline = (content.get("headline") or "Your week ahead in markets").strip()
    subject = f"Pre-market Brief — week of {_week_label(now_pt)} — {headline}"
    html_body = _render_html(date_str, headline, macro, key_events, low_count,
                             market_news, content, holdings, quotes)
    text_body = _render_text(date_str, headline, macro, key_events, market_news, content)

    send_email(subject, text_body, html_body)
    return {"status": "sent", "date": now_pt.isoformat(), "events": len(key_events),
            "tickers": tickers, "analysis": bool(content)}


def _week_label(now: datetime) -> str:
    monday = now - timedelta(days=now.weekday())
    return f"{monday.strftime('%b')} {monday.day}"


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def _pct(v: Optional[float]) -> str:
    return "—" if v is None else f"{v:+.2f}%"


def _price(v: Optional[float]) -> str:
    return "—" if v is None else f"{v:,.2f}"


def _chg_color(v: Optional[float]) -> str:
    if v is None:
        return LABEL
    return ADD_TX if v >= 0 else TRIM_TX


def _val(v: Any) -> str:
    return "—" if v in (None, "", "None") else escape(str(v))


# --------------------------------------------------------------------------- #
# HTML rendering (table-based, all inline styles)
# --------------------------------------------------------------------------- #
def _section_label(text: str) -> str:
    return (f'<tr><td style="{FONT}color:{LABEL};font-size:12px;letter-spacing:1px;'
            f'text-transform:uppercase;padding:22px 24px 2px 24px;">{escape(text)}</td></tr>')


def _h2(text: str) -> str:
    return (f'<tr><td style="{FONT}color:{TEXT};padding:0 24px 8px 24px;">'
            f'<h2 style="{FONT}color:{TEXT} !important;font-size:21px;margin:0;font-weight:bold;">'
            f'{escape(text)}</h2></td></tr>')


def _macro_bar(macro: List[Dict[str, Any]]) -> str:
    cells = ""
    for m in macro:
        cells += (
            f'<td align="left" width="20%" valign="top" style="{FONT}background:{TINT};'
            f'padding:10px 8px;border:1px solid #ffffff;">'
            f'<div style="{FONT}color:{LABEL};font-size:12px;">{escape(m["label"])}</div>'
            f'<div style="{FONT}color:{TEXT};font-size:16px;font-weight:bold;">{_price(m.get("price"))}</div>'
            f'<div style="{FONT}color:{_chg_color(m.get("change_pct"))};font-size:14px;">{_pct(m.get("change_pct"))}</div>'
            f'</td>'
        )
    return (f'<tr><td style="padding:14px 24px 0 24px;"><table role="presentation" width="100%" '
            f'cellpadding="0" cellspacing="0" border="0"><tr>{cells}</tr></table></td></tr>')


def _events_section(key_events: List[Dict[str, Any]], low_count: int,
                    notes: Dict[str, str]) -> str:
    if not key_events:
        body = (f'<tr><td style="{FONT}color:{LABEL};font-size:16px;padding:0 24px 8px;">'
                f'No high- or medium-impact US events on the calendar this week.</td></tr>')
        return _section_label("Section 1") + _h2("This Week's Events") + body
    rows = ""
    for e in key_events:
        badge = (f'<span style="{FONT}{IMPACT_STYLE.get(e["importance"], IMPACT_STYLE["Low"])}'
                 f'font-size:12px;font-weight:bold;padding:2px 8px;border-radius:3px;">'
                 f'{escape(e["importance"])}</span>')
        why = notes.get(e.get("id", ""), "")
        meta = (f'Prior: <b style="color:{TEXT}">{_val(e.get("previous"))}</b>'
                f'&nbsp;&nbsp;Forecast: <b style="color:{TEXT}">{_val(e.get("forecast"))}</b>')
        if e.get("actual") not in (None, "", "None"):
            meta += f'&nbsp;&nbsp;Actual: <b style="color:{TEXT}">{_val(e.get("actual"))}</b>'
        rows += (
            f'<tr><td style="padding:0 24px 12px 24px;">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="background:#ffffff;border:1px solid #ececec;border-radius:4px;">'
            f'<tr><td style="{FONT}padding:12px 14px;">'
            f'<div style="{FONT}color:{LABEL};font-size:13px;">{escape(e["day"])} {escape(e["date"])} · {escape(e["time"])} &nbsp; {badge}</div>'
            f'<div style="{FONT}color:{TEXT};font-size:17px;font-weight:bold;margin:3px 0;">{escape(e["event"])}</div>'
            f'<div style="{FONT}color:{LABEL};font-size:14px;">{meta}</div>'
            + (f'<div style="{FONT}color:{TEXT};font-size:15px;margin-top:5px;">{escape(why)}</div>' if why else "")
            + f'</td></tr></table></td></tr>'
        )
    if low_count:
        rows += (f'<tr><td style="{FONT}color:{LABEL};font-size:13px;padding:0 24px 8px;">'
                 f'+ {low_count} lower-impact items (bill auctions, minor releases) omitted.</td></tr>')
    return _section_label("Section 1") + _h2("This Week's Events") + rows


def _scenarios_section(section2: List[Dict[str, Any]]) -> str:
    if not section2:
        return ""
    blocks = ""
    for s in section2:
        blocks += (
            f'<tr><td style="padding:0 24px 12px 24px;">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="background:{TINT};border-radius:4px;"><tr><td style="{FONT}padding:14px 16px;">'
            f'<div style="{FONT}color:{TEXT};font-size:17px;font-weight:bold;margin-bottom:6px;">{_val(s.get("event"))}</div>'
            f'<div style="{FONT}color:{TEXT};font-size:15px;margin-bottom:6px;">'
            f'<b style="color:{TRIM_TX}">HOT ▲</b> {_val(s.get("hot"))}</div>'
            f'<div style="{FONT}color:{TEXT};font-size:15px;">'
            f'<b style="color:{ADD_TX}">COOL ▼</b> {_val(s.get("cool"))}</div>'
            f'</td></tr></table></td></tr>'
        )
    return _section_label("Section 2") + _h2("How Each Event Moves The Market") + blocks


def _history_section(section3: List[str]) -> str:
    if not section3:
        return ""
    rows = ""
    for h in section3:
        rows += (
            f'<tr><td style="padding:0 24px 10px 24px;">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
            f'<tr><td style="{FONT}color:{TEXT};font-size:15px;padding:8px 14px;'
            f'background:#ffffff;border-left:3px solid {ACCENT};">{_val(h)}</td></tr>'
            f'</table></td></tr>'
        )
    return _section_label("Section 3") + _h2("What Happened Last Time") + rows


def _action_block(title: str, items: List[str], bg: str, tx: str) -> str:
    lis = "".join(
        f'<div style="{FONT}color:{tx};font-size:15px;margin:4px 0;">• {_val(i)}</div>'
        for i in (items or [])
    ) or f'<div style="{FONT}color:{tx};font-size:15px;">—</div>'
    return (
        f'<tr><td style="padding:0 24px 12px 24px;">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'style="background:{bg};border-radius:4px;"><tr><td style="{FONT}padding:14px 16px;">'
        f'<div style="{FONT}color:{tx};font-size:16px;font-weight:bold;margin-bottom:6px;">{escape(title)}</div>'
        f'{lis}</td></tr></table></td></tr>'
    )


def _guidance_section(section4: Dict[str, Any]) -> str:
    if not section4:
        return ""
    trim = _action_block("TRIM", section4.get("trim", []), TRIM_BG, TRIM_TX)
    add = _action_block("ADD", section4.get("add", []), ADD_BG, ADD_TX)
    watch = ""
    if section4.get("watch"):
        watch = (f'<tr><td style="{FONT}color:{TEXT};font-size:15px;padding:2px 24px 8px;">'
                 f'<b style="color:{TEXT}">Watch this week:</b> {_val(section4.get("watch"))}</td></tr>')
    return _section_label("Section 4") + _h2("Portfolio Guidance") + trim + add + watch


def _market_news_section(market_news: List[Dict[str, Any]]) -> str:
    if not market_news:
        return ""
    items = ""
    for n in market_news[:6]:
        items += (f'<div style="{FONT}color:{TEXT};font-size:14px;margin:4px 0;">• {escape(n["title"])} '
                  f'<span style="color:{LABEL};">({escape(n["source"])})</span></div>')
    return (_section_label("Top Market News")
            + f'<tr><td style="padding:0 24px 8px 24px;">{items}</td></tr>')


def _render_html(date_str, headline, macro, key_events, low_count, market_news,
                 content, holdings, quotes) -> str:
    notes = content.get("event_notes", {}) if isinstance(content, dict) else {}
    header = (
        f'<tr><td style="padding:24px 24px 0 24px;">'
        f'<div style="{FONT}color:{TEXT};font-size:13px;letter-spacing:2px;text-transform:uppercase;">Pre-market Brief</div>'
        f'<div style="{FONT}color:{TEXT};font-size:24px;font-weight:bold;line-height:1.25;margin-top:4px;">{escape(headline)}</div>'
        f'<div style="{FONT}color:{LABEL};font-size:14px;margin-top:4px;">{escape(date_str)}</div>'
        f'</td></tr>'
    )
    footer = (
        f'<tr><td style="padding:18px 24px 28px 24px;border-top:1px solid #ececec;">'
        f'<div style="{FONT}color:{LABEL};font-size:12px;line-height:1.5;">'
        f'Data: Finviz Elite (quotes &amp; economic calendar). Analysis: Google Gemini. '
        f'Macro figures use ETF proxies (S&amp;P=SPY, Nasdaq=QQQ, Brent=BNO, Gold=GLD, VIX=VIXY). '
        f'Historical parallels are AI-generated and illustrative. This is not financial advice.'
        f'</div></td></tr>'
    )
    inner = (
        header
        + _macro_bar(macro)
        + _events_section(key_events, low_count, notes)
        + _scenarios_section(content.get("section2", []) if isinstance(content, dict) else [])
        + _history_section(content.get("section3", []) if isinstance(content, dict) else [])
        + _guidance_section(content.get("section4", {}) if isinstance(content, dict) else {})
        + _market_news_section(market_news)
        + footer
    )
    return (
        f'<!doctype html><html><body style="margin:0;padding:0;background:#eeeeee;">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'style="background:#eeeeee;"><tr><td align="center" style="padding:16px 8px;">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'style="max-width:600px;background:#ffffff;border:1px solid #e2e2e2;">'
        f'{inner}'
        f'</table></td></tr></table></body></html>'
    )


# --------------------------------------------------------------------------- #
# Plain-text fallback
# --------------------------------------------------------------------------- #
def _render_text(date_str, headline, macro, key_events, market_news, content) -> str:
    notes = content.get("event_notes", {}) if isinstance(content, dict) else {}
    out = [f"PRE-MARKET BRIEF — {date_str}", headline, "=" * 56, "",
           "MACRO: " + "  ".join(f"{m['label']} {_price(m.get('price'))} {_pct(m.get('change_pct'))}" for m in macro),
           "", "SECTION 1 — THIS WEEK'S EVENTS", "-" * 56]
    for e in key_events:
        out.append(f"{e['day']} {e['date']} [{e['importance']}] {e['event']}")
        out.append(f"   Prior {_val(e.get('previous'))} | Forecast {_val(e.get('forecast'))} | Actual {_val(e.get('actual'))}")
        if notes.get(e.get("id", "")):
            out.append(f"   {notes[e['id']]}")
    s2 = content.get("section2", []) if isinstance(content, dict) else []
    if s2:
        out += ["", "SECTION 2 — HOW EACH EVENT MOVES THE MARKET", "-" * 56]
        for s in s2:
            out += [f"* {s.get('event')}", f"   HOT: {s.get('hot')}", f"   COOL: {s.get('cool')}"]
    s3 = content.get("section3", []) if isinstance(content, dict) else []
    if s3:
        out += ["", "SECTION 3 — WHAT HAPPENED LAST TIME", "-" * 56] + [f"* {h}" for h in s3]
    s4 = content.get("section4", {}) if isinstance(content, dict) else {}
    if s4:
        out += ["", "SECTION 4 — PORTFOLIO GUIDANCE", "-" * 56,
                "TRIM: " + "; ".join(s4.get("trim", []) or ["—"]),
                "ADD:  " + "; ".join(s4.get("add", []) or ["—"]),
                "WATCH: " + str(s4.get("watch", "—"))]
    if market_news:
        out += ["", "TOP MARKET NEWS", "-" * 56] + [f"* {n['title']} ({n['source']})" for n in market_news[:6]]
    out += ["", "Data: Finviz. Analysis: Gemini. Historical parallels illustrative. Not financial advice."]
    return "\n".join(out)
