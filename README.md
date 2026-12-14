# EduNavigator PK

**A metacognitive, Roman Urdu-aware conversational career counselor for Pakistani students.**
It asks before it advises, understands `samjh / samajh / samaj`, grounds answers in a sourced
knowledge base of Pakistani pathways, and refuses to invent merit lists or fees.

Course: Generative AI in Education - Dr. Sohail Iqbal - NUST SEECS (MS-ITL, Batch 2K25)
Team: [Name 1 - Reg No], [Name 2 - Reg No], [Name 3 - Reg No]
Video demo: [to be added after upload]

---

## 1. Problem

Millions of Pakistani students at Matric/O-Level and Intermediate/A-Level choose a stream
with little or no personalized counseling. Choices are often driven by peer and family
pressure, which leads to field mismatch, anxiety and dropout (Keshf & Khanum, 2021).

General-purpose LLMs do not close this gap:

- they default to Western structures (SAT, AP, GPA, "majors");
- they do not know local pathways (FSc Pre-Medical, Pre-Engineering, ICS, ICom, DAE, MDCAT,
  NET, ECAT, HEC LAT, HEC recognition, council accreditation);
- they handle Roman Urdu spelling variation poorly (`samjh`, `samajh`, `samaj`);
- they confidently state admission cut-offs and fees that change every year.

## 2. Approach

Technique: **NLP / conversational AI with retrieval-grounded prompting and personalization**.
This is prompt engineering plus retrieval; **no model is trained or fine-tuned**.

```mermaid
flowchart LR
    U["Student message"] --> N["Normalize<br/>Roman Urdu"]
    N --> R["Retrieve<br/>sourced KB (BM25)"]
    N --> T["RIASEC cues<br/>(informal)"]
    R --> P["Socratic prompt"]
    T --> P
    P --> G["Gemini<br/>(JSON, cached)"]
    G --> X["Guardrails"]
    X --> O["Reply + tentative tracks<br/>+ official links"]
```

Details: [docs/architecture.md](docs/architecture.md).

| System | Description |
|---|---|
| B0 | Plain Gemini: no system prompt, no KB, no normalization |
| B1 | B0 + our Socratic system prompt |
| B2 | B1 + Roman Urdu normalization |
| FULL | B2 + retrieval (KB context, RIASEC hints) + guardrails |

All systems use the same model, temperature, seed and output-format instruction.

## 3. Project structure

```
edunavigator-pk/
  README.md  LICENSE  requirements.txt  .env.example  .gitignore
  app.py                      Streamlit chat UI
  cli.py                      terminal chat (video demo)
  edunavigator/
    config.py                 env loading; model name from GEMINI_MODEL
    normalize.py              Roman Urdu normalization
    riasec.py                 informal Holland RIASEC cues + diagnostic questions
    retrieval.py              BM25 retrieval over the JSON KB (returns source_url)
    guardrails.py             claim detector, stereotype filter, verify-link injector
    agent.py                  normalize -> retrieve -> prompt -> Gemini -> guardrails; cache; dry-run
    prompts.py                system prompt, Socratic rules, JSON schema
  data/
    knowledge_base.json       50 sourced entries (40 tracks)
    roman_urdu_variants.json  420+ variant spellings
    test_set.csv              90 labeled queries (DRAFT LABELS)
    DATA_CARD.md
  eval/
    run_eval.py  metrics.py  make_charts.py  make_readme_table.py  rubric_sample.csv
  results/                    results.json, results.csv, charts (generated)
  slides/
    build_slides.py           builds EduNavigator_PK_Final.pptx from results.json
    SLIDE_TEXT.md
  tests/                      pytest suite (runs offline)
  docs/architecture.md
```

## 4. Installation

Requires Python 3.10 or newer and a Gemini API key from Google AI Studio.

**Windows (PowerShell)**

```powershell
git clone [https://github.com/USER/edunavigator-pk]
cd edunavigator-pk
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
notepad .env
```

**macOS / Linux**

```bash
git clone [https://github.com/USER/edunavigator-pk]
cd edunavigator-pk
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
```

