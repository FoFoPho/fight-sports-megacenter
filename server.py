"""
Flask backend — serves the UI and provides the data API.
"""

import json
import os
import time
import threading
from datetime import datetime
from flask import Flask, jsonify, render_template, request
from scrapers import aggregator, tapology

app = Flask(__name__,
            template_folder="templates",
            static_folder="static")

CACHE_FILE = os.path.join(os.path.dirname(__file__), "data", "cache.json")
CACHE_TTL = 1800  # 30 minutes

_cache_lock = threading.Lock()


def _load_cache() -> dict | None:
    try:
        with open(CACHE_FILE) as f:
            data = json.load(f)
        if time.time() - data.get("ts", 0) < CACHE_TTL:
            return data
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        pass
    return None


def _save_cache(events: list) -> None:
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w") as f:
        json.dump({"ts": time.time(), "events": events}, f)


def _get_events(force: bool = False) -> list:
    with _cache_lock:
        if not force:
            cached = _load_cache()
            if cached:
                return cached["events"]
        events = aggregator.fetch_all()
        _save_cache(events)
        return events


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/events")
def api_events():
    force = request.args.get("refresh") == "1"
    events = _get_events(force=force)
    return jsonify({"events": events, "fetched_at": datetime.now().isoformat()})


@app.route("/api/card/<path:event_path>")
def api_card(event_path):
    """Fetch the full fight card for an event (on demand)."""
    path = "/" + event_path
    card = tapology.scrape_event_card(path)
    return jsonify({"card": card})


@app.route("/api/refresh")
def api_refresh():
    events = _get_events(force=True)
    return jsonify({"events": events, "fetched_at": datetime.now().isoformat()})
