"""
TheSportsDB scraper — legitimate keyed API, replacement for the
Tapology sources that Cloudflare now blocks (PFL, Bellator, ONE
Championship, GLORY, Boxing, Quintet).
"""

import os
import re
import time
import requests
from datetime import datetime

API_KEY = os.environ.get("SPORTSDB_API_KEY", "3")
BASE = f"https://www.thesportsdb.com/api/v1/json/{API_KEY}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}

# TheSportsDB league id → canonical org name (matches aggregator.py's
# TARGET_ORGS / ORG_PRIORITY / ORG_COLORS keys).
# UFC is intentionally excluded: espn.py already covers it reliably, and
# TheSportsDB's naming diverges enough from ESPN's to defeat aggregator.py's
# dedup, producing a duplicate UFC card.
LEAGUES = {
    "4467": "Bellator",
    "5430": "PFL",
    "4495": "ONE Championship",
    "4798": "GLORY",
    "4445": "Boxing",
    "4853": "Quintet",
}


def _headliner(name: str) -> str:
    m = re.search(r'(.+\s+vs\.?\s+.+)$', name, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _date_obj(date_str: str, time_str: str) -> datetime | None:
    if not date_str:
        return None
    try:
        return datetime.fromisoformat(f"{date_str}T{time_str or '00:00:00'}")
    except ValueError:
        return None


def _fetch_league(league_id: str, org: str) -> list[dict]:
    url = f"{BASE}/eventsnextleague.php"
    try:
        r = requests.get(url, headers=HEADERS, params={"id": league_id}, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    events = []
    for e in data.get("events") or []:
        name = e.get("strEvent") or f"{org} Event"
        date_obj = _date_obj(e.get("dateEvent", ""), e.get("strTime", ""))

        events.append({
            "name": name,
            "org": org,
            "date_str": e.get("dateEvent", ""),
            "date_obj": date_obj.isoformat() if date_obj else None,
            "headliner": _headliner(name),
            "broadcast": {"label": None, "url": None},
            "tapology_url": None,
            "boxing_p4p": False,
            "card": [],
            "source": "sportsdb",
        })

    return events


def fetch_events() -> list[dict]:
    """Fetch next upcoming event for each mapped league from TheSportsDB."""
    all_events = []
    for league_id, org in LEAGUES.items():
        all_events.extend(_fetch_league(league_id, org))
        time.sleep(0.5)
    return all_events
