"""E6: radar backtest on real outbreaks, run "as if live".

For each event and state, the radar's spike score for a month uses only that
state's earlier months, so a flag is what an official would have seen then.
Reported per event x state:
  - whether the official reference month is in the data at all
  - first flagged month from 12 months before to 6 months after the
    reference, and the lead time in months (positive = before the reference)
  - keyword count vs semantic (meaning-matched) count of calls
  - a random sample of up to 50 semantic matches written to CSV for the
    hand-check of precision (fill the `relevant` column with 1 / 0)

Reference months and sources: docs/PREP.md section 1.

  python -m eval.e6_backtest
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from app.index import get_index
from app.param2 import QueryCache
from app.radar import watch_vector
from eval.common import results_dir, save

EVENTS = [
    {"event": "Lumpy skin disease 2022", "query": "lumpy skin disease in cattle", "keyword": r"lumpy|\blsd\b",
     "states": {"GUJARAT": "2022-05", "RAJASTHAN": "2022-08"}},
    {"event": "Pink bollworm 2021", "query": "pink bollworm attack in cotton", "keyword": r"pink\s*-?\s*boll\s*-?\s*worm|\bpbw\b",
     "states": {"PUNJAB": "2021-09", "HARYANA": "2021-09"}},
    {"event": "Desert locust 2020", "query": "locust attack", "keyword": r"locust|tiddi|टिड्डी",
     "states": {"RAJASTHAN": "2020-05"}},
    {"event": "Fall armyworm 2018", "query": "fall armyworm in maize", "keyword": r"fall\s*-?\s*army\s*-?\s*worm|\bfaw\b|spodoptera\s*frugiperda",
     "states": {"KARNATAKA": "2018-07"}},
]


def months_between(a: str, b: str) -> int:
    ya, ma = map(int, a.split("-"))
    yb, mb = map(int, b.split("-"))
    return (yb - ya) * 12 + (mb - ma)


def main() -> None:
    idx = get_index()
    cache = QueryCache()
    qtext = idx.questions["question"]
    rows, rng = [], np.random.default_rng(0)
    for ev in EVENTS:
        v, _ = cache.embed_query(ev["query"])  # MC-4 (cached afterwards)
        r = watch_vector(v, ev["query"], 0)
        months = r["months"]
        kw = re.compile(ev["keyword"], re.I)
        kw_q = np.flatnonzero(qtext.str.contains(kw).to_numpy())
        sims = idx.question_scores(v)
        sem_q = np.flatnonzero(sims >= r["theta"])
        calls = idx.calls
        for st, ref in ev["states"].items():
            si = [s["key"] for s in r["states"]].index(st)
            in_state = calls["state"] == st
            kw_n = int((in_state & calls["qid"].isin(kw_q)).sum())
            sem_n = int((in_state & calls["qid"].isin(sem_q)).sum())
            t_ref = months.index(ref) if ref in months else None
            ref_in_data = t_ref is not None and r["rate"][si][t_ref] is not None
            first = None
            if t_ref is not None:
                for t in range(max(0, t_ref - 12), min(len(months), t_ref + 7)):
                    if r["flag"][si][t]:
                        first = months[t]
                        break
            lead = months_between(first, ref) if first else None
            rows.append({"event": ev["event"], "state": st.title(), "reference": ref, "ref_month_in_data": ref_in_data,
                         "first_flag": first, "lead_months": lead, "keyword_calls": kw_n, "semantic_calls": sem_n})
        # precision sample (all states), for hand-labelling
        m = calls[calls["qid"].isin(sem_q)]
        samp = m.sample(min(50, len(m)), random_state=0) if len(m) else m
        out = pd.DataFrame({"question": qtext.iloc[samp["qid"]].to_numpy(), "state": samp["state"].to_numpy(),
                            "year": samp["year"].to_numpy(), "month": samp["month"].to_numpy(),
                            "similarity": np.round(sims[samp["qid"].to_numpy()], 3), "relevant": ""})
        out.to_csv(results_dir() / f"e6_precision_{ev['event'].split()[0].lower()}.csv", index=False)

    md = "| Event | State | Reference month | In data? | First radar flag | Lead (months) | Keyword calls | Semantic calls |\n|---|---|---|---|---|---|---|---|\n"
    md += "".join(
        f"| {x['event']} | {x['state']} | {x['reference']} | {'yes' if x['ref_month_in_data'] else '**no**'} | {x['first_flag'] or '—'} | "
        f"{'—' if x['lead_months'] is None else x['lead_months']} | {x['keyword_calls']} | {x['semantic_calls']} |\n"
        for x in rows
    )
    md += "\nPrecision: hand-label the `relevant` column in eval/results/e6_precision_*.csv, then report relevant / labelled.\n"
    save("e6_backtest", {"rows": rows}, md)


if __name__ == "__main__":
    main()
