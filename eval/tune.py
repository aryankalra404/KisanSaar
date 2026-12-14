"""Tune the two thresholds from hand labels instead of guessing.

  python -m eval.tune theta-sample   # radar: sample calls across similarity bands to judge
  python -m eval.label_server        # judge them (about this problem: yes / no)
  python -m eval.tune theta          # recommend RADAR_THETA
  python -m eval.tune minsim         # recommend ASK_MIN_SIM from the E2 judgements

theta: for each radar problem (examples + E6 events), up to PER_BAND past
questions are sampled from every 0.05-wide similarity band from 0.30 to 0.95.
Because each band is sampled evenly, precision above a threshold is estimated
by weighting every band by how many calls it really holds. The recommendation
is the lowest threshold whose estimated precision is >= TARGET (keeps recall
as high as possible).

minsim: from E2, the share of questions whose top-1 result was judged
relevant, by the top-1 similarity. The recommendation is the lowest score bin
from which Hit@1 stays >= MIN_HIT.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.index import get_index
from eval.common import query_vectors, save
from eval.labels import read_labels, read_tasks, write_tasks

ROOT = Path(__file__).resolve().parent.parent
BANDS = np.round(np.arange(0.30, 0.951, 0.05), 2)
PER_BAND = 4
TARGET = 0.80
MIN_HIT = 0.5
MIN_JUDGED = 40  # no recommendation from fewer judgements than this


def problems() -> list[str]:
    from eval.e6_backtest import EVENTS

    ex = json.loads((ROOT / "app" / "resources" / "examples.json").read_text(encoding="utf-8"))
    return list(dict.fromkeys([e["q"] for e in ex["radar"]] + [e["query"] for e in EVENTS]))


def theta_sample() -> None:
    idx = get_index()
    probs = problems()
    V = query_vectors(probs)
    rng = np.random.default_rng(3)
    calls = idx.call_counts
    items, bands = [], []
    for p, v in zip(probs, V):
        s = idx.question_scores(v)
        for lo in BANDS[:-1]:
            inb = np.flatnonzero((s >= lo) & (s < lo + 0.05))
            bands.append({"problem": p, "band": float(lo), "questions": int(len(inb)), "calls": int(calls[inb].sum())})
            for q in rng.choice(inb, min(PER_BAND, len(inb)), replace=False) if len(inb) else []:
                items.append({"key": f"{p}|{int(q)}", "group": p, "prompt": p, "hint": f"similarity band {lo:.2f}–{lo + 0.05:.2f}",
                              "item": idx.questions.at[int(q), "question"], "band": float(lo), "score": round(float(s[q]), 3)})
    write_tasks("theta", items, bands=bands)


def theta() -> None:
    tasks, labels = read_tasks("theta"), read_labels("theta")
    it = pd.DataFrame(tasks.get("items", []))
    if it.empty or not any(k in labels for k in it["key"]):
        print("No judgements yet: run `python -m eval.tune theta-sample`, then judge with `python -m eval.label_server`.")
        return
    it["y"] = it["key"].map(labels)
    it = it.dropna(subset=["y"])
    if len(it) < MIN_JUDGED:
        print(f"Only {len(it)} judged; judge at least {MIN_JUDGED} before trusting a threshold.")
        return
    bands = pd.DataFrame(tasks["bands"])
    # precision per (problem, band), weighted by the calls in that band
    pb = it.groupby(["prompt", "band"])["y"].agg(["mean", "size"]).reset_index().rename(columns={"prompt": "problem"})
    pb = pb.merge(bands, on=["problem", "band"])
    rows = []
    for t in BANDS[:-1]:
        sel = pb[pb["band"] >= t - 1e-9]
        w = sel["calls"].sum()
        prec = float((sel["mean"] * sel["calls"]).sum() / w) if w else float("nan")
        rel_calls = float((sel["mean"] * sel["calls"]).sum())
        rows.append({"theta": float(t), "est_precision": round(prec, 3), "est_relevant_calls": int(rel_calls), "judged": int(sel["size"].sum())})
    df = pd.DataFrame(rows)
    ok = df[df["est_precision"] >= TARGET]
    rec = float(ok["theta"].min()) if len(ok) else None
    md = (f"{len(it)} judged calls over {it['prompt'].nunique()} problems. Precision above each threshold is estimated by weighting "
          "each similarity band by its real number of calls.\n\n| θ | est. precision | est. relevant calls kept | judged |\n|---|---|---|---|\n")
    md += "".join(f"| {r.theta:.2f} | {r.est_precision:.2f} | {r.est_relevant_calls:,} | {r.judged} |\n" for r in df.itertuples())
    md += f"\n**Recommended `RADAR_THETA` = {rec:.2f}** (lowest θ with estimated precision ≥ {TARGET}).\n" if rec is not None else f"\nNo θ reaches precision {TARGET}.\n"
    save("tune_theta", {"rows": rows, "recommended": rec}, md)


def minsim() -> None:
    tasks, labels = read_tasks("e2"), read_labels("e2")
    rows = []
    for run in tasks.get("runs", []):
        k = f"{run['id']}|{run['top'][0]}"
        if k in labels:
            rows.append({"best": run["best"], "hit1": bool(labels[k])})
    if not rows:
        print("No E2 judgements yet.")
        return
    if len(rows) < MIN_JUDGED:
        print(f"Only {len(rows)} E2 questions have a judged top-1; need at least {MIN_JUDGED}.")
        return
    df = pd.DataFrame(rows)
    edges = np.round(np.arange(0.2, 1.01, 0.05), 2)
    df["bin"] = pd.cut(df["best"], edges, right=False)
    tab = df.groupby("bin", observed=True)["hit1"].agg(["mean", "size"]).reset_index()
    rec = None
    for i in range(len(tab)):
        if (tab["mean"].iloc[i:] >= MIN_HIT).all():
            rec = float(tab["bin"].iloc[i].left)
            break
    md = "| Top-1 similarity | n | Hit@1 |\n|---|---|---|\n" + "".join(f"| {r.bin} | {r.size} | {r.mean:.2f} |\n" for r in tab.itertuples())
    md += f"\n**Recommended `ASK_MIN_SIM` = {rec:.2f}** (Hit@1 ≥ {MIN_HIT} from here up; below it, Ask says \"no close match\").\n" if rec is not None else "\nNo stable cut-off yet.\n"
    save("tune_minsim", {"recommended": rec, "n": len(df)}, md)


if __name__ == "__main__":
    {"theta-sample": theta_sample, "theta": theta, "minsim": minsim}[sys.argv[1]]()
