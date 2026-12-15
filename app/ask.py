"""Ask: any-language question -> expert-consensus answer, in the user's script
where one exists.

One model call (the query embedding, 0 if cached). Everything after is plain
code: cosine search, greedy grouping of answer vectors, counting, Unicode
rules and the safety list.
"""
from __future__ import annotations

import os
from collections import Counter

import numpy as np
import pandas as pd

from app import safety
from app.index import Index, get_index
from app.lang import STATE_SCRIPT, detect_script, script_to_lang
from app.param2 import embedder_name

TOP_Q = int(os.getenv("ASK_TOP_QUESTIONS", "60"))  # nearest past questions
TOP_A = int(os.getenv("ASK_TOP_ANSWERS", "40"))  # answers that go into grouping
TAU = float(os.getenv("ASK_GROUP_TAU", "0.80"))  # answer-to-group cosine to join a group
MIN_SIM = float(os.getenv("ASK_MIN_SIM", "0.45"))  # below this: "no close match"
RECENCY = float(os.getenv("ASK_RECENCY", "0.03"))  # light boost for newer answers
FIRST_YEAR, LAST_YEAR = 2009, 2024


def _title(s: str) -> str:
    return s.title().replace(" And ", " and ")


def _candidates(idx: Index, sims: np.ndarray, state: str | None, crop: str | None) -> tuple[pd.DataFrame, list[str]]:
    k = min(TOP_Q, int((sims > -1).sum()))
    top = np.argpartition(-sims, k - 1)[:k]
    top = top[np.argsort(-sims[top])]
    pos, qsim = [], []
    for q in top:
        p = idx.answers_by_qid.get(int(q))
        if p is not None:
            pos.extend(p)
            qsim.extend([sims[q]] * len(p))
    cand = idx.answers.iloc[pos].copy()
    cand["sim"] = np.asarray(qsim, np.float32)
    notes = []
    if state:
        f = cand[cand["state"] == state.upper()]
        if len(f) >= 3:
            cand = f
        else:
            notes.append(f"Few close matches from {_title(state)}, so answers from all states are shown.")
    if crop:
        f = cand[cand["crop"].str.contains(crop, case=False, regex=False)]
        if len(f) >= 3:
            cand = f
        else:
            notes.append(f"Few close matches for {crop}, so all crops are shown.")
    # Same answer text under several matched questions: merge it.
    merged = (
        cand.groupby("tid", sort=False)
        .agg(
            answer=("answer", "first"),
            count=("count", "sum"),
            sim=("sim", "max"),
            states=("state", lambda s: sorted(set(s))),
            crop=("crop", "first"),
            qtype=("qtype", "first"),
            year_min=("year_min", "min"),
            year_max=("year_max", "max"),
            script=("script", "first"),
            lang=("lang", "first"),
            qid=("qid", "first"),
        )
        .reset_index()
    )
    recency = RECENCY * (merged["year_max"] - FIRST_YEAR) / (LAST_YEAR - FIRST_YEAR)
    merged["score"] = merged["sim"] + recency
    merged = merged.sort_values("score", ascending=False).head(TOP_A).reset_index(drop=True)
    return merged, notes


def _group(idx: Index, cand: pd.DataFrame) -> tuple[list[list[int]], np.ndarray, np.ndarray]:
    """Greedy grouping: each answer joins the first group whose centroid is
    within TAU, else starts a new group. Answers not yet embedded stay alone."""
    vecs, ok = idx.answer_vectors(cand["tid"].to_numpy())
    groups: list[list[int]] = []
    cents: list[np.ndarray] = []
    for i in range(len(cand)):
        if ok[i] and cents:
            s = np.array([c @ vecs[i] for c in cents])
            j = int(np.argmax(s))
            if s[j] >= TAU:
                groups[j].append(i)
                c = vecs[groups[j]].mean(0)
                cents[j] = c / (np.linalg.norm(c) or 1)
                continue
        groups.append([i])
        cents.append(vecs[i] if ok[i] else np.zeros(vecs.shape[1], np.float32))
    return groups, vecs, ok


