"""The release mapping as SSSOM files (issue #2; design
`docs/superpowers/specs/2026-12-28-sssom-export-design.md`; column dictionary
`docs/sssom.md`).

Four files from one guarded build (`build.MappingBuild`):

  aou_mondo           source code or OHDSI standard concept -> Mondo label
                      (rungs source_exact, standard_exact)
  aou_mondo_hpo       OHDSI standard concept -> HPO phenotype (rung hpo_exact)
  aou_mondo_climb     OHDSI standard concept -> Mondo label (rung climb), with the full
                      SNOMED `Is a` path up to the concept whose link it borrowed
  aou_mondo_excluded  the curated exclusions, `predicate_modifier: Not`

Pure: the caller fetches the vocabulary lookups (concept identities, ICD names, SNOMED
`Is a` edges) and passes them in. Vocabulary-only: no counts, no patient data. No SNOMED
CT text is written (no SNOMED `subject_label`, no SNOMED names in comments).
"""
from __future__ import annotations

from typing import NamedTuple


# --------------------------------------------------------------------------- #
# Climb chains                                                                 #
# --------------------------------------------------------------------------- #
class ClimbChain(NamedTuple):
    anchor: int                       # the mapped ancestor whose link the row borrows
    distance: int                     # SNOMED Is a steps (concept_ancestor's minimum)
    chain: tuple[int, ...] | None     # start ... anchor; None when the edges disagree
    ambiguous: bool                   # more than one shortest path


def _anchor(ladder, std: int, mondo_id: str) -> int | None:
    """Among the climb anchors that carry `mondo_id`, the highest-scoring flagged link,
    then the lowest concept id: so the chain and the row's flag describe the same link."""
    _lev, ancs = ladder.climb_via.get(std, (None, []))
    carrying = [a for a in ancs if mondo_id in ladder.standard_exact.get(a, ())]
    if not carrying:
        return None

    def score(a):
        f = ladder.link_flags.get((int(a), str(mondo_id)))
        return f[0] if f else -1
    return sorted(carrying, key=lambda a: (-score(a), int(a)))[0]


def _shortest_path(start: int, target: int, distance: int,
                   parents_of: dict) -> tuple[tuple[int, ...] | None, bool]:
    """One shortest `Is a` path of exactly `distance` steps, lowest id at each choice.

    Layers L0 = {start}, L(k+1) = unseen parents of L(k). The nodes on some shortest path
    are found backwards from the target; the walk forward then picks, at each step, the
    lowest-id parent that is on one."""
    layers = [{start}]
    seen = {start}
    for _ in range(distance):
        nxt = {p for x in layers[-1] for p in parents_of.get(x, ()) if p not in seen}
        seen |= nxt
        layers.append(nxt)
    if target not in layers[-1]:
        return None, False
    on = [set() for _ in layers]
    on[distance] = {target}
    for k in range(distance - 1, -1, -1):
        on[k] = {x for x in layers[k] if on[k + 1] & set(parents_of.get(x, ()))}
    path, cur, ambiguous = [start], start, False
    for k in range(distance):
        cands = sorted(p for p in parents_of.get(cur, ()) if p in on[k + 1])
        ambiguous = ambiguous or len(cands) > 1
        cur = cands[0]
        path.append(cur)
    return tuple(path), ambiguous


def climb_chains(ladder, isa_edges) -> dict[tuple[int, str], ClimbChain]:
    """`{(standard_concept_id, mondo_id): ClimbChain}` for every climbed pair of `ladder`
    (`ladder.CodeLadder`). `isa_edges` are `(child, parent)` SNOMED `Is a` pairs."""
    parents_of: dict[int, list[int]] = {}
    for c, p in isa_edges:
        parents_of.setdefault(int(c), []).append(int(p))
    out = {}
    for std, terms in ladder.climbed.items():
        lev, _ancs = ladder.climb_via.get(std, (None, []))
        for t in terms:
            a = _anchor(ladder, std, t)
            if a is None or lev is None:
                continue
            chain, amb = _shortest_path(int(std), int(a), int(lev), parents_of)
            out[(int(std), str(t))] = ClimbChain(int(a), int(lev), chain, amb)
    return out


