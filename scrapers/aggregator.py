"""
Aggregates data from all sources, deduplicates, and ranks by org priority + date.
"""

import re
from datetime import datetime, timedelta
from . import tapology, espn, adcc, sportsdb

# Only show events from these organizations (or boxing P4P fights)
TARGET_ORGS = {
    "UFC", "ONE Championship", "PFL", "Bellator", "ACA",
    "GLORY", "Krush",
    "RWS", "Lumpinee", "Max Muay Thai", "MTGP",
    "WNO", "ADCC", "EBI", "CJI", "UFC BJJ", "Polaris", "Quintet",
    "Boxing", "MMA",
}

# Lower number = higher in the display
ORG_PRIORITY = {
    "UFC":             1,
    "ONE Championship": 2,
    "PFL":             3,
    "Bellator":        3,
    "GLORY":           4,
    "Boxing":          5,
    "Krush":           6,
    "ACA":             7,
    "ADCC":            8,
    "WNO":             9,
    "UFC BJJ":         10,
    "EBI":             11,
    "CJI":             11,
    "Polaris":         12,
    "Quintet":         13,
    "RWS":             14,
    "Lumpinee":        15,
    "Max Muay Thai":   16,
    "MTGP":            17,
    "Muay Thai":       18,
    "Kickboxing":      19,
    "Grappling":       20,
    "BJJ":             21,
    "MMA":             22,
    "Boxing":          5,
}

ORG_COLORS = {
    "UFC":             "#d20a0a",
    "ONE Championship": "#0066cc",
    "PFL":             "#e8a020",
    "Bellator":        "#e8a020",
    "GLORY":           "#cc0000",
    "Boxing":          "#8b0057",
    "Krush":           "#cc0000",
    "ACA":             "#2e7d32",
    "ADCC":            "#1a237e",
    "WNO":             "#4a148c",
    "UFC BJJ":         "#b71c1c",
    "EBI":             "#880e4f",
    "CJI":             "#1b5e20",
    "Polaris":         "#0d47a1",
    "Quintet":         "#4e342e",
    "RWS":             "#bf360c",
    "Lumpinee":        "#bf360c",
    "Max Muay Thai":   "#bf360c",
    "MTGP":            "#bf360c",
    "Muay Thai":       "#bf360c",
    "Kickboxing":      "#880e4f",
    "Grappling":       "#4a148c",
    "BJJ":             "#4a148c",
    "MMA":             "#37474f",
}


def _priority(event: dict) -> int:
    org = event.get("org") or ""
    return ORG_PRIORITY.get(org, 50)


def _date_key(event: dict) -> datetime:
    raw = event.get("date_obj")
    if raw:
        try:
            d = datetime.fromisoformat(raw)
            # Strip timezone info for naive comparison
            if d.tzinfo is not None:
                d = d.replace(tzinfo=None)
            return d
        except (ValueError, TypeError):
            pass
    return datetime(2099, 1, 1)


def _same_day(a: dict, b: dict) -> bool:
    da, db = _date_key(a), _date_key(b)
    if da == datetime(2099, 1, 1) or db == datetime(2099, 1, 1):
        return False
    return da.date() == db.date()


def _is_duplicate(a: dict, b: dict) -> bool:
    """True if two events refer to the same fight card."""
    name_a = (a.get("name") or "").lower().strip()
    name_b = (b.get("name") or "").lower().strip()
    if name_a == name_b:
        return True
    # One name is a prefix/subset of the other on the same day
    if (name_a.startswith(name_b[:20]) or name_b.startswith(name_a[:20])):
        if _same_day(a, b):
            return True
    return False


def fetch_all(days_back: int = 2, days_ahead: int = 14) -> list[dict]:
    now = datetime.now()
    window_start = now - timedelta(days=days_back)
    window_end = now + timedelta(days=days_ahead)

    # Gather from all sources
    tap_events = tapology.fetch_events(days_back, days_ahead)
    espn_events = espn.fetch_events(days_back, days_ahead)
    adcc_events = adcc.fetch_events()
    sportsdb_events = sportsdb.fetch_events()

    raw = tap_events + espn_events + adcc_events + sportsdb_events

    # Filter: must be a target org (or boxing P4P, or Netflix broadcast), and within the date window
    filtered = []
    for e in raw:
        org = e.get("org") or ""
        boxing_p4p = e.get("boxing_p4p", False)
        broadcast_label = ((e.get("broadcast") or {}).get("label") or "").lower()
        on_netflix = "netflix" in broadcast_label
        if org not in TARGET_ORGS and not boxing_p4p and not on_netflix:
            continue

        date_obj = _date_key(e)
        if date_obj == datetime(2099, 1, 1):
            if e.get("date_str"):
                filtered.append(e)
            continue
        if window_start <= date_obj <= window_end:
            filtered.append(e)

    # Deduplicate (prefer Tapology over ESPN for the same event)
    deduped = []
    for event in filtered:
        duplicate = False
        for existing in deduped:
            if _is_duplicate(event, existing):
                # Take the longer/richer name first
                if len(event.get("name", "")) > len(existing.get("name", "")):
                    existing["name"] = event["name"]
                # Fill in missing fields
                for k in ("date_obj", "date_str", "tapology_url"):
                    if not existing.get(k) and event.get(k):
                        existing[k] = event[k]
                # Prefer broadcast if we have one
                if (not (existing.get("broadcast") or {}).get("label") and
                        (event.get("broadcast") or {}).get("label")):
                    existing["broadcast"] = event["broadcast"]
                # Re-derive headliner from the (possibly updated) name
                name = existing.get("name", "")
                vs = re.search(r':\s*(.+\s+vs\.?\s+.+)$', name, re.IGNORECASE)
                if vs:
                    existing["headliner"] = vs.group(1).strip()
                elif not existing.get("headliner") and event.get("headliner"):
                    existing["headliner"] = event["headliner"]
                duplicate = True
                break
        if not duplicate:
            deduped.append(event)

    # Assign org color
    for e in deduped:
        e["color"] = ORG_COLORS.get(e.get("org") or "", "#455a64")

    # Sort: primary by org priority, secondary by date
    deduped.sort(key=lambda e: (_priority(e), _date_key(e)))

    return deduped
