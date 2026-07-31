"""
TheSportsDB scraper — legitimate keyed API, covers ONE Championship,
GLORY, Boxing, and Quintet (orgs ESPN doesn't have). UFC/PFL/Bellator
are handled by espn.py instead, which has richer per-bout data.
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
# UFC, PFL, and Bellator are intentionally excluded — espn.py covers
# them with full-card, prelim/main, and broadcast data this API lacks.
LEAGUES = {
    "4495": "ONE Championship",
    "4798": "GLORY",
    "4445": "Boxing",
    "4853": "Quintet",
}

# Best-effort watch destination when no per-event broadcast data exists.
# Omitted for orgs (like Boxing) that span many promoters/networks.
ORG_WATCH_DEFAULTS = {
    "ONE Championship": "https://www.onefc.com",
    "GLORY": "https://glorykickboxing.com",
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


def _build_event(e: dict, org: str) -> dict:
    name = e.get("strEvent") or f"{org} Event"
    date_obj = _date_obj(e.get("dateEvent", ""), e.get("strTime", ""))

    return {
        "name": name,
        "org": org,
        "date_str": e.get("dateEvent", ""),
        "date_obj": date_obj.isoformat() if date_obj else None,
        "main_card_time": None,
        "headliner": _headliner(name),
        "broadcast": {"label": None, "url": None},
        "watch_url": ORG_WATCH_DEFAULTS.get(org),
        "poster": e.get("strPoster") or e.get("strThumb") or None,
        "description": e.get("strDescriptionEN") or None,
        "tapology_url": None,
        "boxing_p4p": False,
        "card": [],
        "source": "sportsdb",
    }


def _fetch_endpoint(endpoint: str, league_id: str, org: str) -> list[dict]:
    url = f"{BASE}/{endpoint}"
    try:
        r = requests.get(url, headers=HEADERS, params={"id": league_id}, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []
    return [_build_event(e, org) for e in (data.get("events") or [])]


def fetch_events() -> list[dict]:
    """Fetch the next-upcoming and most-recently-completed event for
    each mapped league, so a card stays visible through the day it
    airs (TheSportsDB's 'next' endpoint alone drops it the moment it's
    no longer the single next event)."""
    all_events = []
    for league_id, org in LEAGUES.items():
        all_events.extend(_fetch_endpoint("eventsnextleague.php", league_id, org))
        time.sleep(0.5)
        all_events.extend(_fetch_endpoint("eventspastleague.php", league_id, org))
        time.sleep(0.5)
    return all_events