# --------------------------------------------------------------------------- #
# CURIEs and columns                                                           #
# --------------------------------------------------------------------------- #
# OMOP vocabulary_id -> CURIE prefix. Any other vocabulary is written `OMOP:<concept_id>`.
# The Nebraska Lexicon is a SNOMED CT extension: its codes are SNOMED CT identifiers.
# ICD-O-3 is not given a prefix: OMOP's ICD-O-3 condition codes are OMOP-built
# histology-topography pairs (`8140/3-C50.9`, `NULL-C77.0`), not ICD-O-3 identifiers.
CURIE_PREFIX = {"SNOMED": "SCTID", "Nebraska Lexicon": "SCTID", "ICD10CM": "ICD10CM",
                "ICD9CM": "ICD9CM", "MeSH": "MESH"}
CURIE_MAP = {
    "SCTID": "http://snomed.info/id/",                     # as Mondo's own SSSOM files
    "ICD10CM": "http://purl.bioontology.org/ontology/ICD10CM/",
    "ICD9CM": "http://purl.bioontology.org/ontology/ICD9CM/",
    "MESH": "http://id.nlm.nih.gov/mesh/",
    "MONDO": "http://purl.obolibrary.org/obo/MONDO_",
    "HP": "http://purl.obolibrary.org/obo/HP_",
    "OMOP": "https://athena.ohdsi.org/search-terms/terms/",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "semapv": "https://w3id.org/semapv/vocab/",
    "oboInOwl": "http://www.geneontology.org/formats/oboInOwl#",
}
LABELLED_VOCABULARIES = ("ICD10CM", "ICD9CM")      # public domain; SNOMED text is not
ROW_COLUMNS = ["subject_id", "subject_label", "predicate_id", "predicate_modifier",
               "object_id", "object_label", "mapping_justification", "mapping_provider",
               "comment", "aou_rung", "ladder_resolution", "omop_concept_id", "omop_concept_code", "mapping_chain",
               "climb_distance",
               "chain_ambiguous", "hierarchy_flag", "link_review"]
MONDO_RELEASE_IRI = "http://purl.obolibrary.org/obo/mondo/releases/{v}/mondo.owl"


def curie(concept_id: int, identities: dict) -> str:
    """`PREFIX:code` for a concept whose vocabulary has a prefix, else `OMOP:<id>` (also
    when `identities` lacks the id). `identities` is `{concept_id: (vocabulary_id,
    concept_code)}`."""
    ident = identities.get(int(concept_id))
    if ident and ident[0] in CURIE_PREFIX:
        return f"{CURIE_PREFIX[ident[0]]}:{ident[1]}"
    return f"OMOP:{int(concept_id)}"


def omop_code(concept_id: int, identities: dict) -> str:
    """OMOP's `concept_code` for a subject written `OMOP:<concept_id>` (a vocabulary with
    no CURIE prefix, e.g. ICD-O-3), so the code is readable without Athena; else ""."""
    ident = identities.get(int(concept_id))
    return str(ident[1]) if ident and ident[0] not in CURIE_PREFIX else ""


def _frame(rows: list[dict]):
    import pandas as pd
    df = pd.DataFrame([{c: r.get(c, "") for c in ROW_COLUMNS} for r in rows],
                      columns=ROW_COLUMNS)
    return df.fillna("").astype(str)


def _label(concept_id: int, identities: dict, icd_names: dict) -> str:
    ident = identities.get(int(concept_id))
    if ident and ident[0] in LABELLED_VOCABULARIES:
        return str(icd_names.get(int(concept_id), ""))
    return ""


def _sorted(df):
    return df.sort_values(["aou_rung", "subject_id", "object_id"], kind="stable") \
        .reset_index(drop=True)


