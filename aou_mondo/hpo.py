"""HPO inputs for the HPO-exact rung, as SSSOM mapping sets (handoff §4.4, §5).

The rung takes a SNOMED -> HPO mapping set with predicates instead of reading `hp.obo`
xrefs directly, so the source is swappable (frozen xrefs, OMOP2OBO, a UMLS crosswalk,
Monarch-SNOMED sets when they ship) and the HPO axis's sensitivity to it can be measured.

HPO PR #11730 removed every SNOMED xref from HPO on 2026-09-01, so the HPO step cannot be
rerun on a current HPO release. Two sources (`hpo_snomed_sssom`):

- `mapping_commons` (the default): the removed xrefs as the Monarch mapping commons
  publishes them, `hp-snomed-xref.sssom.tsv`, pinned by commit and sha256 (`COMMONS_PIN`;
  ADR 2026-12-28-hpo-snomed-xrefs-from-mapping-commons). A strict subset of the next
  source: 12 xrefs on 8 HPO phenotypes were removed between June and the snapshot.
- `obo`: the inline `SNOMEDCT_US` xrefs of `hp.obo` 2026-06-23, the last release that
  carries them (`xrefs_to_sssom`), kept for comparison.

Either is refused loudly when it carries no SNOMED xref. `hp.obo` 2026-06-23 stays the
source of the HPO hierarchy (`parse_hpo_dag`).

OBO parsing is ported from `charmpheno:main:analysis/cloud/mondo_usage_cloud.py`
(`parse_hpo_xrefs`, `parse_hpo_dag`, `hpo_data_version`, `normalize_xref_vocab`;
commit 7f7883c). Pure: no I/O except `load_hpo_obo` and `load_hpo_snomed_sssom`.
"""
from __future__ import annotations

import hashlib
import io
import sys
import urllib.request
from pathlib import Path

from aou_mondo.identity import HPO_VERSION, HPO_XREF_SOURCE

HPO_OBO_URL = "https://purl.obolibrary.org/obo/hp/releases/{v}/hp.obo"

# HPO xref prefixes -> OMOP vocabulary_id. UMLS has no OMOP key: carried, not matched.
_XREF_VOCAB = {
    "SNOMEDCT_US": "SNOMED", "SNOMEDCT": "SNOMED", "SNOMED_CT": "SNOMED", "SCTID": "SNOMED",
    "ICD10": "ICD10CM", "ICD-10": "ICD10CM", "ICD10CM": "ICD10CM", "ICD-10-CM": "ICD10CM",
    "ICD9": "ICD9CM", "ICD-9": "ICD9CM", "ICD9CM": "ICD9CM", "ICD-9-CM": "ICD9CM",
    "MSH": "MeSH", "MESH": "MeSH", "UMLS": "UMLS",
}

# SSSOM CURIE prefixes for the OMOP vocabularies we read back.
SSSOM_PREFIX_OF_VOCAB = {"SNOMED": "SNOMEDCT", "ICD10CM": "ICD10CM", "ICD9CM": "ICD9CM",
                         "MeSH": "MESH", "UMLS": "UMLS"}
VOCAB_OF_SSSOM_PREFIX = {v: k for k, v in SSSOM_PREFIX_OF_VOCAB.items()}
VOCAB_OF_SSSOM_PREFIX.update({"SNOMEDCT_US": "SNOMED", "SCTID": "SNOMED"})

SSSOM_COLUMNS = ["subject_id", "subject_label", "predicate_id", "object_id",
                 "mapping_justification", "mapping_set_id", "mapping_set_version"]
XREF_PREDICATE = "oboInOwl:hasDbXref"
DEFAULT_PREDICATES = frozenset({XREF_PREDICATE, "skos:exactMatch", "owl:equivalentClass"})


def normalize_xref_vocab(prefix: str):
    """An xref prefix (`SNOMEDCT_US`) -> the OMOP vocabulary_id (`SNOMED`), or None."""
    return _XREF_VOCAB.get(str(prefix).strip().upper())


