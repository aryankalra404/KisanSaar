# KisanSaar · किसानसार

**KisanSaar turns India's farmer helpline into an answer engine for every language and an early-warning radar for crop and livestock outbreaks.**

> [!IMPORTANT]
> **Status: building.** This is our BharatGen Embeddathon 2026 entry (Techfest, IIT Bombay). The pipeline, search, radar, web app and evaluation scripts are built and run end to end on a development stand-in. Param 2 API access starts at **6 pm IST on 16 Dec 2026**; until it does, every result below is *pending*.

The only AI model inside the product is **Param 2 Embedding**, used three ways: **search**, **grouping** and **trend detection**.

## The problem

- About 46% of India's workforce works in farming (46.1% in 2023-24, Periodic Labour Force Survey, as reported in the [Economic Survey 2024-25](https://www.downtoearth.org.in/agriculture/economic-survey-2025-employment-increased-in-agriculture-sector-decreased-in-manufacturing-and-services)).
- Since 2004, the **Kisan Call Centre (KCC)** has answered tens of millions of farmer calls. Each call logs the question (usually typed in English) and the expert's answer, **often in the farmer's own language**.
- This is a huge expert answer bank, and a record of which problems hit which districts when. Nobody can search it, because farmers ask in Punjabi, Hindi or Marathi while the logged questions are in English.

## What it does

| | For whom | What happens |
|---|---|---|
| **Ask** | Farmers | Ask in any language or script. Param 2 finds matching past calls across languages, groups the experts' answers, and shows the advice most of them gave, in your language where it exists. |
| **Assist** | KCC advisors | Advisor mode: English question + farmer's state → consensus answer in that state's language → copy. |
| **Radar** | Agriculture officials, KVKs, state departments | Describe a problem in any language. See meaning-matched calls on an India map and timeline, normalised by call volume, with unusual spikes flagged. Jump to what experts advised for it. |

Also: a **safety flag** for answers that name a banned or restricted pesticide (official CIB&RC list), a **glass-box panel** behind every result (matched calls, scores, crop, state, year, model calls used), and a **"What's new" tab** (emerging issues): it groups one state-month's calls by meaning, compares each group with the same season in earlier years, and labels it with its most typical real question, using 0 model calls. Replaying Rajasthan in July 2020, it surfaces the locust control-room calls from Churu, Bikaner and Jodhpur.

### Worked example (illustrative mockup, not real output)

A wheat farmer in Punjab types **ਕਣਕ ਦੇ ਪੱਤੇ ਪੀਲੇ ਪੈ ਰਹੇ ਹਨ** *("my wheat leaves are turning yellow")*. Param 2 matches past English KCC questions like *"yellowing of wheat leaves"*. The top ~40 answers are grouped, and the card shows the biggest group's answer **in Punjabi**:

```
✅ ‹representative KCC answer, verbatim, in Punjabi›
   N past KCC answers agree · YYYY–YYYY · Punjab, Haryana
   [Copy]  [Why this answer? ▸]     Other advice: ‹group 2› ‹group 3›
```

*A real screenshot will replace this after the build. We don't invent answer text or counts.*

## How it works

```mermaid
flowchart LR
  K[KCC data<br/>HF + data.gov.in] --> C[Rule-based clean<br/>+ dedupe] --> E[Param 2 embed<br/>questions + answers] --> V[(vectors +<br/>state/district/month)]
  Q[User text,<br/>any language] --> QE[Param 2 embed<br/>1 call]
  QE --> S[Ask: top-40 → group answers<br/>→ language pick + safety]
  QE --> R[Radar: matches by region × month<br/>÷ call volume → z-score spikes]
  V --> S
  V --> R
  V --> W[What's new: group a state-month's calls<br/>vs same season before · 0 calls]
```

