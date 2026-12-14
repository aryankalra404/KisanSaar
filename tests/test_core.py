"""Fast checks of the rule-based parts (no data, no key, no model).

  python -m tests
"""
from __future__ import annotations

import numpy as np

from app import safety
from app.emerging import ADMIN_RE, CUT_OFF
from app.lang import detect_script, script_to_lang
from app.radar import spike_scores


def test_script_rules():
    assert detect_script("ਕਣਕ ਦੇ ਪੱਤੇ ਪੀਲੇ") == "Gurmukhi"
    assert detect_script("गेहूं की पत्तियां पीली") == "Devanagari"
    assert detect_script("gehu me peela pan") == "Latin"
    assert detect_script("कपाशीवर whitefly आली आहे") == "Devanagari"  # code-mixed: the Indian script wins
    assert script_to_lang("Devanagari", "MAHARASHTRA") == "Marathi"
    assert script_to_lang("Devanagari", "UTTAR PRADESH") == "Hindi"


def test_safety_list():
    assert safety.worst(safety.check("spray monocrotophos 36 SL")) in ("red", "amber")
    assert safety.worst(safety.check("apply phorate 10 G granules")) == "red"  # banned 2018
    assert [f["name"] for f in safety.check("use trizophos 2 ml")] == ["Triazophos"]  # misspelling found by E5
    assert safety.check("फोरेट डालें")  # Indian-script spelling
    assert not safety.check("apply nitrogen 50 kg per acre")  # near-miss words don't fire
    assert not safety.check("spray neem oil 5 ml per litre")


def test_spike_scores_skip_gaps():
    rate = np.array([1.0, 1.0, 0.0, 1.2, 0.9, 1.1, 9.0])
    has = np.array([True, True, False, True, True, True, True])
    z = spike_scores(rate, has)
    assert np.isnan(z[2])  # a month with no data is a gap, never a zero
    assert np.isnan(z[:3]).all()  # no score until 3 earlier observed months
    assert z[6] > 3  # the jump is flagged
    assert abs(z[5]) < 1


def test_emerging_text_rules():
    assert CUT_OFF.search("nutrient management in")
    assert not CUT_OFF.search("locust control room churu contact number")
    assert ADMIN_RE.search("pm kisan samman nidhi beneficiary status")
    assert not ADMIN_RE.search("the contact number of locust control room")  # helpline calls stay in


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
