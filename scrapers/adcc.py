"""
ADCC scraper — adcombat.com works without JS.
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
import re

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}

WATCH_URL = "https://adcombat.com/adcc-events/"


def fetch_events() -> list[dict]:
    try:
        r = requests.get("https://adcombat.com/adcc-events/", headers=HEADERS, timeout=15)
        r.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(r.text, "lxml")
    events = []

    for article in soup.select("article"):
        title_el = article.select_one("h2, h3, .entry-title")
        if not title_el:
            continue
        name = title_el.get_text(strip=True)
        if not name:
            continue

        # Date: look for pattern like "Dec 05 2026" in the article text
        text = article.get_text(separator=" ", strip=True)
        date_match = re.search(r'(\w{3}\s+\d{1,2}\s+\d{4})', text)
        date_obj = None
        date_str = ""
        if date_match:
            date_str = date_match.group(1)
            try:
                date_obj = datetime.strptime(date_str, "%b %d %Y")
            except ValueError:
                pass

        img_el = article.select_one("img")
        poster = img_el.get("src") if img_el else None

        events.append({
            "name": name,
            "org": "ADCC",
            "date_str": date_str,
            "date_obj": date_obj.isoformat() if date_obj else None,
            "main_card_time": None,
            "headliner": "",
            "broadcast": {"label": None, "url": None},
            "watch_url": WATCH_URL,
            "poster": poster,
            "description": None,
            "tapology_url": None,
            "boxing_p4p": False,
            "card": [],
            "source": "adcc",
        })

    return events
