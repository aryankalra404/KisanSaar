# Evaluation

[← README](../README.md) · [PLAN](../PLAN.md)

> **All results pending.** Tables are filled only from script output, and each table names the script that produced it. No hand-estimated numbers.

**How to run everything** (after the index is built with Param 2):

```bash
python -m eval.e1_retrieval                 # E1, automatic
python -m eval.e2_testset run               # E2 retrieval + automatic proxy
python -m eval.e3_consensus run             # E3 blind pairs
python -m eval.tune theta-sample            # radar threshold sample
python -m eval.e6_backtest                  # E6 + precision sample
python -m eval.label_server                 # people judge E2 / E3 / θ / E6 at http://localhost:8770
python -m eval.e2_testset score && python -m eval.e3_consensus score
python -m eval.tune theta && python -m eval.tune minsim && python -m eval.e6_backtest
python -m eval.e4_system --live && python -m eval.e5_failures
```

Judgements are stored in `eval/labels/<kind>.json`, keyed by (test item × result), so a re-run only asks for new results. With the dev stand-in everything goes to git-ignored `dev/` folders instead.

**Metrics:** Hit@k (at least one relevant result in the top k) · MRR@10 · Precision@5 · win rate (blind pairwise) · p50/p95 latency.
**Baseline:** BM25 (`rank_bm25`, keyword maths, not a model), used only in evaluation. Hypothesis to test: cross-lingual BM25 is near 0.

## E1. Automatic retrieval (2,000 held-out KCC rows)

A result is relevant if it has the **same `Crop` and `QueryType`** as the held-out row. This proxy under-counts relevance, but it is the same for both methods.

- **E1a:** English `QueryText` → question index.
- **E1b, cross-lingual:** the regional-language `KccAns` as the query → English question index, split by language. Devanagari is split into Hindi and Marathi by state.

| Setup | Method | n | Hit@1 | Hit@5 | MRR@10 |
|---|---|---|---|---|---|
| E1a | BM25 | — | — | — | — |
| E1a | Param 2 | — | — | — | — |
| E1b | BM25 | — | — | — | — |
| E1b | Param 2 | — | — | — | — |

| E1b language | n | BM25 Hit@5 | Param 2 Hit@5 | Param 2 MRR@10 |
|---|---|---|---|---|
| Hindi · Marathi · Gujarati · Tamil · Telugu · Bengali · Odia · Punjabi · Kannada (one row each) | — | — | — | — |

## E2. Human test set

[`eval/testset_e2.csv`](../eval/testset_e2.csv): **206 farmer-style questions**. There are 166 in the native script of 10 Indian languages (Hindi, Marathi, Gujarati, Punjabi, Tamil, Telugu, Bengali, Kannada, Odia and Malayalam), 24 romanised, 16 code-mixed and 12 short or misspelt English ones. Each has an expected crop (a pattern over KCC crop names), the problem, the state and an English gloss. **The questions were drafted with an AI assistant and must be checked by native speakers before results are reported** (the README says so).

Script: `eval/e2_testset.py`. Each question costs 1 model call (MC-4, cached). The top 5 past questions are judged relevant or not on the labelling page.

**Automatic proxy (no people):** the share of the top 5 whose KCC crop matches the expected crop, for Param 2 and BM25. It is only a sanity check and is never mixed with the human numbers.

| Language / style | n | Param 2 crop match@5 | BM25 crop match@5 |
|---|---|---|---|
| per language, romanised, code-mixed, English, **All** | — | — | — |

**Human judgements** (top 5 judged, so MRR is @5):

| Language / style | n | P@5 | Hit@1 | Hit@5 | MRR@5 |
|---|---|---|---|---|---|
| per language, romanised, code-mixed, English, **All** | — | — | — | — | — |

## E3. Does consensus help?

Script: `eval/e3_consensus.py`. 40 test questions are taken round-robin across languages. Each pair is the most-given answer to the single closest past question (top-1) against the consensus answer Ask shows. The page shows each pair as A/B in random order and never says which is which. Identical pairs count as ties without judging. Pesticide mentions are counted automatically with the official list.

| Consensus wins | Top-1 wins | Ties | Banned mentions (top-1 / consensus) | Any flagged pesticide (top-1 / consensus) |
|---|---|---|---|---|
| — | — | — | — / — | — / — |

## E4. System numbers

| Model calls per request | p50 / p95 latency | Index rows / MB | Embedding throughput | Build time | Vector dim |
|---|---|---|---|---|---|
| — (designed: 1) | — | — | — | — | TBD |

## E5. Failures

Five real failures: query → what we returned → cause → fix. `python -m eval.e5_failures` writes a worksheet of candidates. It lists E2 questions with nothing relevant in the top 5, questions below the no-match cut-off, E3 pairs where top-1 beat consensus, and **safety-list spelling gaps** (answer words close to a listed pesticide that the matcher missed). The gap check already found 38 misspellings in a 60k-answer sample, e.g. "trizophos" (146 times), "chloropyrifos" (81), "melathion" (71) and "mencojeb" (47). They were added as aliases on 15 Dec.

## Threshold tuning

The defaults (radar θ = 0.60, Ask no-match cut-off 0.45) are guesses until Param 2's real score range is known. `eval/tune.py` replaces them with judged values:

- **Radar θ:** up to 4 past questions per 0.05 similarity band are judged for every radar problem (about 140). The script estimates precision above each θ by weighting each band by its real number of calls, then recommends the lowest θ with precision ≥ 0.80.
- **Ask cut-off:** from the E2 judgements, Hit@1 by top-1 similarity. The cut-off is the lowest score from which Hit@1 stays ≥ 0.5.

Neither recommends anything from fewer than 40 judgements. Set the results as `RADAR_THETA` / `ASK_MIN_SIM` in `.env`.

| Threshold | Default | Tuned | Judged |
|---|---|---|---|
| Radar θ | 0.60 | — | — |
| Ask no-match cut-off | 0.45 | — | — |

## E6. Radar backtest on real outbreaks

For each known event, run problem watch over the historical data **as if live** (using only data up to each month) and report:

- **Lead time:** the first month the radar flags the event in the right states, against the officially reported month. Official dates must come from a cited government or news source, not from memory.
- **Coverage:** the semantic-match count against the keyword count, i.e. how many more reports meaning-based matching finds.
- **Precision:** a hand-check of a random sample of 50 semantic matches per event, judged on the labelling page. The column fills in when `eval/e6_backtest.py` is rerun.

| Event | Region | Official report (source) | First radar flag | Keyword count | Semantic count | Precision (sample) |
|---|---|---|---|---|---|---|
| Lumpy skin disease 2022 | Rajasthan, Gujarat | TBD | — | — | — | — |
| Pink bollworm 2021–23 | Punjab, Haryana | TBD | — | — | — | — |
| Locust 2020 *(check it is in the data)* | Rajasthan | TBD | — | — | — | — |
| Fall armyworm 2018–19 *(check)* | Karnataka | TBD | — | — | — | — |

**Caveat:** the HF copy is thin for this (only 29 keyword hits for "lumpy"). Say which rows came from the extra data.gov.in pull (`calls.parquet` has a `source` column: `huggingface` or `data.gov.in`), and report low-n events honestly.
