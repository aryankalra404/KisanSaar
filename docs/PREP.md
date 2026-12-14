# Pre-build prep (14 Dec 2026)

[← PLAN](../PLAN.md)

Planning only, allowed before the start under the rules ("You may plan your idea and sketch your design before the start"). Nothing here is product code or data processing.

---

## 1. Official dates for the E6 radar backtest

E6 measures **lead time**: the first month the radar flags an event against the month it was officially reported. Sources disagree on most of these dates, so the table gives a **reference month** plus the earliest credible signal. Before the build, pick one reference per event and state the choice in [EVALUATION.md](EVALUATION.md).

| Event | Region | Earliest credible signal | Reference month for E6 (suggested) | Sources |
|---|---|---|---|---|
| **Lumpy skin disease 2022** | Gujarat → Rajasthan → 15+ states | First 2022 cases in Gujarat: **23 Apr 2022** (USDA FAS) or **2 May 2022**, Jamnagar (J. Global Biosecurity) or May 2022, Kutch. Rajasthan from about July, with deaths peaking in Aug. | **Gujarat: May 2022 · Rajasthan: Aug 2022** | [USDA FAS, Aug 2022](https://www.fas.usda.gov/data/india-outbreak-lumpy-skin-disease-cattle-raises-alarm-cattle-rearing-communities-state-gujarat) · [USDA FAS, northern spread](https://www.fas.usda.gov/data/india-update-lumpy-skin-disease-spreads-northern-states-india) · [J. Global Biosecurity brief](https://jglobalbiosecurity.com/index.php/up-j-gb/article/download/187/453?inline=1) · [IDSP/MoHFW note](https://idsp.mohfw.gov.in/WriteReadData/l892s/40425862341659957299.pdf) · [Down To Earth, 23 Aug 2022: 35,000 deaths in 9 states](https://www.downtoearth.org.in/news/wildlife-biodiversity/lumpy-disease-35-000-cattle-killed-in-9-states-84540) · [PIB: India's first LSD case was Odisha, 2019](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1882191) |
| **Pink bollworm (North zone)** | Punjab, Haryana | First found on Bt cotton in the **2018 season**, near ginning mills in Jind (HR) and Bathinda (PB). The big outbreak was **Aug–Sep 2021** (Sirsa, Fatehabad, Hisar, Jind, Bathinda, Mansa). | **Sep 2021** (and a check for any 2018 blip) | [ICAR-CICR pink bollworm advisory](https://cicr.icar.gov.in/wp-content/uploads/PA_77_pink.pdf) · [Down To Earth, "Cotton curse"](https://www.downtoearth.org.in/news/agriculture/cotton-curse-how-pink-bollworm-evolved-to-be-the-biggest-threat-for-bt-cotton-92458) · [Tribune: Mansa, Fazilka, Abohar](https://www.tribuneindia.com/news/punjab/cotton-under-pink-bollworm-attack-in-mansa-fazilka-abohar-farmers-worried-639790) |
| **Desert locust 2020** | Rajasthan (then MP, UP, Maharashtra) | First sightings and control work from **11 Apr 2020**. Swarms entered Rajasthan **13 May** (Mongabay) or **22 May** (LWO official, via DTE). | **May 2020** | [Vikaspedia (govt info): control from 11 Apr](https://en.vikaspedia.in/viewcontent/agriculture/crop-production/integrated-pest-managment/locusts-management/desert-locust-damage-in-india?lgn=en) · [Mongabay India explainer](https://india.mongabay.com/2020/06/explainer-locust-swarms-in-india-millimeters-in-size-but-millions-in-numbers/) · [Down To Earth, LWO quote](https://www.downtoearth.org.in/news/climate-change/locust-swarms-how-the-other-plague-is-affecting-several-states-72134) |
| **Fall armyworm 2018** | Karnataka (then about 20 states) | First seen in maize in **May 2018** (EPPO; Bangalore Rural and Chikkaballapur). ICAR surveys 9–18 Jul found more than 70% prevalence in Chikkaballapur. **ICAR pest alert issued 30 Jul 2018.** | **Jul 2018** | [EPPO distribution record](https://gd.eppo.int/taxon/LAPHFR/distribution/IN_kt) · [ICRISAT, "Emerging threat of FAW in India"](https://oar.icrisat.org/11057/1/The%20Emerging%20threat%20of%20Fall%20Armyworm%20in%20India.pdf) · [Mongabay India, Aug 2018](https://india.mongabay.com/2018/08/pest-responsible-for-food-crisis-in-africa-reaches-karnataka) |

**What this changes in the plan**

- **Lumpy:** report lead time **per state**. Gujarat comes about 3 months before Rajasthan, so a single national date would blur the result. Bonus event: India's first LSD wave was **Odisha in 2019** (PIB), which is also inside the 2009–2024 data.
- **Pink bollworm:** 2018 is a weak early signal that ICAR documented. If the radar flags it, that is a genuine early warning ahead of the 2021 outbreak. Worth checking for.
- **Locust:** the 2019–20 winter attack in Gujarat and Rajasthan (Dec 2019) is another wave to check. I did not confirm a date for it, so look it up before using it.
- **Primary sources still to find:** a PIB or DAHD release with the first-detection date for Gujarat LSD in 2022, and the ICAR-NBAIR alert PDF for fall armyworm. The current references are mostly secondary sources (USDA, journals, news) and are labelled as such.

## 2. Banned and restricted pesticide list (for the safety flag)

- **Official source (CIB&RC / DPPQS):** "List of pesticides which are banned, refused registration and restricted in use **as on 31.03.2024**", linked from the [PPQS registered-products page](https://ppqs.gov.in/divisions/cib-rc/registered-products).
- **Previous version:** [Revised list as on 01.06.2023 (uploaded 28.07.2023)](https://ppqs.gov.in/revised-list-pesticides-which-are-banned-refused-registration-and-restricted-use-01062023-uploaded).
- **Use the 31.03.2024 list.** The KCC data ends in 2024, so it matches the corpus period. Cite it with its "as on" date.
- **Categories to keep separate in the UI:**
  - **Banned / withdrawn:** show a red flag.
  - **Refused registration:** legally not marketable, so also red.
  - **Restricted use:** amber, with the restriction (e.g. aluminium phosphide only by govt-approved pest-control operators; some products restricted on certain crops).
- **Be careful with dates:** the KCC answers span 2009–2024. Something legal in 2012 may be banned now. The flag should say "banned as of 2024", not imply the advisor was wrong at the time. The ban notification date (e.g. S.O. 3951(E), 8 Aug 2018, which banned Alachlor and others) lets the glass box say "this answer predates the ban".
- **To do in the build window:** build the name and spelling CSV (Latin and Indian-script spellings, brand names that are common in KCC answers).

## 3. Doubt-section questions (ordered by impact)

Post these in the Techfest portal's **Doubt** section (email isn't answered). Ask the first three first, as early as possible.

1. **Preparing public data before the start.** May we download and look at a public dataset (the KCC transcripts on Hugging Face / data.gov.in) before 6 pm on 16 Dec? Or must all downloading, cleaning and preparation happen inside the 24 hours? *(This decides how much prep we can do now.)*
2. **Serving vectors after the API ends.** API access stops at 6 pm on 17 Dec. May the submitted product keep serving Param 2 vectors that were computed during the window (stored corpus vectors and cached query vectors)? How will judges test a live demo after 6 pm, and is a recorded video acceptable?
3. **Non-AI algorithms in the product.** Are classical algorithms that are not models allowed: cosine similarity search (numpy/FAISS), clustering (greedy threshold, k-means, agglomerative), z-score anomaly detection, rule-based Unicode script detection, and BM25 (as an evaluation baseline only)?
4. **API details.** What are the output dimension, maximum input length, batch size and rate limit? Does the model need query/document prefixes or instructions? Are the vectors normalised?
5. **Extra public data during the window.** May we pull more public KCC rows from the data.gov.in API during the 24 hours, with credit? (It needs a free data.gov.in key, which is not a model.)
6. **Demo and test questions written in advance.** Does writing test questions and demo queries before 6 pm count as building?
7. **Translation for writing test questions.** May we use a translation tool to help *write evaluation questions* (never inside the product), if we disclose it?
8. **Repo visibility.** Must the repo be public, or is a private repo shared with the judges fine?

## 4. UI sketches

Mobile-first. One page, two tabs. Every number and answer below is a placeholder (‹…›), never invented output. Large type, because many farmers will be on low-end phones.

### Ask (farmer)

```
┌──────────────────────────────────────┐
│ किसानसार KisanSaar        [Ask][Radar]│
├──────────────────────────────────────┤
│ Ask your farming question in any     │
│ language                             │
│ ┌──────────────────────────────────┐ │
│ │ ਕਣਕ ਦੇ ਪੱਤੇ ਪੀਲੇ ਪੈ ਰਹੇ ਹਨ          │ │
│ └──────────────────────────────────┘ │
│ State [Punjab ▾]  Crop [Any ▾] [Ask] │
│ Try: ਪੰਜਾਬੀ · हिंदी · मराठी · ગુજરાતી ·│
│      தமிழ் · తెలుగు · বাংলা · English │
├──────────────────────────────────────┤
│ ✅ MOST COMMON ADVICE  · ਪੰਜਾਬੀ        │
│ ‹representative KCC answer, verbatim›│
│ N past KCC answers agree             │
│ YYYY–YYYY · Punjab, Haryana          │
│ [Copy]          [Why this answer? ▸] │
├──────────────────────────────────────┤
│ ⚠ Mentions <pesticide>: banned in    │  ← only if flagged
│   India (CIB&RC list, 31.03.2024)    │
├──────────────────────────────────────┤
│ Other advice                         │
│ ▸ ‹group 2 answer› · n agree · हिंदी │
│ ▸ ‹group 3 answer› · n agree · Eng   │
├──────────────────────────────────────┤
│ Not right? Call KCC 1800-180-1551    │
└──────────────────────────────────────┘

"Why this answer?" (glass box, opens below)
┌──────────────────────────────────────┐
│ Model calls for this search: 1       │
│ Matched past questions (English):    │
│ ‹score› ‹matched question›  ‹st› ‹yr›│
│ ‹score› ‹matched question›  ‹st› ‹yr›│
│ ‹score› ‹matched question›  ‹st› ‹yr›│
│ …                                    │
│ Answers grouped: top 40 → ‹k› groups │
│ Your script: Gurmukhi → Punjabi      │
└──────────────────────────────────────┘
```

- **No-match state:** if the top similarity is below the cut-off, show "No close past answer. Call KCC 1800-180-1551 or your local KVK" and the example chips. Never show a weak answer.
- **Advisor mode** is a toggle in the header. It changes the box to "Farmer's question (English)" plus "Farmer's state", and the card puts the answer in that state's language first, with a large **Copy** button.

### Radar (officials)

```
┌───────────────────────────────────────────────────────────┐
│ Describe a problem, any language                          │
│ [ गाय के शरीर पर गांठें                          ] [Watch] │
│ Examples: lumpy skin · pink bollworm · locust · armyworm  │
├──────────────────────────────┬────────────────────────────┤
│        INDIA MAP             │ Month  [◀ Aug 2022 ▶] ▷ play│
│  states shaded by            │                            │
│  matches per 1,000 calls     │ ⚠ Spikes this month        │
│  ● red ring = flagged spike  │ ‹state›    z=‹z›  ‹n› calls│
│                              │ ‹state›    z=‹z›  ‹n› calls│
│  (click a state → timeline)  │ ‹state›    z=‹z›  ‹n› calls│
├──────────────────────────────┴────────────────────────────┤
│ Timeline: Rajasthan, rate per 1,000 calls, 2016–2024      │
│      ▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▂▃█▆▃▂▁▁▁▁▁▁▁▁▁▁▁▁▁▁              │
│  ── baseline (same month, earlier years) ··· flag line    │
├───────────────────────────────────────────────────────────┤
│ Evidence: top matching calls (Rajasthan, Aug 2022)        │
│ ‹score› ‹matched KCC question›       ‹district› ‹date›    │
│ ‹score› ‹matched KCC question›       ‹district› ‹date›    │
│ …                                                         │
│ Keyword "lumpy": n  ·  meaning match: N                   │
│ [What did experts advise for this? →]   (0 extra calls)   │
└───────────────────────────────────────────────────────────┘
```

- **Normalise by volume, always.** Label the map in rate, not raw counts, and say so on screen.
- **Minimum-count guard:** greys out regions with too few calls, so a single call doesn't light up a small state.
- **Replay, not live:** the month picker makes clear that the data ends in 2024.
- **"What did experts advise?"** opens Ask with the same text and the same vector, so it costs 0 extra calls.
- **Emerging issues (P1)** goes in a third panel: per state and month, the 3 clusters whose share jumped most, each labelled with its most central real question.
