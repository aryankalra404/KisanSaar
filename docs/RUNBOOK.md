# API-day runbook (16 Dec, 6 pm → 17 Dec, 6 pm IST)

[← README](../README.md) · [PLAN](../PLAN.md) · [Model calls](MODEL_CALLS.md) · [Evaluation](EVALUATION.md)

The code is ready. Use the 24 hours of API access for the work only the API can do: embedding, caching and the numbers. **Everything that needs Param 2 must be done before 6 pm on 17 Dec.** After that, the app runs on stored vectors and cached queries only.

Commands assume `source .venv/bin/activate` in the repo root, and that **`KISANSAAR_DEV_EMBED` is not set** (`unset KISANSAAR_DEV_EMBED`).

## Before 6 pm on 16 Dec

- [ ] Fresh clone works: `pip install -r requirements.txt`, then `python -m pipeline.download` and `python -m pipeline.clean`.
- [ ] Register for a data.gov.in key and put it in `.env` as `DATAGOV_API_KEY`.
- [ ] Run `python -m pipeline.datagov probe`, then `python -m pipeline.datagov pull` (the extra KCC months for the radar backtest; no model involved).
- [ ] Rerun `python -m pipeline.clean` so the pulled months are in the corpus **before** embedding starts. Clean rewrites the ids, so it must not run while an embed job is running.
- [ ] Read the API email the moment it arrives. Note the URL, auth header, model name, limits and prefixes.

## 18:00 · Smoke test (15 min)

```bash
python -m pipeline.smoke
```

- It makes about 30 requests (MC-5) and prints the response shape, dimension, largest working batch, whether long inputs are cut off, and throughput.
- It also shows whether Hindi, Punjabi and Tamil questions land nearer the right English KCC question than an unrelated one, with and without `query:` / `passage:` prefixes.
- Copy the suggested `PARAM2_*` values into `.env`. Use a prefix only if it clearly beats no prefix, and **decide prefixes now**: changing them later means re-embedding everything.
- Record the facts in [MODEL_CALLS.md](MODEL_CALLS.md#api-facts-measure-at-6-pm-on-16-dec).
- **If the cross-lingual margin is near 0 for every prefix,** say so in the README and E5, and lean on romanised and English queries in the demo.

## 18:15 · Start the embedding (runs for hours, unattended)

```bash
nohup python -m pipeline.embed questions --workers 4 > embed-q.log 2>&1 &
```

- Questions come first: the radar and Ask both need them. The most-asked questions are embedded first, so a partial index is already useful.
- **Workers:** start with 4. If the log shows 429s or retries, stop the job (`pkill -f pipeline.embed`), lower `--workers` and start it again. It checkpoints every chunk and resumes where it stopped.
- Check the throughput line. If the smoke test's estimate is more than about 14 h for questions + answers at the allowed rate, embed fewer answers with `python -m pipeline.embed answers --limit 120000` (most-given answers first). The radar and emerging issues need no answer vectors. Ask still runs, but answers without a vector can't be grouped, so its consensus gets weaker the fewer are embedded (checked on 15 Dec: with none, every answer is its own group).
- Run the answers right after: `nohup python -m pipeline.embed answers --workers 4 > embed-a.log 2>&1 &`.

## While it runs

- **Once about 50k questions are embedded,** run `uvicorn app.main:app --port 8000` and try the examples. The banner shows how much of the index is ready.
- **Cache warm-up (MC-4)** stores every example, radar and test query so they work after the API ends. Rerun it whenever a demo query changes:

```bash
python -m pipeline.warm_cache
```

- Run the evaluations that need the API now, so their queries are cached:

```bash
python -m eval.e2_testset run
python -m eval.e3_consensus run
python -m eval.tune theta-sample
python -m eval.e6_backtest
python -m eval.e1_retrieval
```

- **Judging (people, in parallel):** run `python -m eval.label_server` and open http://localhost:8770.
  - Native speakers first check `eval/testset_e2.csv` (the AI-drafted questions). Fix or drop bad rows, then rerun `e2_testset run`.
  - Order: θ sample (~140 items, ~15 min), then E2 top-5 (~1,000 items, split across people), E3 pairs (35), and the E6 precision samples.
- **When the θ and E2 judging is done:**
  - Run `python -m eval.tune theta` and `python -m eval.tune minsim`. Put the recommended `RADAR_THETA` / `ASK_MIN_SIM` in `.env` and the Tuned column of EVALUATION.md.
  - Rerun `python -m eval.e6_backtest` with the new θ.

## By 12:00 on 17 Dec · Deploy

```bash
python -m pipeline.warm_cache
python -m pipeline.artifacts publish <hf-user>/kisansaar-index
python -m pipeline.deploy_space <hf-user>/KisanSaar <hf-user>/kisansaar-index
```

- The first command is final: every example and test query is now cached.
- `publish` uploads the corpus, vectors and cache to a private dataset repo.
- `deploy_space` pushes the code, and the Space downloads the index at start-up.
- Then, in the Space settings, add the secret `HF_TOKEN` (a **read-only** token). Optionally add `PARAM2_API_URL` / `PARAM2_API_KEY` as secrets so new queries work until 6 pm.
- **Test the Space with the API key unset:** examples must answer and new text must get the "try an example" message.

## 12:00–17:30 · Numbers, write-up, submit

- [ ] `python -m eval.e2_testset score`, `python -m eval.e3_consensus score`, `python -m eval.e4_system --live`, `python -m eval.e5_failures`
- [ ] Copy each table from `eval/results/*.md` into [EVALUATION.md](EVALUATION.md). Only real script output goes in, with the script named.
- [ ] Pick five real failures from `eval/results/e5_failures.md` for E5.
- [ ] README: update the status banner, the results summary and the deploy link.
- [ ] Final checks (PLAN §9):
  - `grep` finds model calls only where MODEL_CALLS.md says.
  - There is no key in git history (`git log -p | grep -i "PARAM2_API_KEY="` shows only the empty example).
  - Fresh-clone run steps work.
  - The repo is visible to the judges.
- [ ] Record the 2-minute demo on cached queries: `python -m eval.pick_demo` picks the questions, and [DEMO.md](DEMO.md) has the script.
- [ ] **Submit by 17:30.** Don't wait until 17:59.

## If something breaks

| Problem | Do this |
|---|---|
| 401/403 from the API | Check `PARAM2_AUTH_HEADER` (e.g. `x-api-key`) and `PARAM2_AUTH_SCHEME` (empty for a raw key) |
| Response not understood | Paste the start of the response into `app/param2.py:_parse` (one more shape) |
| 429 / slow | Fewer workers, smaller `PARAM2_BATCH`. The job resumes. |
| Ran `clean` mid-embed | Stop the job and restart it: it realigns the existing vectors by text and only embeds new texts |
| App says vectors don't match the corpus | Run `python -m pipeline.embed questions` (and `answers`): this realigns them without new calls for old texts |
| Running out of time | Questions are enough for the radar and emerging issues. Ask needs answer vectors to group advice; the job embeds the most-given answers first. |
