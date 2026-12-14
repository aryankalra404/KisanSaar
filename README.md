# KisanSaar · किसानसार

**KisanSaar turns India's farmer helpline into an answer engine for every language and an early-warning radar for crop and livestock outbreaks.**

> [!IMPORTANT]
> **Status: pre-build design.** This is our BharatGen Embeddathon 2026 entry (Techfest, IIT Bombay). Under the rules, building starts at **6 pm IST on 16 Dec 2026**, so there is no code yet, and every result below is *pending*.

The only AI model inside the product is **Param 2 Embedding**, used three ways: **search**, **grouping** and **trend detection**.

## The problem

- About 45% of India's workforce works in farming *(source to be cited)*.
- Since 2004, the **Kisan Call Centre (KCC)** has answered tens of millions of farmer calls. Each call logs the question (usually typed in English) and the expert's answer, **often in the farmer's own language**.
- This is a huge expert answer bank, and a record of which problems hit which districts when. Nobody can search it, because farmers ask in Punjabi, Hindi or Marathi while the logged questions are in English.

## What it does

| | For whom | What happens |
|---|---|---|
| **Ask** | Farmers | Ask in any language or script. Param 2 finds matching past calls across languages, groups the experts' answers, and shows the advice most of them gave, in your language where it exists. |
| **Assist** | KCC advisors | Advisor mode: English question + farmer's state → consensus answer in that state's language → copy. |
| **Radar** | Agriculture officials, KVKs, state departments | Describe a problem in any language. See meaning-matched calls on an India map and timeline, normalised by call volume, with unusual spikes flagged. Jump to what experts advised for it. |

Also: a **safety flag** for answers that name a banned or restricted pesticide (official CIB&RC list), a **glass-box panel** behind every result (matched calls, scores, crop, state, year, model calls used), and **emerging-issues discovery** per state.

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
```

Everything after the embedding is plain code: cosine search, grouping, counting, z-scores and Unicode rules. Details: [PLAN.md § How it works](PLAN.md#4-how-it-works).

## Model calls

**Param 2 Embedding is the only model, and it only embeds text.** Full registry: [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md).

| ID | Call | When | Count |
|---|---|---|---|
| MC-1 | embed KCC questions | offline index build | once per row |
| MC-2 | embed KCC answers | offline index build | once per row |
| MC-3 | embed user text (Ask, advisor, radar) | per request | **1** (0 if cached) |
| MC-4 | embed example, demo and test queries | offline cache and evaluation | once per query |

**Not used:** LLMs, translation, speech-to-text or text-to-speech (including the browser Web Speech API), OCR, re-rankers, language-ID models, other embedders.

## Evaluation

*Results pending.* Protocol and tables: [docs/EVALUATION.md](docs/EVALUATION.md).

- **E1** retrieval on 2,000 held-out rows vs BM25, cross-lingual and split by language
- **E2** human test set in 8+ languages
- **E3** consensus vs top-1
- **E4** latency and calls per request
- **E5** failures
- **E6** radar backtest on real outbreaks: lumpy skin disease 2022, pink bollworm 2021–23, and more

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
- The radar signal is thin in the 1M-row copy (e.g. only 29 keyword hits for "lumpy"), so we add official data.gov.in rows for the showcase states. The data ends in 2024, so the radar replays history rather than showing today.
- The safety flag is rule-based and can miss unusual spellings.
- The API ends at 6 pm IST on 17 Dec. After that, the live demo answers cached queries.

## Run it

> **TODO (build window):** setup, `.env` (see `.env.example`), index build, run and deploy link.

## Repo

[PLAN.md](PLAN.md) (the living plan) · [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md) · [docs/EVALUATION.md](docs/EVALUATION.md) · [official problem statement (PDF)](docs/BharatGen_Problem_Statement.pdf) · [CLAUDE.md](CLAUDE.md) (notes for coding agents)

**Licence:** to be decided. The data stays under its own terms.
