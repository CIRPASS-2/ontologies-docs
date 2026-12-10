"""Release metadata, unchanged semantics and complete-reference correspondence."""
import io
import json
import subprocess
import tarfile
from pathlib import Path
import pytest
from rdflib import Graph, URIRef, Literal, RDF, OWL
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS
from scripts import release_metadata as release
from scripts.build_textile_complete import MODULES, INVENTORY, build
from scripts.release_documents import verify_generated
from migration.public_records import verify_transition

ROOT = Path(__file__).resolve().parents[1]


def test_exact_release_headers_preserve_every_other_triple_and_source_byte():
    assert (ROOT/'VERSION').read_bytes() == b'2.1.0\n'
    for path in [*('ontology/' + p.name for p in (ROOT/'ontology').glob('textile-*.ttl')),
                 'compat/textile-connector.ttl']:
        old = release.baseline_bytes(path)
        assert (ROOT/path).read_bytes() == release.expected_bytes(old, path), path
        current = Graph().parse(ROOT/path)
        ontology = URIRef('https://w3id.org/eudpp/' + Path(path).stem)
        assert set(current.objects(ontology, OWL.versionIRI)) == {URIRef(str(ontology) + '/2.1.0')}
        assert set(current.objects(ontology, OWL.versionInfo)) == {Literal('Version 2.1.0')}
        if path == 'ontology/textile-common.ttl':
            assert not list(current.objects(ontology, OWL.priorVersion))
            assert (ontology, DCTERMS.replaces, URIRef('https://w3id.org/eudpp/textile-connector/2.0.0')) in current
        else:
            assert set(current.objects(ontology, OWL.priorVersion)) == {URIRef(str(ontology) + '/2.0.0')}
        restored = release.restore_graph(current, path)
        assert isomorphic(restored, Graph().parse(data=old, format='turtle'))
        allowed = {OWL.versionIRI, OWL.versionInfo, OWL.priorVersion,
                   DCTERMS.modified, DCTERMS.bibliographicCitation}
        current_body=Graph(); original_body=Graph()
        for triple in current:
            if triple[0] != ontology:current_body.add(triple)
        for triple in restored:
            if triple[0] != ontology:original_body.add(triple)
        assert isomorphic(current_body, original_body), path
        for s, p, o in {t for t in current if t[0]==ontology} ^ {t for t in restored if t[0]==ontology}:
            assert s == ontology and p in allowed, (path, s, p, o)
        assert set(current.objects(ontology, OWL.imports)) == set(restored.objects(ontology, OWL.imports))
    assert (ROOT/release.DPP_PATH).read_bytes() == release.expected_dpp_bytes(release.baseline_bytes(release.DPP_PATH))
    assert (ROOT/'catalog-v001.xml').read_bytes() == release.expected_catalogue(release.baseline_bytes('catalog-v001.xml'))


def test_release_restoration_rejects_an_unapproved_semantic_change():
    path = 'ontology/textile-durability.ttl'
    graph = Graph().parse(ROOT/path)
    graph.add((URIRef('urn:unexpected'), RDF.type, OWL.Class))
    with pytest.raises(ValueError, match='Unauthorized release graph'):
        release.restore_graph(graph, path)


def test_historical_scientific_example_shape_and_cleanup_inputs_are_preserved():
    areas = ('examples', 'shacl', 'dependencies', 'mireot', 'migration/core-sources',
             'migration/historical', 'migration/preservation-inputs', 'traceability',
             'docs/decisions')
    raw = subprocess.check_output(['git', 'archive', release.BASELINE, '--', *areas], cwd=ROOT)
    expected = set()
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            if member.isfile():
                expected.add(member.name)
                original = archive.extractfile(member).read()
                if member.name in ('examples/README.md', release.DPP_PATH):
                    original = release.preserved_bytes(original, member.name)
                assert (ROOT/member.name).read_bytes() == original, member.name
    current = {p.relative_to(ROOT).as_posix() for area in areas
               for p in (ROOT/area).rglob('*') if p.is_file()}
    assert current == expected
    verify_transition(ROOT)


def test_complete_reference_has_exact_scope_and_no_external_expansion():
    raw, scope = build(ROOT)
    assert len(MODULES) == len(set(MODULES)) == 12
    assert not (ROOT/'docs/derived/textile-ontology-complete.ttl').exists()
    assert raw == subprocess.check_output(['git', 'show', 'ca18f7b19681ad3dd7105f30d8467b00a1607f32:docs/derived/textile-ontology-complete.ttl'], cwd=ROOT)
    assert json.loads((ROOT/'docs/derived/textile-complete-sources.json').read_text('utf8')) == scope
    graph = Graph().parse(data=raw, format='turtle')
    assert set(graph.subjects(RDF.type, OWL.Ontology)) == {URIRef('https://w3id.org/eudpp/textile-ontology')}
    assert scope['defined_resources'] == 911
    assert len(scope['imported_ontologies']) == 7
    assert 'connector' not in {row['module'] for row in scope['sources']}
    expected_body=Graph()
    network=Graph().parse(ROOT/'ontology/textile-ontology.ttl')
    root_ontology=URIRef('https://w3id.org/eudpp/textile-ontology')
    for triple in network:
        if triple[0] != root_ontology and triple[1] != OWL.imports:expected_body.add(triple)
    for module in MODULES:
        source = Graph().parse(ROOT/f'ontology/textile-{module}.ttl')
        owner = URIRef('https://w3id.org/eudpp/textile-' + module)
        for triple in source:
            if triple[0] != owner:expected_body.add(triple)
    actual_body=Graph()
    for triple in graph:
        if triple[0] != root_ontology:actual_body.add(triple)
    assert isomorphic(expected_body,actual_body), 'Complete body differs from exact source union'


