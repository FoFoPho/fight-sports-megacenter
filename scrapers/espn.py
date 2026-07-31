"""
ESPN scraper — covers UFC, PFL, and Bellator via ESPN's undocumented
site API. Each event's `competitions` array is the full bout-by-bout
card, grouped by start time into Prelims / Main Card.
"""

import requests
from datetime import datetime, timedelta

from .broadcast import parse_broadcast

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}

LEAGUE_SLUGS = {
    "ufc": "UFC",
    "pfl": "PFL",
    "bellator": "Bellator",
}


def _parse_date(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _fightcenter_link(links: list) -> str | None:
    for link in links or []:
        if "summary" in (link.get("rel") or []):
            return link.get("href")
    return None


def _build_card(competitions: list) -> list[dict]:
    bouts = []
    for comp in competitions:
        competitors = comp.get("competitors", [])
        names = []
        for c in competitors[:2]:
            n = (c.get("athlete", {}).get("displayName") or
                 c.get("team", {}).get("displayName") or "")
            if n:
                names.append(n)
        if len(names) < 2:
            continue
        bouts.append({
            "fighter_a": names[0],
            "fighter_b": names[1],
            "weight_class": (comp.get("type") or {}).get("abbreviation", ""),
            "result": "",
        })
    return bouts


def _fetch_league(slug: str, org: str, start: str, end: str) -> list[dict]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/mma/{slug}/scoreboard"
    try:
        r = requests.get(url, headers=HEADERS, params={"dates": f"{start}-{end}"}, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []

    events = []
    for e in data.get("events", []):
        competitions = e.get("competitions", [])
        if not competitions:
            continue

        # Group bouts by start time to derive Prelims vs Main Card
        times = sorted({c.get("date") for c in competitions if c.get("date")})
        date_obj = _parse_date(times[0]) if times else _parse_date(e.get("date", ""))
        main_card_time = _parse_date(times[-1]) if len(times) > 1 else None

        broadcast_raw = ""
        # Sources list bouts chronologically (opener first, main event
        # last), so the main-card broadcast/headliner comes from the
        # last competition, not the first.
        main_bout = competitions[-1]

        broadcasts = main_bout.get("broadcasts", [])
        if broadcasts:
            broadcast_raw = broadcasts[0].get("names", [""])[0]
        broadcast = parse_broadcast(broadcast_raw)

        watch_url = broadcast.get("url") or _fightcenter_link(e.get("links"))

        names = []
        for c in main_bout.get("competitors", [])[:2]:
            n = (c.get("athlete", {}).get("displayName") or
                 c.get("team", {}).get("displayName") or "")
            if n:
                names.append(n)

        events.append({
            "name": e.get("name", f"{org} Event"),
            "org": org,
            "date_str": e.get("date", "")[:10],
            "date_obj": date_obj.isoformat() if date_obj else None,
            "main_card_time": main_card_time.isoformat() if main_card_time else None,
            "headliner": " vs. ".join(names) if len(names) == 2 else "",
            "broadcast": broadcast,
            "watch_url": watch_url,
            "poster": None,
            "description": None,
            "tapology_url": None,
            "boxing_p4p": False,
            "card": _build_card(competitions),
            "source": "espn",
        })

    return events


def fetch_events(days_back: int = 2, days_ahead: int = 14) -> list[dict]:
    now = datetime.utcnow()
    start = (now - timedelta(days=days_back)).strftime("%Y%m%d")
    end = (now + timedelta(days=days_ahead)).strftime("%Y%m%d")

    all_events = []
    for slug, org in LEAGUE_SLUGS.items():
        all_events.extend(_fetch_league(slug, org, start, end))
    return all_events
