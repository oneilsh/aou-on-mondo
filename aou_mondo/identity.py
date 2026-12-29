"""The mapping identity: what a released table or payload was built from.

Every released artifact records `MappingIdentity`. Downstream consumers (CHARMPheno's
caches) key on it instead of on this package's source hashes, so a refactor that does
not change any mapping does not invalidate their caches (handoff §4.2).

`GUARD_VERSION` is bumped whenever a change to a rung or a guard can change a mapping
for the same inputs. Add a line to the changelog below in the same commit.

Guard changelog
---------------
guards-v1 (2026-12-14): the guard set of CHARMPheno's `native-mondo-v6`/`-v7`, ported
    unchanged: curated xref exclusions (thrombophilia due to thrombin defect ->
    SCTID 111293003), the hierarchy-consistency test (min_unrelated = 10), and the
    multi-map guard (ancestor targets plus the shared-context fan-in test). New here:
    exclusions also apply to the source-exact rung (CHARMPheno's model had no such rung).
guards-v2 (2026-12-14): two curated exclusions added, reviewed from the hierarchy test's
    SNOMED suspects: epilepsy with generalized tonic-clonic seizures -> SCTID 352818000
    ('Epilepsy'), TWIST1-related craniosynostosis -> SCTID 57219006 ('Craniosynostosis
    syndrome'). Experiment 2026-12-14-guards-one-at-a-time.
guards-v3 (2026-12-14): the hierarchy-consistency test FLAGS instead of dropping
    (`Guards.hierarchy_mode = "flag"`; "drop" reproduces v2). Its 24 effective v2 drops
    were reviewed with the maintainer: 18 are dropped by the new curated 'Maps to'
    exclusions (`guards.EXCLUDED_MAPS_TO`, a new guard "excluded_maps_to"), 6 are kept
    (`guards.REVIEWED_KEEP_MAPS_TO`: anencephaly, macular degeneration, proteinuria,
    ITP, cleft palate, syndactyly), so 6 links return relative to v2. Hierarchy scores
    are now computed for every exact row, SNOMED rows included, and are published as
    flags on the ladder tables. ADR 2026-12-14-hierarchy-test-flags-not-drops; report
    2026-12-14-hierarchy-drop-review.
guards-v4 (2026-12-15): the subtype-capture guard is ON by default
    (`Guards.subtype_capture`, `guards.subtype_capture_rows`): a standard-exact link
    (t, s) coming only from t's SNOMED same_as is dropped when a strict Mondo ancestor
    of t has its own ICD/MeSH code mapping to s, so the general concept labels the
    general term. 27 links on CDR v9 (report 2026-12-15-subtype-capture-links;
    experiment 2026-12-15-2021-label-rules). `GUARD_SETTINGS["guards_v3_equivalent"]`
    reproduces v3. `Rungs.climb_disorders_only` stays an option, off by default (a
    near no-op on CDR v9).
guards-v5 (2026-12-15): the most-specific guard is ON by default (`Guards.most_specific`,
    `guards.nested_term_pairs`): at the two exact rungs, a code that reaches a Mondo term
    and that term's Mondo ancestor keeps only the more specific term, as the climb's tie
    reduction already did. So no code is mapped to a term together with its ancestor. On
    CDR v9 it touches 44 OHDSI standard concepts at step 2 and no source code (experiment
    2026-12-15-2149-mapping-stats, run 2). `GUARD_SETTINGS["guards_v4_equivalent"]`
    reproduces v4.
guards-v6 (2026-12-28): the disease filter keeps Mondo labels that are human diseases as
    well as disease susceptibilities (`Guards.susceptibility_diseases`,
    `omop_mapping.disease_nodes`): a label is kept when an is-a path reaches it from
    human disease without passing through disease susceptibility. mondo2omop's filter
    dropped every descendant of disease susceptibility, and with it the whole
    'hereditary neoplastic syndrome' subtree (NF1, tuberous sclerosis, MEN1, Lynch,
    Li-Fraumeni). On Mondo 2026-06-02, 289 Mondo labels return, 64 with a SNOMED or
    ICD-10-CM `same_as`; labels that are only susceptibilities, and injury, stay out.
    Two curated entries for links the returning labels exposed (experiment
    2026-12-28-1647-susceptibility-diseases): EXCLUDED_MAPS_TO 'fibromatosis multiple
    non ossifying' -> SCTID 715432009 -> 377252 'Neurofibromatosis type 1' (a
    non-standard SNOMED code; NF1 diagnoses were labelled with it), and
    EXCLUDED_MONDO_XREFS 'goiter, multinodular 1, ...' -> SCTID 267369002 'Simple
    goiter'. `link_review` now lets the curated lists win over `declared`.
    Issue #1; ADR 2026-12-28-susceptibility-diseases-are-diseases.
    `GUARD_SETTINGS["guards_v5_equivalent"]` reproduces v5.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

PACKAGE_VERSION = "0.1.0"
GUARD_VERSION = "guards-v6"

# The shared basis with the clinical paper (AGENTS.md "Version pins"). Changing one is
# an ADR.
MONDO_VERSION = "2026-06-02"
HPO_VERSION = "2026-06-23"     # the HPO hierarchy; the last release with inline SNOMEDCT_US xrefs
# The HPO step's SNOMED xrefs: the Monarch mapping commons file, pinned by commit
# (ADR 2026-12-28-hpo-snomed-xrefs-from-mapping-commons; `hpo.COMMONS_PIN`).
HPO_XREF_SOURCE = "monarch-mapping-commons@0707f87 (2026-12-22)"
CDR_VERSION = "v9"


def cdr_label(release_date: str | None = None, queried: str | None = None) -> str:
    """The CDR as published in payloads, never the BigQuery dataset id:
    "All of Us CDR v9 (2025-02-13)" with the CDR's release date (`vocab.cdr_release_date`),
    else "All of Us CDR v9 (queried 2026-12-29)" with the date the run read the CDR, else
    "All of Us CDR v9". A date tells a CDR version's mid-version updates apart
    (maintainer, 2026-12-29)."""
    base = f"All of Us CDR {CDR_VERSION}"
    if release_date:
        return f"{base} ({release_date})"
    return f"{base} (queried {queried})" if queried else base


@dataclass(frozen=True)
class MappingIdentity:
    """(package version, Mondo version, HPO-source version, OMOP vocabulary version,
    guard version), plus the switches that were on, since a table built with a guard
    off is a different mapping."""
    package_version: str
    mondo_version: str
    hpo_source_version: str | None
    omop_vocabulary_version: str
    guard_version: str
    rungs: tuple[str, ...]
    guards: tuple[str, ...]

    def as_dict(self) -> dict:
        d = asdict(self)
        d["rungs"] = list(self.rungs)
        d["guards"] = list(self.guards)
        return d

    def key(self) -> str:
        """A stable one-line key, for cache keys and file headers."""
        return "|".join([
            f"aou_mondo={self.package_version}", f"mondo={self.mondo_version}",
            f"hpo={self.hpo_source_version or 'none'}",
            f"vocab={self.omop_vocabulary_version}", f"guards={self.guard_version}",
            "rungs=" + ",".join(self.rungs), "on=" + ",".join(self.guards)])
