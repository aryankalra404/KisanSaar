# KisanSaar: the plan

**KisanSaar turns India's farmer helpline into an answer engine for every language and an early-warning radar for crop and livestock outbreaks.** (*saar* = the essence)

This is the living plan. It holds the current best defaults, not fixed rules: if something better wins during the build, change it here. Hard rules are only the ones in [CLAUDE.md](CLAUDE.md). Judge-facing summary: [README.md](README.md). Required registries: [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md), [docs/EVALUATION.md](docs/EVALUATION.md). Official rules: [docs/BharatGen_Problem_Statement.pdf](docs/BharatGen_Problem_Statement.pdf).

---

## 1. The idea

Since 2004, India's **Kisan Call Centre (KCC)** has answered tens of millions of farmer calls. Every call is logged with a short question (mostly English, typed by the operator) and the **expert's answer, very often written in the farmer's own language**. It is a huge, free, expert-written record of what farmers ask, where and when, and nobody can search it.

KisanSaar uses Param 2 Embedding three ways:

1. **Search:** a farmer asks in any language (*"ਕਣਕ ਦੇ ਪੱਤੇ ਪੀਲੇ ਪੈ ਰਹੇ ਹਨ"*, *"gehu me peela pan"*, *"कापसावर गुलाबी बोंडअळी"*). Param 2 finds the matching past calls, even though their questions are in English.
2. **Grouping:** the matching expert answers are grouped, and the app shows the advice most of them gave, in the farmer's language where one exists.
3. **Trend detection (Outbreak Radar):** describe a problem in any language, and the radar counts meaning-matched calls by region and month, then flags unusual spikes. For example, the 2022 lumpy skin disease wave in cattle shows up in the data.

**No LLM is needed, because the answers and the reports already exist.** KisanSaar finds, counts and shows them. It never writes new text.

## 2. Users

| User | Uses | How |
|---|---|---|
| **Farmers** | Ask | Ask in any language or script, romanised or code-mixed. Get the expert-consensus answer. |
| **KCC advisors** | Assist | KCC answers in 22 languages, 6 am–10 pm daily, across about 21 centres. Advisors type the farmer's question in English, then write the answer in the farmer's language. Advisor mode does that: English question + state → consensus answer in that state's language → copy. A real deployment path. |
| **Agriculture officials, KVKs, state agriculture departments** | Radar | Watch a pest or disease across states and months. Spot emerging issues early. Jump to what experts advised for it. |

## 3. Features (current priority)

**Two main pillars, equally important: Ask and Radar.**

**Build status (15 Dec):** every feature below is built and runs end to end on the dev stand-in. Ask (1–4), Radar (5–9), safety flag (10), glass box (11), advisor mode (12), emerging issues as the "What's new" tab (13) and recency (14) are all in. What's left needs the API window: real Param 2 vectors, tuned thresholds and the evaluation numbers. See [docs/RUNBOOK.md](docs/RUNBOOK.md).

### P0: Ask
1. **Ask box, any language.** Large text, mobile-first, clickable example questions in about 8 languages.
2. **Semantic search.** Embed the query with Param 2 (1 call) and find the top ~40 past KCC questions by cosine similarity.
3. **Expert-consensus card.** Group the top ~40 matches by the similarity of their *answers*. The biggest group is the consensus. Show its representative answer, *"N past KCC answers agree · 2019–2024 · MP, Rajasthan, UP"*, plus 1–2 alternative groups. Say "answers agree", not "experts agree", because KCC logs don't identify the expert.
4. **Your language first.** Detect the script with Unicode ranges (a rule, not a model), and prefer a consensus answer in that script. Otherwise show the original with a "written in Hindi" tag. Filters for state and crop.

### P0: Radar (problem watch)
5. **Describe a problem** in any language (*"lumps on cow's skin"* / *"गाय के शरीर पर गांठें"*). Embed it once.
6. **Count** calls whose question similarity is above a threshold θ, by state (or district) × month.
7. **Normalise** by that region-month's total KCC call volume, so changes in KCC's own volume don't look like outbreaks.
8. **Flag spikes** with a simple anomaly score: a z-score against the same months in earlier years, or a rolling baseline.
9. **UI:** an India choropleth map, a timeline, the top example calls as glass-box evidence, and a **"What did experts advise for this?"** link that opens Ask with the same text. That reuses the same query vector, so it costs 0 extra calls.

