# Evaluation

[← README](../README.md) · [PLAN](../PLAN.md)

> **All results pending.** Tables are filled only from script output, and each table names the script that produced it. No hand-estimated numbers.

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

150–250 farmer-style questions in 8+ languages, plus romanised and code-mixed ones, with spelling mistakes and dialect words. Each is labelled with the expected crop and problem, and the top 5 results are judged relevant or not. If a translation tool helped write any questions, disclose it in the README.

| Language / style | n | P@5 | Hit@1 | MRR@10 |
|---|---|---|---|---|
| per language, romanised, code-mixed, **All** | — | — | — | — |

## E3. Does consensus help?

40 queries, blind: top-1 nearest answer vs the consensus representative. Also count how many answers in each arm mention a banned pesticide.

| Consensus wins | Top-1 wins | Ties | Banned mentions (top-1 / consensus) |
|---|---|---|---|
| — | — | — | — / — |

## E4. System numbers

| Model calls per request | p50 / p95 latency | Index rows / MB | Embedding throughput | Build time | Vector dim |
|---|---|---|---|---|---|
| — (designed: 1) | — | — | — | — | TBD |

## E5. Failures

Five real failures: query → what we returned → cause → fix. Likely areas to check: rare crops, very short queries, Santali/Bodo, stale advice, safety-list spelling gaps.

## E6. Radar backtest on real outbreaks

For each known event, run problem watch over the historical data **as if live** (using only data up to each month) and report:

- **Lead time:** the first month the radar flags the event in the right states, against the officially reported month. Official dates must come from a cited government or news source, not from memory.
- **Coverage:** the semantic-match count against the keyword count, i.e. how many more reports meaning-based matching finds.
- **Precision:** a hand-check of a random sample of 50 semantic matches.

| Event | Region | Official report (source) | First radar flag | Keyword count | Semantic count | Precision (sample) |
|---|---|---|---|---|---|---|
| Lumpy skin disease 2022 | Rajasthan, Gujarat | Gujarat May 2022 · Rajasthan Aug 2022 ([PREP §1](PREP.md#1-official-dates-for-the-e6-radar-backtest)) | — | — | — | — |
| Pink bollworm 2021–23 | Punjab, Haryana | Sep 2021 (first found 2018) ([PREP §1](PREP.md#1-official-dates-for-the-e6-radar-backtest)) | — | — | — | — |
| Locust 2020 *(check it is in the data)* | Rajasthan | May 2020 (first sightings 11 Apr) ([PREP §1](PREP.md#1-official-dates-for-the-e6-radar-backtest)) | — | — | — | — |
| Fall armyworm 2018–19 *(check)* | Karnataka | Jul 2018, ICAR alert 30 Jul ([PREP §1](PREP.md#1-official-dates-for-the-e6-radar-backtest)) | — | — | — | — |

**Caveat:** the HF copy is thin for this (only 29 keyword hits for "lumpy"). Say which rows came from the extra data.gov.in pull, and report low-n events honestly.
