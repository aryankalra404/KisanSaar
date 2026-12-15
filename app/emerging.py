"""Emerging issues: what suddenly grew in a state this month?  (0 model calls)

Uses only the stored question vectors, so it costs no Param 2 calls at all.

For one state and month ("as if live": only earlier months are used):
  1. Take that month's calls and group their questions: greedy leader
     clustering on cosine >= TAU (most-asked questions lead).
  2. Each group gets a centre (the call-weighted mean vector). Calls from this
     month and from the baseline months are each assigned to their nearest
     centre (if within TAU). Baseline = the same season (+-1 calendar month)
     in up to SEASON_YEARS earlier years when at least MIN_SEASON such months
     exist, so wheat sowing in November isn't "new" every November. Otherwise
     the state's previous BASE_OBS observed months, and the result says so.
  3. Compare the group's share of all calls now with its share before:
       expected = before_share * calls_now
       score    = (calls - expected) / sqrt(expected + 1)     (Poisson-style)
     Flagged when score >= Z, lift >= LIFT and calls >= MIN_COUNT.
  4. The label is the group's most central real question (no text is written).
"""
from __future__ import annotations

import os
import re
from functools import lru_cache

import numpy as np
import pandas as pd

from app.index import get_index
from app.radar import BASE_OBS, MIN_BASE

TAU = float(os.getenv("EMERGE_TAU", "0.80"))
Z = float(os.getenv("EMERGE_Z", "3.0"))
LIFT = float(os.getenv("EMERGE_LIFT", "2.0"))
MIN_COUNT = int(os.getenv("EMERGE_MIN_COUNT", "5"))
SEASON_YEARS = int(os.getenv("EMERGE_SEASON_YEARS", "6"))
MIN_SEASON = int(os.getenv("EMERGE_MIN_SEASON", "2"))
MIN_TOTAL = 50  # a state-month with fewer raw calls counts as "no data" (same rule as the radar)
MAX_GROUPS = 600
CUT_OFF = re.compile(r"(?:\b(?:in|of|the|for|to|about|regarding|on|and|with)|…|\.\.\.)\s*$")
# "Problems only" leaves out admin calls (schemes, insurance, loans), which
# spike with policy deadlines rather than in the field. Phone-number and
# helpline questions stay in: "locust control room contact number" was the
# clearest locust signal in Rajasthan, July 2020.
ADMIN_TYPES = {"Government Schemes", "Crop Insurance", "Credit", "Training and Exposure Visits",
               "Market Information", "Weather"}
ADMIN_RE = re.compile(
    r"\b(?:yojana|yojna|scheme|samman|nidhi|pm[ -]?kisan|beneficiary|kcc card|kisan credit|loan|insurance|bima|"
    r"pmfby|subsidy|application status|registration|e-?kyc|aadhaar|account|installment|instalment)\b"
)  # questions beyond this many groups are left unclustered (rarely reached)


def _title(s: str) -> str:
    return s.title().replace(" And ", " and ")


@lru_cache(maxsize=64)
def observed_months(state: str) -> list[tuple[int, int, int]]:
    """(year, month, total raw calls) for every month with data, oldest first."""
    t = get_index().totals
    t = t[(t["state"] == state) & (t["total"] >= MIN_TOTAL)].sort_values(["year", "month"])
    return [(int(y), int(m), int(n)) for y, m, n in t[["year", "month", "total"]].itertuples(index=False)]


def months_for(state: str) -> list[dict]:
    obs = observed_months(state)
    return [{"year": y, "month": m, "total": n, "has_baseline": i >= MIN_SEASON} for i, (y, m, n) in enumerate(obs)]


@lru_cache(maxsize=1)
def _admin_qids() -> np.ndarray:
    q = get_index().questions["question"]
    mask = np.zeros(len(q), bool)
    mask[q.str.contains(ADMIN_RE).to_numpy()] = True
    return mask


def _month_calls(state: str, months: list[tuple[int, int]], problems_only: bool) -> pd.DataFrame:
    idx = get_index()
    c = idx.calls
    key = c["year"].to_numpy() * 100 + c["month"].to_numpy()
    want = np.isin(key, [y * 100 + m for y, m in months]) & (c["state"].to_numpy() == state)
    sel = c.loc[want, ["qid", "district", "qtype"]]
    keep = idx.qdone[sel["qid"].to_numpy()]
    if problems_only:
        keep &= ~sel["qtype"].isin(ADMIN_TYPES).to_numpy() & ~_admin_qids()[sel["qid"].to_numpy()]
    return sel[keep]


def _leaders(vecs: np.ndarray, order: np.ndarray) -> list[int]:
    """Greedy leader clustering: a question starts a new group unless it is
    within TAU of an existing leader. Returns leader positions."""
    leaders: list[int] = []
    L = np.zeros((MAX_GROUPS, vecs.shape[1]), np.float32)
    for i in order:
        if leaders and float((L[: len(leaders)] @ vecs[i]).max()) >= TAU:
            continue
        if len(leaders) == MAX_GROUPS:
            break
        L[len(leaders)] = vecs[i]
        leaders.append(int(i))
    return leaders


