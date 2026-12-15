"""Rule-based safety flag against the official CIB&RC list of banned,
withdrawn, refused-registration and restricted pesticides (updated
31.10.2026, ppqs.gov.in). Plain string matching: NOT a model.

Severity:
  red    banned / withdrawn / refused registration, or restricted and the
         call's crop is one it is banned on
  amber  restricted in use (the restriction is shown)
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CSV = Path(__file__).resolve().parent / "resources" / "pesticides.csv"
LIST_DATE = "31.10.2026"
STATUS_LABEL = {
    "banned": "Banned in India",
    "withdrawn": "Withdrawn in India",
    "refused": "Refused registration in India",
    "restricted": "Restricted use in India",
}


@dataclass
class Entry:
    name: str
    status: str
    since: int | None
    order: str
    restriction: str
    crops: list[str]
    pattern: re.Pattern


@lru_cache(maxsize=1)
def entries() -> list[Entry]:
    out = []
    with open(CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            parts = []
            for a in sorted(r["aliases"].split("|"), key=len, reverse=True):
                a = a.strip().lower()
                if not a:
                    continue
                if re.search(r"[a-z0-9]", a):  # Latin: whole word
                    parts.append(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])")
                else:  # Indian scripts: substring (no reliable word boundaries)
                    parts.append(re.escape(a))
            out.append(
                Entry(
                    name=r["name"],
                    status=r["status"],
                    since=int(r["since"]) if r["since"] else None,
                    order=r["order"],
                    restriction=r["restriction"],
                    crops=[c for c in r["banned_on_crops"].split("|") if c],
                    pattern=re.compile("|".join(parts), re.I),
                )
            )
    return out


def check(text: str, crop: str = "", year: int | None = None) -> list[dict]:
    """Flags for one answer. `crop` and `year` come from the KCC call."""
    low = (text or "").lower()
    crop_low = (crop or "").lower()
    hits = []
    for e in entries():
        m = e.pattern.search(low)
        if not m:
            continue
        on_banned_crop = any(re.search(r"(?<![a-z])" + re.escape(c), crop_low) for c in e.crops)
        severity = "red" if e.status != "restricted" or on_banned_crop else "amber"
        note = ""
        if e.status != "restricted" and e.since and year and year < e.since:
            note = f"This answer was given in {year}, before the {e.since} ban."
        hits.append(
            {
                "name": e.name,
                "matched": m.group(0),
                "status": e.status,
                "label": STATUS_LABEL[e.status] + (f" on {crop}" if on_banned_crop else ""),
                "severity": severity,
                "restriction": e.restriction,
                "order": e.order,
                "since": e.since,
                "note": note,
                "source": f"CIB&RC list of banned, refused and restricted pesticides (updated {LIST_DATE})",
            }
        )
    return hits


def worst(flags: list[dict]) -> str | None:
    if any(f["severity"] == "red" for f in flags):
        return "red"
    if flags:
        return "amber"
    return None
