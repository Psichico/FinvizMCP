"""Flask web service that triggers the pre-market brief when pinged.

Deploy on Render as a free web service. An external scheduler (e.g. cron-job.org)
hits /run?token=... at 6am Pacific on weekdays to send the email.
"""
from __future__ import annotations

import logging
import os
import traceback
from html import escape

from dotenv import load_dotenv
from flask import Flask, jsonify, request

import brief

load_dotenv()
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
logger = logging.getLogger("premarket-brief")

app = Flask(__name__)


@app.get("/")
def health():
    return jsonify(service="premarket-brief", status="ok")


@app.route("/run", methods=["GET", "POST"])
def run():
    expected = os.environ.get("RUN_TOKEN", "")
    provided = request.args.get("token") or request.headers.get("X-Run-Token", "")
    if not expected or provided != expected:
        return jsonify(error="forbidden"), 403

    force = request.args.get("force", "").lower() in ("1", "true", "yes")
    try:
        result = brief.build_and_send(force=force)
        return jsonify(result), 200
    except Exception as exc:  # noqa: BLE001
        logger.error("Brief failed: %s\n%s", exc, traceback.format_exc())
        return jsonify(status="error", error=str(exc)), 500


PANEL_HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pre-market Brief</title>
<style>
  :root{color-scheme:light dark}
  body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
       max-width:520px;margin:0 auto;padding:40px 20px;line-height:1.5}
  h1{font-size:22px;margin:0 0 4px}
  p.sub{color:#888;margin:0 0 28px;font-size:14px}
  button{font-size:16px;font-weight:600;padding:14px 22px;border:0;border-radius:10px;
         background:#111;color:#fff;cursor:pointer;width:100%}
  button:disabled{opacity:.55;cursor:default}
  #status{margin-top:18px;font-size:14px;white-space:pre-wrap;padding:12px 14px;
          border-radius:8px;display:none}
  .ok{background:#e7f6ec;color:#127a3d;display:block!important}
  .err{background:#fdecea;color:#c0392b;display:block!important}
  .busy{background:#eef2f7;color:#445;display:block!important}
  .spin{display:inline-block;width:14px;height:14px;border:2px solid #aaa;
        border-top-color:transparent;border-radius:50%;animation:s .8s linear infinite;
        vertical-align:-2px;margin-right:6px}
  @keyframes s{to{transform:rotate(360deg)}}
</style></head><body>
  <h1>Pre-market Brief</h1>
  <p class="sub">Send today's watchlist brief to your inbox, on demand.</p>
  <button id="go" onclick="send()">Send brief now</button>
  <div id="status"></div>
<script>
  var TOKEN="__TOKEN__";
  function send(){
    var b=document.getElementById('go'), s=document.getElementById('status');
    b.disabled=true;
    s.className='busy';
    s.innerHTML='<span class="spin"></span>Sending… first run can take up to a minute (the server may be waking up).';
    fetch('/run?force=1&token='+encodeURIComponent(TOKEN))
      .then(function(r){return r.json().then(function(j){return {ok:r.ok,j:j};});})
      .then(function(res){
        if(res.ok && res.j.status==='sent'){
          s.className='ok';
          s.textContent='✓ Sent! Tickers: '+(res.j.tickers||[]).join(', ')+
                        (res.j.analysis?'  · with AI analysis':'  · data-only');
        } else if(res.ok && res.j.status==='skipped'){
          s.className='ok'; s.textContent='Skipped: '+res.j.reason;
        } else {
          s.className='err'; s.textContent='✗ '+(res.j.error||'Failed');
        }
      })
      .catch(function(e){s.className='err';s.textContent='✗ '+e;})
      .finally(function(){b.disabled=false;});
  }
</script>
</body></html>"""


@app.get("/panel")
def panel():
    expected = os.environ.get("RUN_TOKEN", "")
    provided = request.args.get("token", "")
    if not expected or provided != expected:
        return "Forbidden — add ?token=YOUR_RUN_TOKEN to the URL.", 403
    return PANEL_HTML.replace("__TOKEN__", escape(provided))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
