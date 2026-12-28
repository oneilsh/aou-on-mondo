---
status: done
created: 2026-12-28
---

# Experiment 2026-12-28 — susceptibility-diseases

## Intent
Issue #1; ADR [2026-12-28-susceptibility-diseases-are-diseases](../../docs/decisions/2026-12-28-susceptibility-diseases-are-diseases.md).
guards-v6 keeps a Mondo label that is a human disease as well as a disease susceptibility,
so the hereditary neoplastic syndrome subtree (NF1, tuberous sclerosis, MEN1, Lynch,
Li-Fraumeni) returns: 289 Mondo labels on Mondo 2026-06-02, 64 with a SNOMED or ICD-10-CM
`same_as` (checked locally, vocabulary only). This run counts the release at guards-v6
(`aou_mondo`) beside the guards-v5 behavior (`aou_mondo_v5`) on the v9 CDR. Three
questions:

1. **What the returning Mondo labels carry in All of Us:** how many are used and reported
   (published counts above the floor), and the largest (`[returned]` lines).
2. **What else moves:** standard-exact links, climbed codes and terms, side by side
   (`strategies.json`). Expected: links and labels only gained, and some climbed codes
   now stopping at a returning label (NF1 codes no longer climbing past it).
3. **NF1 and 'fibromatosis multiple non ossifying' (MONDO:0023154):** which OHDSI standard
   concept MONDO:0023154's `same_as` SNOMED 715432009 reaches, and whether NF1 now shares
   it (`[focus]` lines). That settles the curated entry: `EXCLUDED_MONDO_XREFS` if the
   xref is wrong, `EXCLUDED_MAPS_TO` if the xref is right and OMOP 'Maps to' sends it to
   the NF1 concept. The maintainer decides the entry.

If the returning labels are mostly unused, the change matters for the label space but not
for counts. If NF1 and MONDO:0023154 share a standard concept, the curated entry goes in
right after this run, with its own guard-version bump.

