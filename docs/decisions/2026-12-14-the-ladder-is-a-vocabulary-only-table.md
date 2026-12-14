# 2026-12-14 — The ladder is a vocabulary-only table; count spaces are rung settings

**Status:** Accepted
**Date:** 2026-12-14

## Context

CHARMPheno has the ladder twice: the dashboard applies it to `condition_occurrence` rows in
Spark (rungs source-exact, standard-exact, HPO-exact, climb), and the topic model applies
two rungs to `condition_era` codes. The handoff asks for one implementation with
switchable rungs and guards, and for a released mapping table (§4.1, §4.5).

## Decision

- Rung 1 is keyed by the source concept and rungs 2-4 by the standard concept, so the
  ladder is two lookup tables computed from the vocabulary alone (`CodeLadder`). Patients
  only enter when a consumer applies `CodeLadder.resolve(source, standard)` to its records.
  The climb's universe (every standard Condition concept, or only those in use) bounds
  which rows the table has, never how a code resolves.
- The dashboard's count spaces become rung settings (`ladder.COUNT_SPACES`): `source`,
  `standard`, `source_climb`, `source_climb_hpo`, and `era` for the model.
- A code with an exact Mondo term never reaches the HPO rung or the climb, even when
  rung 2 is switched off. That is what makes `source` space match the dashboard's.
- The curated xref exclusions apply to the source-exact rung too. The hierarchy test and
  the multi-map guard act only on 'Maps to' targets, so they leave a term's own source
  codes alone: tularemia's ICD code still resolves to tularemia by source.

## Alternatives considered

- **A per-record function only.** Leaves nothing to release or diff, and every consumer
  re-derives the tables.
- **Guards on the source rung too.** The hierarchy and multi-map failures live in OMOP's
  'Maps to', not in Mondo's xrefs; dropping the source code would lose a correct mapping.

## Consequences

- The released table carries no patient data, so it can be published without the egress
  floor (subject to vocabulary licensing; it carries ids, not names).
- Guard effects can be compared code by code (`ladder.compare_ladders`, `build.guard_log`)
  before any patient count is taken.
- The source-exact exclusion is new behavior relative to CHARMPheno (it had no such rung
  with guards). It is recorded in the guard changelog (`identity.py`, guards-v1).