### P1: makes it a winner
10. **Safety flag.** A rule-based match against the official banned and restricted pesticide list (CIB&RC), shown as a red warning. Don't lead with a flagged answer if the group has a clean one.
11. **Glass-box panel.** The matched questions, similarity scores, crop, state, year, and *"model calls for this search: 1"*.
12. **Advisor mode** (a toggle): English question + state → answer in that state's language → one-click copy. Similar recent calls from the district, where "recent" is relative to the newest data.
13. **Emerging-issues auto-discovery.** Per state, cluster the chosen month's call embeddings (0 model calls, since the corpus vectors are reused). Flag clusters whose share of calls jumped against the baseline, and label each with its most central real question (no LLM). The data ends in 2024, so this works as a month picker / replay, not as live news.
14. **Recency boost.** Lightly favour newer answers.

**Cut order if short on time:** recency → emerging issues → advisor mode. **Never cut search, problem watch, the evaluation or the README.**

**Left out on purpose** (all are AI models): speech-to-text, including the browser Web Speech API; text-to-speech; translation; OCR; re-rankers; language-ID libraries like `langdetect`, fastText and cld3. Say so in the README.

## 4. How it works

```
             offline (once, in the 24 h)                              online (per request)
KCC parquet (+ data.gov.in rows) ─► clean + dedupe ─► Param2 embed │  Ask:   text ─► embed (1 call) ─► top-40 ─► group answers
                                     questions (+ answers for Ask)  │                                ─► language pick + safety + recency
                                               │                    │  Radar: text ─► embed (1 call) ─► all calls ≥ θ ─► counts by
                        vectors (float16) + metadata (state, district,                                 region × month ÷ volume ─► z-score
                        crop, type, year, month) + region-month totals │                                ─► map + timeline + evidence
                                                                    │  Emerging: stored vectors (0 calls) ─► cluster ─► share jump
```

