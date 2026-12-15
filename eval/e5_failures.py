"""E5: a worksheet of likely failures to write up (query -> what we returned ->
cause -> fix). It only *finds candidates*; people write the cause and fix.

Candidates, worst first:
  - E2 questions judged with no relevant result in the top 5
  - E2 questions where Ask said "no close match"
  - E3 pairs where top-1 beat consensus
  - answers that mention a pesticide spelt in a way the safety list missed
    (words close to a listed name that the matcher didn't catch)

  python -m eval.e5_failures   ->  eval/results/e5_failures.md
"""
from __future__ import annotations

import difflib
import re

import pandas as pd

from app import safety
from app.ask import MIN_SIM
from app.index import get_index
from eval.common import results_dir
from eval.labels import read_labels, read_tasks


def main() -> None:
    idx = get_index()
    lines = ["# E5 failure candidates", "", "Pick five real ones for docs/EVALUATION.md: query → what we returned → cause → fix.", ""]
    e2, l2 = read_tasks("e2"), read_labels("e2")
    by_id = {}
    for it in e2.get("items", []):
        by_id.setdefault(it["group"], []).append(it)
    misses = []
    for run in e2.get("runs", []):
        its = by_id.get(run["id"], [])
        if its and all(i["key"] in l2 for i in its) and not any(l2[i["key"]] for i in its):
            misses.append((run, its))
    lines += [f"## E2: nothing relevant in the top 5 ({len(misses)})", ""]
    for run, its in sorted(misses, key=lambda x: x[0]["best"])[:25]:
        lines.append(f"- **{its[0]['prompt']}** ({its[0]['hint']}), best similarity {run['best']:.2f} → top: “{its[0]['item']}”")
    low = [r for r in e2.get("runs", []) if r["best"] < MIN_SIM]
    lines += ["", f"## E2: below the no-match cut-off ({len(low)})", ""]
    lines += [f"- {r['id']} ({r['lang']}, {r['style']}), best {r['best']:.2f}: “{by_id.get(r['id'], [{}])[0].get('prompt', '')}”" for r in sorted(low, key=lambda r: r["best"])[:25]]

    e3, l3 = read_tasks("e3"), read_labels("e3")
    items3 = {i["key"]: i for i in e3.get("items", [])}
    lost = [p for p in e3.get("pairs", []) if p["key"] in l3 and l3[p["key"]] != "tie" and (l3[p["key"]] == "A") != p["a_is_consensus"]]
    lines += ["", f"## E3: top-1 beat consensus ({len(lost)})", ""]
    for p in lost:
        it = items3[p["key"]]
        cons, top = (it["A"], it["B"]) if p["a_is_consensus"] else (it["B"], it["A"])
        lines.append(f"- **{it['prompt']}**: consensus “{cons[:140]}” lost to “{top[:140]}”")

    # safety-list spelling gaps: words within edit distance of a listed name, in answers the matcher left unflagged
    import csv

    with open(safety.CSV, encoding="utf-8") as f:
        aliases = [a.strip().lower() for r in csv.DictReader(f) for a in (r["name"] + "|" + r["aliases"]).split("|")]
    names = sorted({a for a in aliases if len(a) >= 6 and a.isascii() and " " not in a})
    words = pd.Series(re.findall(r"[a-z][a-z\-]{5,}", " ".join(idx.answers["answer"].str.lower().sample(min(60000, len(idx.answers)), random_state=1))))
    counts = words.value_counts()
    gaps = []
    for w, n in counts.items():
        if n < 3 or w in names:
            continue
        m = difflib.get_close_matches(w, names, n=1, cutoff=0.86)
        if m and not safety.check(w):
            gaps.append((w, m[0], int(n)))
    lines += ["", f"## Safety list: possible spelling gaps ({len(gaps)})", "", "Word in answers → closest listed name (times seen in a 60k-answer sample). Add real ones as aliases in app/resources/pesticides.csv.", ""]
    lines += [f"- `{w}` → {m} ({n})" for w, m, n in gaps[:40]]
    out = results_dir() / "e5_failures.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
