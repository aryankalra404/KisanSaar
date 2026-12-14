"""E2: the human test set (eval/testset_e2.csv, 206 farmer-style questions in
11 languages, romanised and code-mixed, some misspelt).

  python -m eval.e2_testset run     # retrieve; automatic proxy table; write judging tasks
  python -m eval.label_server       # people judge the top 5 per question (relevant or not)
  python -m eval.e2_testset score   # human metrics from the judgements

`run` embeds each question once (MC-4, cached) and takes the 10 nearest past
questions. Two kinds of numbers come out, and they are never mixed:
  - automatic proxy (no people): share of top-5 results whose KCC crop matches
    the expected crop, for Param 2 and for BM25 over the same questions;
  - human (after judging): P@5, Hit@1, Hit@5 and MRR@5 per language and style.

The questions were drafted with help from an AI assistant and must be checked
by native speakers before results are reported (see the README disclosure).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.index import get_index
from eval.common import BM25, crop_match, method_name, query_vectors, question_labels, results_dir, save
from eval.labels import read_labels, read_tasks, write_tasks

ROOT = Path(__file__).resolve().parent.parent
TESTSET = ROOT / "eval" / "testset_e2.csv"
K = 10


def load() -> pd.DataFrame:
    return pd.read_csv(TESTSET, dtype=str).fillna("")


def top_answer(idx, qid: int) -> str:
    rows = idx.answers_by_qid.get(qid)
    if rows is None or not len(rows):
        return ""
    a = idx.answers.iloc[rows].sort_values("count", ascending=False)
    return str(a.iloc[0]["answer"])[:300]


def run() -> None:
    idx = get_index()
    ts = load()
    V = query_vectors(ts["query"].tolist())
    crops, _ = question_labels(idx.calls, len(idx.questions))
    print("building BM25 over past questions …")
    bm25 = BM25(idx.questions["question"].tolist())

    items, per = [], []
    for r, v in zip(ts.itertuples(index=False), V):
        s = idx.question_scores(v)
        top = np.argpartition(-s, K)[:K]
        top = top[np.argsort(-s[top])]
        b = bm25.scores(r.query)
        btop = np.argsort(-b)[:K] if b.max() > 0 else np.array([], int)
        per.append({"id": r.id, "lang": r.lang, "style": r.style, "best": float(s[top[0]]),
                    "p_crop5": float(crop_match(crops[top[:5]], r.crop).mean()),
                    "b_crop5": float(crop_match(crops[btop[:5]], r.crop).mean()) if len(btop) else 0.0,
                    "top": [int(q) for q in top]})
        for rank, q in enumerate(top[:5], 1):
            items.append({"key": f"{r.id}|{int(q)}", "group": r.id, "rank": rank,
                          "prompt": r.query, "hint": f"{r.gloss_en} · expected: {r.crop.split('|')[0]}, {r.problem} · {r.lang}, {r.style}",
                          "item": idx.questions.at[int(q), "question"], "detail": top_answer(idx, int(q)),
                          "score": round(float(s[q]), 3)})
    write_tasks("e2", items, runs=per)

    df = pd.DataFrame(per)
    df["group"] = np.where(df["style"] == "native", df["lang"], df["style"])
    rows = [(g, d) for g, d in df.groupby("group", sort=False)] + [("**All**", df)]
    md = ("**Automatic proxy, not human judgement:** share of the top 5 past questions whose KCC crop matches the "
          f"question's expected crop ({method_name()} vs BM25 over the same {len(idx.questions):,} past questions).\n\n"
          f"| Language / style | n | {method_name()} crop match@5 | BM25 crop match@5 |\n|---|---|---|---|\n")
    md += "".join(f"| {g} | {len(d)} | {d['p_crop5'].mean():.2f} | {d['b_crop5'].mean():.2f} |\n" for g, d in rows)
    save("e2_proxy", {"rows": per}, md)


def score() -> None:
    tasks = read_tasks("e2")
    labels = read_labels("e2")
    ts = load().set_index("id")
    out = []
    for run in tasks.get("runs", []):
        keys = [f"{run['id']}|{q}" for q in run["top"][:5]]
        if not all(k in labels for k in keys):
            continue
        rel = np.array([bool(labels[k]) for k in keys])
        first = int(np.argmax(rel)) + 1 if rel.any() else None
        out.append({"id": run["id"], "lang": ts.at[run["id"], "lang"], "style": ts.at[run["id"], "style"],
                    "p5": rel.mean(), "hit1": bool(rel[0]), "hit5": bool(rel.any()), "rr": 1 / first if first else 0.0,
                    "best": run["best"]})
    if not out:
        print("No fully judged questions yet: run `python -m eval.label_server` and judge the E2 items.")
        return
    df = pd.DataFrame(out)
    df["group"] = np.where(df["style"] == "native", df["lang"], df["style"])
    rows = [(g, d) for g, d in df.groupby("group", sort=False)] + [("**All**", df)]
    md = (f"Human judgements of the top 5 results ({method_name()}), {len(df)} of {len(tasks.get('runs', []))} questions fully judged.\n\n"
          "| Language / style | n | P@5 | Hit@1 | Hit@5 | MRR@5 |\n|---|---|---|---|---|---|\n")
    md += "".join(f"| {g} | {len(d)} | {d['p5'].mean():.2f} | {d['hit1'].mean():.2f} | {d['hit5'].mean():.2f} | {d['rr'].mean():.2f} |\n" for g, d in rows)
    save("e2_testset", {"rows": out}, md)


if __name__ == "__main__":
    {"run": run, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "run"]()