# --------------------------------------------------------------------------- #
# The main file: source_exact and standard_exact                               #
# --------------------------------------------------------------------------- #
def mapping_rows(build, identities: dict, icd_names: dict, mondo_label_of: dict,
                 mondo_version: str):
    """The `aou_mondo` file's rows: one per (code, Mondo label, rung) of the ladder's
    source_exact and standard_exact tables (`build.MappingBuild`)."""
    lad = build.ladder
    provider = MONDO_RELEASE_IRI.format(v=mondo_version)
    rows = []
    if lad.rungs.source_exact:
        for cid, terms in lad.source_exact.items():
            subj = curie(cid, identities)
            for t in sorted(terms):
                rows.append(dict(
                    subject_id=subj, subject_label=_label(cid, identities, icd_names),
                    predicate_id="skos:exactMatch", object_id=t,
                    object_label=mondo_label_of.get(t, ""),
                    mapping_justification="semapv:UnspecifiedMatching",
                    mapping_provider=provider, aou_rung="source_exact",
                    omop_concept_id=str(int(cid)),
                    omop_concept_code=omop_code(cid, identities),
                    mapping_chain=f"{t} same_as {subj}"))
    if lad.rungs.standard_exact:
        routes: dict = {}
        m = build.mapping
        for mid, src, std in zip(m["mondo_id"], m["concept_id"], m["standard_concept_id"]):
            routes.setdefault((int(std), str(mid)), set()).add(int(src))
        for std, terms in lad.standard_exact.items():
            subj = curie(std, identities)
            for t in sorted(terms):
                srcs = routes.get((int(std), t), set())
                direct = int(std) in srcs
                chain = sorted(f"{t} same_as {subj}" if s == int(std) else
                               f"{t} same_as {curie(s, identities)} >Maps to> {subj}"
                               for s in srcs)
                flag = lad.flag_of(std, t)
                rows.append(dict(
                    subject_id=subj, subject_label=_label(std, identities, icd_names),
                    predicate_id="skos:exactMatch" if direct else "skos:closeMatch",
                    object_id=t, object_label=mondo_label_of.get(t, ""),
                    mapping_justification=("semapv:UnspecifiedMatching" if direct
                                           else "semapv:MappingChaining"),
                    mapping_provider=provider if direct else "",
                    aou_rung="standard_exact", omop_concept_id=str(int(std)),
                    omop_concept_code=omop_code(std, identities),
                    mapping_chain=" | ".join(chain),
                    hierarchy_flag=flag[1] if flag else "",
                    link_review=flag[2] if flag else ""))
    return _sorted(_frame(rows))


# --------------------------------------------------------------------------- #
# The HPO, climb and exclusions files                                          #
# --------------------------------------------------------------------------- #
def hpo_rows(build, identities: dict, hpo_label_of: dict):
    """The `aou_mondo_hpo` file's rows: one per (OHDSI standard concept, HPO phenotype) for
    every standard concept with an HPO xref (`build.hpo_xrefs`), not only those the ladder
    sends to HPO (issue #14). `ladder_resolution` says which way the ladder resolves the
    concept: `hpo` (its HPO step, `ladder.hpo_exact`) or `mondo` (its exact Mondo rung
    claims the concept first; prefer the main file's row). The xrefs were never curated as
    mappings, so the predicate stays `oboInOwl:hasDbXref`."""
    lad = build.ladder
    rows = []
    if lad.rungs.hpo_exact:
        xrefs = getattr(build, "hpo_xrefs", None) or lad.hpo_exact
        for std, hps in xrefs.items():
            way = ("hpo" if std in lad.hpo_exact else
                   "mondo" if std in lad.standard_exact else "")
            for hp in sorted(hps):
                rows.append(dict(
                    subject_id=curie(std, identities), predicate_id="oboInOwl:hasDbXref",
                    object_id=hp, object_label=hpo_label_of.get(hp, ""),
                    mapping_justification="semapv:UnspecifiedMatching",
                    aou_rung="hpo_exact", ladder_resolution=way,
                    omop_concept_id=str(int(std)),
                    omop_concept_code=omop_code(std, identities)))
    return _sorted(_frame(rows))


