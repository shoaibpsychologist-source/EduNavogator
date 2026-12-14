# Architecture

EduNavigator PK is a prompt-engineering plus retrieval system. No model is trained or
fine-tuned. Gemini is called through the official `google-genai` SDK; the model name
comes from the `GEMINI_MODEL` environment variable.

## Pipeline (FULL system)

```mermaid
flowchart LR
    U["Student message<br/>(English / Roman Urdu / mixed)"] --> N["1. Normalize<br/>normalize.py<br/>phonetic variant dictionary"]
    N --> R["2. Retrieve<br/>retrieval.py<br/>BM25 over sourced JSON KB"]
    N --> T["RIASEC cues<br/>riasec.py<br/>informal interest signal"]
    R --> P["3. Socratic prompt<br/>prompts.py<br/>system prompt + KB context + question hints"]
    T --> P
    P --> G["4. Gemini API<br/>JSON output<br/>cached on disk"]
    G --> X["5. Guardrails<br/>guardrails.py<br/>claims, stereotypes, verify links"]
    X --> O["Reply + tentative tracks<br/>+ official source links"]
```

## Baselines

| System | System prompt | Normalization | Retrieval + RIASEC | Guardrails |
|---|---|---|---|---|
| B0 | no | no | no | no |
| B1 | yes | no | no | no |
| B2 | yes | yes | no | no |
| FULL | yes | yes | yes | yes |

Every system receives the same output-format instruction (JSON keys and the allowed
track IDs) in the user turn, so track accuracy is comparable. Temperature, seed and
max output tokens are identical and read from `.env`.

## Components

1. **normalize.py** - lowercases, squashes repeated letters, and maps informal spellings
   (`samjh`, `samaj`, `smjh` -> `samajh`; `pre med` -> `pre medical`) using longest-match
   lookup in `data/roman_urdu_variants.json` (400+ variant spellings). Whole tokens only.
2. **retrieval.py** - Okapi BM25 over unigrams and bigrams of each KB entry's id, name,
   keywords (weighted) and description. Returns top-k hits with `source_url`,
   `last_verified` and `verify`. No embeddings, so it is transparent and offline.
3. **riasec.py** - counts interest cue words per Holland dimension and picks diagnostic
   questions for the least-known dimensions. Shown to the model and the student as a hint,
   never as a test result.
4. **prompts.py** - system prompt (Socratic rules, ethics rules, Pakistani context,
   language rules) and the JSON output schema.
5. **agent.py** - orchestration, on-disk response cache (key = SHA-256 of model, prompts
   and settings), dry-run mode with a clearly labeled MOCK stub, robust JSON parsing.
6. **guardrails.py** - removes unsupported numeric claims (merit, fee, date, marks),
   removes stereotyping sentences, adds inclusive / scholarship / family-pressure notes,
   and appends official source links.

## Design choices

- **Retrieval-grounded prompting instead of fine-tuning**: no labeled counseling corpus
  exists for Pakistan; prompting plus a small curated KB is cheaper, auditable and
  easy to correct.
- **Keyword BM25 instead of embeddings**: 50 entries, offline tests, explainable hits.
- **Numbers are never stored or generated**: admission figures change every year, so the
  KB keeps numeric fields null and the guardrail removes any figure the model produces.
- **Post-hoc guardrails plus prompt rules**: the prompt asks for safe behaviour; the
  rule layer catches what the model still gets wrong. Raw and final outputs are both
  evaluated so the effect of each layer is visible.
