# Model calls

[← README](../README.md) · [PLAN](../PLAN.md)

The rules require the README to list every call the product makes to a model, and **a hidden call means disqualification**. This file is the full list, and the README table is its summary. Update both whenever a call is added, removed or moved.

**The only model: Param 2 Embedding (BharatGen), used only to turn text into vectors.** All calls go through one client module, so `grep` finds a single place.

| ID | Input | When | Calls | Code location |
|---|---|---|---|---|
| MC-1 | KCC corpus questions (unique, normalised), including extra data.gov.in rows | Offline index build | 1 per unique question, batched (220,089 in the HF copy) | `pipeline/embed.py questions` → `app/param2.py:embed_texts` |
| MC-2 | KCC corpus answers (unique texts, for Ask grouping) | Offline index build | 1 per unique answer, batched (265,181) | `pipeline/embed.py answers` → `app/param2.py:embed_texts` |
| MC-3 | User text: Ask query, advisor query, radar problem description | Per request | **1** (0 if cached) | `app/main.py:_vector` → `app/param2.py:QueryCache.embed_query` |
| MC-4 | Example, demo, test and radar queries | Offline cache warm-up and evaluation | 1 per query, batched | `pipeline/warm_cache.py`, `eval/e1_retrieval.py`, `eval/e2_testset.py`, `eval/e3_consensus.py`, `eval/tune.py`, `eval/pick_demo.py`, `eval/e6_backtest.py`, `eval/e4_system.py --live` (via `eval/common.py:query_vectors` or `QueryCache`) → `app/param2.py` |
| MC-5 | ~30 fixed probe texts (crop phrases, 5 cross-lingual pairs) | API smoke test at 6 pm on 16 Dec: shape, dimension, batch and length limits, prefixes | once, about 30 requests | `pipeline/smoke.py` → `app/param2.py:Param2Client` |

**Development stand-in (not a model, never in the submission):** `app/dev_embed.py` is a hashing vectoriser over character n-grams, used only with `KISANSAAR_DEV_EMBED=1` before the API exists. The UI shows a DEV MODE banner while it is on, and dev vectors, caches and results are stored apart (`vectors/dev/`, `cache/queries-dev.sqlite`, `eval/results/dev/`).

**Check:** `grep -rnE "embed_texts|Param2Client|embed_query|query_vectors" app pipeline eval` lists every call site. Outside `app/param2.py` it finds exactly the files in the table above.

**0 model calls:** answer grouping, script detection, safety flag, recency, filters, radar counting/normalising/z-scores, emerging-issues clustering (it reuses stored vectors), "find similar" from a result, "what experts advised" from the radar (it reuses the query vector), "Watch on the radar" / "What did experts advise?" from an emerging issue (`qid` requests use that past question's stored MC-1 vector: `app/main.py:_source`), the BM25 baseline (evaluation only).

**Not used anywhere in the product:** LLMs or text generation, translation, speech-to-text or text-to-speech (including the browser Web Speech API), OCR, re-rankers, other embedding models, language-ID or transliteration models.

## API facts (measure at 6 pm on 16 Dec)

Output dimension · max input length · batch size · rate limit · latency · query/document prefix needed? · vectors normalised? are all **TBD**.
