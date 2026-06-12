"""Flask web service that triggers the pre-market brief when pinged.

Deploy on Render as a free web service. An external scheduler (e.g. cron-job.org)
hits /run?token=... at 6am Pacific on weekdays to send the email.
"""
from __future__ import annotations

import logging
import os
import traceback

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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
