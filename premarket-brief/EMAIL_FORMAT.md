# Email Newsletter Format — single source of truth

The brief renderer (`brief.py`) and the Gemini prompt (`gemini.py`) both implement
this spec. **Edit this file to change the format**, then mirror changes in those two
files. Facts (calendar numbers, macro quotes) are rendered from Finviz data in Python;
Gemini supplies only the written analysis (the "why", scenarios, history, guidance).

## Content — four sections

**Section 1 — THIS WEEK'S EVENTS**
List each notable US economic event this week with: date, event name, impact badge
(High/Medium/Low), prior value, forecast, and a 1-sentence "why it matters".
Source: Finviz economic calendar (real prior/forecast/actual). Low-importance noise
(bill auctions, etc.) is summarized, not listed line by line.

**Section 2 — HOW EACH EVENT AFFECTS THE STOCK MARKET**
For the top 3 events, two scenarios each:
- HOT (above consensus): which sectors/indices fall & by how much historically, who benefits.
- COOL (below consensus): which sectors rally, Fed implications, bond-market reaction.

**Section 3 — WHAT HAPPENED LAST TIME**
2–3 dated historical parallels with specific %/tickers. (AI-generated from history;
treated as illustrative, see footer disclaimer.)

**Section 4 — PORTFOLIO GUIDANCE**
Honest, specific: what to TRIM (sectors/ETF types), what to ADD (sectors/ETFs/stocks),
and the one key thing to watch this week before acting.

## HTML rules — mobile & email client compliant

Gmail/Outlook strip most CSS, so:
- Table-based layout only (`<table>`/`<tr>`/`<td>`); never div/flex/grid for structure.
- ALL styles inline on every element. No `<style>` blocks, no classes, no CSS vars.
- Main container `width="100%"`, inline `max-width:600px`.
- `font-family:Arial,Helvetica,sans-serif` on every text element.
- No `border-radius` > 4px. No box-shadow, transitions, or CSS variables.
- Hex colors only.
- Headings ≥ 20px, body text ≥ 16px (mobile legibility).
- Two-column action blocks (TRIM/ADD) and the index bar are rendered as full-width
  stacked tables so they remain legible on mobile without media queries.

### Palette (high-contrast, dark text)
| Use | Hex |
|-----|-----|
| Primary text | `#1a1a1a` |
| Secondary / labels | `#555555` |
| Background | `#ffffff` |
| Block tint | `#f4f4f2` |
| Trim background / text | `#fce8e6` / `#b71c1c` |
| Add background / text | `#e8f5e9` / `#1b5e20` |
| Section-3 accent border | `#d35400` |

### Layout order
1. Header — newsletter name + headline + date.
2. Macro bar — S&P, NQ, Brent, Gold, VIX (each label + price + % change).
3. Section 1 — events.
4. Section 2 — scenario blocks (`#f4f4f2`).
5. Section 3 — historical quotes (`border-left:3px solid #d35400`).
6. Section 4 — TRIM (`#fce8e6`) and ADD (`#e8f5e9`) blocks + "watch this week".
7. Footer — disclaimer, `#555555`, 12px.