def _assign(vecs: np.ndarray, centres: np.ndarray) -> np.ndarray:
    """Nearest centre per row, or -1 if none is within TAU."""
    if not len(vecs):
        return np.zeros(0, int)
    s = vecs @ centres.T
    best = s.argmax(1)
    best[s[np.arange(len(s)), best] < TAU] = -1
    return best


def emerging(state: str, year: int, month: int, top: int = 10, problems_only: bool = True) -> dict:
    idx = get_index()
    obs = observed_months(state)
    pos = next((i for i, (y, m, _) in enumerate(obs) if (y, m) == (year, month)), None)
    if pos is None:
        return {"state": state, "year": year, "month": month, "issues": [], "note": "No data for this state and month."}
    total_now = obs[pos][2]
    season = [o for o in obs[:pos] if 0 < year - o[0] <= SEASON_YEARS
              and min((o[1] - month) % 12, (month - o[1]) % 12) <= 1]
    seasonal = len(season) >= MIN_SEASON
    base = season if seasonal else obs[max(0, pos - BASE_OBS) : pos]
    glass = {
        "model_calls": 0,
        "params": {"tau": TAU, "z": Z, "lift": LIFT, "min_count": MIN_COUNT, "baseline_months": BASE_OBS},
        "problems_only": problems_only,
        "baseline": [f"{y}-{m:02d}" for y, m, _ in base],
        "baseline_kind": "same season, earlier years" if seasonal else "previous months (no same-season data)",
    }
    if len(base) < (MIN_SEASON if seasonal else MIN_BASE):
        return {"state": state, "year": year, "month": month, "issues": [], "glass": glass,
                "note": f"Not enough earlier months to compare with (need {MIN_BASE}, have {len(base)})."}
    total_base = sum(n for *_, n in base)

    now = _month_calls(state, [(year, month)], problems_only)
    q_now = now["qid"].value_counts()
    qids = q_now.index.to_numpy()
    w = q_now.to_numpy().astype(np.float32)
    V = idx.qvec[qids].astype(np.float32)
    leaders = _leaders(V, np.argsort(-w, kind="stable"))
    if not leaders:
        return {"state": state, "year": year, "month": month, "issues": [], "glass": glass, "note": "No embedded questions this month."}

    # centres: call-weighted mean of the questions nearest each leader
    first = _assign(V, V[leaders])
    C = np.zeros((len(leaders), V.shape[1]), np.float32)
    np.add.at(C, first[first >= 0], V[first >= 0] * w[first >= 0, None])
    C /= np.maximum(np.linalg.norm(C, axis=1, keepdims=True), 1e-9)

    g_now = _assign(V, C)
    k_now = np.bincount(g_now[g_now >= 0], weights=w[g_now >= 0], minlength=len(C))

    then = _month_calls(state, [(y, m) for y, m, _ in base], problems_only)
    q_then = then["qid"].value_counts()
    g_then = _assign(idx.qvec[q_then.index.to_numpy()].astype(np.float32), C)
    wt = q_then.to_numpy().astype(np.float64)
    k_then = np.bincount(g_then[g_then >= 0], weights=wt[g_then >= 0], minlength=len(C))

    p0 = (k_then + 0.5) / (total_base + 1.0)  # smoothed share before
    expected = p0 * total_now
    score = (k_now - expected) / np.sqrt(expected + 1.0)
    lift = (k_now / total_now) / p0
    flagged = (score >= Z) & (lift >= LIFT) & (k_now >= MIN_COUNT)

    order = [g for g in np.argsort(-score) if k_now[g] >= MIN_COUNT][:top]
    # district counts per group (map each call's qid to its group)
    g_of_qid = dict(zip(qids.tolist(), g_now.tolist()))
    now = now.assign(g=now["qid"].map(g_of_qid))

    issues = []
    for g in order:
        members = np.flatnonzero(g_now == g)
        cent = V[members] @ C[g]
        # label: the most central question that reads as complete (the logs
        # often cut questions off, e.g. "nutrient management in")
        texts = [idx.questions.at[int(qids[i]), "question"] for i in members]
        whole = np.array([len(t) >= 12 and not CUT_OFF.search(t) for t in texts])
        label_i = members[int(np.argmax(cent + whole))]
        ex = members[np.argsort(-(w[members] + cent))][:4]
        dist = now.loc[now["g"] == g, "district"].value_counts()
        issues.append({
            "qid": int(qids[label_i]),
            "label": idx.questions.at[int(qids[label_i]), "question"],
            "calls": int(k_now[g]),
            "per_1000": round(1000 * k_now[g] / total_now, 2),
            "per_1000_before": round(1000 * k_then[g] / total_base, 2),
            "calls_before": int(k_then[g]),
            "lift": round(float(lift[g]), 1),
            "score": round(float(score[g]), 1),
            "flag": bool(flagged[g]),
            "questions": int(len(members)),
            "examples": [{"question": idx.questions.at[int(qids[i]), "question"], "calls": int(w[i])} for i in ex if i != label_i][:3],
            "districts": [{"district": _title(d), "calls": int(n)} for d, n in dist.head(3).items() if d not in ("NA", "0")],
        })
    glass.update({"groups": len(C), "questions": int(len(qids)), "calls_now": int(w.sum()), "total_now": total_now, "total_before": total_base})
    return {"state": state, "state_name": _title(state), "year": year, "month": month, "issues": issues, "glass": glass,
            "flagged": int(sum(i["flag"] for i in issues))}
