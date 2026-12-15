---
status: pending
created: 2026-12-15
---

# Experiment 2026-12-15 — label-rules

## Intent
Follow-up to [2026-12-15-1936-label-sizing](../2026-12-15-1936-label-sizing/README.md).
Size two general rules for the labels of CHARMPheno's DAG-gated model, rules that are
one sentence each in the methods and replace case-by-case curation for the worst
failures:

1. **Disorder-only climb** (`Rungs.climb_disorders_only`): a standard concept climbs to a
   Mondo term only if it descends from SNOMED 'Disease' (4274025). Clinical findings
   (symptoms, signs, abnormal results) attest no disease label by climbing. In OMOP's
   SNOMED, `concept_class_id` is 'Clinical Finding' for disorders and findings alike, so
   descent from Disease is the separator (as in CHARMPheno's anchor selection,
   `charmpheno:claude/hybrid-domain-reliability-review-ckn2bq:analysis/cloud/anchor_hierarchy_cloud.py`).
   It replaces the HPO rung as the label filter: the HPO rung also claimed disorder codes
   (malignant hyperthermia, metabolic myopathy, meconium ileus, syndactyly), and it
   depends on HPO's frozen 2026-06-23 xrefs.
2. **Subtype capture** (`Guards.subtype_capture`, `guards.subtype_capture_rows`): a
   standard-exact link (t, s) that comes only from t's SNOMED `same_as` is dropped when a
   strict Mondo ancestor of t has its own ICD or MeSH code mapping to s. s is then the
   general concept, and the general term keeps it. This is the moyamoya pattern the
   previous run found (moyamoya disease 1, limb-girdle and congenital MD, EPO-receptor
   polycythemia), fixed from the vocabulary alone, so `condition_era` users get it too.

Both are off by default: the release mapping and its guard version do not move.

| config | rungs | guards |
|---|---|---|
| `era` | standard-exact, climb | guards-v3 |
| `source_climb_hpo` | source-exact, standard-exact, HPO-exact, climb | guards-v3 |
| `source_climb_disorders` | source-exact, standard-exact, climb (disorders only) | guards-v3 |
| `source_climb_disorders_subtype` | the same | guards-v3 + subtype capture |

What would settle it: if the disorder-only climb removes most of the climbed labels the
HPO rung removed while keeping the disorder nodes the HPO rung lost, it becomes the
label filter. If subtype capture removes the subtype nodes that source-exact removed (and
few others), it goes into the next guard version for review.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/label-sizing && git checkout claude/label-sizing && git pull --ff-only && make aou-run SLUG=label-rules
```

Outputs in `$RUNS_ROOT/2026-12-15-2021-label-rules/` as in the previous experiment. The
run also prints `[subtype]` lines (each captured subtype and the ancestor it returns
the concept to, by Mondo name) and `n_climb_findings_dropped` (concepts that no longer
climb).

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of nodes; person figures floored)>

## Interpretation
<what you concluded>
