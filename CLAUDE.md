# CLAUDE.md

**KisanSaar**, our BharatGen Embeddathon 2026 entry: an any-language answer engine plus an outbreak radar over India's Kisan Call Centre data. Read [README.md](README.md) for the pitch and [PLAN.md](PLAN.md) for the current plan.

## Hard rules (only these)

1. **Param 2 Embedding is the only model the product runs.** No LLMs, translation, speech-to-text or text-to-speech (including the browser Web Speech API), OCR, re-rankers, other embedders, or language-ID/transliteration models. List every model call in [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md), because a hidden call means disqualification.
2. **Never commit or share the API key.** It lives in `.env` (see `.env.example`).
3. **No product code before 16 Dec 2026, 6 pm IST.** The build window ends, and the API stops, at 6 pm IST on 17 Dec.

## Everything else is a default

Do what's best for a winning project at each stage, and change these when something better wins:

- **Stack:** Python + FastAPI, numpy/FAISS cosine search, one HTML/JS + Tailwind page, Hugging Face Spaces.
- **Features:** Ask (consensus answers in the user's language) and Radar (problem watch) come first. Then safety flag, glass box, advisor mode, emerging issues, recency. See PLAN §3.
- **Layout:** `app/`, `web/`, `pipeline/`, `eval/`. `data/`, `vectors/` and `cache/` are git-ignored.
- Keep API jobs batched, resumable and retried. Cache query vectors for every example, demo and test query before the API ends.
- Don't cut the evaluation or the README. Fill the tables in [docs/EVALUATION.md](docs/EVALUATION.md) only with real script output.
