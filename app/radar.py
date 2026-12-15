"""Outbreak Radar (problem watch).

Describe a problem in any language -> embed once (0 calls if cached) ->
every past call whose question is within THETA -> counts by state x month
-> divided by that state-month's total KCC calls -> spike score against
the state's own past. Plain counting and z-scores: no model.

Spike score ("as if live": only past months are used)
  baseline = the state's previous BASE_OBS *observed* months (needs >= MIN_BASE)
  z        = (rate - mean) / max(std, floor)
  flagged  = z >= Z_FLAG and matches >= MIN_COUNT
`floor` stops a flat-zero baseline from turning 1 call into z = infinity.

Why "observed" months: the 1M-row Hugging Face copy holds only 2-4 whole
months per year (e.g. 2022 = Feb, Apr, Sep, Oct), so a calendar window would
almost never have a baseline. Months with no data are gaps, never zeros.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from app.index import get_index
from app.param2 import embedder_name

THETA = float(os.getenv("RADAR_THETA", "0.60"))
Z_FLAG = float(os.getenv("RADAR_Z", "3.0"))
MIN_COUNT = int(os.getenv("RADAR_MIN_COUNT", "5"))
BASE_OBS = int(os.getenv("RADAR_BASE_OBS", "8"))
MIN_BASE = int(os.getenv("RADAR_MIN_BASE", "3"))


def _title(s: str) -> str:
    return s.title().replace(" And ", " and ")


def _months(totals: pd.DataFrame) -> list[tuple[int, int]]:
    ym = totals[["year", "month"]].drop_duplicates().sort_values(["year", "month"])
    lo, hi = ym.iloc[0], ym.iloc[-1]
    out, y, m = [], int(lo.year), int(lo.month)
    while (y, m) <= (int(hi.year), int(hi.month)):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def spike_scores(rate: np.ndarray, has_data: np.ndarray) -> np.ndarray:
    """z per month against the state's previous BASE_OBS observed months."""
    z = np.full(len(rate), np.nan)
    seen: list[float] = []
    for t in range(len(rate)):
        if not has_data[t]:
            continue
        past = seen[-BASE_OBS:]
        if len(past) >= MIN_BASE:
            mu, sd = float(np.mean(past)), float(np.std(past))
            sd = max(sd, 0.5 * mu, 1.0)  # floor, in matches per 1,000 calls
            z[t] = (rate[t] - mu) / sd
        seen.append(float(rate[t]))
    return z


def watch_vector(v: np.ndarray, text: str, model_calls: int, theta: float | None = None) -> dict:
    idx = get_index()
    theta = THETA if theta is None else theta
    sims = idx.question_scores(v)
    matched_q = np.flatnonzero(sims >= theta)
    calls = idx.calls
    hit = np.isin(calls["qid"].to_numpy(), matched_q)
    m = calls.loc[hit, ["qid", "state", "district", "year", "month"]].copy()
    m["sim"] = sims[m["qid"].to_numpy()]

    months = _months(idx.totals)
    mi = {ym: i for i, ym in enumerate(months)}
    states = sorted(s for s in idx.totals["state"].unique() if s not in ("NA", "0"))
    tot = np.zeros((len(states), len(months)))
    cnt = np.zeros((len(states), len(months)))
    si = {s: i for i, s in enumerate(states)}
    for r in idx.totals.itertuples():
        if r.state in si and (r.year, r.month) in mi:
            tot[si[r.state], mi[(r.year, r.month)]] = r.total
    g = m.groupby(["state", "year", "month"]).size()
    for (s, y, mo), c in g.items():
        if s in si and (y, mo) in mi:
            cnt[si[s], mi[(y, mo)]] = c

    has = tot >= 50  # a state-month needs enough calls to say anything
    rate = np.where(has, cnt / np.maximum(tot, 1) * 1000, 0.0)  # per 1,000 calls
    z = np.vstack([spike_scores(rate[i], has[i]) for i in range(len(states))])
    flag = (z >= Z_FLAG) & (cnt >= MIN_COUNT)

    nat_tot, nat_cnt = tot.sum(0), cnt.sum(0)
    nat_has = nat_tot >= 500
    nat_rate = np.where(nat_has, nat_cnt / np.maximum(nat_tot, 1) * 1000, 0.0)

    spikes = [
        {
            "state": _title(states[i]),
            "key": states[i],
            "year": months[t][0],
            "month": months[t][1],
            "z": round(float(z[i, t]), 1),
            "matches": int(cnt[i, t]),
            "rate": round(float(rate[i, t]), 2),
        }
        for i, t in zip(*np.nonzero(flag))
    ]
    spikes.sort(key=lambda s: -s["z"])

    # Top-matching distinct questions, as glass-box evidence.
    top = m.sort_values("sim", ascending=False).drop_duplicates("qid").head(12)
    examples = [
        {
            "question": idx.questions.at[int(r.qid), "question"],
            "score": round(float(r.sim), 3),
            "calls": int((m["qid"] == r.qid).sum()),
        }
        for r in top.itertuples()
    ]
    return {
        "query": text,
        "theta": theta,
        "months": [f"{y}-{mo:02d}" for y, mo in months],
        "states": [{"key": s, "name": _title(s)} for s in states],
        "count": cnt.astype(int).tolist(),
        "total": tot.astype(int).tolist(),
        "rate": [[round(float(x), 3) if h else None for x, h in zip(r, hr)] for r, hr in zip(rate, has)],
        "z": [[None if np.isnan(x) else round(float(x), 2) for x in row] for row in z],
        "flag": flag.tolist(),
        "national": {
            "count": nat_cnt.astype(int).tolist(),
            "rate": [round(float(x), 3) if h else None for x, h in zip(nat_rate, nat_has)],
        },
        "spikes": spikes[:40],
        "examples": examples,
        "glass": {
            "model_calls": model_calls,
            "embedder": embedder_name(),
            "matched_questions": int(len(matched_q)),
            "matched_calls": int(hit.sum()),
            "params": {"theta": theta, "z_flag": Z_FLAG, "min_count": MIN_COUNT, "baseline_observed_months": BASE_OBS, "min_baseline": MIN_BASE},
        },
    }


def calls_for(v: np.ndarray, state: str, year: int, month: int, theta: float | None = None, n: int = 15) -> list[dict]:
    """The matching calls behind one map cell (evidence drill-down). 0 model calls."""
    idx = get_index()
    theta = THETA if theta is None else theta
    sims = idx.question_scores(v)
    c = idx.calls
    sel = c[(c["state"] == state) & (c["year"] == year) & (c["month"] == month)].copy()
    sel["sim"] = sims[sel["qid"].to_numpy()]
    sel = sel[sel["sim"] >= theta]
    agg = (
        sel.groupby(["qid", "district"]).agg(calls=("sim", "size"), sim=("sim", "first"), crop=("crop", "first"))
        .reset_index().sort_values(["sim", "calls"], ascending=False).head(n)
    )
    return [
        {
            "question": idx.questions.at[int(r.qid), "question"],
            "district": _title(r.district),
            "crop": r.crop,
            "calls": int(r.calls),
            "score": round(float(r.sim), 3),
        }
        for r in agg.itertuples()
    ]
