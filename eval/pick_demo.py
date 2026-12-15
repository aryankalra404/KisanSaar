"""Pick the demo's hero questions from real results, not hopes.

Runs every Ask example and E2 test question through Ask (all cached by
`pipeline.warm_cache`, so 0 new model calls), and every radar example through
the radar, then ranks them for the 2-minute video:

  Ask:   consensus answer in the asker's own script, many answers agree,
         a strong match, and no banned-pesticide flag on the consensus.
  Radar: a flagged spike in the expected state, with many matching calls.

  python -m eval.pick_demo      ->  eval/results/pick_demo.md

Use what it ranks first, and update app/resources/examples.json so the
clickable examples are the ones that really work. Never demo a question that
isn't in this table.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app.ask import ask_vector
from app.radar import watch_vector
from eval.common import method_name, query_vectors, save
from eval.e2_testset import load

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ex = json.loads((ROOT / "app" / "resources" / "examples.json").read_text(encoding="utf-8"))
    ts = load()
    asks = [{"q": e["q"], "state": e.get("state"), "lang": e.get("en", ""), "src": "example"} for e in ex["ask"]]
    asks += [{"q": r.query, "state": r.state, "lang": f"{r.lang}, {r.style}", "src": r.id} for r in ts.itertuples(index=False)]
    V = query_vectors([a["q"] for a in asks])
    rows = []
    for a, v in zip(asks, V):
        r = ask_vector(v, a["q"], 0, state=a["state"])
        if r["no_match"]:
            continue
        c = r["consensus"]
        red = c["safety_level"] == "red"
        score = (2.0 if c["in_your_language"] else 0) + min(c["agree"], 50) / 25 + r["glass"]["best_score"] - (3 if red else 0)
        rows.append({"rank_score": round(score, 2), "q": a["q"], "src": a["src"], "about": a["lang"], "state": a["state"],
                     "own_script": c["in_your_language"], "answer_lang": c["lang"], "agree": c["agree"],
                     "best": r["glass"]["best_score"], "banned_flag": red, "answer": c["answer"][:90]})
    df = pd.DataFrame(rows).sort_values("rank_score", ascending=False)

    radar = []
    RV = query_vectors([e["q"] for e in ex["radar"]])
    for e, v in zip(ex["radar"], RV):
        r = watch_vector(v, e["q"], 0)
        top = r["spikes"][:3]
        radar.append({"q": e["q"], "about": e.get("en", ""), "matched_calls": r["glass"]["matched_calls"],
                      "spikes": "; ".join(f"{s['state']} {s['year']}-{s['month']:02d} (z {s['z']:.1f}, {s['matches']} calls)" for s in top) or "none"})

    md = f"Embedder: {method_name()}. {len(df)} of {len(asks)} Ask questions found a close match.\n\n"
    md += "### Ask: best demo questions\n\n| # | Question | Source | Own script? | Agree | Best sim | Banned flag | Consensus (start) |\n|---|---|---|---|---|---|---|---|\n"
    md += "".join(f"| {i} | {r.q} | {r.src} ({r.about}) | {'yes' if r.own_script else 'no: ' + r.answer_lang} | {r.agree} | {r.best:.2f} | {'⛔' if r.banned_flag else ''} | {r.answer} |\n"
                  for i, r in enumerate(df.head(20).itertuples(), 1))
    md += "\n### Radar examples\n\n| Problem | Matching calls | Top spikes |\n|---|---|---|\n"
    md += "".join(f"| {r['q']} ({r['about']}) | {r['matched_calls']:,} | {r['spikes']} |\n" for r in radar)
    md += "\nFor the safety beat, a question whose *top-1* answer names a banned pesticide but whose consensus doesn't is ideal: see E3's banned-mention counts.\n"
    save("pick_demo", {"ask": df.to_dict("records"), "radar": radar}, md)


if __name__ == "__main__":
    main()