def test_all_generated_formats_navigation_webvowl_and_resource_coverage():
    report = verify_generated(ROOT)
    assert report['coverage']['complete'] == 911
    assert report['modules'] == 12 and report['graph_formats'] == 56
    landing = (ROOT/'docs/widoco/index.html').read_text('utf8')
    assert landing.count('<tr class="module-row">') == 12
    assert 'complete/index-en.html' in landing
    assert 'Legacy Connector compatibility' in landing


def test_release_presentation_and_independent_profile_identity():
    import re
    landing = (ROOT/'docs/widoco/index.html').read_text('utf8')
    assert landing.count('<p class="intro">') == 1
    assert not re.search(r'<p\b[^>]*>\s*<p\b', landing)
    complete = (ROOT/'docs/widoco/complete/index-en.html').read_text('utf8')
    assert 'Download serialization (canonical network entry point)' in complete
    assert '28 triples and twelve direct module imports' in complete
    for module in (*MODULES, 'connector', 'complete'):
        assert 'Ontology Specification Draft' in (ROOT/f'docs/widoco/{module}/index-en.html').read_text('utf8')
    profile = 'shacl/textile-quantitative-shapes.ttl'
    assert (ROOT/profile).read_bytes() == release.baseline_bytes(profile)
    graph = Graph().parse(ROOT/profile)
    identity = URIRef('https://w3id.org/eudpp/textile-shacl/quantitative/dev/integration-2026-11.3')
    assert set(graph.objects(None, OWL.versionIRI)) == {identity}
    from xml.etree import ElementTree as ET
    routes = {row.attrib['name']: row.attrib['uri'] for row in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    assert routes[str(identity)] == profile


ADJUSTMENT_BASELINE = 'ca18f7b19681ad3dd7105f30d8467b00a1607f32'
# Exact approved edits to protected contracts for the DPP MIREOT 2.1.0 identity.
DPP_IDENTITY_CONTRACT_EDITS = {
    'migration/mat_alignment.py': ((
        b"            if name=='catalog-v001.xml' and (ROOT/'VERSION').read_text('utf8').strip()=='2.1.0':\n"
        b"                from scripts.release_metadata import expected_catalogue\n"
        b"                data=expected_catalogue(data)\n",
        b"            if (ROOT/'VERSION').read_text('utf8').strip()=='2.1.0':\n"
        b"                from scripts.release_metadata import DPP_PATH, expected_catalogue, expected_dpp_bytes\n"
        b"                if name=='catalog-v001.xml':\n"
        b"                    data=expected_catalogue(data)\n"
        b"                elif name==DPP_PATH:\n"
        b"                    data=expected_dpp_bytes(data)\n"),),
    'migration/phase4_contract.py': ((
        b"            for triple in source_triples: old.add(triple)\n",
        b"            for triple in source_triples: old.add(triple)\n"
        b"            if releasing:\n"
        b"                old = release.expected_dpp_graph(old)\n"),),
    'migration/refresh_publication.py': ((
        b"The local rebuilt MIREOT\\nversion is 2.0.0 and is not an upstream CORE version. No upstream",
        b"The local rebuilt MIREOT\\nversions (DPP 2.1.0, the other five 2.0.0) are not upstream CORE versions; for\\n"
        b"example, the DPP subset is extracted from P_DPP 2.2.0. No upstream"),),
}


def approved_dpp_contract_bytes(raw, path):
    for old, new in DPP_IDENTITY_CONTRACT_EDITS.get(path, ()):
        assert raw.count(old) == 1, path
        raw = raw.replace(old, new)
    return raw


def test_adjustment_preserves_all_canonical_protected_and_individual_documentation_bytes():
    areas = ('ontology', 'compat', 'examples', 'shacl', 'dependencies', 'mireot',
             'migration', 'traceability', 'docs/decisions', 'docs/widoco', 'widoco/sections',
             'catalog-v001.xml', 'VERSION')
    raw = subprocess.check_output(['git', 'archive', ADJUSTMENT_BASELINE, '--', *areas], cwd=ROOT)
    expected = set()
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            if not member.isfile(): continue
            if member.name.startswith(('docs/widoco/complete/', 'widoco/sections/complete/')) or member.name == 'docs/widoco/index.html': continue
            expected.add(member.name)
            original = archive.extractfile(member).read()
            if member.name in ('examples/README.md', release.DPP_PATH):
                original = release.preserved_bytes(original, member.name)
            if member.name == 'catalog-v001.xml':
                original = release.expected_dpp_catalogue(original)
            original = approved_dpp_contract_bytes(original, member.name)
            assert (ROOT/member.name).read_bytes() == original, member.name
    assert expected
    # The complete cross-reference body and all diagram nodes/edges are reused.
    path = 'docs/widoco/complete/sections/crossref-en.html'
    assert (ROOT/path).read_bytes() == subprocess.check_output(['git', 'show', ADJUSTMENT_BASELINE+':'+path], cwd=ROOT)
    path = 'docs/widoco/complete/webvowl/data/ontology.json'
    old = json.loads(subprocess.check_output(['git', 'show', ADJUSTMENT_BASELINE+':'+path], cwd=ROOT))
    current = json.loads((ROOT/path).read_text('utf8'))
    assert {k:v for k,v in current.items() if k != 'header'} == {k:v for k,v in old.items() if k != 'header'}
    assert current['header']['sourceGraphSha256'] == old['header']['sourceGraphSha256']


def test_complete_canonical_downloads_metadata_provenance_and_skos_coverage():
    import hashlib, re
    from rdflib import RDFS
    from rdflib.namespace import SKOS
    from scripts.widoco_annotations import Anchors
    canonical = Graph().parse(ROOT/'ontology/textile-ontology.ttl')
    ontology = URIRef('https://w3id.org/eudpp/textile-ontology')
    folder = ROOT/'docs/widoco/complete'
    assert len(canonical) == 28 and len(set(canonical.objects(ontology, OWL.imports))) == 12
    assert (folder/'ontology.ttl').read_bytes() == (ROOT/'ontology/textile-ontology.ttl').read_bytes()
    for name, fmt in (('ontology.owl','xml'), ('ontology.nt','nt'), ('ontology.jsonld','json-ld')):
        graph = Graph().parse(folder/name, format=fmt)
        assert len(graph) == 28 and isomorphic(graph, canonical)
    page = (folder/'index-en.html').read_text('utf8')
    assert '<h1>CIRPASS Textile Ontology</h1>' in page
    imports = page.split('<dt>Imports:</dt>',1)[1].split('<dt>Download serialization',1)[0]
    assert set(re.findall(r'href="([^"]+)"', imports)) == set(map(str,canonical.objects(ontology,OWL.imports)))
    prov = Graph().parse(folder/'provenance/provenance-en.ttl')
    PROV = 'http://www.w3.org/ns/prov#'
    version = canonical.value(ontology, OWL.versionIRI)
    subjects = set(prov.subjects(URIRef(PROV+'wasDerivedFrom'), version))
    assert len(subjects) == 1 and version not in subjects
    note = str(prov.value(next(iter(subjects)), DCTERMS.provenance))
    assert hashlib.sha256((ROOT/'ontology/textile-ontology.ttl').read_bytes()).hexdigest() in note
    raw, scope = build(ROOT)
    assert scope['sha256'] in note
    graph = Graph().parse(data=raw,format='turtle')
    anchors = Anchors(); anchors.feed((folder/'sections/crossref-en.html').read_text('utf8'))
    for kind, count in ((SKOS.Concept,244), (SKOS.ConceptScheme,32)):
        terms = set(graph.subjects(RDF.type,kind))
        assert len(terms) == count
        for term in terms:
            assert str(term) in anchors.ids or str(term).rsplit('#',1)[-1] in anchors.ids


def test_temporary_input_is_deterministic_external_and_not_a_public_resolver_target(tmp_path):
    from scripts.build_textile_complete import write_input
    from scripts.generate_widoco_offline import write_policy
    from scripts.validate_public import package_files
    from xml.etree import ElementTree as ET
    from rdflib import BNode, Namespace
    a, b = tmp_path/'first.ttl', tmp_path/'second.ttl'
    assert write_input(a) == write_input(b)
    assert a.read_bytes() == b.read_bytes() == build(ROOT)[0]
    with pytest.raises(ValueError,match='outside the public repository'):
        write_input(ROOT/'docs/derived/textile-ontology-complete.ttl')
    assert not any(Path(p).name == 'textile-ontology-complete.ttl' for p in package_files(ROOT))
    routes = {r.attrib['name']:r.attrib['uri'] for r in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    for iri in ('https://w3id.org/eudpp/textile-ontology','https://w3id.org/eudpp/textile-ontology/2.1.0'):
        assert routes[iri] == 'ontology/textile-ontology.ttl'
    assert not any('textile-ontology-complete.ttl' in p for p in routes.values())
    policy = tmp_path/'ont-policy.rdf'; write_policy(ROOT,policy)
    graph = Graph().parse(policy,format='xml')
    OM=Namespace('http://jena.hpl.hp.com/schemas/2003/03/ont-manager#')
    mapped = {str(graph.value(n,OM.publicURI)):str(graph.value(n,OM.altURL))
              for n in graph.subjects(OM.publicURI,None)}
    assert mapped == {iri:(ROOT/path).resolve().as_uri() for iri,path in routes.items()}
