"""MC-4: embed every example, demo, radar and test query into the query cache,
so they keep working (0 model calls) after the API ends on 17 Dec, 6 pm IST.

Sources: app/resources/examples.json, eval/e6 event queries, and any
eval/testset*.csv with a `query` column (E2). Batched.

  python -m pipeline.warm_cache
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app.param2 import QueryCache, embed_texts

ROOT = Path(__file__).resolve().parent.parent


def queries() -> list[str]:
    ex = json.loads((ROOT / "app" / "resources" / "examples.json").read_text(encoding="utf-8"))
    qs = [e["q"] for e in ex["ask"] + ex["radar"]]
    from eval.e6_backtest import EVENTS

    qs += [e["query"] for e in EVENTS]
    for f in sorted((ROOT / "eval").glob("testset*.csv")):
        qs += pd.read_csv(f)["query"].dropna().astype(str).tolist()
    return list(dict.fromkeys(" ".join(q.split()) for q in qs))


def main() -> None:
    cache = QueryCache()
    qs = queries()
    miss = [q for q in qs if cache.get(q) is None]
    print(f"{len(qs)} queries, {len(miss)} not cached yet")
    for s in range(0, len(miss), 64):
        batch = miss[s : s + 64]
        for q, v in zip(batch, embed_texts(batch, "query")):
            cache.put(q, v)
        print(f"  cached {min(s + 64, len(miss))}/{len(miss)}")


if __name__ == "__main__":
    main()
