# Publication scope and historical preservation

This 2.1.0 release contains twelve active Textile modules, their
existing network entry point and seven bounded external graphs. The thirteen
canonical Textile graphs use distinct `/2.1.0` version IRIs. Only the same
20-graph import closure is used for runtime validation. The separate Connector
compatibility graph retains its original identity and term namespace.
The complete reference documents this canonical network and its twelve modules.
Its four RDF downloads represent the canonical network entry point; the merged
rendering input is temporary, outside the repository and publication package. Full CORE snapshots and
historical RDF remain reference inputs. Publication remains pending.

The public instance-data area contains [20 numbered illustrative examples and
one optional reference-individual dataset](../examples/README.md). All 21 Turtle
files are positive inputs to the public runtime validator; dedicated positive,
negative and reasoning fixtures remain under `tests/abox_corpus/`. These examples
are neither complete production DPPs nor regulatory compliance evidence.

`CURRENT_PACKAGE` in `PUBLICATION_MANIFEST.txt` enumerates owned package areas,
including the migration specification, reproducibility scripts, historical archive
and extracted historical runtime. SHA256SUMS covers every member except itself.
The 1.1.2 archive has its own immutable inventory and catalogue. Textile 2.0.0
is separately frozen from the approved Git baseline in the sibling package
`dpp-textiles-frozen-2.0.0`, whose own catalogue and 799 checksums are verified.
Use one selected catalogue per load and disable network fallback.

`PRESERVED_REFERENCE_MATERIAL` lists the three earlier Graphwise reference files.
They remain outside current runtime and the direct checksum contract. Their
historical archive copies are preserved as ZIP members; unpacked Graphwise
copies are excluded from the current package inventory. No current catalogue
entry points to a Graphwise graph. The two earlier root Textile drafts remain
in Git history. See [dependencies](DEPENDENCIES.md) and
[migration treatment](CORE_2026_MIGRATION.md).

Historical 2.0.0 bytes are preserved in Git and in the frozen local package.
A deliberately selected historical catalogue resolves its offline closure; this
does not verify public HTTP dereferencing or deployment. See the
[composition guidance](MODELLING_GUIDE.md#issue-12-fibre-composition-and-packaging),
[CORE migration guide](CORE_2026_MIGRATION.md), and the
[1.1.2 historical catalogue](../migration/historical/1.1.2/catalog-v001.xml).

The committed `.1` package is reproducible from its pinned Git snapshot with
`python -B -m scripts.reconstruct_phase2b` and an absent destination. Its
catalogue must be selected independently of the historical `.2` and current `.3` catalogues; public HTTP resolution is
not established by these local checks. Common and Connector are separate
ontology identities, with the latter generated as a complete compatibility graph.