def climb_rows(build, identities: dict, chains: dict, mondo_label_of: dict):
    """The `aou_mondo_climb` file's rows: one per climbed (OHDSI standard concept, Mondo
    label). `chains` is `climb_chains(build.ladder, ...)`; a pair whose chain the edges do
    not realise is written with an empty `mapping_chain`."""
    lad = build.ladder
    rows = []
    if lad.rungs.climb:
        for std, terms in lad.climbed.items():
            lev, _ = lad.climb_via.get(std, (None, []))
            for t in terms:
                ch = chains.get((int(std), str(t)))
                chain, flag, dist, amb = "", None, lev, False
                if ch is not None:
                    dist, amb = ch.distance, ch.ambiguous
                    flag = lad.link_flags.get((ch.anchor, str(t)))
                    if ch.chain:
                        chain = " >is_a> ".join(curie(c, identities) for c in ch.chain) \
                            + f" >standard_exact> {t}"
                rows.append(dict(
                    subject_id=curie(std, identities), predicate_id="skos:broadMatch",
                    object_id=t, object_label=mondo_label_of.get(t, ""),
                    mapping_justification="semapv:MappingChaining", aou_rung="climb",
                    omop_concept_id=str(int(std)),
                    omop_concept_code=omop_code(std, identities), mapping_chain=chain,
                    climb_distance="" if dist is None else str(int(dist)),
                    chain_ambiguous="true" if amb else "false",
                    hierarchy_flag=flag[1] if flag else "",
                    link_review=flag[2] if flag else ""))
    return _sorted(_frame(rows))


def excluded_rows(identities: dict, mondo_label_of: dict, released: set, *,
                  xrefs=None, maps_to=None, reasons=None):
    """The `aou_mondo_excluded` file's rows (`predicate_modifier: Not`) and the excluded
    'Maps to' keys that get no row because the same (OHDSI standard concept, Mondo label)
    link is in the release through another source code (`released`)."""
    from aou_mondo import guards as G
    xrefs = G.EXCLUDED_MONDO_XREFS if xrefs is None else xrefs
    maps_to = G.EXCLUDED_MAPS_TO if maps_to is None else maps_to
    reasons = G.EXCLUSION_REASONS if reasons is None else reasons
    rows, survivors = [], []
    for key in sorted(xrefs):
        mid, vocab, code = key
        subj = f"{CURIE_PREFIX.get(vocab, vocab)}:{code}"
        rows.append(dict(
            subject_id=subj, predicate_id="skos:exactMatch", predicate_modifier="Not",
            object_id=mid, object_label=mondo_label_of.get(mid, ""),
            mapping_justification="semapv:ManualMappingCuration",
            comment=reasons.get(key, ""), mapping_chain=f"{mid} same_as {subj}"))
    for key in sorted(maps_to):
        mid, vocab, code, std = key
        if (int(std), str(mid)) in released:
            survivors.append(key)
            continue
        src = f"{CURIE_PREFIX.get(vocab, vocab)}:{code}"
        subj = curie(std, identities)
        rows.append(dict(
            subject_id=subj, predicate_id="skos:closeMatch", predicate_modifier="Not",
            object_id=mid, object_label=mondo_label_of.get(mid, ""),
            mapping_justification="semapv:ManualMappingCuration",
            comment=reasons.get(key, ""), omop_concept_id=str(int(std)),
            omop_concept_code=omop_code(std, identities),
            mapping_chain=f"{mid} same_as {src} >Maps to> {subj}"))
    return _sorted(_frame(rows)), survivors


# --------------------------------------------------------------------------- #
# Metadata, writer, export                                                     #
# --------------------------------------------------------------------------- #
class SssomFile(NamedTuple):
    name: str               # file stem: <name>.sssom.tsv
    metadata: dict
    rows: object            # pandas DataFrame, ROW_COLUMNS


