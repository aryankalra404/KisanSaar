"""Batched, resumable, retried embedding job.

  MC-1  python -m pipeline.embed questions   (unique KCC questions)
  MC-2  python -m pipeline.embed answers     (unique KCC answer texts)

Rows are embedded most-frequent first, so a partial index already covers
most calls. Progress is checkpointed after every chunk; rerun the same
command to resume. Vectors are unit length, stored as float16 in
vectors/<embedder>/<target>.f16.npy with a done-mask beside them.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from app.param2 import dev_mode, embed_texts, embedder_name

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def vec_dir() -> Path:
    d = ROOT / "vectors" / ("dev" if dev_mode() else "param2")
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_target(target: str) -> tuple[list[str], np.ndarray]:
    """Texts (indexed by id) and the priority order to embed them in."""
    if target == "questions":
        q = pd.read_parquet(DATA / "questions.parquet")
        freq = pd.read_parquet(DATA / "calls.parquet", columns=["qid"])["qid"].value_counts()
        weight = freq.reindex(q["qid"]).fillna(0).to_numpy()
        return q["question"].tolist(), np.argsort(-weight, kind="stable")
    if target == "answers":
        t = pd.read_parquet(DATA / "answer_texts.parquet")
        a = pd.read_parquet(DATA / "answers.parquet", columns=["tid", "count"])
        weight = a.groupby("tid")["count"].sum().reindex(t["tid"]).fillna(0).to_numpy()
        return t["answer"].tolist(), np.argsort(-weight, kind="stable")
    raise SystemExit(f"unknown target {target}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=["questions", "answers"])
    ap.add_argument("--limit", type=int, default=0, help="embed at most this many rows in total (0 = all)")
    ap.add_argument("--workers", type=int, default=4, help="parallel requests")
    ap.add_argument("--chunk", type=int, default=0, help="rows per checkpoint (default batch*workers*8)")
    args = ap.parse_args()

    texts, order = load_target(args.target)
    n = len(texts)
    if args.limit:
        order = order[: args.limit]
    d = vec_dir()
    vec_path, done_path, meta_path = d / f"{args.target}.f16.npy", d / f"{args.target}.done.npy", d / f"{args.target}.json"

    done = np.load(done_path) if done_path.exists() else np.zeros(n, dtype=bool)
    todo = order[~done[order]]
    print(f"[{embedder_name()}] {args.target}: {n:,} rows, {done.sum():,} done, {len(todo):,} to do")
    if not len(todo):
        return

    batch = 32
    chunk = args.chunk or batch * args.workers * 8
    vecs = None
    if vec_path.exists():
        vecs = np.load(vec_path, mmap_mode="r+")

    t0, n_done = time.time(), 0
    with ThreadPoolExecutor(args.workers) as pool:
        for c in range(0, len(todo), chunk):
            ids = todo[c : c + chunk]
            batches = [ids[i : i + batch] for i in range(0, len(ids), batch)]
            results = list(pool.map(lambda b: embed_texts([texts[i] for i in b], "doc"), batches))
            if vecs is None:  # dimension is known only after the first call
                dim = results[0].shape[1]
                vecs = np.lib.format.open_memmap(vec_path, mode="w+", dtype=np.float16, shape=(n, dim))
                meta_path.write_text(json.dumps({"dim": dim, "embedder": embedder_name(), "rows": n}))
            for b, v in zip(batches, results):
                vecs[b] = v.astype(np.float16)
                done[b] = True
            vecs.flush()
            np.save(done_path, done)
            n_done += len(ids)
            rate = n_done / (time.time() - t0)
            left = (len(todo) - n_done) / rate if rate else 0
            print(f"  {done.sum():,}/{n:,}  {rate:,.0f} rows/s  ~{left/60:,.1f} min left", flush=True)


if __name__ == "__main__":
    main()
