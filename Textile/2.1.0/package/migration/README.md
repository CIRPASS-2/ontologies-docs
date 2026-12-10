# Migration and preservation tools

The public migration resources retain source snapshots, attribution inventories,
term mappings, instance correspondence and executable preservation contracts.
See [CORE migration patterns](../docs/CORE_2026_MIGRATION.md),
[source traceability](../docs/SOURCE_TRACEABILITY.md) and
[publication scope](../docs/PUBLICATION_SCOPE.md). Historical publications and
their independent catalogues remain under `historical/`; choose one catalogue
per session and disable network fallback.

## Reproduction

Use a full Git checkout with the baseline history and install the versions in
`requirements-validation.txt`. Current public validation is:

```text
python -B scripts/validate_public.py --full --complete-report
```

The preservation contracts retain exact graph, byte, source and historical-package
checks. Normative historical source bytes in `preservation-inputs/` and whole-graph
fingerprints in `public-records.json` avoid depending on unrelated branch objects.
Original working records remain in the reachable baseline Git history; public
validation and reproduction do not use a private document archive. The TXT-DEC
reference pages link to maintained rationale without changing ontology locators.

The frozen 2.0.0 check reconstructs a missing cache outside the checkout from
the original committed inventory, then verifies every byte and the offline closure.
An explicitly supplied package is always verified as supplied. Manual reconstruction:

```text
python -B -m migration.reconstruct_frozen_2_0_0 ABSENT_DESTINATION
python -B -m scripts.reconstruct_phase2b ABSENT_DESTINATION
python -B -m scripts.reconstruct_phase3 ABSENT_DESTINATION
```

Historical mutation and report tools describe their original stage and should be
used in an isolated checkout of that stage, rather than rerunning migration on
the current ontology. Preparation, extraction, mapping, shape generation and
regression scripts remain available; their original source-selection and
scientific-attribution inputs are retained. Current graph changes are governed
by the cumulative contracts, not by regenerating historical implementation logs.

## Working report destinations

Retired report inputs and outputs use an external temporary working-records
directory by default. Set `TEXTILE_WORKING_RECORDS` to another directory outside
the repository when reproducing a historical reporting workflow. Missing initial
report inputs can be seeded from the reachable cumulative baseline; subsequent
outputs remain external. The private maintenance archive is never consulted.

Public documentation and deterministic traceability can be refreshed with
`python -B -m migration.refresh_publication`; `--integrity` refreshes current
manifest membership and checksums. Diagram and WIDOCO generation remain separate
maintenance operations. Historical archives, source snapshots and their original
checksums must not be rewritten.