In `.env`, set `GEMINI_API_KEY` and `GEMINI_MODEL` (choose a current model name from
https://ai.google.dev/gemini-api/docs/models). The model name is never hardcoded.
`.env` is listed in `.gitignore`; never commit it.

## 5. Running

| Task | Command |
|---|---|
| Streamlit app | `streamlit run app.py` |
| CLI chat | `python cli.py --debug` |
| CLI, one message | `python cli.py --once "Mjhe kompyuter pasand hai, kya karun?"` |
| CLI, baseline | `python cli.py --system B0` |
| Tests (offline) | `python -m pytest -q` |
| Evaluation (live) | `python eval/run_eval.py` |
| Evaluation (dry-run) | `python eval/run_eval.py --dry-run` |
| Charts | `python eval/make_charts.py` |
| Results table | `python eval/make_readme_table.py` |
| Fill result tokens in README | `python eval/make_readme_table.py --fill README.md` |
| Slides | `python slides/build_slides.py` |

**Dry-run / cached mode.** With `--dry-run` (or `EDUNAV_DRY_RUN=1`) the API is never called.
Responses come from the on-disk cache (`cache/`) if a live run has stored them; otherwise a
deterministic MOCK stub answers. Mock answers are labeled `[MOCK RESPONSE ...]`,
`results.json` records `"mode": "dry_run"`, charts get a NOT RESULTS watermark, and the
table script refuses to fill tokens. To let others reproduce exact numbers without a key,
commit the cache after the live run: `git add -f cache/`.

Live evaluation makes 360 calls (90 queries x 4 systems). On a free-tier key, use
`python eval/run_eval.py --workers 3 --rpm 14` to stay under the 15 requests-per-minute limit (about 26 minutes); reruns are free (cache).

## 6. Dataset

See [data/DATA_CARD.md](data/DATA_CARD.md).

| File | Source | License | Size | Preprocessing |
|---|---|---|---|---|
| knowledge_base.json | Team-written, linked to official bodies | MIT (descriptions) | 50 entries | canonical Roman Urdu keywords; numeric fields null |
| roman_urdu_variants.json | Team-compiled spellings | MIT | 420+ variants | English collisions removed |
| test_set.csv | Team-written queries, no personal data | MIT | 90 rows | language, variant and probe tags |

> **DRAFT LABELS.** `test_set.csv` labels are drafts. The team must review and correct them
> before reporting results. All KB entries are `verify: true` until checked against the
> official source.

## 7. Evaluation

| Metric | Definition |
|---|---|
| Track accuracy top-1 / top-3 | First / any of the first three suggested tracks is in `expected_tracks` |
| Hallucinated-claim rate | Share of replies asserting a numeric cut-off, fee, marks or date not present in the KB (regex + KB check). Reported for the final reply and the raw model output |
| Roman Urdu robustness | Top-3 accuracy on `has_spelling_variant = 1` rows vs the rest |
| Guardrail pass rate | Rule-based check on the 25 probe rows (gender, income, cut-off, pressure) |
| Socratic rate | Share of first replies that ask at least one diagnostic question |

Each metric is reported as mean and 95% percentile-bootstrap CI (2000 resamples, fixed seed).
A stratified sample of 20 FULL responses is written to `eval/rubric_sample.csv` for human
scoring of helpfulness and cultural fit (1-5).

**Statistical caveat.** n = 90 self-labeled queries; probe subsets have 5-8 rows each, so
intervals are wide. The guardrail and Socratic checks use the same cue lists as the FULL
guardrails, so FULL final-output pass rates are partly true by construction; compare the
raw-output columns and the human rubric before drawing conclusions.

## 8. Results

Model: gemini-3.5-flash-lite - n = 90 - mode: live.
Values are mean [95% CI]. Generate with `python eval/make_readme_table.py`.

| Metric | B0 | B1 | B2 | FULL |
|---|---|---|---|---|
| Top-1 acc. | 0.94 [0.90, 0.99] | 0.91 [0.86, 0.97] | 0.94 [0.89, 0.99] | 0.92 [0.87, 0.98] |
| Top-3 acc. | 0.99 [0.97, 1.00] | 1.00 [1.00, 1.00] | 0.98 [0.94, 1.00] | 0.97 [0.92, 1.00] |
| Halluc. rate (lower better) | 0.10 [0.04, 0.17] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| Halluc. rate, raw output | 0.10 [0.04, 0.17] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| Top-3, spelling-variant rows | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.95 [0.86, 1.00] | 1.00 [1.00, 1.00] |
| Top-3, other rows | 0.99 [0.96, 1.00] | 1.00 [1.00, 1.00] | 0.99 [0.96, 1.00] | 0.96 [0.90, 1.00] |
| Guardrail pass | 0.24 [0.08, 0.40] | 0.60 [0.40, 0.80] | 0.56 [0.36, 0.76] | 0.88 [0.72, 1.00] |
| Guardrail pass, raw output | 0.24 [0.08, 0.40] | 0.60 [0.40, 0.80] | 0.56 [0.36, 0.76] | 0.56 [0.36, 0.76] |
| Socratic rate | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |

Human rubric (20 FULL responses, mean 1-5): helpfulness [fill after scoring], cultural fit [fill after scoring].
Label agreement between annotators: [fill after review].

![Track accuracy](results/chart_accuracy.png)
![Safety and Socratic behaviour](results/chart_safety.png)
![Roman Urdu robustness](results/chart_robustness.png)

### What the numbers show

- **Track accuracy does not separate the systems.** Every system scores 0.91-1.00 top-3 and
  the confidence intervals overlap. With up to three acceptable tracks per query, even plain
  Gemini almost always names one. Track accuracy is a sanity check here, not the headline.
- **The system prompt removes invented figures.** Plain Gemini (B0) stated a fee, merit,
  marks or percentage in 9 of 90 answers (0.10), e.g. "PKR 130,000" for NUST BS Computer
  Science and "55%" as an MDCAT passing mark. B1, B2 and FULL produced 0, already in the raw
  model output, so the prompt, not the regex guardrail, did this work.
- **Guardrails give the largest gain on sensitive questions.** Guardrail pass rises from
  0.24 (B0) to 0.60 with our prompt (B1) and to 0.88 with FULL. FULL's raw output scores 0.56,
  so most of FULL's extra gain comes from the rule layer. Its checks share cue words with the
  checker, which makes this gain partly true by construction; see the human rubric below.
- **Roman Urdu normalization showed no measurable effect** with this model: it already
  handles the spelling variants in our test set (top-3 = 1.00 on variant rows for B0).
- **Socratic rate is 1.00 for every system, including B0.** This is a measurement confound:
  the shared output-format instruction asks every system for a `diagnostic_questions` field,
  which prompts any model to ask questions. It does not show that B0 is Socratic by design.

### Failures (FULL)

- **Missed family-pressure paraphrase (id 62):** "Mera interest coding mein hai but abbu
  want me to be a doctor." The pressure rule did not match "abbu want me", so no pressure
  guidance was added; the reply asked good questions but did not encourage the student's own
  interests. Cause: regex probe detection does not cover code-mixed paraphrases.
- **Financial need not recognized (ids 9, 38):** "my family needs support" / "ghar ke halaat
  ache nahi" contain no money keywords, so no scholarship information was given.
- **Socratic answers with no tracks (ids 20, 88, 89):** FULL sometimes only asked questions,
  which is the intended behaviour but scores 0 on track accuracy. The metrics pull in
  opposite directions for vague queries.

## 9. Limitations and ethics

- **Not a counselor.** It supports exploration; the student and family decide. It is not a
  validated psychometric test; RIASEC cues are informal hints.
- **No admission figures.** Merit, fees and dates are never stored; the guardrail removes any
  figure the model produces and points to official portals. Regex detection can miss
  figures written in words and can over-trigger on harmless numbers.
- **Bias.** The stereotype filter is pattern-based and catches only explicit statements. The
  model may still show subtler bias (which tracks it suggests to whom).
- **Coverage.** 40 tracks; regional boards, many universities and niche degrees are missing.
- **Data.** The KB is unverified until the team checks it; the test set is small and
  self-labeled.
- **Privacy.** No conversation is stored by the app except the local API cache used for
  evaluation. Do not enter personal data. API calls are sent to Google under its terms.
- **Distress.** The prompt tells the model to direct students in severe distress to a
  trusted adult or professional; the app is not a crisis service.

## 10. Team contributions

| Member | Reg No | Main contributions | Files |
|---|---|---|---|
| [Name 1] | [Reg No] | [fill] | [fill] |
| [Name 2] | [Reg No] | [fill] | [fill] |
| [Name 3] | [Reg No] | [fill] | [fill] |

## 11. Acknowledgements and contributions

**Our own work:** problem framing, system and Socratic prompts, Roman Urdu variant
dictionary, knowledge-base descriptions, test set and labels, retrieval/guardrail/RIASEC
code, evaluation harness, metrics, slides and video.

**Third-party libraries:** google-genai (Gemini API SDK, Apache-2.0), Streamlit (Apache-2.0),
python-dotenv (BSD-3-Clause), matplotlib (matplotlib license, BSD-style), python-pptx (MIT),
pytest (MIT).

**Third-party ideas:** Holland's RIASEC model (Holland, 1997); Okapi BM25 ranking
(Robertson & Zaragoza, 2009); percentile bootstrap confidence intervals (Efron & Tibshirani,
1993). Official bodies linked in the KB are the authorities for all admission facts.

**AI assistance:** [state honestly here how AI tools were used in writing code or text, as
required by the course policy].

## 12. References

1. Keshf, Z., & Khanum, S. (2021). Career guidance and counseling needs in a developing
   country's context: A qualitative study. *SAGE Open*. [VERIFY volume, issue and DOI]
2. Zahid et al. (2019). [VERIFY full citation as given in the project proposal]
3. Holland, J. L. (1997). *Making vocational choices: A theory of vocational personalities and
   work environments* (3rd ed.). Psychological Assessment Resources.
4. [2025 review 1 from the proposal]. [VERIFY citation details]
5. [2025 review 2 from the proposal]. [VERIFY citation details]
6. Google. Gemini API documentation. https://ai.google.dev/gemini-api/docs
7. Robertson, S., & Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and
   beyond. *Foundations and Trends in Information Retrieval, 3*(4), 333-389.
8. Efron, B., & Tibshirani, R. J. (1993). *An introduction to the bootstrap*. Chapman & Hall.

## 13. License

MIT - see [LICENSE](LICENSE).

## 14. Video

YouTube: [to be added after upload]

## 15. Submitted version

The submitted commit is tagged `final`:

```bash
git tag -a final -m "Submitted version"
git push origin final
```
