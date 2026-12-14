"""E3: does consensus help?  Blind pairwise: the single nearest past answer
(top-1) vs KisanSaar's consensus answer, for 40 test questions.

  python -m eval.e3_consensus run     # build 40 blind A/B pairs + safety counts
  python -m eval.label_server         # people pick A, B or tie (they never see which is which)
  python -m eval.e3_consensus score   # unblind and count wins

Top-1 = the most-given answer to the closest past question (in the farmer's
state when it has one, like Ask). Consensus = what Ask shows. The 40 questions
are taken round-robin across languages from eval/testset_e2.csv, skipping
questions where Ask finds no close match. Pairs whose two answers are the same
text are counted as ties without judging. Banned / restricted pesticide
mentions in each arm are counted automatically with the official list.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from app import safety
from app.ask import ask_vector
from app.index import get_index
from eval.common import method_name, query_vectors, save
from eval.e2_testset import load
from eval.labels import read_labels, read_tasks, write_tasks

N = 40


def round_robin(ts: pd.DataFrame) -> pd.DataFrame:
    groups = [g for _, g in ts.groupby("lang", sort=False)]
    order = []
    for i in range(max(len(g) for g in groups)):
        order += [g.index[i] for g in groups if i < len(g)]
    return ts.loc[order]


def top1(idx, sims: np.ndarray, state: str) -> dict | None:
    ans = idx.answers
    for q in np.argsort(-sims)[:50]:
        rows = idx.answers_by_qid.get(int(q))
        if rows is None:
            continue
        a = ans.iloc[rows]
        local = a[a["state"] == state]
        a = (local if len(local) else a).sort_values("count", ascending=False).iloc[0]
        return {"answer": str(a["answer"]), "crop": str(a["crop"]), "year": int(a["year_max"])}
    return None


def run() -> None:
    idx = get_index()
    ts = round_robin(load())
    V = query_vectors(ts["query"].tolist())
    rng = np.random.default_rng(7)
    items, pairs = [], []
    for r, v in zip(ts.itertuples(index=False), V):
        if len(pairs) == N:
            break
        out = ask_vector(v, r.query, 0, state=r.state)
        if out["no_match"]:
            continue
        t1 = top1(idx, idx.question_scores(v), r.state)
        if t1 is None:
            continue
        c = out["consensus"]
        cons = {"answer": c["answer"], "safety": c["safety"]}
        t1["safety"] = safety.check(t1["answer"], t1["crop"], t1["year"])
        same = " ".join(t1["answer"].split()).lower() == " ".join(cons["answer"].split()).lower()
        a_is_cons = bool(rng.integers(2))
        A, B = (cons, t1) if a_is_cons else (t1, cons)
        p = {"key": f"e3-{r.id}", "id": r.id, "lang": r.lang, "identical": same, "a_is_consensus": a_is_cons,
             "top1_red": any(f["severity"] == "red" for f in t1["safety"]),
             "cons_red": any(f["severity"] == "red" for f in cons["safety"]),
             "top1_any": bool(t1["safety"]), "cons_any": bool(cons["safety"])}
        pairs.append(p)
        if not same:
            items.append({"key": p["key"], "group": p["key"], "prompt": r.query, "hint": f"{r.gloss_en} · {r.lang}",
                          "A": A["answer"], "B": B["answer"]})
    write_tasks("e3", items, pairs=pairs)
    print(f"{len(pairs)} pairs ({sum(p['identical'] for p in pairs)} identical, counted as ties)")


def score() -> None:
    tasks, labels = read_tasks("e3"), read_labels("e3")
    pairs = tasks.get("pairs", [])
    win = {"consensus": 0, "top1": 0, "tie": 0}
    judged = 0
    for p in pairs:
        if p["identical"]:
            win["tie"] += 1
            judged += 1
            continue
        v = labels.get(p["key"])
        if v is None:
            continue
        judged += 1
        if v == "tie":
            win["tie"] += 1
        else:
            win["consensus" if (v == "A") == p["a_is_consensus"] else "top1"] += 1
    red = (sum(p["top1_red"] for p in pairs), sum(p["cons_red"] for p in pairs))
    anyf = (sum(p["top1_any"] for p in pairs), sum(p["cons_any"] for p in pairs))
    md = (f"{judged} of {len(pairs)} pairs judged blind ({sum(p['identical'] for p in pairs)} pairs had the same answer and count as ties). Embedder: {method_name()}.\n\n"
          "| Consensus wins | Top-1 wins | Ties | Banned mentions (top-1 / consensus) | Any flagged pesticide (top-1 / consensus) |\n|---|---|---|---|---|\n"
          f"| {win['consensus']} | {win['top1']} | {win['tie']} | {red[0]} / {red[1]} | {anyf[0]} / {anyf[1]} |\n")
    save("e3_consensus", {"wins": win, "judged": judged, "pairs": len(pairs), "banned": red, "flagged": anyf}, md)


if __name__ == "__main__":
    {"run": run, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "run"]()
