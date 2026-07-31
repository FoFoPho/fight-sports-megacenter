"""
ESPN scraper — supplemental UFC data and boxing P4P enrichment.
"""

import requests
from datetime import datetime

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


def fetch_ufc_events() -> list[dict]:
    """Fetch UFC events from ESPN's public scoreboard API."""
    url = "https://site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    events = []
    for e in data.get("events", []):
        comps = e.get("competitions", [{}])
        comp = comps[0] if comps else {}
        competitors = comp.get("competitors", [])
        names = []
        for c in competitors[:2]:
            n = (c.get("athlete", {}).get("displayName") or
                 c.get("team", {}).get("displayName") or "")
            if n:
                names.append(n)

        broadcast_raw = ""
        broadcasts = comp.get("broadcasts", [])
        if broadcasts:
            broadcast_raw = broadcasts[0].get("names", [""])[0]

        date_raw = e.get("date", "")
        date_obj = None
        if date_raw:
            try:
                date_obj = datetime.fromisoformat(date_raw.replace("Z", "+00:00"))
            except ValueError:
                pass

        events.append({
            "name": e.get("name", "UFC Event"),
            "org": "UFC",
            "date_str": date_raw[:10] if date_raw else "",
            "date_obj": date_obj.isoformat() if date_obj else None,
            "headliner": " vs. ".join(names) if len(names) == 2 else "",
            "broadcast": {"label": broadcast_raw, "url": None},
            "tapology_url": None,
            "boxing_p4p": False,
            "card": [],
            "source": "espn",
        })

    return events
