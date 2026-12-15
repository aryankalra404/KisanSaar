"""E1: automatic retrieval on the 2,000 held-out KCC rows, Param 2 vs BM25.

A retrieved past question is relevant if its (most common) Crop and
QueryType equal the held-out row's. Held-out questions are removed from
the index, so neither method can find the row itself.

  E1a  English QueryText            -> question index
  E1b  regional-language KccAns     -> English question index (cross-lingual),
       split by language (Devanagari split into Hindi / Marathi by state)

Query embeddings are MC-4 calls (batched, then cached).

  python -m eval.e1_retrieval [--limit N]
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from app.index import get_index
from app.param2 import QueryCache, embed_texts
from eval.common import BM25, ROOT, method_name, question_labels, rank_metrics, save


def embed_all(texts: list[str], cache: QueryCache) -> np.ndarray:
    vecs: list = [cache.get(t) for t in texts]
    miss = [i for i, v in enumerate(vecs) if v is None]
    for s in range(0, len(miss), 256):
        ids = miss[s : s + 256]
        out = embed_texts([texts[i] for i in ids], "query")
        for i, v in zip(ids, out):
            cache.put(texts[i], v)
            vecs[i] = v
    return np.vstack(vecs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    idx = get_index()
    hold = pd.read_parquet(ROOT / "data" / "holdout.parquet")
    if args.limit:
        hold = hold.head(args.limit)
    crop, qtype = question_labels(idx.calls, len(idx.questions))
    searchable = idx.qdone.copy()
    searchable[hold["qid"].to_numpy()] = False  # no self-match
    ids = np.flatnonzero(searchable)
    print(f"index: {len(ids):,} questions; holdout {len(hold):,}")
    bm25 = BM25(idx.questions["question"].to_numpy()[ids].tolist())
    qmat = idx.qvec[ids].astype(np.float32)

    def run(texts: list[str], gold: pd.DataFrame, cache: QueryCache) -> tuple[list, list]:
        V = embed_all(texts, cache)
        rel_p, rel_b = [], []
        for k, t in enumerate(texts):
            gc, gq = gold.iloc[k]["crop"], gold.iloc[k]["qtype"]
            sp = qmat @ V[k]
            part = np.argpartition(-sp, 10)[:10]
            top_p = ids[part[np.argsort(-sp[part])]]
            sb = bm25.scores(t)
            top_b = ids[np.argsort(-sb)[:10]] if sb.any() else np.array([], int)
            rel = lambda top: np.array([(crop[q] == gc) and (qtype[q] == gq) for q in top] + [False] * (10 - len(top)))
            rel_p.append(rel(top_p))
            rel_b.append(rel(top_b))
        return rel_p, rel_b

    cache = QueryCache()
    rows, by_lang = [], []
    a_p, a_b = run(hold["QueryText"].tolist(), hold, cache)
    rows += [("E1a", "BM25", rank_metrics(a_b)), ("E1a", method_name(), rank_metrics(a_p))]

    xl = hold[hold["script"] != "Latin"].reset_index(drop=True)
    b_p, b_b = run(xl["answer"].tolist(), xl, cache)
    rows += [("E1b", "BM25", rank_metrics(b_b)), ("E1b", method_name(), rank_metrics(b_p))]
    for lang, g in xl.groupby("lang"):
        k = g.index.to_numpy()
        mp, mb = rank_metrics([b_p[i] for i in k]), rank_metrics([b_b[i] for i in k])
        by_lang.append((lang, len(k), mb["hit@5"], mp["hit@5"], mp["mrr@10"]))
    by_lang.sort(key=lambda r: -r[1])

    md = "| Setup | Method | n | Hit@1 | Hit@5 | MRR@10 |\n|---|---|---|---|---|---|\n"
    md += "".join(f"| {s} | {m} | {r['n']} | {r['hit@1']} | {r['hit@5']} | {r['mrr@10']} |\n" for s, m, r in rows)
    md += f"\n| E1b language | n | BM25 Hit@5 | {method_name()} Hit@5 | {method_name()} MRR@10 |\n|---|---|---|---|---|\n"
    md += "".join(f"| {l} | {n} | {b} | {p} | {m} |\n" for l, n, b, p, m in by_lang)
    save("e1_retrieval", {"rows": [{"setup": s, "method": m, **r} for s, m, r in rows], "by_language": by_lang}, md)


if __name__ == "__main__":
    main()