REPO = "https://github.com/oneilsh/aou-on-mondo"
DOCS = f"{REPO}/blob/HEAD/docs/sssom.md"
RELEASE_URL = REPO + "/releases/download/{tag}/{name}.sssom.tsv"
EXTENSION_SLOTS = {"aou_rung": "xsd:string", "ladder_resolution": "xsd:string", "omop_concept_id": "xsd:integer",
                   "omop_concept_code": "xsd:string", "mapping_chain": "xsd:string",
                   "climb_distance": "xsd:integer",
                   "chain_ambiguous": "xsd:boolean", "hierarchy_flag": "xsd:string",
                   "link_review": "xsd:string"}
HPO_LICENSE = "https://hpo.jax.org/app/license"
HPO_PR = "https://github.com/obophenotype/human-phenotype-ontology/pull/11730"

_TITLES = {
    "aou_mondo": "All of Us Mondo mapping: source codes and OHDSI standard concepts to "
                 "Mondo labels (exact rungs)",
    "aou_mondo_hpo": "All of Us Mondo mapping: OHDSI standard concepts to HPO phenotypes "
                     "(HPO rung)",
    "aou_mondo_climb": "All of Us Mondo mapping: OHDSI standard concepts climbed to their "
                       "nearest mapped Mondo label",
    "aou_mondo_excluded": "All of Us Mondo mapping: curated exclusions",
}
_ABOUT = {
    "aou_mondo": "Rungs source_exact (a source code in a Mondo label's same_as) and "
                 "standard_exact (the OHDSI standard concept of such a code, directly or "
                 "through OMOP 'Maps to').",
    "aou_mondo_hpo": "Every OHDSI standard concept that an HPO phenotype lists as a SNOMED "
                     "CT cross-reference. Column ladder_resolution says which way the ladder "
                     "resolves it: hpo (its HPO step, rung hpo_exact: no exact Mondo label) "
                     "or mondo (an exact Mondo label claims it first; prefer the main "
                     "file). Apply the ladder with the hpo rows only; use all rows for a "
                     "fuller OMOP to HPO view.",
    "aou_mondo_climb": "Rung climb: an OHDSI standard concept with no exact match, climbed "
                       "up the SNOMED CT Is a hierarchy to the nearest concept with an "
                       "exact Mondo label; mapping_chain gives the path.",
    "aou_mondo_excluded": "Links the maintainers reviewed and rejected (predicate_modifier "
                          "Not), with the reason in comment.",
}


def _metadata(name: str, rows, identity, *, release_tag: str, mapping_date: str,
              mondo_version: str) -> dict:
    used = set()
    for col in ("subject_id", "object_id", "predicate_id", "mapping_justification"):
        used |= {str(v).split(":", 1)[0] for v in rows[col] if ":" in str(v)}
    desc = (f"{_ABOUT[name]} Scope: built by aou-on-mondo on the OMOP vocabulary release "
            f"{identity.omop_vocabulary_version}, the one All of Us CDR v9 ships; check the "
            "release before using it with other OMOP data. It covers every standard "
            "condition concept in that release and the source codes Mondo itself "
            "cross-references, and is not limited to codes used in All of Us records. "
            f"Vocabulary-only: no counts, no patient data. Columns: {DOCS}")
    meta = {
        "curie_map": {p: CURIE_MAP[p] for p in sorted(used) if p in CURIE_MAP},
        "mapping_set_id": RELEASE_URL.format(tag=release_tag, name=name),
        "mapping_set_version": identity.key(),
        "mapping_set_title": _TITLES[name],
        "mapping_set_description": desc,
        "mapping_date": mapping_date,
        "subject_source_version": identity.omop_vocabulary_version,
        "see_also": [REPO],
    }
    if name == "aou_mondo_hpo":
        meta["mapping_set_description"] = desc + (
            " The SNOMED CT cross-references behind these rows were removed from HPO on "
            "2026-09-01 (HPO pull request 11730) and were never reviewed as mappings; "
            f"they are taken from {identity.hpo_source_version}. This step cannot be "
            "rerun on a current HPO release.")
        meta["license"] = HPO_LICENSE
        meta["object_source"] = "http://purl.obolibrary.org/obo/hp.owl"
        meta["see_also"] = [REPO, HPO_PR, "https://github.com/monarch-initiative/"
                            "monarch-mapping-commons/blob/0707f878d80c50ba4897609e95a07"
                            "29ef947c96f/mappings/hp-snomed-xref.sssom.tsv"]
    else:
        meta["object_source"] = MONDO_RELEASE_IRI.format(v=mondo_version)
        meta["object_source_version"] = mondo_version
    present = [s for s in EXTENSION_SLOTS if s in rows.columns
               and rows[s].astype(str).ne("").any()]
    meta["extension_definitions"] = [
        {"slot_name": s, "property": f"{DOCS}#{s}", "type_hint": EXTENSION_SLOTS[s]}
        for s in present]
    return meta