Everything after the embedding is plain code: cosine search, grouping, counting, z-scores and Unicode rules. "What's new" and every hand-off between tabs reuse stored vectors, so they make no model calls. Details: [PLAN.md § How it works](PLAN.md#4-how-it-works).

## Model calls

**Param 2 Embedding is the only model, and it only embeds text.** Full registry: [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md).

| ID | Call | When | Count |
|---|---|---|---|
| MC-1 | embed KCC questions | offline index build | once per unique question (220k) |
| MC-2 | embed KCC answers | offline index build | once per unique answer (264k) |
| MC-3 | embed user text (Ask, advisor, radar) | per request | **1** (0 if cached) |
| MC-4 | embed example, demo and test queries | offline cache and evaluation | once per query |
| MC-5 | API smoke test (about 30 fixed probe texts) | once, at the start of the API window | ~30 requests |

**Not used:** LLMs, translation, speech-to-text or text-to-speech (including the browser Web Speech API), OCR, re-rankers, language-ID models, other embedders.

## Evaluation

*Results pending.* Protocol and tables: [docs/EVALUATION.md](docs/EVALUATION.md).

- **E1** retrieval on 2,000 held-out rows vs BM25, cross-lingual and split by language
- **E2** human test set: 206 questions in 10 Indian languages plus romanised, code-mixed and misspelt English
- **E3** consensus vs top-1
- **E4** latency and calls per request
- **E5** failures
- **E6** radar backtest on real outbreaks: lumpy skin disease 2022, pink bollworm 2021–23, and more
- **Threshold tuning:** the radar and no-match thresholds are set from hand judgements, not guessed

All hand judging happens on a small local page (`python -m eval.label_server`). E3 is blind: judges see answers A and B in random order.

**Disclosure:** the E2 test questions were drafted with an AI assistant (outside the product). Native speakers on the team must check them before E2 results are reported *(not done yet)*. No AI tool judges any result.

## Data and credits

- **Kisan Call Centre transcripts**, Ministry of Agriculture & Farmers Welfare, via **AIKosh** and **data.gov.in**. Working copy: [`Omegaindebt/Kisan_Call_Centre_Transcripts`](https://huggingface.co/datasets/Omegaindebt/Kisan_Call_Centre_Transcripts) on Hugging Face (thanks to the uploader).
- Banned and restricted pesticide list: DPPQS / CIB&RC, [ppqs.gov.in](https://ppqs.gov.in).
- [Param 2 Embedding](https://bharatgen.com) by BharatGen.
- The data stays under its own terms. Licences will be verified during the build.

## Limitations (known up front)

- KCC advice is historical and general. It doesn't replace the local KVK.
- "N answers agree" counts past answers, not distinct experts.
- Script ≠ language. Devanagari is split into Hindi and Marathi by state.
- Some states (Odisha, Karnataka) mostly logged English answers, and low-resource languages may have few.
- The radar signal is thin in the 1M-row copy (e.g. only 29 keyword hits for "lumpy"). It also holds **only 2–4 whole months per year** (e.g. 2022 = Feb, Apr, Sep, Oct), so Sep 2021 (pink bollworm), May 2020 (locust) and Jul 2018 (fall armyworm) are missing. We add official data.gov.in rows for the showcase states and months. The data ends in 2024, so the radar replays history rather than showing today.
- The safety flag is rule-based and can miss unusual spellings. A check over real answers found 38 common misspellings (e.g. "trizophos", "melathion"), which are now on the list; `eval/e5_failures.py` finds more.
- The API ends at 6 pm IST on 17 Dec. After that, the live demo answers cached queries.

## Run it

Python 3.11.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then fill PARAM2_API_URL and PARAM2_API_KEY

python -m pipeline.download     # KCC parquet from Hugging Face -> data/raw/
python -m pipeline.datagov pull # extra KCC months from data.gov.in (needs DATAGOV_API_KEY; resumable)
python -m pipeline.clean        # rule-based clean, dedupe, holdout, radar totals
python -m pipeline.smoke        # MC-5: measure the API first (dimension, batch, prefixes)
python -m pipeline.embed questions --workers 4   # MC-1, resumable: rerun to continue
python -m pipeline.embed answers   --workers 4   # MC-2
python -m pipeline.warm_cache   # MC-4: cache every example / demo / test query

uvicorn app.main:app --port 8000   # open http://localhost:8000
```

Evaluation: see the run order at the top of [docs/EVALUATION.md](docs/EVALUATION.md). Tables are written to `eval/results/` and hand judgements to `eval/labels/`.

Deploy: a Hugging Face Space (Docker) that downloads the built index from a private dataset repo at start-up (`pipeline/artifacts.py`, `pipeline/deploy_space.py`). Steps are in [docs/RUNBOOK.md](docs/RUNBOOK.md#by-1200-on-17-dec--deploy).

Without the API key, prefix the commands with `KISANSAAR_DEV_EMBED=1` to use a hashing stand-in (not a model, not cross-lingual). The page then shows a DEV MODE banner, and results go to the git-ignored `eval/results/dev/`.

**Deploy link:** *TBD.*

## Repo

[PLAN.md](PLAN.md) (the living plan) · [docs/RUNBOOK.md](docs/RUNBOOK.md) (API-day steps) · [docs/DEMO.md](docs/DEMO.md) (2-minute demo) · [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md) · [docs/EVALUATION.md](docs/EVALUATION.md) · [official problem statement (PDF)](docs/BharatGen_Problem_Statement.pdf) · [CLAUDE.md](CLAUDE.md) (notes for coding agents)

**Licence:** to be decided. The data stays under its own terms.
