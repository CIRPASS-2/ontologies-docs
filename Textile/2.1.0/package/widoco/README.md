# WIDOCO documentation sources

This directory contains the human-maintained sources used to generate
the CIRPASS-2 Textile ontology documentation.

## Structure

- `index-template.html` — template for the ontology-network landing page.
- `sections/<module>/` — human-authored WIDOCO editorial sections for each
  textile ontology module.

Generated documentation is written to `docs/widoco/`.

## Requirements

Documentation generation has been validated with:

- Java 17
- WIDOCO 1.4.25, JDK 17 distribution
- JAXB API 2.3.1
- Python with `rdflib`

The following local files are expected:

- `tools/widoco-1.4.25_JDK-17.jar`
- `tools/jaxb-api-2.3.1.jar`

The JAR files are local tooling dependencies and are intentionally excluded
from Git.

## Generate the documentation

From the repository root on Windows PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File ".\scripts\generate-widoco-docs.ps1"
```

## Release 2.1.0 generation and deployment

The default command generates the twelve active modules, the separate legacy
Connector compatibility page and the complete network reference. The
landing page lists twelve active modules. Use `-Widoco` and `-Jaxb` to supply
local JAR paths; keep generation logs outside the package.

`ontology/textile-ontology.ttl` is the sole canonical network entry point,
with twelve module imports. The complete page's four primary RDF downloads
represent that graph: exact source Turtle and three graph-equivalent formats.

`scripts/build_textile_complete.py` deterministically constructs a temporary
rendering input containing the twelve module bodies, without external expansion.
Its CLI requires `--output` outside the repository; the generation pipeline uses
an automatically cleaned system temporary directory. The input is not a public
RDF resource or resolver target. Its module hashes and rendering hash remain in
`docs/derived/textile-complete-sources.json` for reproducibility. WIDOCO 1.4.25's
direct imported-ontology documentation misses 244 SKOS concepts and 32 concept
schemes; this temporary input preserves complete coverage of all 911 resources.

`scripts/generate_widoco_offline.py` translates the existing catalogue into a
local Jena import policy in that temporary directory and runs the Java 17 source
launcher `scripts/OfflineWidoco.java`. Network connections are forbidden and
WIDOCO's optional automatic remote changelog fetch is disabled. Canonical
`owl:priorVersion` and the maintained CHANGELOG.md remain intact.

Individual outputs are `docs/widoco/<slug>/index-en.html`, for `core`, `common`,
`structure`, `durability`, `assessment`, `indicator`, `associated-materials`,
`process`, `context`, `repairability`, `recyclability` and `soc`. The complete
entry page is `docs/widoco/complete/index-en.html`; the legacy compatibility page
is `docs/widoco/connector/index-en.html`.

Deploy each entire output directory, including HTML sections, resources,
provenance, four RDF downloads and WebVOWL files. The network landing page is
`docs/widoco/index.html`. The package manifest, checksums, catalogue, canonical
sources, traceability, licences and preservation inputs accompany the release
package; `docs/derived/textile-complete-sources.json` specifies the internal rendering scope.

Following the existing versioned Textile layout, proposed immutable destinations
are `Textile/2.1.0/<slug>/`, `Textile/2.1.0/complete/`,
`Textile/2.1.0/index.html` and `Textile/2.1.0/package/`. Existing unversioned
module navigation follows `Textile/textile-<slug>/index-en.html`; the proposed
complete link is `Textile/textile-ontology-complete/index-en.html`. These are
future deployment destinations, not claims of live resolution. Update stable
navigation only after maintainer approval; do not overwrite historical version
folders. Common needs its own new navigation destination. The common CIRPASS-2
documentation can link to the complete page and the twelve module pages.

Persistent `https://w3id.org/eudpp/textile-<module>` identities and existing term
namespaces remain unchanged. Their new version endpoints end in `/2.1.0`.
Common has no invented 2.0.0 predecessor; its `dcterms:replaces` distinguishes
replacement of Connector from version succession. Historical 2.0.0 and 1.1.2
resources retain their original bytes and catalogues. Resolver deployment is a
separate operation; full upstream CORE endpoints remain outside Textile control.

The pipeline restores exact canonical Turtle and synchronises RDF/XML, N-Triples
and JSON-LD from the module source or, for complete, the canonical network entry
point. WebVOWL retains the complete rendering graph; its sourceGraphSha256
identifies that temporary input and canonicalDownloadSha256 identifies the
separate downloadable graph. WebVOWL display ownership is corrected
from `rdfs:isDefinedBy` for the multiple-namespace consultation view, without
changing RDF. Run `python -B -m pytest tests/test_release_candidate.py` and the
existing synchronisation checks, followed by public validation. This is separate
from the final full regression run and publication approval.

## Specification status and quantitative profile identity

The WIDOCO banner "Ontology Specification Draft" is retained, consistently with
the existing CIRPASS-2 Battery complete reference and Textile 2.0.0 pages. It
identifies the ontology specification's technical status; the release number
does not imply regulatory approval, standardisation or an adopted DPP mandate.

The quantitative SHACL profile intentionally retains the independent version
IRI `https://w3id.org/eudpp/textile-shacl/quantitative/dev/integration-2026-11.3`
and its existing catalogue route. Textile Ontology 2.1.0 packages that exact
profile unchanged; the package version and profile version identify different
resources. Its constraints and source bytes remain pinned by the preservation
contracts. A future profile identity change requires a separate versioning
choice; this ontology release neither silently renames nor promotes it.

RDF requests for `https://w3id.org/eudpp/textile-ontology` and its `/2.1.0`
version must serve the canonical network entry point. HTML requests may serve
the complete reference. A physical `complete/` documentation directory does not
introduce a new ontology IRI; no resolver targets the temporary merged input.
