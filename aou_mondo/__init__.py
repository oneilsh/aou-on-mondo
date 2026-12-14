"""aou_mondo: a regenerable, versioned, Mondo-anchored mapping of OMOP condition codes.

What lives here (pure Python, flat layout, shippable on Spark `--py-files`):

  * `graph`        plain DAG walks (copied from spark-vi; no dependency on it);
  * `ontology`     Mondo release download and load;
  * `omop_mapping` the mondo2omop port (`same_as` -> concept -> Maps to -> standard);
  * `guards`       the three guards: curated xref exclusions, hierarchy consistency,
                   multi-map;
  * `ladder`       the switchable rungs (source-exact, standard-exact, HPO-exact, climb)
                   as lookup tables;
  * `hpo`          HPO OBO parsing and SSSOM mapping sets for the HPO rung;
  * `vocab`        OMOP vocabulary access: BigQuery SQL or in-memory frames;
  * `build`        the guarded build, its guard log and report;
  * `identity`     the mapping identity tuple and version pins;
  * `disclosure`   the AoU egress floor.

Depends on pandas only; `google-cloud-bigquery` is needed only to construct
`vocab.BigQueryVocab`. Imports nothing from CHARMPheno or spark-vi.
"""
from aou_mondo.identity import (GUARD_VERSION, MONDO_VERSION, HPO_VERSION,  # noqa: F401
                                PACKAGE_VERSION, MappingIdentity)

__version__ = PACKAGE_VERSION
