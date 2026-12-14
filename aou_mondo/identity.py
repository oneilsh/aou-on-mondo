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
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

PACKAGE_VERSION = "0.1.0"
GUARD_VERSION = "guards-v2"

# The shared basis with the clinical paper (AGENTS.md "Version pins"). Changing one is
# an ADR.
MONDO_VERSION = "2026-06-02"
HPO_VERSION = "2026-06-23"     # the last HPO release with inline SNOMEDCT_US xrefs
CDR_VERSION = "v9"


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
