# Model calls

[← README](../README.md) · [PLAN](../PLAN.md)

The rules require the README to list every call the product makes to a model, and **a hidden call means disqualification**. This file is the full list, and the README table is its summary. Update both whenever a call is added, removed or moved.

**The only model: Param 2 Embedding (BharatGen), used only to turn text into vectors.** All calls go through one client module, so `grep` finds a single place.

| ID | Input | When | Calls | Code location |
|---|---|---|---|---|
| MC-1 | KCC corpus questions, including extra data.gov.in rows | Offline index build | 1 per row, batched | *TBD (build)* |
| MC-2 | KCC corpus answers (for Ask) | Offline index build | 1 per row, batched | *TBD* |
| MC-3 | User text: Ask query, advisor query, radar problem description | Per request | **1** (0 if cached) | *TBD* |
| MC-4 | Example, demo, test and radar queries | Offline cache warm-up and evaluation | 1 per query, batched | *TBD* |

**0 model calls:** answer grouping, script detection, safety flag, recency, filters, radar counting/normalising/z-scores, emerging-issues clustering (it reuses stored vectors), "find similar" from a result, "what experts advised" from the radar (it reuses the query vector), the BM25 baseline (evaluation only).

**Not used anywhere in the product:** LLMs or text generation, translation, speech-to-text or text-to-speech (including the browser Web Speech API), OCR, re-rankers, other embedding models, language-ID or transliteration models.

## API facts (measure at 6 pm on 16 Dec)

Output dimension · max input length · batch size · rate limit · latency · query/document prefix needed? · vectors normalised? are all **TBD**.