## Run
On the workbench (branch `fix/susceptibility-filter`, PR for issue #1):

```bash
cd ~/repos/aou-on-mondo && git fetch origin fix/susceptibility-filter && git checkout fix/susceptibility-filter && git pull --ff-only && make aou-run SLUG=susceptibility-diseases && make aou-run SLUG=mapping-stats-v6
```

The second experiment ([2026-12-28-1707-mapping-stats-v6](../2026-12-28-1707-mapping-stats-v6/README.md))
is vocabulary only: the guards-v6 figures for the explainer page.

Outputs in `$RUNS_ROOT/2026-12-28-1647-susceptibility-diseases/`: one folder per strategy
(payloads, `identity.json`, summary), `strategies.json`, and `review.json` /
`review.html` for the release. The run prints `[strategy]`, `[returned]` and `[focus]`
lines. The `[focus]` lines carry concept names and stay on the workbench: report the
concept ids and what they show.

## Run log
- 2026-12-28, run 1 (commit a77187d): completed. Two counting queries, 4.1 GB billed each
  (8.3 GB), 0.55 and 0.53 slot-hours (1.08 in all), 8 to 9 s each. guards-v6 before its
  curated entries; it found the two links below.
- 2026-12-28, run 2 (commit 0831198): completed, with the two curated entries. 8.2 GB
  billed, 1.04 slot-hours, 9 s per query.

## Results
v9 CDR; rungs `source_climb_hpo`; every HPO xref per SNOMED code. Counts of Mondo labels,
codes and links; one pooled person count. Both builds report guard version guards-v6 and
carry the curated lists; `aou_mondo_v5` is the same build with `susceptibility_diseases`
off. Run 2:

| figure | guards-v5 behavior (`aou_mondo_v5`) | guards-v6 (`aou_mondo`, release) | change |
|---|--:|--:|--:|
| Mondo mapped labels | 9,897 | 9,964 | +67 |
| Mondo used labels | 5,376 | 5,415 | +39 |
| Mondo reported labels (>20) | 3,145 | 3,160 | +15 |
| standard-exact links | 9,153 | 9,216 | +63 |
| climbed standard concepts | 26,334 | 26,298 | -36 |
| catalog entries, step 1 | 5,210 | 5,247 | +37 |
| catalog entries, step 2 | 18,722 | 18,770 | +48 |
| catalog entries, step 4 | 76,528 | 76,420 | -108 |
| flagged links in the release: declared / kept | 295 / 6 | 299 / 6 | +4 / 0 |
| HPO used labels | 1,371 | 1,369 | -2 |
| persons climbed (pooled) | 412,113 | 412,103 | -10 |

**The returning Mondo labels** (`[returned]`, run 2): 63 have a code in the CDR vocabulary.
16 are reported, 25 used under the floor, 21 unused, 1 absent from the payload. The 16
reported are the hereditary tumour syndromes: neurofibromatosis, NF1, NF2-related
schwannomatosis, schwannomatosis, tuberous sclerosis, MEN, MEN1, MEN2, MEN2A, Lynch
syndrome, hereditary nonpolyposis colon cancer, classic familial adenomatous polyposis,
nevoid basal cell carcinoma syndrome, PTEN hamartoma tumor syndrome, hereditary multiple
osteochondromas, cutaneous malignant melanoma susceptibility 1.

Run 1 (before the curated entries) had a 17th: 'goiter, multinodular 1, with or without
Sertoli-Leydig cell tumors' (MONDO:0007681), carrying several times more published
diagnoses than the other 16 together.

**Links of the focus labels** (`[focus]`, run 2; vocabulary facts):

| Mondo label | `same_as` | OHDSI standard concept | shared with |
|---|---|---|---|
| neurofibromatosis type 1 (MONDO:0018975) | SNOMED 92824003, ICD-10-CM Q85.01 | 377252 | none (run 1: MONDO:0023154) |
| fibromatosis multiple non ossifying (MONDO:0023154) | SNOMED 715432009 (concept 37395851, not standard) | none kept: its 'Maps to' 377252 is excluded | |
| neurofibromatosis (MONDO:0021061) | SNOMED 19133005, ICD-10-CM Q85.0 | 376938 | none |
| NF2-related schwannomatosis (MONDO:0007039) | SNOMED 92503002, ICD-10-CM Q85.02 | 380975 | none |
| tuberous sclerosis (MONDO:0001734) | SNOMED 7199000, ICD-10-CM Q85.1 | 380839 | none |
| multiple endocrine neoplasia type 1 (MONDO:0007540) | SNOMED 30664006, ICD-10-CM E31.21 | 28127 | none |
| Lynch syndrome (MONDO:0005835) | SNOMED 716318002 | 37396489 | none |
| Li-Fraumeni syndrome (MONDO:0018875) | SNOMED 428850001 | 4323645 | none |
| hereditary neoplastic syndrome (MONDO:0015356) | SNOMED 699346009 | 44782478 | none |

In run 1, under the guards-v5 behavior, NF1 was not a disease node and MONDO:0023154
carried NF1's OHDSI standard concept alone: its published count under v5 equalled NF1's
under v6. In run 2 MONDO:0023154 is absent from the payload: no `condition_occurrence`
row records its code as the source code.

## Interpretation
- **The fix works as intended.** Every hereditary tumour syndrome checked reaches its own
  OHDSI standard concept, by source code and by standard concept, and shares it with no
  other Mondo label. Links are only gained (+63). The climb loses 36 concepts and 108
  catalog entries: codes that now stop at a returning label instead of climbing past it.
  The pooled persons-climbed figure barely moves.
- **The external report is confirmed and fixed for NF1.** SNOMED 715432009, MONDO:0023154's
  only cross-reference, is 'Multiple non-ossifying fibromatosis', a non-standard concept
  that OMOP maps to the NF1 standard concept (377252). Under guards-v5 every NF1 diagnosis
  coded at that concept was labelled 'fibromatosis multiple non ossifying'. Mondo's xref
  is right, so the entry is `EXCLUDED_MAPS_TO` (MONDO:0023154, SNOMED 715432009, 377252);
  the code keeps its source-exact link. Decided by the maintainer from the concept names,
  2026-12-28.
- **Bringing back a subtree brought back a wrong xref.** 'goiter, multinodular 1, ...'
  (MONDO:0007681) is a rare DICER1-related familial form under 'multinodular goiter'
  (MONDO:0000334, `same_as` SNOMED 237570007). Its only matched cross-reference, SNOMED
  267369002, is 'Simple goiter', a common condition, so on its return it took every
  simple goiter diagnosis. It came back because Mondo also classes it under hereditary
  neoplastic syndrome. The xref is wrong: `EXCLUDED_MONDO_XREFS` (MONDO:0007681, SNOMED
  267369002). Decided by the maintainer, 2026-12-28; a Mondo curation issue to report.
- **The signal to watch** in a change that brings labels back: a returning label whose
  published count is far above its peers.
- Both entries are part of guards-v6 (not released before them); the guards-v5 strategy
  carries them too, so the before/after isolates the disease filter.