- **Stack (as built):** Python + FastAPI. numpy cosine search over float16 vectors, scored in float32 chunks (no FAISS so far: a whole Ask request took about 30 ms (p50) with 512-dim stand-in vectors; recheck with Param 2's dimension in E4). pandas + pyarrow. One plain HTML/CSS/JS page with no CDN, so it works offline. The map is hand-drawn SVG from the DataMeet state GeoJSON (CC BY 4.0). Deployed as a Hugging Face Space (Docker) that downloads the index from a private dataset repo.
- **Embedding job:** batched, resumable (checkpoint every N rows), retries with backoff, running in the background from hour 1. Embed questions first. The radar needs only question vectors, and Ask needs answers too.
- **Corpus split:** the radar needs *dense* coverage of showcase states and years, so embed all their cleaned questions. Ask can use a stratified sample (every state, script and the top 150 crops). Size it by measured throughput: 30k / 100k / 250k+.
- **Consensus:** greedy grouping of answer vectors by cosine ≥ τ (fallback: agglomerative clustering). Weight each group by its dedupe counts. The representative is the group medoid, with the user's script preferred. τ is tuned on a small dev set. If grouping is noisy, show the top 3 answers with agreement counts. If the top similarity is too low, show "no close match, call KCC" instead.
- **Script → language:** count characters per Unicode block. Devanagari is Hindi, Marathi and others, so break the tie by state (Maharashtra → Marathi). Advisor mode maps state → script (Punjab → Gurmukhi, Gujarat → Gujarati, TN → Tamil, AP/Telangana → Telugu, …), checked against the data. Odisha and Karnataka answers are mostly English.
- **Radar maths:**
  - `rate = matches / total calls` per region-month, with the totals counted from the raw rows.
  - `z = (rate − mean of the same month in earlier years) / std`, or a rolling 12-month baseline.
  - Flag above a threshold, with a minimum-count guard for small regions.
  - θ is tuned on about 100 hand-labelled match / no-match calls.
- **After the API ends (17 Dec, 6 pm):** the corpus vectors are on disk. Cache the vectors for every example, demo, test and radar query before 6 pm. "Find similar" from any result uses stored vectors, with 0 calls. On a cache miss, show a clear message plus the examples. Where vectors live in the deploy (Space storage or an HF dataset repo) is TBD.
- **API facts are TBD** (dimension, max length, batch size, rate limit, prefixes). Measure them at 6 pm and record them in [docs/MODEL_CALLS.md](docs/MODEL_CALLS.md).

## 5. Data

- **Primary:** Hugging Face [`Omegaindebt/Kisan_Call_Centre_Transcripts`](https://huggingface.co/datasets/Omegaindebt/Kisan_Call_Centre_Transcripts): 1,000,000 rows, 122 MB parquet, 2009–2024, 37 states.
  - Columns: `StateName, DistrictName, BlockName, Season, Sector, Category, Crop, QueryType, QueryText, KccAns, CreatedOn, year, month`.
  - Sectors: about 776k Agriculture, 205k Horticulture, 9.6k Animal Husbandry, 1.8k Fisheries.
  - Examples: *"ASKING ABOUT ATTACK OF WILT IN GARLIC"* → a Marathi answer; *"Fertilizer dose information of Sesame"* → Gujarati; *"Asking about tuberose seedrate"* → Tamil.
- **Official sources (cite in the README):** **AIKosh** ("Kisan Call Centre (KCC) transcripts of farmers' queries and answers"), the **data.gov.in** KCC transcripts catalogue and API, and KCC-CHAKSHU (ICAR). Publisher: Ministry of Agriculture & Farmers Welfare / KCC.
- **Found in the build (14 Dec):** the HF copy holds only 2–4 whole months per year (2009–2024), e.g. 2022 = Feb, Apr, Sep, Oct. Of the E6 reference months only Sep 2022 (lumpy) exists. The radar baseline therefore uses each state's previous *observed* months and shows missing months as gaps. The data.gov.in pull below is now required for E6, not optional. It is written: `python -m pipeline.datagov probe` then `pull` (resource `cef25fe2-9231-4128-8aec-2c948fedd43f`, the official KCC transcripts with the same 12 fields). It saves one file per state-month, and `clean.py` uses a pulled month *instead of* the HF rows for that month, so nothing is counted twice. The embed job carries old vectors over by text, so adding rows only embeds the new texts. Tested offline against a fake API; not yet run against the real one (needs our key).
- **Radar data risk (be honest about it):** the HF copy is 1M rows over 15 years, so the signal is thin. "lumpy" has only **29 keyword hits**. Plan: during the build window, **pull extra KCC rows for the showcase states and years from the data.gov.in KCC API** (it needs a free data.gov.in API key, which is not a model; keep it in `.env`). Doubt Q6 below.
- **Safety list:** the banned and restricted pesticides from DPPQS / CIB&RC (ppqs.gov.in; APEDA FarmerConnect also lists them). Hand-make a CSV of names, status and common spellings, including Indian-script spellings.
- **Profiling (2,500 random rows, 14 Dec, estimates):**
  - **~37% junk** (weather, market price, "contact helpline", numeric codes). "Farmer asked query on weather" alone is ~14%.
  - Answer script: ~59% Latin, ~29% Devanagari, and the rest Gujarati, Gurmukhi, Telugu, Tamil, Bengali and Kannada.
  - **Every question is English**, which is exactly why cross-lingual search matters.
  - Median answer length is 82 characters. About 10% of calls are about schemes (PM-KISAN etc.), so those are covered for free.
  - Expect ~500k usable rows after cleaning.
- **Real events already seen in the data:** "lumpy" peaks in 2022 in Gujarat and Rajasthan, and "pink bollworm" peaks in Punjab and Haryana in 2021–23. To check during the build: locust 2020 (Rajasthan) and fall armyworm 2018–19 (Karnataka).
- **Cleaning (rules):**
  - Drop QueryType Weather and Market Information, numeric junk codes, "contact KVK / helpline"-only answers, and answers under 25 characters.
  - Normalise the questions (lowercase, collapse spaces, strip "farmer asked / asking about").
  - Dedupe (question + answer) and keep the count as agreement evidence.
  - Hold out 2,000 rows for evaluation.
  - Keep the raw region-month totals for the radar's normalisation.
- **Licences:** data.gov.in is usually GODL-India, and AIKosh and the HF card are TBD. Verify during the build. The data stays under its own terms.

## 6. Evaluation

Most teams will write "it works well". We hand in tables. The full protocol is in [docs/EVALUATION.md](docs/EVALUATION.md):

- **E1** automatic retrieval with a BM25 baseline, including cross-lingual results by language
- **E2** a human-written test set
- **E3** consensus vs top-1
- **E4** system numbers
- **E5** failures
- **E6** radar backtest on real outbreaks

## 7. 24-hour schedule (16 Dec 6 pm → 17 Dec 6 pm IST)

For 2 people: **A** (backend, search) and **B** (data, radar, evaluation, frontend). Solo: cut emerging issues and advisor mode early.

| Time | A | B |
|---|---|---|
| 18:00–18:45 | API smoke test: dimension, batch size, max length, latency, rate limit. Does a Hindi query match an English KCC question? | Download the parquet and profile it. Start the data.gov.in pull for the showcase states and years. |
| 18:45–20:00 | Resumable embedding job in the background (questions first) | Clean, dedupe, hold out, sample. Region-month totals. Hand over the corpus. |
| 20:00–23:30 | Search API + consensus + language pick | Radar: problem-watch counts, normalisation, keyword comparison. Label about 100 calls to tune θ. |
| 23:30–01:00 | First end-to-end search demo on the partial index | Frontend shell: Ask tab + Radar tab (map + timeline) |
| 01:00–05:00 | **Sleep in shifts**, with one person watching the embedding job | |
| 05:00–09:00 | Answer embeddings → full consensus. Safety flag, filters. | Anomaly scoring, E6 backtest, E1 + BM25 |
| 09:00–12:00 | Deploy (HF Spaces). **Cache all example, test and radar query vectors.** Emerging issues if on track. | E2 test questions + labelling. Map and mobile polish. |
| 12:00–15:00 | Fix bugs found in evaluation, check latency | README + evaluation tables and charts |
| 15:00–16:30 | **Freeze features.** Fresh-clone test, deploy test, 2-minute demo video. | |
| 16:30–17:30 | **Submit** (one link: repo + README + evaluation + demo). Don't wait until 17:59. | |

## 8. Before 6 pm on 16 Dec

The rules say *"You may plan your idea and sketch your design before the start. Building the product starts at 6 pm on 16 December."*

**Ask in the Techfest portal's Doubt section** (email isn't answered):

1. Can we download and explore public datasets before 6 pm, or must all data preparation happen inside the 24 hours?
2. Are non-AI algorithms allowed inside the product: BM25, cosine grouping or k-means/agglomerative clustering, z-score anomaly detection, FAISS, and rule-based script detection?
3. What are the API rate limits, batch size, maximum input length and output dimension? Does the model use query/document prefixes?
4. API access ends at 6 pm on 17 Dec. How will judges test live demos? May we keep serving embeddings computed during the window (stored and cached vectors)?
5. Is it fine to use a translation tool to *write evaluation questions* (not inside the product)?
6. May we pull extra public KCC rows from the data.gov.in API during the build window, with credit?
7. Does writing test questions or demo queries before 6 pm count as building?
8. Must the repo be public, or is a private repo shared with the judges fine? Does a recorded video count as the demo?

**Safe to do now:**

- [ ] Attend the compulsory briefing on 16 Dec at 10 am, and write down the full scoring rubric here
- [ ] Register on techfest.org before 16 Dec, 5 pm, and keep the Team ID. Decide solo or pair, and who is leader.
- [ ] Sketch the UI on paper: Ask (box → consensus → alternatives → evidence) and Radar (map → timeline → evidence → "what experts advised")
- [ ] Install Python 3.11. Create Hugging Face (and Render) accounts. Register for a data.gov.in API key.
- [ ] List 10 hero demo questions and 3 radar demo problems (after Q7)
- [ ] Find the official CIB&RC banned-pesticide list URL
- [ ] Look up the official report dates for the E6 events (lumpy 2022, pink bollworm, locust 2020, fall armyworm 2018–19) with sources

## 9. Submission (by 5:30 pm on 17 Dec)

- [ ] One link, submitted once by the team leader: code + README (with every model call) + evaluation + demo link
- [ ] `grep -rnE "embed_texts|Param2Client|embed_query|query_vectors" app pipeline eval` finds exactly the call sites in docs/MODEL_CALLS.md. There are no STT/TTS/translate/LLM imports or browser speech APIs.
- [ ] No API key in git history
- [ ] Evaluation tables come from scripts. "Results pending" is left only where it's true.
- [ ] README status banner updated. Run steps tested from a fresh clone (done on the stand-in, 15 Dec; repeat with Param 2).
- [ ] The deployed demo works on cached queries with the API key unset
- [ ] Repo visible to the judges (check in a private window)

**2-minute demo outline:**

| Time | Beat |
|---|---|
| 0:00–0:15 | The problem: millions of KCC calls nobody can search, answers in farmers' languages |
| 0:15–0:45 | **Ask:** a Punjabi wheat-yellowing query → a Punjabi consensus answer, "N answers agree" |
| 0:45–1:00 | Glass box: English matches, scores, "model calls: 1" |
| 1:00–1:30 | **Radar:** "गाय के शरीर पर गांठें" → the 2022 lumpy spike on the map and timeline → "what experts advised" |
| 1:30–1:50 | Proof: BM25 vs Param 2 by language, plus the E6 backtest |
| 1:50–2:00 | Close: the pitch line, credits |

Use cached queries only, and real numbers only. Cut any beat that isn't real.

## 10. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Low rate limit | Index 30k high-quality rows for Ask, but keep dense question coverage for the radar showcase states and years |
| Thin radar signal | data.gov.in rows for the showcase states; show state × quarter instead of district × month; report it honestly |
| Param 2 weak on a language (e.g. Santali) | Report it in E5. Demo the strong languages. |
| API down or slow | A cache of every example and test query. Retries with backoff. |
| Noisy answer grouping | Top 3 answers + agreement counts |
| Running out of time | Follow the cut order in §3. Never cut search, problem watch, the evaluation or the README. |

---

## Research notes (14 Dec): why this idea

**What the judges care about** (BharatGen's own priorities, from their public work):

- **Agriculture is BharatGen's flagship domain.** They launched AgriParam, the BhashaBench-Krishi benchmark and a farmer app, and "Farmer questions" is on the organisers' sample list.
- **"Glass box, not black box."** Prof. Ganesh Ramakrishnan, who leads BharatGen, says AI should be transparent, so show *why* every result appears.
- **Government and public-good use.** BharatGen is MeitY-funded. The reported national winner of their 2025 GenAI hackathon was a multilingual grievance assistant.
- **AIKosh** lists the KCC dataset. Sourcing from it signals that we build on the national AI ecosystem.
- **Past embedding-hackathon winners** did one thing well, worked live and were presented clearly. Polish beats cleverness.

**Alternatives checked:**

| Idea | Real public data? | Automatic eval? | Answers in local language? | Teams doing it | Verdict |
|---|---|---|---|---|---|
| **KCC farmer answers (KisanSaar)** | ✅ 1M real calls | ✅ crop + query-type labels | ✅ ~40% of answers | Medium | **Pick** |
| Grievance routing | ❌ synthetic only (Kaggle, Nandi) | ⚠️ synthetic labels | ❌ | Medium | Strong theme, weak data |
| Schemes finder | ⚠️ partial scraped PDFs | ❌ manual only | ❌ mostly English | **Very high** | Crowded |
| Legal (IPC→BNS) | ✅ but <1k sections, English | ❌ | ❌ | Medium | Too small |
| Scam detector | ⚠️ small or synthetic sets | ⚠️ | ⚠️ Hinglish only | Low | Data too weak |
| e-Shram job-code finder (NCO-2015, 3,600 jobs) | ✅ | ❌ manual only | ❌ | Low | Best backup idea |

Also rejected: complaint routing (no public labelled data), legal help and student doubts (small corpora, painful Hindi PDFs, hard to evaluate), and review themes (generic, weak India angle). KCC is the one dataset that is **massive, real, multilingual on the answer side, and labelled** (crop, query type, state, date), which makes automatic evaluation and a radar backtest possible.

**Against the judging criteria:**

| Criterion | Why KisanSaar scores high |
|---|---|
| Useful | Farmers get expert answers. Advisors answer faster. Officials see outbreaks. |
| Serves India | About 45% of India's workforce is in farming (cite a source). 10+ languages, every state, government data. |
| Works end to end | 1 model call per request. Everything else is plain code, with few moving parts. |
| Quality of results | Real expert answers, consensus over one-offs, measured against BM25, and a backtest on real outbreaks |
| Clearly explained | A one-line pitch, a glass box on every result, and tables split by language |
