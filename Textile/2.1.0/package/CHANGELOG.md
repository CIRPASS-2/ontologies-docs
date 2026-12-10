# Changelog


## 2.1.0 - 2026-12-04

Prepared from the approved cumulative integration and public cleanup. Product
property scopes now use TextileProduct where appropriate; durability disjointness
and pilling annotations are consistent; process-type restrictions use class
fillers; Example 02 expresses 145 g/m^2 as 0.145 kg/m^2. Common is canonical with
the retained Connector term namespace; Connector remains a separate compatibility
resource. The twelve module references and complete network reference are
generated from the release sources. The complete reference retains all 911
Textile-defined resources; its primary RDF downloads are the canonical network
entry point with twelve imports. The merged rendering input is temporary and
excluded from RDF distribution. Internal working records remain archived
outside the current package; stable TXT-DEC pointers and scientific provenance
are preserved. Publication and tagging remain pending.

DPP MIREOT identity correction (2026-12-10): the current DPP bounded extract,
which adds the approved issue #15 `dpp:commodityCode` declaration (103 triples),
now declares `https://w3id.org/eudpp/textile-dpp-mireot/2.1.0` instead of reusing
the `/2.0.0` version IRI of the different 96-triple Textile 2.0.0 extract. The
active catalogue maps the stable IRI and `/2.1.0` to the current extract and no
longer maps `/2.0.0`. The historical 2.0.0 graph, catalogues and checksums are
unchanged. Term IRIs, logical axioms, imports and the upstream P_DPP 2.2.0
reference are unchanged; no CORE dependency was re-extracted.

Compatibility implications of the semantic corrections:

- Issue #26 specialises textile-specific property domains/ranges, including
  external damage and the product branch of context observations. Existing
  data using those relations can acquire TextileProduct typing; consumers must
  review subjects and objects that were previously treated only as generic
  products. The retained generic scopes, process branch and apparel-specific
  repairability scope remain unchanged.
- Issue #27 explicitly makes degradation phenomena and observed performance
  parameters disjoint in Durability, matching the existing complete-network
  commitment. Dual typing such as Pilling and PillingResistance conflicts in
  standalone and complete closures. Model the phenomenon and the resistance
  characteristic as separate individuals linked through the assessment pattern.
- Issue #28 replaces eight fixed class-IRI `owl:hasValue` restrictions with
  `owl:someValuesFrom` class fillers. The resulting commitment requires a value
  in the appropriate process class and no longer supplies the class IRI itself
  as a fixed individual value. Producers must use typed process-type individuals;
  the open-world existential is not a closed-world required-field check.

These changes retain term IRIs but can change entailments and data compatibility.
A 2.1.0 release number is not a blanket backwards-compatibility guarantee.

## integration-2026-11.2

Canonical Textile Common replaces the active Connector document, while a complete
generated Connector representation preserves all existing term IRIs. The approved
reference-duration SHACL profile and isolated catalogue routes are integrated.

## integration-2026-11.1 (unpublished)

Retain issue #9 clarifications and integrate the issue #12 fibre and packaging decisions.
The active catalogue uses separate development version IRIs.

## CORE MAT classification alignment - 2026-11-02

Addressed Nader Jelassi's source PR #19 review: FibreTypeConcept now subclasses
CORE MaterialType and hasFibreType specializes CORE hasMaterialType. These two
project-approved OWL bridges preserve SKOS classifications, structured
composition and product roles. No JRC-prescribed alignment is claimed.
Removed the obsolete local skos:closeMatch declaration from Textile Connector
and corrected the fibre-composition and PackagingMaterial modelling notes.
Candidate version identities, six creators, CORE/MIREOT inputs and historical
bytes remain unchanged. See the
[preservation and reproduction guidance](migration/README.md#reproduction).

## Final creator metadata update - 2026-10-27

Added Ivo Ladenius, Andreas Schneider, Jan Merckx and Piero de Sabbata as
creators on all 13 Textile ontology headers, preserving Elio Hbeich and
BOUGACHA Racem. Canonical graphs change only by those 52 creator triples.
Regenerated all twelve WIDOCO modules and the network landing page. The owner
also approved normalizing 27 previously inconsistent non-Turtle documentation
exports to their canonical sources; exact differences are recorded in
[creator export differences](migration/creator-export-differences.json). Candidate version and
semantic axioms are unchanged.

## 2.0.0 candidate — 2026-10-27

Breaking migration to owner-designated October 2026 CORE: bounded SOC/CON,
updated P_DPP/EVENT and structurally compatible ACTOR/MAT reuse. Retained Textile
threshold expressions, evaluations, reference bases, reporting levels, parts,
regulatory sources and instructions. IDENT remains deferred.

E10 is now `example-10-textile-soc-v2.0.0.ttl`. V08/I08 retain maximum/range
threshold behaviour and the original inverted-range defect. Strict SHACL result
matching, a separate complete-report profile and migration/inference controls
cover the changed contract. Historical 1.1.2/SoC MIREOT 1.1.3 bytes are preserved.
No creator changes or publication approval are included.

## Targeted independent audit corrections

Historical catalogue isolation; attribution for 42 copied SOC definitions;
inverse and non-textile component membership; evaluation ownership; complete
96-resource mapping inventory; explicit converter failures; metadata and E10
restoration; bounded CON fidelity; additional constraint regressions.
See [reproduction guidance](migration/README.md#reproduction).

## 1.1.2 historical baseline

Accepted baseline `1ca2aa89241785dedeab430247bc9947daf69881` is preserved with
its original changelog, manifest, catalogue, sources and generated documentation.

## Unpublished integration-2026-11.3

Integrate the five approved Assessment interoperability properties and the
separate temporal guidance, retaining Common and complete Connector compatibility.
The assessed-aspect profile remains optional and unversioned. This internal
identity is not a public release number.
