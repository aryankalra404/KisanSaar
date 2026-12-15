"""Script and language rules. Plain Unicode-range counting: NOT a model.

Script != language. Devanagari and Bengali script are shared by several
languages, so we break the tie with the state the call came from.
"""
from __future__ import annotations

# (script name, first code point, last code point)
SCRIPT_RANGES = [
    ("Devanagari", 0x0900, 0x097F),
    ("Bengali", 0x0980, 0x09FF),
    ("Gurmukhi", 0x0A00, 0x0A7F),
    ("Gujarati", 0x0A80, 0x0AFF),
    ("Odia", 0x0B00, 0x0B7F),
    ("Tamil", 0x0B80, 0x0BFF),
    ("Telugu", 0x0C00, 0x0C7F),
    ("Kannada", 0x0C80, 0x0CFF),
    ("Malayalam", 0x0D00, 0x0D7F),
    ("OlChiki", 0x1C50, 0x1C7F),
    ("MeeteiMayek", 0xABC0, 0xABFF),
    ("Arabic", 0x0600, 0x06FF),
]

# Default language for a script when the state doesn't decide it.
SCRIPT_DEFAULT_LANG = {
    "Latin": "English",
    "Devanagari": "Hindi",
    "Bengali": "Bengali",
    "Gurmukhi": "Punjabi",
    "Gujarati": "Gujarati",
    "Odia": "Odia",
    "Tamil": "Tamil",
    "Telugu": "Telugu",
    "Kannada": "Kannada",
    "Malayalam": "Malayalam",
    "OlChiki": "Santali",
    "MeeteiMayek": "Manipuri",
    "Arabic": "Urdu",
}

# Script tie-breaks by state (state names as in the KCC data, upper case).
STATE_LANG_OVERRIDE = {
    ("Devanagari", "MAHARASHTRA"): "Marathi",
    ("Devanagari", "GOA"): "Konkani",
    ("Devanagari", "SIKKIM"): "Nepali",
    ("Bengali", "ASSAM"): "Assamese",
    ("Bengali", "MANIPUR"): "Manipuri",
}

# Advisor mode: the script a state's farmers are usually answered in.
STATE_SCRIPT = {
    "PUNJAB": "Gurmukhi",
    "GUJARAT": "Gujarati",
    "TAMILNADU": "Tamil",
    "PUDUCHERRY": "Tamil",
    "ANDHRA PRADESH": "Telugu",
    "TELANGANA": "Telugu",
    "KARNATAKA": "Kannada",
    "KERALA": "Malayalam",
    "ODISHA": "Odia",
    "WEST BENGAL": "Bengali",
    "TRIPURA": "Bengali",
    "ASSAM": "Bengali",
    "MAHARASHTRA": "Devanagari",
    "UTTAR PRADESH": "Devanagari",
    "MADHYA PRADESH": "Devanagari",
    "RAJASTHAN": "Devanagari",
    "BIHAR": "Devanagari",
    "HARYANA": "Devanagari",
    "HIMACHAL PRADESH": "Devanagari",
    "CHHATTISGARH": "Devanagari",
    "JHARKAND": "Devanagari",
    "UTTARAKHAND": "Devanagari",
    "DELHI": "Devanagari",
    "GOA": "Devanagari",
    "SIKKIM": "Devanagari",
    "JAMMU AND KASHMIR": "Devanagari",
}


def _script_of(ch: str) -> str | None:
    cp = ord(ch)
    if ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
        return "Latin"
    for name, lo, hi in SCRIPT_RANGES:
        if lo <= cp <= hi:
            return name
    return None


def script_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for ch in text or "":
        s = _script_of(ch)
        if s:
            counts[s] = counts.get(s, 0) + 1
    return counts


def detect_script(text: str) -> str:
    """Dominant script by letter count. Indian scripts beat Latin on a tie-ish
    mix, because Indian answers often carry Latin chemical names."""
    counts = script_counts(text)
    if not counts:
        return "Unknown"
    indic = {k: v for k, v in counts.items() if k != "Latin"}
    if indic:
        best = max(indic, key=indic.get)
        if indic[best] >= 0.25 * sum(counts.values()):
            return best
    return max(counts, key=counts.get)


def script_to_lang(script: str, state: str | None = None) -> str:
    if state:
        lang = STATE_LANG_OVERRIDE.get((script, state.upper()))
        if lang:
            return lang
    return SCRIPT_DEFAULT_LANG.get(script, "Unknown")