def export_sssom(build, identities: dict, icd_names: dict, isa_edges, mondo_label_of: dict,
                 hpo_label_of: dict, *, mondo_version: str, release_tag: str = "unreleased",
                 mapping_date: str) -> tuple[list[SssomFile], dict]:
    """The four files of one guarded build, and a report of the chains and of the
    excluded 'Maps to' links that survive through another source code."""
    lad = build.ladder
    chains = climb_chains(lad, isa_edges)
    released = {(int(c), str(t)) for c, ts in lad.standard_exact.items() for t in ts}
    excl, survivors = excluded_rows(identities, mondo_label_of, released)
    frames = {
        "aou_mondo": mapping_rows(build, identities, icd_names, mondo_label_of,
                                  mondo_version),
        "aou_mondo_hpo": hpo_rows(build, identities, hpo_label_of),
        "aou_mondo_climb": climb_rows(build, identities, chains, mondo_label_of),
        "aou_mondo_excluded": excl,
    }
    files = [SssomFile(n, _metadata(n, df, build.identity, release_tag=release_tag,
                                    mapping_date=mapping_date, mondo_version=mondo_version),
                       df) for n, df in frames.items()]
    report = {"chains": len(chains),
              "ambiguous": sum(1 for c in chains.values() if c.ambiguous),
              "unrealised": sum(1 for c in chains.values() if c.chain is None),
              "excluded_survivors": survivors}
    return files, report


def _yaml_lines(key: str, value, indent: str = "") -> list[str]:
    """A tiny YAML emitter for the header: dicts, lists of scalars or dicts, scalars as
    JSON strings (valid YAML, so ':' '#' and quotes are safe)."""
    import json
    if isinstance(value, dict):
        out = [f"{indent}{key}:"]
        for k, v in value.items():
            out += _yaml_lines(k, v, indent + "  ")
        return out
    if isinstance(value, list):
        out = [f"{indent}{key}:"]
        for v in value:
            if isinstance(v, dict):
                items = list(v.items())
                out.append(f"{indent}  - {items[0][0]}: {json.dumps(str(items[0][1]))}")
                out += [f"{indent}    {k}: {json.dumps(str(x))}" for k, x in items[1:]]
            else:
                out.append(f"{indent}  - {json.dumps(str(v))}")
        return out
    return [f"{indent}{key}: {json.dumps(str(value))}"]


def write_sssom(f: SssomFile, directory):
    """`<directory>/<name>.sssom.tsv`: the metadata as `# `-prefixed YAML, then the rows
    with only the columns that are non-empty somewhere (tabs and newlines in cells become
    spaces)."""
    from pathlib import Path
    path = Path(directory) / f"{f.name}.sssom.tsv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = f.rows.astype(str).replace({r"[\t\r\n]+": " "}, regex=True)
    keep = [c for c in rows.columns if rows[c].ne("").any()
            or c in ("subject_id", "predicate_id", "object_id", "mapping_justification")]
    header = [line for k, v in f.metadata.items() for line in _yaml_lines(k, v)]
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write("".join(f"# {line}\n" for line in header))
        rows[keep].to_csv(fh, sep="\t", index=False, lineterminator="\n")
    return path
