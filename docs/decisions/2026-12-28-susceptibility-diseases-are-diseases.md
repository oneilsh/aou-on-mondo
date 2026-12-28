# 2026-12-28 — A Mondo label that is a disease as well as a susceptibility is a disease label

**Status:** Proposed (maintainer accepts on merge)
**Date:** 2026-12-28
**Guard version:** guards-v6
**Issue:** #1

## Context

The disease filter came with the mondo2omop port (`aou_mondo/omop_mapping.py`,
`disease_nodes`): keep the Mondo labels under human disease (MONDO:0700096), then drop
every descendant of disease susceptibility (MONDO:0042489), disease characteristic
(MONDO:0021125) and injury (MONDO:0021178).

External feedback on the published CHARMPheno dashboard pointed out that this removes the
hereditary tumour syndromes. Mondo classifies 'hereditary neoplastic syndrome'
(MONDO:0015356) under hereditary disease *and* under inherited disease susceptibility, so
its whole subtree was dropped: neurofibromatosis type 1, NF2-related schwannomatosis,
tuberous sclerosis, MEN1/2A/2B, Lynch syndrome, Li-Fraumeni syndrome. Their source codes
never reached them, and NF1 diagnoses were reported to land on 'fibromatosis multiple non
ossifying' (MONDO:0023154) instead.

Checked on Mondo 2026-06-02 (vocabulary only):

- The three roots are top-level classes, not under human disease. The drop therefore only
  removed Mondo labels that are under human disease *and* under a root: 289 under disease
  susceptibility, 6 under injury, none under disease characteristic.
- Of the 289, 278 are the hereditary neoplastic syndrome subtree (the syndrome included).
  64 have a SNOMED or ICD-10-CM `same_as` (63 in the subtree, as the feedback counted,
  plus the syndrome itself); 98 counting MeSH; 281 are in a Mondo rare subset.
- 491 Mondo labels are *only* under disease susceptibility (susceptibility loci, mostly
  OMIM entries). 8 carry a SNOMED or ICD-10-CM `same_as`, and those codes name the common
  disease (migraine, idiopathic generalized epilepsy, osteoarthritis) or the ICD-10-CM
  susceptibility category Z15. They must stay out: a diagnosis code does not attest a
  susceptibility locus.
- Older Mondo releases placed disease susceptibility under human disease (our test
  fixture still does), so a rule must not depend on where the root sits.

## Decision

- **Keep a Mondo label when an is-a path reaches it from human disease without passing
  through disease susceptibility** (`disease_nodes(..., susceptibility_diseases=True)`,
  `graph.descendants_avoiding`). In words: a Mondo label that Mondo classifies as a human
  disease is a disease label, even when Mondo also classes it as a susceptibility. A label
  that is only a susceptibility stays out, whichever layout the release uses.
- **Injury and disease characteristic keep the original drop** (every descendant).
- **One switch**, `Guards.susceptibility_diseases` (default on, listed in the identity's
  guards). It is not a drop, so `GUARDS_OFF` keeps it on; `False` is mondo2omop's filter.
  `GUARD_SETTINGS["guards_v5_equivalent"]` (and the v2 to v4 equivalents) turn it off.
- **guards-v6.** The change can change mappings; the guard version moves with it.
- **Two curated entries in the same version**, for links the returning labels exposed
  (experiment 2026-12-28-1647-susceptibility-diseases; reviewed by concept name with the
  maintainer on 2026-12-28):
  - `EXCLUDED_MAPS_TO` ('fibromatosis multiple non ossifying' MONDO:0023154, SNOMED
    715432009, 377252). The code is 'Multiple non-ossifying fibromatosis', a
    non-standard concept that OMOP maps to 'Neurofibromatosis type 1'. Mondo's xref is
    right, so the code keeps its source-exact link; the 'Maps to' link goes, and NF1
    diagnoses stop being labelled with it (the external report). It is the first SNOMED
    entry in that list: a non-standard SNOMED code has a 'Maps to' hop like an ICD code.
    `guards.link_review` now gives the curated lists precedence over `declared`.
  - `EXCLUDED_MONDO_XREFS` ('goiter, multinodular 1, with or without Sertoli-Leydig cell
    tumors' MONDO:0007681, SNOMED 267369002). The code is 'Simple goiter', a common
    condition; the label is a rare DICER1-related familial form that returned with the
    hereditary neoplastic syndrome subtree and took every simple goiter diagnosis. The
    xref is wrong; its Mondo parent 'multinodular goiter' keeps its own code.
- **This repository diverges from mondo2omop here on purpose** and says so in the module
  docstring. The port was a starting point, not a dependency: nothing is imported from
  monarch-initiative/mondo2omop at run time.

On Mondo 2026-06-02 the decision adds 289 Mondo labels to the 22,918 the filter kept
(23,207), and 148 `same_as` xrefs (64 SNOMED, 9 ICD-10-CM, 75 MeSH); it removes none.

## Alternatives considered

- **Stop excluding disease susceptibility** (drop it from the drop list). Same result on
  2026-06-02, because the root is top-level there; but on a release that puts the root under
  human disease it would let all 491 susceptibility-only labels in, with the broad codes
  above. Rejected as layout-dependent.
- **Carve out the hereditary neoplastic syndrome subtree only.** Brings back 278 of the 289
  and names the case the feedback raised. Rejected: it is a special case for one subtree,
  and the other 11 (two atypical hemolytic-uremic syndrome subtypes, familial meningioma,
  craniosynostosis 7, and others) are disease labels by the same reasoning. None of the
  11 has a SNOMED or ICD-10-CM `same_as`, so the choice changes no mapping today.
- **The same path rule for injury.** Would bring back 6 Mondo labels under human disease
  and injury: vascular brain injury, acute lung injury, brain injury, spinal cord injury,
  nervous system injury, traumatic brain injury. Deferred, not rejected: 'nervous system
  injury' carries a broad SNOMED code, and the climb would send every nervous system
  injury code without a Mondo label of its own to it. That needs a look at what it does
  to the counts first (issue #1, open question).

## Consequences

- Hereditary tumour syndromes enter the label space at every rung, including the
  ICD-10-CM codes Q85.0, Q85.01, Q85.02, Q85.03, Q85.1, E31.2, E31.21, E71.440 and D82.0 at
  the source-exact step.
- Bringing back a subtree brings back its xrefs, including wrong ones that never mattered
  while the labels were filtered out (the goiter case). The before/after run is where they
  show up: a returning label whose published count is far above its peers.
- DAG-gated models (CHARMPheno) see more labels; they key their caches on the identity
  tuple, which the guard-version bump changes.
- Comparisons against CHARMPheno's dashboard and earlier experiments must name the guard
  version: figures before guards-v6 lack these 289 Mondo labels.
