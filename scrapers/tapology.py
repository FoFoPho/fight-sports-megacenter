"""
Tapology scraper — primary data source.
Covers UFC, PFL, ONE, ACA, boxing, kickboxing, Muay Thai, grappling.
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import re
import time

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BASE = "https://www.tapology.com"

# Org detection keywords → canonical org name
ORG_PATTERNS = [
    (r'\bUFC\b(?!\s+BJJ)',       "UFC"),
    (r'\bUFC\s+BJJ\b',           "UFC BJJ"),
    (r'\bONE\s+Championship\b|\bONE\s+FC\b|\bONE\s+Friday\b|\bONE\s+\d+\b|\bONE\b(?=\s+(vs|Championship|Friday|\d))', "ONE Championship"),
    (r'\bPFL\b|\bProfessional\s+Fighters\s+League\b', "PFL"),
    (r'\bBellator\b',            "Bellator"),
    (r'\bACA\b|\bAbsolute\s+Championship\s+Akhmat\b', "ACA"),
    (r'\bGLORY\b',               "GLORY"),
    (r'\bKrush\b',               "Krush"),
    (r'\bRWS\b|\bRajadamnern\b', "RWS"),
    (r'\bLumpinee\b|\bLumpini\b', "Lumpinee"),
    (r'\bMax\s+Muay\s+Thai\b',   "Max Muay Thai"),
    (r'\bMTGP\b|\bMuay\s+Thai\s+Grand\s+Prix\b', "MTGP"),
    (r'\bWNO\b|\bWho.?s\s+Number\s+One\b', "WNO"),
    (r'\bADCC\b',                "ADCC"),
    (r'\bEBI\b|\bEddie\s+Bravo\s+Invitational\b', "EBI"),
    (r'\bCJI\b|\bCraig\s+Jones\s+Invitational\b', "CJI"),
    (r'\bPolaris\b',             "Polaris"),
    (r'\bQuintet\b',             "Quintet"),
    (r'\bMVP\b|\bMost\s+Valuable\s+Promotions\b', "MMA"),
]

# P4P boxing fighters to flag (top-tier only)
BOXING_P4P = [
    # Heavyweights
    "usyk", "fury", "joshua", "wilder", "dubois", "wardley",
    "zhang", "parker", "hrgovic", "pulev",
    # Super Middleweights / Light heavyweights
    "canelo", "benavidez", "plant", "charlo", "bivol", "beterbiev",
    "zurdo", "arreola", "ramirez",
    # Welterweights / Super welterweights
    "crawford", "spence", "errol", "bud crawford", "tszyu", "garcia",
    "fundora", "jermell",
    # Lightweights
    "davis", "haney", "lomachenko", "tank", "loma", "vasyl",
    "george kambosos", "devin haney",
    # Bantamweights / Featherweights / 118–130
    "inoue", "nakatani", "fulton", "tapales", "donaire", "nery",
    "espinoza", "navarrete",
    # Super flyweight / Flyweight
    "chocolatito", "estrada", "rungvisai", "roman",
    # General title fight markers (used for any division)
    "taylor", "serrano",
]

# Sport keywords used only for ORG labeling — boxing is intentionally excluded
# because we only want boxing events that have a named P4P fighter
SPORT_KEYWORDS = {
    "muay thai": "Muay Thai",
    "kickbox": "Kickboxing",
    "grappling": "Grappling",
    "jiu-jitsu": "BJJ",
    " bjj ": "BJJ",
}

# Broadcast link mappings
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


def detect_org(name: str) -> str | None:
    for pattern, org in ORG_PATTERNS:
        if re.search(pattern, name, re.IGNORECASE):
            return org
    return None


def is_boxing_p4p(name: str) -> bool:
    low = name.lower()
    return any(f in low for f in BOXING_P4P)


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


def parse_tapology_date(text: str) -> datetime | None:
    """Parse dates like 'Saturday, May  2,  4:00 AM ET' → datetime (naive, ET)."""
    text = re.sub(r'\s+', ' ', text).strip()
    # Remove day-of-week
    text = re.sub(r'^\w+day,\s*', '', text)
    # Remove ET/PT suffix
    text = re.sub(r'\s*[A-Z]{2,3}$', '', text).strip()
    for fmt in ("%B %d, %I:%M %p", "%B %d, %I:%M%p"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(year=datetime.now().year)
        except ValueError:
            pass
    return None


_WEIGHT_CLASSES = re.compile(
    r'(Women\'?s?\s+\w+weight|Super\s+\w+weight|Light\s+Heavyweight|'
    r'Welterweight|Lightweight|Middleweight|Heavyweight|Bantamweight|'
    r'Featherweight|Flyweight|Strawweight|Catchweight|\d+\s*lbs?)',
    re.IGNORECASE
)


def scrape_event_card(event_url: str) -> list[dict]:
    """
    Scrape the full fight card from a Tapology event page.
    Returns list of {fighter_a, fighter_b, weight_class, result}.
    Tapology uses 'div.fullsize' as the bout row container.
    """
    try:
        r = requests.get(BASE + event_url, headers=HEADERS, timeout=15)
        r.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(r.text, "lxml")
    bouts = []

    # Primary: Tapology bout rows use class 'fullsize'
    rows = soup.select("div.fullsize")

    for row in rows:
        fighter_links = row.select("a[href*='/fightcenter/fighters/']")
        unique: dict[str, str] = {}
        for a in fighter_links:
            m = re.search(r'/fighters/(\d+)', a.get("href", ""))
            if m and m.group(1) not in unique:
                unique[m.group(1)] = a.get_text(strip=True)
        names = list(unique.values())
        if len(names) < 2:
            continue

        row_text = row.get_text(separator=" ", strip=True)
        wc_match = _WEIGHT_CLASSES.search(row_text)
        wc = wc_match.group(1) if wc_match else ""

        bouts.append({
            "fighter_a": names[0],
            "fighter_b": names[1],
            "weight_class": wc,
            "result": "",
        })

    return bouts[:15]


def _parse_sidebar_date(text: str) -> datetime | None:
    """Parse dates like '05.02.2026,  7:00 PM ET' from the Pick'Em sidebar."""
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'\s*[A-Z]{2,3}$', '', text).strip()
    for fmt in ("%m.%d.%Y, %I:%M %p", "%m.%d.%Y, %I:%M%p",
                "%m.%d.%Y, %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    return None


def _build_event(name: str, href: str, date_str: str, date_obj: datetime | None,
                 broadcast_raw: str) -> dict:
    org = detect_org(name)
    boxing_flag = is_boxing_p4p(name)

    if not org and boxing_flag:
        org = "Boxing"
    elif not org:
        low = name.lower()
        for kw, sport in SPORT_KEYWORDS.items():
            if kw in low:
                org = sport
                break

    broadcast = parse_broadcast(broadcast_raw)

    headliner = ""
    vs_match = re.search(r':\s*(.+\s+vs\.?\s+.+)$', name, re.IGNORECASE)
    if vs_match:
        headliner = vs_match.group(1).strip()
    elif re.search(r'\s+vs\.?\s+', name, re.IGNORECASE):
        headliner = name

    return {
        "name": name,
        "org": org,
        "date_str": date_str,
        "date_obj": date_obj.isoformat() if date_obj else None,
        "headliner": headliner,
        "broadcast": broadcast,
        "tapology_url": href,
        "boxing_p4p": boxing_flag,
        "card": [],
    }


def fetch_events(days_back: int = 2, days_ahead: int = 14) -> list[dict]:
    """
    Fetch combat sports events from Tapology.
    Parses both the main event list and the Pick'Em sidebar (which has the
    biggest/featured events: UFC PPVs, PFL, ACA, major boxing, etc).
    """
    all_events = []
    seen_urls = set()
    # sidebar_data: url → {name, date_str, date_obj} from the Pick'Em sidebar.
    # These are the "featured" events (UFC PPVs, PFL, big boxing) that may not
    # appear in the main list. We collect them first but process AFTER the main
    # list so the main-list entries (which carry broadcast info) take priority.
    sidebar_data: dict[str, dict] = {}

    for page in range(1, 6):
        url = f"{BASE}/fightcenter?page={page}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            r.raise_for_status()
            html = r.text
        except Exception:
            break

        soup = BeautifulSoup(html, "lxml")

        # ── Section A: collect Pick'Em sidebar entries (date only, no broadcast) ──
        for sidebar in soup.select("div.pickDeadlineSidebar"):
            for tr in sidebar.select("tr"):
                tds = tr.find_all("td")
                if len(tds) < 2:
                    continue
                anchor = tds[0].find("a", href=re.compile(r'/fightcenter/events/'))
                if not anchor:
                    continue
                href = anchor.get("href", "")
                name = anchor.get_text(strip=True)
                if not name or href in sidebar_data:
                    continue
                raw_date = tds[1].get_text(strip=True)
                sidebar_data[href] = {
                    "name": name,
                    "raw_date": raw_date,
                    "date_obj": _parse_sidebar_date(raw_date),
                }

        # ── Section B: Main event list (has broadcast info) ──
        event_anchors = soup.select("a[href*='/fightcenter/events/']")
        unique = {}
        for a in event_anchors:
            href = a.get("href", "")
            if href and href not in unique:
                unique[href] = a

        if not unique:
            break

        for href, anchor in unique.items():
            if href in seen_urls:
                continue
            seen_urls.add(href)

            name = anchor.get_text(strip=True)
            if not name or len(name) < 3:
                continue

            container = (anchor.find_parent("li") or
                         anchor.find_parent("tr") or
                         anchor.find_parent("div"))

            date_str = ""
            broadcast_raw = ""
            date_obj = None

            if container:
                ctx_text = container.get_text(separator=" | ", strip=True)

                date_match = re.search(
                    r'(\w+day,\s+\w+\s+\d+,\s+\d+:\d+\s*[AP]M\s+[A-Z]+)',
                    ctx_text
                )
                if date_match:
                    date_str = date_match.group(1)
                    date_obj = parse_tapology_date(date_str)

                if not date_obj:
                    short_match = re.search(
                        r'(\w+\s+\d+,\s+\d+(?::\d+)?\s*[ap]m)', ctx_text, re.IGNORECASE
                    )
                    if short_match:
                        date_str = short_match.group(1)

                # Also try sidebar date format: "MM.DD.YYYY,  HH:MM AM/PM ET"
                if not date_obj:
                    sidebar_match = re.search(
                        r'(\d{2}\.\d{2}\.\d{4},\s*\d{1,2}:\d{2}\s*[APap][Mm](?:\s+[A-Z]{2,3})?)',
                        ctx_text
                    )
                    if sidebar_match:
                        date_str = sidebar_match.group(1)
                        date_obj = _parse_sidebar_date(date_str)

                # Supplement from sidebar_data if we have it
                if not date_obj and href in sidebar_data:
                    sd = sidebar_data[href]
                    date_str = sd["raw_date"]
                    date_obj = sd["date_obj"]

                broadcast_match = re.search(
                    r'(Stream on [^|•\n]+|YouTube|ESPN\+?|Paramount\+|DAZN|'
                    r'UFC Fight Pass|Fight Pass|Max|Showtime|Prime Video|Netflix|'
                    r'Fite(?:\s+TV)?|FloGrappling|ONE\+?\s+App|Internet PPV|PPV)',
                    ctx_text, re.IGNORECASE
                )
                if broadcast_match:
                    broadcast_raw = broadcast_match.group(1)

            if not date_str and not date_obj:
                continue

            all_events.append(_build_event(name, href, date_str, date_obj, broadcast_raw))

        time.sleep(0.3)

    # ── Section C: add sidebar-only events (featured events not in main list) ──
    # These are high-profile events (UFC PPVs, PFL, boxing) that appear in the
    # Pick'Em sidebar but may not have scrolled into the main event list yet.
    for href, info in sidebar_data.items():
        if href in seen_urls:
            continue  # already captured from main list with richer data
        seen_urls.add(href)
        all_events.append(_build_event(
            info["name"], href, info["raw_date"], info["date_obj"], ""
        ))

    return all_events
