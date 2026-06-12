"""Build and send the daily pre-market brief."""
from __future__ import annotations

import logging
import os
from datetime import datetime
from html import escape
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import finviz_data
import gemini
from emailer import send_email
from watchlist import DEFAULT_WATCHLIST_URL, Holding, fetch_watchlist

logger = logging.getLogger(__name__)

PACIFIC = ZoneInfo("America/Los_Angeles")


def _fmt_pct(v: Optional[float]) -> str:
    if v is None:
        return "—"
    return f"{v:+.2f}%"


def _fmt_price(v: Optional[float]) -> str:
    return "—" if v is None else f"${v:,.2f}"


def _fmt_vol(v: Optional[float]) -> str:
    if v is None:
        return "—"
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if v >= 1_000:
        return f"{v / 1_000:.0f}K"
    return f"{v:.0f}"


def build_and_send(force: bool = False) -> Dict[str, Any]:
    """Main entry point. Returns a small status dict."""
    now_pt = datetime.now(PACIFIC)
    if not force and now_pt.weekday() >= 5:
        logger.info("Weekend (%s) — skipping.", now_pt.strftime("%A"))
        return {"status": "skipped", "reason": "weekend", "date": now_pt.isoformat()}

    finviz_key = os.environ.get("FINVIZ_API_KEY", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    watchlist_url = os.environ.get("WATCHLIST_URL", DEFAULT_WATCHLIST_URL)

    holdings: List[Holding] = fetch_watchlist(watchlist_url)
    if not holdings:
        raise RuntimeError("Watchlist is empty — nothing to report.")
    tickers = [h.ticker for h in holdings]

    quotes = finviz_data.get_quotes(tickers, finviz_key)
    ticker_news = finviz_data.get_ticker_news(tickers, finviz_key, days_back=1)
    market_news = finviz_data.get_market_news(finviz_key, days_back=1, max_items=8)

    analysis = gemini.generate_analysis(quotes, ticker_news, market_news, gemini_key)

    date_str = now_pt.strftime("%A, %B %d, %Y")
    subject = f"Pre-market brief — {now_pt.strftime('%b %d')} — {_headline_movers(quotes, tickers)}"
    text_body = _render_text(date_str, now_pt, holdings, quotes, ticker_news, market_news, analysis)
    html_body = _render_html(date_str, now_pt, holdings, quotes, ticker_news, market_news, analysis)

    send_email(subject, text_body, html_body)
    return {
        "status": "sent",
        "date": now_pt.isoformat(),
        "tickers": tickers,
        "analysis": bool(analysis),
    }


def _headline_movers(quotes: Dict[str, Dict[str, Any]], tickers: List[str]) -> str:
    moved = [
        (t, quotes[t].get("change_pct"))
        for t in tickers
        if quotes.get(t, {}).get("change_pct") is not None
    ]
    moved.sort(key=lambda x: abs(x[1]), reverse=True)
    top = moved[:2]
    if not top:
        return "watchlist update"
    return ", ".join(f"{t} {_fmt_pct(p)}" for t, p in top)


# --------------------------------------------------------------------------- #
# Plain-text rendering
# --------------------------------------------------------------------------- #
def _render_text(date_str, now_pt, holdings, quotes, ticker_news, market_news, analysis) -> str:
    as_of = now_pt.strftime("%I:%M %p %Z").lstrip("0")
    lines = [f"PRE-MARKET BRIEF — {date_str}",
             f"As of {as_of}",
             "=" * 56, ""]
    if analysis:
        lines += ["ANALYSIS", "-" * 56, analysis, ""]
    lines += ["WATCHLIST (pre-market)", "-" * 56]
    for h in holdings:
        q = quotes.get(h.ticker, {})
        if q.get("missing"):
            lines.append(f"{h.ticker:<6} (no data returned)")
            continue
        lines.append(
            f"{h.ticker:<6} {_fmt_price(q.get('price')):>10}  "
            f"{_fmt_pct(q.get('change_pct')):>8}  vol {_fmt_vol(q.get('volume')):>6}  "
            f"relvol {q.get('relative_volume') if q.get('relative_volume') is not None else '—'}"
        )
        for n in ticker_news.get(h.ticker, [])[:2]:
            lines.append(f"        • {n['title']} ({n['source']})")
    lines += ["", "MARKET NEWS", "-" * 56]
    for n in market_news:
        lines.append(f"• {n['title']} ({n['source']})")
    lines += ["", "Data: Finviz Elite. Analysis: Gemini. Not financial advice."]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# HTML rendering
# --------------------------------------------------------------------------- #
def _color(v: Optional[float]) -> str:
    if v is None:
        return "#666"
    return "#127a3d" if v >= 0 else "#c0392b"


def _render_html(date_str, now_pt, holdings, quotes, ticker_news, market_news, analysis) -> str:
    as_of = now_pt.strftime("%I:%M %p %Z").lstrip("0")
    rows = []
    for h in holdings:
        q = quotes.get(h.ticker, {})
        if q.get("missing"):
            rows.append(
                f"<tr><td style='padding:8px;border-bottom:1px solid #eee'><b>{escape(h.ticker)}</b></td>"
                f"<td colspan='4' style='padding:8px;border-bottom:1px solid #eee;color:#999'>no data returned</td></tr>"
            )
            continue
        news_html = ""
        for n in ticker_news.get(h.ticker, [])[:2]:
            title = escape(n["title"])
            if n.get("url"):
                title = f"<a href='{escape(n['url'])}' style='color:#2c5fb3;text-decoration:none'>{title}</a>"
            news_html += f"<div style='font-size:12px;color:#555;margin-top:2px'>• {title} <span style='color:#999'>({escape(n['source'])})</span></div>"
        news_cell = news_html or "<span style='color:#bbb;font-size:12px'>—</span>"
        rows.append(
            "<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;vertical-align:top'><b>{escape(h.ticker)}</b>"
            f"<div style='font-size:11px;color:#999'>{escape((q.get('company') or '')[:28])}</div></td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;vertical-align:top'>{_fmt_price(q.get('price'))}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;vertical-align:top;color:{_color(q.get('change_pct'))};font-weight:600'>{_fmt_pct(q.get('change_pct'))}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;text-align:right;vertical-align:top'>{_fmt_vol(q.get('volume'))}</td>"
            f"<td style='padding:8px;border-bottom:1px solid #eee;vertical-align:top'>{news_cell}</td>"
            "</tr>"
        )

    analysis_html = ""
    if analysis:
        body = escape(analysis).replace("\n\n", "</p><p style='margin:8px 0'>").replace("\n", "<br>")
        analysis_html = (
            "<h2 style='font-size:15px;color:#111;margin:18px 0 6px'>Analysis</h2>"
            f"<div style='font-size:14px;line-height:1.5;color:#222'><p style='margin:8px 0'>{body}</p></div>"
        )

    market_html = "".join(
        f"<li style='margin:3px 0'>{escape(n['title'])} <span style='color:#999'>({escape(n['source'])})</span></li>"
        for n in market_news
    )

    return f"""\
<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;max-width:680px;margin:0 auto;color:#222">
  <div style="border-bottom:3px solid #111;padding-bottom:8px;margin-bottom:12px">
    <div style="font-size:20px;font-weight:700">Pre-market Brief</div>
    <div style="font-size:13px;color:#666">{escape(date_str)} · as of {escape(as_of)}</div>
  </div>
  {analysis_html}
  <h2 style="font-size:15px;color:#111;margin:18px 0 6px">Watchlist</h2>
  <table style="border-collapse:collapse;width:100%;font-size:13px">
    <tr style="text-align:left;color:#888;font-size:11px;text-transform:uppercase">
      <th style="padding:6px 8px">Ticker</th><th style="padding:6px 8px;text-align:right">Price</th>
      <th style="padding:6px 8px;text-align:right">Chg</th><th style="padding:6px 8px;text-align:right">Vol</th>
      <th style="padding:6px 8px">News</th>
    </tr>
    {''.join(rows)}
  </table>
  <h2 style="font-size:15px;color:#111;margin:18px 0 6px">Market news</h2>
  <ul style="font-size:13px;line-height:1.5;color:#333;padding-left:18px;margin:6px 0">{market_html or '<li>—</li>'}</ul>
  <div style="font-size:11px;color:#999;border-top:1px solid #eee;margin-top:16px;padding-top:8px">
    Data: Finviz Elite. Analysis: Google Gemini. Figures are pre-market as of run time and may be delayed. Not financial advice.
  </div>
</div>"""