def _pick(cand: pd.DataFrame, members: list[int], vecs, ok, want_script: str) -> tuple[int, bool]:
    """Representative: the weighted medoid, preferring the user's script and an
    answer with no red safety flag. Returns (row, in_user_script)."""
    def medoid(rows: list[int]) -> int:
        if len(rows) == 1:
            return rows[0]
        w = cand.loc[rows, "count"].to_numpy(float)
        v = vecs[rows]
        score = (v @ v.T * w[None, :]).sum(1) if ok[rows].all() else w
        return rows[int(np.argmax(score))]

    def clean(rows: list[int]) -> list[int]:
        return [r for r in rows if safety.worst(safety.check(cand.at[r, "answer"], cand.at[r, "crop"])) != "red"]

    same = [r for r in members if cand.at[r, "script"] == want_script]
    for pool, in_script in ((clean(same), True), (clean(members), False), (same, True), (members, False)):
        if pool:
            return medoid(pool), in_script
    return members[0], False


def _card(cand: pd.DataFrame, rows: list[int], rep: int, in_script: bool, want_lang: str) -> dict:
    sub = cand.loc[rows]
    states = Counter(s for ss in sub["states"] for s in ss)
    r = cand.loc[rep]
    flags = safety.check(r["answer"], r["crop"], int(r["year_max"]))
    return {
        "answer": r["answer"],
        "lang": r["lang"],
        "script": r["script"],
        "in_your_language": bool(in_script),
        "your_language": want_lang,
        "agree": int(sub["count"].sum()),  # past KCC answers (calls), not distinct experts
        "distinct_texts": len(rows),
        "years": [int(sub["year_min"].min()), int(sub["year_max"].max())],
        "states": [_title(s) for s, _ in states.most_common(3)],
        "crop": r["crop"],
        "qtype": r["qtype"],
        "safety": flags,
        "safety_level": safety.worst(flags),
        "members": [
            {"answer": cand.at[i, "answer"], "lang": cand.at[i, "lang"], "count": int(cand.at[i, "count"])}
            for i in rows[:8]
        ],
    }


def ask_vector(
    v: np.ndarray,
    text: str,
    model_calls: int,
    state: str | None = None,
    crop: str | None = None,
    advisor: bool = False,
) -> dict:
    idx = get_index()
    if advisor and state and state.upper() in STATE_SCRIPT:
        want_script = STATE_SCRIPT[state.upper()]
    else:
        want_script = detect_script(text)
        if want_script == "Unknown":
            want_script = "Latin"
    want_lang = script_to_lang(want_script, state)

    sims = idx.question_scores(v)
    best = float(sims.max())
    k = min(15, int((sims > -1).sum()))
    topq = np.argpartition(-sims, k - 1)[:k]
    topq = topq[np.argsort(-sims[topq])]
    evidence = [
        {"question": idx.questions.at[int(q), "question"], "score": round(float(sims[q]), 3), "calls": int(idx.call_counts[q])}
        for q in topq
    ]
    glass = {
        "model_calls": model_calls,
        "embedder": embedder_name(),
        "matched_questions": evidence,
        "best_score": round(best, 3),
        "script_detected": detect_script(text),
        "answer_language_wanted": want_lang,
        "params": {"top_questions": TOP_Q, "top_answers": TOP_A, "group_tau": TAU, "min_sim": MIN_SIM},
    }
    if best < MIN_SIM:
        return {"query": text, "no_match": True, "glass": glass, "notes": []}

    cand, notes = _candidates(idx, sims, state, crop)
    groups, vecs, ok = _group(idx, cand)
    # Rank groups by calls that gave them, weighted by how well they matched.
    weight = [float((cand.loc[g, "count"] * cand.loc[g, "sim"]).sum()) for g in groups]
    order = np.argsort(weight)[::-1]
    cards = []
    for gi in order[:3]:
        rows = groups[gi]
        rep, in_script = _pick(cand, rows, vecs, ok, want_script)
        cards.append(_card(cand, rows, rep, in_script, want_lang))
    glass["answers_grouped"] = int(len(cand))
    glass["groups"] = int(len(groups))
    return {"query": text, "no_match": False, "consensus": cards[0], "alternatives": cards[1:], "glass": glass, "notes": notes}
