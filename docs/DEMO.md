# 2-minute demo

[← README](../README.md) · [Runbook](RUNBOOK.md)

Record on **17 Dec, after the final cache warm-up**, from the deployed Space or `uvicorn app.main:app` **with `PARAM2_API_KEY` unset**. That proves the demo runs on stored vectors and cached queries. Use real output only: if a beat doesn't work on the day, cut it.

## Pick the questions first

```bash
python -m eval.pick_demo      # ranks every cached question by how well it really works
```

From `eval/results/pick_demo.md`, take:

- **Ask hero:** the highest-ranked question in Punjabi or Hindi with "Own script? yes" and no banned flag.
- **Cross-language proof:** a second one in another script (Tamil, Telugu or Bengali), or a romanised one.
- **Radar:** the example whose top spike is the expected state. Otherwise use the "What's new" replay of Rajasthan, July 2020 (locust).

Put the chosen questions first in `app/resources/examples.json` so they are one click away, then run `python -m pipeline.warm_cache` (they are already cached if they came from the table).

## Script (≈ 2:00)

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | Ask tab, empty | India's Kisan Call Centre has answered millions of farmer calls. The questions were logged in English, but many answers are in the farmer's own language. Nobody can search it. |
| 0:15–0:45 | Click the Ask hero example | A Punjabi question finds English KCC questions it shares no words with. The card shows the advice most past answers gave, *in Punjabi*: "N past KCC answers agree", years, states. Then point at the alternatives. |
| 0:45–1:00 | Open "Why this answer?" | The matched English questions and their scores. "Model calls for this search: 1", and 0 because it's cached. Everything else is plain code. |
| 1:00–1:10 | *(optional)* Advisor mode on, an English question and a state | For KCC advisors: English in, the answer in the farmer's language out, one-click copy. |
| 1:10–1:35 | Radar tab, click the radar example | Describe a problem in any language. The map and timeline count meaning-matched calls per 1,000 calls. A red outline marks a spike. Click the state to see the real calls, then "What did experts advise?" (0 extra calls). |
| 1:35–1:50 | What's new tab, "Replay Rajasthan, Jul 2020" | No query at all: the month's calls are grouped by meaning and compared with earlier years. The locust control-room calls stand out. 0 model calls. |
| 1:50–2:00 | README evaluation table | Param 2 vs BM25 by language, and the outbreak backtest. One model, Param 2 Embedding, and no generated text. |

## Before recording

- [ ] The DEV MODE banner is **not** showing.
- [ ] Browser zoom at 110–125% so text is readable in the video. Close other tabs.
- [ ] Each beat was clicked once beforehand (warm caches, no first-load lag).
- [ ] Every number said aloud is on screen or in EVALUATION.md.
