"""E4: system numbers. Model calls per request, latency, index size, vector
dimension. Latency is measured on cached queries (0 model calls) through the
same code path the API uses; pass --live to also time uncached queries.

  python -m eval.e4_system [--live]
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np

from app.ask import ask_vector
from app.index import ROOT, get_index
from app.param2 import QueryCache, dev_mode
from app.radar import watch_vector
from eval.common import save


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args()
    idx = get_index()
    cache = QueryCache()
    ex = json.loads((ROOT / "app" / "resources" / "examples.json").read_text(encoding="utf-8"))
    qs = [e["q"] for e in ex["ask"]]
    rq = [e["q"] for e in ex["radar"]]
    for q in qs + rq:
        cache.embed_query(q)  # warm
    def timeit(fn, items, reps=3):
        out = []
        for _ in range(reps):
            for q in items:
                t = time.perf_counter(); v, n = cache.embed_query(q); fn(v, q, n); out.append((time.perf_counter() - t) * 1000)
        return np.percentile(out, 50), np.percentile(out, 95)
    a50, a95 = timeit(lambda v, q, n: ask_vector(v, q, n), qs)
    r50, r95 = timeit(lambda v, q, n: watch_vector(v, q, n), rq)
    vdir = ROOT / "vectors" / ("dev" if dev_mode() else "param2")
    mb = sum(p.stat().st_size for p in vdir.glob("*.npy")) / 1e6
    meta = json.loads((vdir / "questions.json").read_text())
    live = ""
    if args.live:
        import uuid
        t = []
        for q in qs[:5]:
            s = time.perf_counter(); cache.embed_query(q + " " + uuid.uuid4().hex[:4]); t.append((time.perf_counter() - s) * 1000)
        live = f"\nUncached query embedding (1 model call): p50 {np.percentile(t, 50):.0f} ms over {len(t)}.\n"
    md = (
        "| Model calls per request | Ask p50 / p95 (cached) | Radar p50 / p95 (cached) | Questions / answers indexed | Vectors on disk | Vector dim |\n"
        "|---|---|---|---|---|---|\n"
        f"| 1 (0 if cached) | {a50:.0f} / {a95:.0f} ms | {r50:.0f} / {r95:.0f} ms | {int(idx.qdone.sum()):,} / {int(idx.adone.sum()) if idx.adone is not None else 0:,} | {mb:,.0f} MB | {meta['dim']} |\n"
        + live
    )
    save("e4_system", {"ask_ms": [a50, a95], "radar_ms": [r50, r95], "vectors_mb": mb, "dim": meta["dim"]}, md)


if __name__ == "__main__":
    main()
