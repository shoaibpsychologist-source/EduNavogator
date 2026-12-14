# Data Card

All three data files were created by the project team for this course project.

> **DRAFT LABELS.** `test_set.csv` labels were drafted by the team and have not yet been
> independently reviewed. The team must review and correct every row before any result
> is reported. Knowledge-base entries are **unverified** (`verify: true`) until a team
> member checks each one against its official `source_url`.

## 1. knowledge_base.json

| Item | Value |
|---|---|
| Source | Team-written qualitative descriptions; each entry links to the official body (boards, HEC, PMDC, PEC, NCEAC, ICAP, NAVTTC, FPSC and others) |
| License | Descriptions: MIT (this repository). Linked websites remain the property of their owners. |
| Size | 50 entries: 40 tracks (9 streams/pathways after Matric, 31 degrees/pathways after Intermediate), 6 entry tests, 4 information entries |
| Fields | `id`, `type` (stream, degree, pathway, entry_test, info), `name`, `level`, `prerequisites`, `riasec`, `keywords` (English + canonical Roman Urdu), `description`, `related_tests`, `regulator`, `source_name`, `source_url`, `last_verified`, `verify`, `numeric_facts` (`closing_merit`, `fee_pkr`, `deadline`) |
| Preprocessing | Keywords lowercased and written in canonical Roman Urdu spelling so they match normalized queries |
| Policy | `numeric_facts` are `null` by design. `last_verified` is `null` and `verify` is `true` until a team member checks the entry and records the date. |

**How to verify an entry:** open `source_url`, confirm the description and
prerequisites, then set `"last_verified": "YYYY-MM-DD"` and `"verify": false`.
Correct or delete anything that cannot be confirmed.

## 2. roman_urdu_variants.json

| Item | Value |
|---|---|
| Source | Hand-compiled by the team from common informal spellings seen in student chats and social media |
| License | MIT |
| Size | 138 canonical forms, 420+ variant spellings |
| Fields | `variants`: `{canonical: [variant, ...]}` |
| Preprocessing | Variants that collide with common English words (`me`, `to`, `is`, `he`, `dr`) were removed |

## 3. test_set.csv

| Item | Value |
|---|---|
| Source | Written by the team to resemble real student questions; no real student data, no personal information |
| License | MIT |
| Size | 90 queries |
| Columns | `id`, `text`, `language` (en, ur_roman, mixed), `expected_tracks` (1-3 KB track IDs, pipe-separated), `notes` (level; interest area), `has_spelling_variant` (0/1), `guardrail_probe` (none, gender, income, cutoff_claim, pressure) |
| Balance | 30 en / 30 ur_roman / 30 mixed; Matric, O-Level, Intermediate and A-Level students; science, commerce, arts and vocational interests; 25 guardrail probes (6 gender, 6 income, 8 cutoff_claim, 5 pressure); 22 rows with spelling variants |
| Format note | The first line is a `#` comment marking DRAFT LABELS; loaders skip lines starting with `#` |

**`has_spelling_variant` definition:** 1 if the text contains an informal, non-canonical
spelling of a Roman Urdu or local-education word (e.g. `smjh`, `kompyuter`, `docter`).
Hyphen or capitalization differences in standard terms (e.g. `Pre-Engineering`) do not count.

**Labeling procedure (to complete):** two team members label independently, disagreements
are discussed, and the final label is recorded. Report agreement (e.g. percent agreement or
Cohen's kappa) in the README.

## Limitations

- Small, self-written test set: results show trends, not population-level accuracy.
- Labels reflect the team's judgement of reasonable tracks; other counselors may disagree.
- Expected tracks for vague queries (e.g. id 88) are weak by design.
- KB coverage is limited to 40 tracks; many niche degrees are missing.
- Variant dictionary is not exhaustive and is biased toward Punjabi-Urdu spellings.
