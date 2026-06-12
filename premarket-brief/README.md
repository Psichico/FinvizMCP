# Pre-market Brief — daily watchlist email

A small web service that, when pinged, builds a pre-market brief for the tickers in
[`watchlist.csv`](../watchlist.csv) and emails it to you. It pulls premarket quote
data + news from **Finviz Elite**, writes a narrative with the **free Gemini API**,
and sends the email over the **Brevo HTTPS email API** (because Render's free tier
blocks SMTP). An `smtp` transport is also built in for hosts that allow it.

Designed to run on **Render's free web service** and be triggered every weekday at
**6:00 AM Pacific** by a free external scheduler (**cron-job.org**), because Render's
free web services sleep when idle and can't wake themselves.

```
cron-job.org (6am PT, Mon–Fri)  ──HTTPS GET /run?token=…──▶  Render web service
                                                                  │
                            watchlist.csv (GitHub) ──▶ Finviz ──▶ Gemini ──▶ Gmail SMTP ──▶ your inbox
```

## What you need (one-time)

| Secret | Where to get it |
|--------|-----------------|
| `FINVIZ_API_KEY` | Your Finviz Elite account → https://elite.finviz.com/elite.ashx |
| `GEMINI_API_KEY` | Free at Google AI Studio → https://aistudio.google.com/apikey |
| `BREVO_API_KEY` | Free at https://www.brevo.com → **SMTP & API → API Keys → Generate**. ~300 emails/day free. |
| `EMAIL_FROM` | An email you **verify as a sender** in Brevo (Senders → add → click the confirmation email). Can be your Gmail. |
| `RUN_TOKEN` | Any long random string you invent — it protects the `/run` URL |

`EMAIL_TO` is pre-set to `j.patel.4779@westcliff.edu` and `EMAIL_PROVIDER=brevo` in `render.yaml`.

## Deploy on Render

1. Push this repo to GitHub (already done: `Psichico/FinvizMCP`).
2. Render → **New → Blueprint** → connect the `Psichico/FinvizMCP` repo. Render reads
   [`render.yaml`](render.yaml) and creates a free web service rooted at `premarket-brief/`.
3. When prompted, fill the secret env vars from the table above
   (`FINVIZ_API_KEY`, `GEMINI_API_KEY`, `BREVO_API_KEY`, `EMAIL_FROM`, `RUN_TOKEN`).
4. Deploy. When live you'll get a URL like `https://premarket-brief.onrender.com`.
5. Test it: open `https://premarket-brief.onrender.com/run?token=YOUR_RUN_TOKEN&force=1`
   in a browser. You should get a JSON `{"status":"sent",...}` and an email within a minute.

> `force=1` bypasses the weekend guard so you can test any day. The scheduled runs omit it.

## Schedule it (cron-job.org — free)

1. Sign up at https://cron-job.org → **Create cronjob**.
2. **URL:** `https://premarket-brief.onrender.com/run?token=YOUR_RUN_TOKEN`
3. **Schedule:** every day at **06:00**, days of week **Mon–Fri**.
4. **Timezone:** set to **America/Los_Angeles** — this makes it 6am Pacific year-round
   (handles daylight saving automatically).
5. Save. Optionally enable failure notifications.

The first request each morning also wakes the sleeping Render service, then the brief sends.

## Editing your watchlist

Edit [`watchlist.csv`](../watchlist.csv) on GitHub anytime. Format: `ticker,shares,note`
(only `ticker` required). The service reads it live each run — **no redeploy needed**.

## Local testing

```bash
cd premarket-brief
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
copy ..\.env.example .env      # then edit .env with your keys
python run_local.py --no-send  # builds _preview.html, no email
python run_local.py --force    # actually sends a test email
```

## Environment variables

| Var | Required | Default | Notes |
|-----|----------|---------|-------|
| `FINVIZ_API_KEY` | yes | — | Finviz Elite key |
| `GEMINI_API_KEY` | no | — | Omit to send a data-only brief (no AI narrative) |
| `GEMINI_MODEL` | no | `gemini-2.5-flash` | Free-tier Gemini model |
| `EMAIL_PROVIDER` | no | `brevo` if `BREVO_API_KEY` set, else `smtp` | `brevo` (HTTPS) or `smtp` |
| `BREVO_API_KEY` | for brevo | — | Brevo API key (HTTPS send) |
| `EMAIL_FROM` | yes | = `SMTP_USER` | Brevo: must be a **verified sender** |
| `EMAIL_TO` | yes | — | Comma-separated recipients |
| `SMTP_USER` | for smtp | — | Gmail address |
| `SMTP_PASS` | for smtp | — | Gmail **App Password** |
| `SMTP_HOST` | no | `smtp.gmail.com` | smtp transport only |
| `SMTP_PORT` | no | `465` | 465 (SSL) or 587 (STARTTLS) |
| `WATCHLIST_URL` | no | repo raw URL | Override watchlist source |
| `RUN_TOKEN` | yes | — | Shared secret guarding `/run` |

## Notes & limits

- **Premarket figures** are Finviz's latest print at run time; for liquid names at
  6am PT (9am ET) that reflects premarket trading. Thinly-traded names may show the
  prior close. The brief timestamps itself accordingly.
- **Not financial advice.** The brief describes data and news; it does not recommend trades.
- Render free instances cold-start in ~30–60s; the scheduled ping absorbs that delay.
