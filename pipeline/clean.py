"""Rule-based cleaning of the raw KCC parquet. No model is used.

Outputs (all in data/, git-ignored):
  questions.parquet      one row per unique normalised question  (qid, question)
                          -> embedded once each (MC-1)
  calls.parquet          one row per kept call (qid, state, district, crop,
                          qtype, year, month)                    -> radar counts
  answer_texts.parquet   one row per unique answer text (tid)  -> MC-2
  answers.parquet        one row per unique (qid, answer) pair, with the
                          number of calls that gave it (count)    -> Ask (MC-2)
  holdout.parquet        2,000 rows held out for evaluation (E1)
  totals.parquet         ALL raw calls counted by state x year x month
                          (the radar's normalisation denominator)
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import numpy as np
import pandas as pd

from app.lang import detect_script, script_to_lang

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "data" / "train-00000-of-00001.parquet"
OUT = ROOT / "data"
HOLDOUT_N = 2000
SEED = 42

DROP_QTYPES = {"Weather", "Market Information"}

# Questions that carry no farming content.
JUNK_Q = re.compile(
    r"^(blank call|weather.*|.*\bweather\b.*|.*sms activation.*|ask(ed)? about (gernal|general) information"
    r"|general information|test|na|call drop|.*\bcall (cut|disconnect).*|\W*)$"
)
# Answers that are a brush-off, a thank-you or a phone number, not advice.
JUNK_A = re.compile(
    r"(?:thanks? (?:you )?for calling|blank call|^na$|^information (?:given|provided)\.?$"
    r"|registration process successfully completed|^given data$|^all information provided"
    r"|कॉल करने के लिए धन्यवाद|કોલ કરવા બદલ ધન્યવાદ|some clouds and chance of rain)",
    re.I,
)
CONTACT_ONLY = re.compile(r"(contact|contect|sampark|सम्पर्क|संपर्क).{0,60}\d{6,}", re.I)
LEAD_IN = re.compile(
    r"^\W*(the )?(farmer|farmar|kisan)?\s*(asked|asking|ask|want(s|ed)? to know|wants? information)"
    r"\s*(query\s*)?(about|for|on|regarding|related to)?\s*",
    re.I,
)
TAMIL_QA = re.compile(r"^\s*கேள்வி\s*[:：].*?பதில்\s*[:：]\s*", re.S)


def norm_question(q: str) -> str:
    q = html.unescape(q or "").strip()
    q = re.sub(r"\s+", " ", q)
    q = LEAD_IN.sub("", q)
    q = re.sub(r"^(information|info|tell me|please tell|query)\s+(regarding|about|on|of|related to)\s+", "", q, flags=re.I)
    q = q.strip(" -?.:;,").lower()
    return q


def clean_answer(a: str) -> str:
    a = html.unescape(a or "").strip()
    a = TAMIL_QA.sub("", a)  # Tamil answers repeat the question first
    a = re.sub(r"\s+", " ", a)
    return a.strip()


def is_mojibake(a: str) -> bool:
    return a.count("?") >= 6 and a.count("?") > 0.3 * len(a.replace(" ", ""))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    df = pd.read_parquet(RAW)
    n_raw = len(df)
    df["StateName"] = df["StateName"].fillna("NA").str.strip().str.upper()
    df["DistrictName"] = df["DistrictName"].fillna("NA").str.strip().str.upper()

    # Normalisation denominator: every raw call, junk included.
    totals = (
        df.groupby(["StateName", "year", "month"]).size().rename("total").reset_index()
        .rename(columns={"StateName": "state"})
    )
    totals.to_parquet(OUT / "totals.parquet", index=False)

    df = df[~df["QueryType"].isin(DROP_QTYPES)].copy()
    df["question"] = df["QueryText"].map(norm_question)
    df["answer"] = df["KccAns"].map(clean_answer)

    keep = (
        ~df["question"].str.fullmatch(JUNK_Q)
        & (df["question"].str.len() >= 8)
        & ~df["question"].str.fullmatch(r"[\d\W_]+")
    )
    df = df[keep]
    n_q = len(df)

    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df = df[(df["year"] >= 2009) & df["month"].between(1, 12)]

    # Radar calls: questions are enough; answer quality doesn't matter.
    qcodes, qtext = pd.factorize(df["question"])
    df["qid"] = qcodes.astype(np.int32)
    questions = pd.DataFrame({"qid": np.arange(len(qtext), dtype=np.int32), "question": qtext})
    calls = df[["qid", "StateName", "DistrictName", "Crop", "QueryType", "year", "month"]].rename(
        columns={"StateName": "state", "DistrictName": "district", "Crop": "crop", "QueryType": "qtype"}
    )

    # Ask: needs a real answer.
    a = df[
        (df["answer"].str.len() >= 25)
        & ~df["answer"].str.contains(JUNK_A)
        & ~df["answer"].map(is_mojibake)
        & ~(df["answer"].str.match(CONTACT_ONLY) & (df["answer"].str.len() < 120))
    ].copy()
    n_a = len(a)

    rng = np.random.default_rng(SEED)
    hold_idx = rng.choice(a.index.values, size=HOLDOUT_N, replace=False)
    holdout = a.loc[hold_idx]
    a = a.drop(index=hold_idx)
    # Keep held-out questions out of the Ask index entirely (no leakage).
    a = a[~a["qid"].isin(set(holdout["qid"]))]

    grp = a.groupby(["qid", "answer"], sort=False)
    answers = grp.agg(
        count=("answer", "size"),
        state=("StateName", "first"),
        crop=("Crop", "first"),
        qtype=("QueryType", "first"),
        year_min=("year", "min"),
        year_max=("year", "max"),
    ).reset_index()
    answers["script"] = answers["answer"].map(detect_script)
    answers["lang"] = [script_to_lang(s, st) for s, st in zip(answers["script"], answers["state"])]
    answers.insert(0, "aid", np.arange(len(answers), dtype=np.int32))
    # Unique answer texts are embedded once each (MC-2); tid indexes them.
    tcodes, ttext = pd.factorize(answers["answer"])
    answers["tid"] = tcodes.astype(np.int32)
    pd.DataFrame({"tid": np.arange(len(ttext), dtype=np.int32), "answer": ttext}).to_parquet(
        OUT / "answer_texts.parquet", index=False
    )

    hold = holdout[["qid", "question", "QueryText", "answer", "StateName", "Crop", "QueryType", "year", "month"]].rename(
        columns={"StateName": "state", "Crop": "crop", "QueryType": "qtype"}
    )
    hold["script"] = hold["answer"].map(detect_script)
    hold["lang"] = [script_to_lang(s, st) for s, st in zip(hold["script"], hold["state"])]

    questions.to_parquet(OUT / "questions.parquet", index=False)
    calls.to_parquet(OUT / "calls.parquet", index=False)
    answers.to_parquet(OUT / "answers.parquet", index=False)
    hold.to_parquet(OUT / "holdout.parquet", index=False)

    print(f"raw rows                 {n_raw:>9,}")
    print(f"calls kept (radar)       {n_q:>9,}")
    print(f"unique questions (MC-1)  {len(questions):>9,}")
    print(f"rows with usable answer  {n_a:>9,}")
    print(f"unique (q, answer) Ask   {len(answers):>9,}   (MC-2 embeds unique answers)")
    print(f"unique answers           {answers['answer'].nunique():>9,}")
    print(f"holdout                  {len(hold):>9,}")
    print("answer scripts:\n" + answers["lang"].value_counts().head(15).to_string())


if __name__ == "__main__":
    main()
