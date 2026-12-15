"""Rule-based cleaning of the raw KCC parquet. No model is used.

Outputs (all in data/, git-ignored):
  questions.parquet      one row per unique normalised question  (qid, question)
                          -> embedded once each (MC-1)
  calls.parquet          one row per kept call (qid, state, district, crop,
                          qtype, year, month)                    -> radar counts
  answer_texts.parquet   one row per unique answer text (tid)  -> MC-2
  answers.parquet        one row per unique (qid, answer) pair, with the
                          number of calls that gave it (count)    -> Ask (MC-2)
  holdout.parquet        ~2,000 rows held out for evaluation (E1), chosen by content hash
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
DATAGOV = ROOT / "data" / "datagov"  # complete state-months from pipeline/datagov.py
OUT = ROOT / "data"
HOLDOUT_FRAC = 2560 / 519_312  # about 2,000 distinct held-out rows from the HF copy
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


def load_raw() -> pd.DataFrame:
    """The Hugging Face copy, with any complete state-months pulled from
    data.gov.in used INSTEAD of the HF rows for that state-month (the HF
    copy is a subset of the same source, so adding both would double count)."""
    df = pd.read_parquet(RAW)
    df["source"] = "huggingface"
    files = sorted(DATAGOV.glob("*.parquet")) if DATAGOV.exists() else []
    if not files:
        return df
    extra = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    extra["StateName"] = extra["StateName"].str.upper()
    pulled = set(zip(extra["StateName"], extra["year"].astype(int), extra["month"].astype(int)))
    key = list(zip(df["StateName"].fillna("NA").str.strip().str.upper(), df["year"].astype(int), df["month"].astype(int)))
    replaced = pd.Series([k in pulled for k in key], index=df.index)
    print(f"data.gov.in: {len(files)} state-months, {len(extra):,} calls (replacing {int(replaced.sum()):,} HF rows)")
    return pd.concat([df[~replaced], extra[df.columns.intersection(extra.columns)]], ignore_index=True)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    df = load_raw()
    n_raw = len(df)
    for col in ("QueryText", "KccAns", "QueryType", "Crop"):
        df[col] = df[col].fillna("").astype(str)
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
    calls = df[["qid", "StateName", "DistrictName", "Crop", "QueryType", "year", "month", "source"]].rename(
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

    # Holdout: every row whose content hash falls below a fixed threshold. It
    # depends only on the call's own content, not on which other rows exist, so
    # pulling data.gov.in months (which contain the same calls as the HF copy)
    # keeps the same calls held out and only adds a proportional few new ones.
    h = pd.util.hash_pandas_object(
        a[["StateName", "QueryText", "KccAns", "year", "month"]], index=False, hash_key=f"kisansaar{SEED:07d}"
    ).to_numpy()
    hold_idx = a.index[h < np.uint64(int(HOLDOUT_FRAC * 2**64))]
    holdout = a.loc[hold_idx].drop_duplicates(["QueryText", "KccAns"])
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
