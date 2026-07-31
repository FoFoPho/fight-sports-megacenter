"""
Shared broadcast label → watch URL mapping, used by any scraper that
surfaces a streaming/broadcast label for an event.
"""

import re

BROADCAST_LINKS = {
    "espn+":        "https://plus.espn.com",
    "espn":         "https://www.espn.com",
    "paramount+":   "https://www.paramountplus.com",
    "dazn":         "https://www.dazn.com",
    "ufc fight pass": "https://ufcfightpass.com",
    "fight pass":   "https://ufcfightpass.com",
    "max":          "https://www.max.com",
    "showtime":     "https://www.sho.com",
    "prime video":  "https://www.amazon.com/primevideo",
    "amazon":       "https://www.amazon.com/primevideo",
    "youtube":      "https://www.youtube.com",
    "fite":         "https://www.fite.tv",
    "fite tv":      "https://www.fite.tv",
    "flo":          "https://www.flograppling.com",
    "flograppling": "https://www.flograppling.com",
    "one+ app":     "https://www.onefc.com",
    "one app":      "https://www.onefc.com",
    "netflix":      "https://www.netflix.com",
    "cable/sat":    None,
    "ppv":          None,
}


def parse_broadcast(raw: str) -> dict:
    """Return {label, url} for the broadcast string."""
    if not raw:
        return {"label": None, "url": None}
    raw = raw.strip()
    # Strip "Stream on " prefix
    label = re.sub(r'^stream\s+on\s+', '', raw, flags=re.IGNORECASE).strip()
    # Find matching link
    low = label.lower()
    url = None
    for key, link in BROADCAST_LINKS.items():
        if key in low:
            url = link
            break
    return {"label": label, "url": url}