def parse_hpo_xrefs(obo_text: str) -> list[tuple]:
    """`hp.obo` -> `(hp_id, hp_label, vocab, code)` rows for recognized xref vocabularies,
    one per (term, xref), in file order. OBO qualifiers (`{...}`, ` ! label`) stripped."""
    rows = []
    hp_id = hp_name = None
    in_term = False
    for raw in obo_text.splitlines():
        line = raw.rstrip()
        if line == "[Term]":
            in_term, hp_id, hp_name = True, None, None
            continue
        if line.startswith("[") and line.endswith("]"):
            in_term = False
            continue
        if not in_term:
            continue
        if line.startswith("id:"):
            hp_id = line[3:].strip()
        elif line.startswith("name:"):
            hp_name = line[5:].strip()
        elif line.startswith("xref:") and hp_id and hp_id.startswith("HP:"):
            x = line[5:].strip().split("{")[0].split(" ! ")[0].strip()
            if ":" not in x:
                continue
            prefix, code = x.split(":", 1)
            vocab = normalize_xref_vocab(prefix)
            if vocab:
                rows.append((hp_id, hp_name, vocab, code.strip()))
    return rows


def hpo_data_version(obo_text: str):
    """The `data-version` header (`hp/releases/2026-06-23`), or None."""
    for line in obo_text.splitlines():
        if line.startswith("data-version:"):
            return line.split(":", 1)[1].strip()
        if line.startswith("[Term]"):
            break
    return None


def parse_hpo_dag(obo_text: str) -> tuple[dict, dict]:
    """`hp.obo` -> `(labels {HP:id: name}, parents {HP:id: [is_a parents]})`, obsolete
    terms dropped."""
    labels, parents = {}, {}
    hp_id = hp_name = None
    par: list = []
    obsolete = in_term = False

    def _flush():
        if in_term and hp_id and hp_id.startswith("HP:") and not obsolete:
            labels[hp_id] = hp_name or hp_id
            parents[hp_id] = list(par)

    for raw in obo_text.splitlines():
        line = raw.rstrip()
        if line == "[Term]":
            _flush()
            in_term, hp_id, hp_name, par, obsolete = True, None, None, [], False
            continue
        if line.startswith("[") and line.endswith("]"):
            _flush()
            in_term = False
            continue
        if not in_term:
            continue
        if line.startswith("id:"):
            hp_id = line[3:].strip()
        elif line.startswith("name:"):
            hp_name = line[5:].strip()
        elif line.startswith("is_obsolete:") and line.split(":", 1)[1].strip() == "true":
            obsolete = True
        elif line.startswith("is_a:"):
            p = line[5:].strip().split("{")[0].split(" ! ")[0].strip()
            if p.startswith("HP:"):
                par.append(p)
    _flush()
    return labels, parents


