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
import hashlib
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


def text_hash(texts: list[str]) -> str:
    h = hashlib.sha1()
    for t in texts:
        h.update(t.encode("utf-8", "replace") + b"\0")
    return h.hexdigest()


def realign(d: Path, target: str, texts: list[str]) -> None:
    """The corpus changed (e.g. data.gov.in rows were added and clean.py rerun),
    so ids moved. Carry every existing vector over to its text's new id; only
    texts not seen before are left to embed. No model call is spent twice."""
    vec_path, done_path, meta_path, keys_path = (d / f"{target}{s}" for s in (".f16.npy", ".done.npy", ".json", ".keys.parquet"))
    meta = json.loads(meta_path.read_text())
    if meta.get("hash") == text_hash(texts):
        return
    if not keys_path.exists():
        raise SystemExit(f"{vec_path} has no text keys, so it can't be realigned. Delete {d} and re-embed.")
    old = pd.read_parquet(keys_path)["text"].tolist()
    old_vecs, old_done = np.load(vec_path, mmap_mode="r"), np.load(done_path)
    pos = {t: i for i, t in enumerate(old)}
    new_vecs = np.zeros((len(texts), old_vecs.shape[1]), np.float16)
    new_done = np.zeros(len(texts), bool)
    for j, t in enumerate(texts):
        i = pos.get(t)
        if i is not None and old_done[i]:
            new_vecs[j] = old_vecs[i]
            new_done[j] = True
    del old_vecs
    np.save(vec_path, new_vecs)
    np.save(done_path, new_done)
    pd.DataFrame({"text": texts}).to_parquet(keys_path, index=False)
    meta_path.write_text(json.dumps({**meta, "rows": len(texts), "hash": text_hash(texts)}))
    print(f"realigned {target}: kept {new_done.sum():,} of {len(old):,} old vectors; {len(texts) - new_done.sum():,} texts to embed")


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
    if vec_path.exists():
        realign(d, args.target, texts)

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
                meta_path.write_text(json.dumps({"dim": dim, "embedder": embedder_name(), "rows": n, "hash": text_hash(texts)}))
                pd.DataFrame({"text": texts}).to_parquet(d / f"{args.target}.keys.parquet", index=False)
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