def load_hpo_obo(version: str = HPO_VERSION, cache_dir="data/hpo") -> str:
    """The text of a pinned `hp.obo` release, cached as `<cache_dir>/<version>_hp.obo`."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / f"{version}_hp.obo"
    if not (dest.exists() and dest.stat().st_size > 0):
        url = HPO_OBO_URL.format(v=version)
        sys.stderr.write(f"[hpo] downloading {url}\n")
        urllib.request.urlretrieve(url, dest)  # noqa: S310 (pinned release URL)
    return dest.read_text()


# --------------------------------------------------------------------------- #
# SSSOM                                                                        #
# --------------------------------------------------------------------------- #
def xrefs_to_sssom(obo_text: str, *, vocabularies=("SNOMED",)):
    """The inline xrefs of an `hp.obo` as an SSSOM frame (HP subject, xref object,
    `oboInOwl:hasDbXref`, `semapv:UnspecifiedMatching`).

    Raises when the release carries no SNOMED xref and SNOMED was asked for: an HPO
    axis with no SNOMED xrefs is silently empty (charmpheno:main exp 0120, run 1)."""
    import pandas as pd
    version = hpo_data_version(obo_text)
    rows = [(hp, label, XREF_PREDICATE, f"{SSSOM_PREFIX_OF_VOCAB[v]}:{code}",
             "semapv:UnspecifiedMatching", "hp.obo#xref", version)
            for hp, label, v, code in parse_hpo_xrefs(obo_text) if v in vocabularies]
    if "SNOMED" in vocabularies and not any(r[3].startswith("SNOMEDCT:") for r in rows):
        raise ValueError(f"hp.obo release {version!r} carries 0 SNOMED xrefs; pin a "
                         f"release that has them (the last is {HPO_VERSION})")
    return pd.DataFrame(rows, columns=SSSOM_COLUMNS)


def read_sssom_tsv(path):
    """An SSSOM TSV (comment-prefixed YAML header lines skipped)."""
    import pandas as pd
    return pd.read_csv(path, sep="\t", comment="#", dtype=str)


def sssom_version(sssom_df) -> str | None:
    """The distinct mapping-set versions of a frame, joined; None when absent."""
    if "mapping_set_version" not in sssom_df.columns:
        return None
    vs = sorted({str(v) for v in sssom_df["mapping_set_version"].dropna()})
    return "+".join(vs) or None


def hpo_by_code(sssom_df, *, vocabulary="SNOMED", predicates=DEFAULT_PREDICATES,
                first_only=False) -> dict[str, set]:
    """`{code: {hp_id}}` for one OMOP vocabulary from an SSSOM frame, either direction
    (HP as subject or object), restricted to `predicates`.

    `first_only=True` keeps one HP term per code, the first in frame order: this is what
    the CHARMPheno dashboard did (`hpo_by_snomed.setdefault`), so exp 0120 is
    reproduced with it on. The default keeps every HP term a code maps to."""
    out: dict[str, set] = {}
    for s, p, o in zip(sssom_df["subject_id"], sssom_df["predicate_id"],
                       sssom_df["object_id"]):
        if predicates is not None and p not in predicates:
            continue
        s, o = str(s), str(o)
        hp, other = (s, o) if s.startswith("HP:") else (o, s) if o.startswith("HP:") \
            else (None, None)
        if hp is None or ":" not in other:
            continue
        prefix, code = other.split(":", 1)
        if VOCAB_OF_SSSOM_PREFIX.get(prefix.upper()) != vocabulary:
            continue
        if first_only and code in out:
            continue
        out.setdefault(code, set()).add(hp)
    return out


# --------------------------------------------------------------------------- #
# The mapping commons file (issue #2)                                          #
# --------------------------------------------------------------------------- #
COMMONS_PIN = {
    "repo": "monarch-initiative/monarch-mapping-commons",
    "commit": "0707f878d80c50ba4897609e95a0729ef947c96f",
    "path": "mappings/hp-snomed-xref.sssom.tsv",
    "sha256": "b0a4fa3b4ad05b5f13b52b808d915389fc990a028c533a3f45c9e2e43c73f115",
    "publication_date": "2026-12-22",
}
COMMONS_URL = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"
HPO_SOURCES = ("mapping_commons", "obo")


def parse_commons_sssom(text: str):
    """The commons file's text as an SSSOM frame, `mapping_set_version` filled with
    `HPO_XREF_SOURCE` (the file carries none). Raises when no row has a SNOMED object."""
    df = read_sssom_tsv(io.StringIO(text))
    if not df["object_id"].astype(str).str.startswith("SCTID:").any():
        raise ValueError("the HPO SNOMED xref file carries 0 SNOMED (SCTID) xrefs")
    df["mapping_set_version"] = HPO_XREF_SOURCE
    return df


def load_hpo_snomed_sssom(cache_dir="data/hpo"):
    """The pinned commons file (`COMMONS_PIN`), cached as
    `<cache_dir>/<commit7>_hp-snomed-xref.sssom.tsv` and checked against its sha256
    before it is read."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    pin = COMMONS_PIN
    dest = cache / f"{pin['commit'][:7]}_{Path(pin['path']).name}"
    if not (dest.exists() and dest.stat().st_size > 0):
        url = COMMONS_URL.format(**pin)
        sys.stderr.write(f"[hpo] downloading {url}\n")
        urllib.request.urlretrieve(url, dest)  # noqa: S310 (pinned commit URL)
    data = dest.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != pin["sha256"]:
        raise ValueError(f"{dest}: sha256 {got} does not match the pinned "
                         f"{pin['sha256']}; delete the file to download it again")
    return parse_commons_sssom(data.decode("utf-8"))


def hpo_snomed_sssom(source: str = "mapping_commons", *, hpo_version: str = HPO_VERSION,
                     cache_dir="data/hpo"):
    """The HPO step's SNOMED -> HPO mapping set from one of `HPO_SOURCES`."""
    if source == "mapping_commons":
        return load_hpo_snomed_sssom(cache_dir)
    if source == "obo":
        return xrefs_to_sssom(load_hpo_obo(hpo_version, cache_dir))
    raise ValueError(f"unknown HPO source {source!r}; one of {HPO_SOURCES}")
