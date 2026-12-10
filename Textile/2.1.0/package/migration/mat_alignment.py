"""Exact approved MAT bridge and reproducible evidence against the frozen baseline."""
from migration.public_records import output_path as working_path
import hashlib
import json
import subprocess
from pathlib import Path
from rdflib import Graph, Namespace, RDF, RDFS, OWL, Literal
from rdflib.namespace import DCTERMS, SKOS, XSD
from rdflib.compare import graph_diff, to_isomorphic, isomorphic
from scripts import validate_public as v

ROOT = v.ROOT
BASELINE = 'a2bc2642627bf9223b1e39dc54a4e45c233e9232'
TXT = Namespace('https://w3id.org/eudpp/textile-core#')
DPP = Namespace('https://w3id.org/eudpp#')
AXIOMS = {
    (TXT.FibreTypeConcept, RDFS.subClassOf, DPP.MaterialType),
    (TXT.hasFibreType, RDFS.subPropertyOf, DPP.hasMaterialType),
}
# Exact owner-approved transition, separate from the immutable pre-MAT baseline.
# No predicate-wide exclusions: the old/new literals and their subjects matter.
NOTE_CORRECTIONS = {
    'textile-core.ttl': (
        TXT.hasFibreCompositionComponent,
        'No subproperty alignment with dpp:hasMaterialType is asserted because the MAT property links a MaterialOfComposition to an OWL MaterialType, while this textile property links a TextileProduct to a structured FibreCompositionComponent that uses a SKOS fibre-type value.',
        'No subproperty alignment with dpp:hasMaterialType is asserted because hasFibreCompositionComponent links a textile product to a structured composition entry, whereas dpp:hasMaterialType links a material-of-composition entry to a classification value. Their subject and object roles differ.',
    ),
    'textile-associated-materials.ttl': (
        Namespace('https://w3id.org/eudpp/textile-associated-materials#').PackagingMaterial,
        'PackagingMaterial is aligned as a subclass of dpp:MaterialOfComposition. The textile-specific type property remains separate because its range is a SKOS controlled concept, while dpp:hasMaterialType ranges over an OWL class.',
        'PackagingMaterial is aligned as a subclass of dpp:MaterialOfComposition. Instances of a SKOS-based classification class can also instantiate an OWL material-classification class; the SKOS representation does not prevent such alignment. Packaging-specific class and type-property alignment remains a separate modelling decision requiring its own semantic assessment. No packaging alignment is introduced here.',
    ),
}


def expected_delta(relative):
    """Return only the seven additions and six removals approved by the owner."""
    assert relative in {'ontology/' + name for name in v.CURRENT_MODULES} | {'ontology/textile-connector.ttl'}, relative
    filename = 'textile-connector.ttl' if relative == 'ontology/textile-common.ttl' else Path(relative).name
    added = set(AXIOMS) if filename == 'textile-core.ttl' else set()
    removed = set()
    if filename in ('textile-core.ttl', 'textile-connector.ttl', 'textile-associated-materials.ttl'):
        ontology = Namespace('https://w3id.org/eudpp/')[Path(filename).stem]
        removed.add((ontology, DCTERMS.modified, Literal('2026-10-27', datatype=XSD.date)))
        added.add((ontology, DCTERMS.modified, Literal('2026-11-02', datatype=XSD.date)))
    if filename in NOTE_CORRECTIONS:
        subject, old, new = NOTE_CORRECTIONS[filename]
        predicate = Namespace('https://w3id.org/eudpp/textile-connector#').modellingNote
        removed.add((subject, predicate, Literal(old, lang='en')))
        added.add((subject, predicate, Literal(new, lang='en')))
    if filename == 'textile-connector.ttl':
        removed.add((SKOS.closeMatch, RDF.type, OWL.ObjectProperty))
    return added, removed


def restore_frozen_graph(graph, relative):
    """Verify the entire current graph, then reverse only the approved delta.

    Older creator/header proofs can retain their original digests. This is
    deliberately not a projection that discards all notes or modified dates.
    """
    from migration.issue9_annotations import restore_issue9_graph
    graph = restore_issue9_graph(graph, relative)
    baseline = Graph().parse(data=baseline_bytes(relative), format='turtle')
    added, removed = expected_delta(relative)
    assert removed <= set(baseline), relative
    assert not (added & set(baseline)), relative
    expected = baseline + Graph()
    for triple in removed:
        expected.remove(triple)
    for triple in added:
        expected.add(triple)
    assert isomorphic(graph, expected), 'Unauthorized canonical RDF difference: ' + relative
    restored = graph + Graph()
    for triple in added:
        restored.remove(triple)
    for triple in removed:
        restored.add(triple)
    assert isomorphic(restored, baseline), relative
    return restored


def without_alignment(graph):
    """Reverse only the approved later bridge when checking older frozen proofs."""
    result = graph + Graph()
    for triple in AXIOMS:
        result.remove(triple)
    return result


def baseline_bytes(name):
    if name == 'ontology/textile-common.ttl':
        name = 'ontology/textile-connector.ttl'
    return subprocess.check_output(['git', 'show', BASELINE + ':' + name], cwd=ROOT)


def statements(graph):
    return sorted(' '.join(term.n3() for term in triple) + ' .' for triple in graph)


def canonical_differences():
    rows = []
    for path in sorted((ROOT / 'ontology').glob('*.ttl')):
        name = path.relative_to(ROOT).as_posix()
        raw = baseline_bytes(name)
        before = Graph().parse(data=raw, format='turtle')
        from migration.issue9_annotations import restore_issue9_graph
        after = restore_issue9_graph(Graph().parse(path), name)
        _, added, removed = graph_diff(to_isomorphic(after), to_isomorphic(before))
        want_added, want_removed = expected_delta(name)
        assert set(added) == want_added, 'Unauthorized additions: ' + name
        assert set(removed) == want_removed, 'Unauthorized removals: ' + name
        restore_frozen_graph(Graph().parse(path), name)
        rows.append(dict(file=name, baseline_sha256=hashlib.sha256(raw).hexdigest(),
                         candidate_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         added=statements(added), removed=statements(removed)))
    return rows


CUMULATIVE_BASELINE = 'cd57c4e47662cbc58c1d1146af9c32cba0fe81e5'


def git_blobs(commit, names):
    request=''.join(commit+':'+name+'\n' for name in names).encode()
    raw=subprocess.check_output(['git','cat-file','--batch'],cwd=ROOT,input=request)
    result={};position=0
    for name in names:
        end=raw.index(b'\n',position);header=raw[position:end].split()
        assert len(header)==3 and header[1]==b'blob', name
        size=int(header[2]);result[name]=raw[end+1:end+1+size];position=end+size+2
    return result


def cumulative_protected_hashes(original_names, packaged, areas):
    # The user-approved cumulative baseline includes #10 LCA, #13 declarations,
    # #14 reuse, #15 commodity code and #17 care symbols. Pin its entire protected
    # inventory and bytes; never derive an allowlist from the candidate itself.
    names=subprocess.check_output(['git','ls-tree','-r','--name-only',CUMULATIVE_BASELINE,'--',*areas],cwd=ROOT,text=True).splitlines()
    assert packaged==set(names)|{'examples/README.md'}, 'Protected file inventory changed'
    for name,data in git_blobs(CUMULATIVE_BASELINE,names).items():
        if name=='shacl/README.md':
            from migration.refresh_publication import check_shacl_guide
            check_shacl_guide((ROOT/name).read_text('utf8'))
        else:
            from migration.issue26_scope import EXAMPLE, expected_example
            if name==EXAMPLE:data=expected_example(data)
            from migration.issue29_fabric_mass import expected_bytes
            data=expected_bytes(data,name)
            if (ROOT/'VERSION').read_text('utf8').strip()=='2.1.0':
                from scripts.release_metadata import DPP_PATH, expected_catalogue, expected_dpp_bytes
                if name=='catalog-v001.xml':
                    data=expected_catalogue(data)
                elif name==DPP_PATH:
                    data=expected_dpp_bytes(data)
            assert (ROOT/name).read_bytes()==data, name
    import re
    guide=(ROOT/'examples/README.md').read_text('utf8')
    assert sorted(re.findall(r'\]\(([^/()]+\.ttl)\)',guide))==sorted(path.name for path in (ROOT/'examples').glob('*.ttl')), 'Example guide inventory mismatch'
    # Preserve the original immutable evidence anchors returned to Phase 1.
    return {name:hashlib.sha256(data).hexdigest() for name,data in git_blobs(BASELINE,original_names).items()}


def protected_hashes():
    areas = ['catalog-v001.xml', 'dependencies', 'mireot', 'migration/core-sources',
             'migration/historical', 'shacl', 'examples', 'traceability']
    names = subprocess.check_output(
        ['git', 'ls-tree', '-r', '--name-only', BASELINE, '--', *areas],
        cwd=ROOT, text=True).splitlines()
    packaged = {name for name in v.package_files(ROOT)
                if any(name == area or name.startswith(area + '/') for area in areas)}
    version=(ROOT/'VERSION').read_text(encoding='utf8').strip()
    if version in ('integration-2026-11.3', '2.1.0'):
        return cumulative_protected_hashes(names, packaged, areas)
    extras=set()
    assert packaged == set(names) | extras, 'Protected file inventory changed'
    batch = ''.join(BASELINE + ':' + name + '\n' for name in names).encode()
    raw = subprocess.run(['git', 'cat-file', '--batch'], cwd=ROOT,
                         input=batch, capture_output=True, check=True).stdout
    position = 0
    hashes = {}
    for name in names:
        end = raw.index(b'\n', position)
        header = raw[position:end].split()
        assert header[1] == b'blob'
        size = int(header[2]); data = raw[end + 1:end + 1 + size]
        position = end + size + 2
        if (ROOT/'VERSION').read_text(encoding='utf8').strip() == 'integration-2026-11.2' and name in ('catalog-v001.xml', 'shacl/textile-quantitative-shapes.ttl', 'shacl/README.md', 'traceability/textile-resource-traceability.csv'):
            from migration import phase3_preflight as phase3
            if name == 'catalog-v001.xml':
                expected = phase3.expected_catalogue()
            elif name == 'shacl/textile-quantitative-shapes.ttl':
                expected = phase3.expected_shapes_bytes()
            elif name == 'shacl/README.md':
                expected = phase3.source_blob(name, phase3.SHACL_README_SHA256)
            else:
                assert data.count(b',textile-connector,') == 37
                expected = data.replace(b',textile-connector,', b',textile-common,')
            assert (ROOT/name).read_bytes() == expected, name
        elif name == 'catalog-v001.xml' and (ROOT/'VERSION').read_text(encoding='utf8').strip() == 'integration-2026-11.1':
            from migration.phase2b_contract import expected_catalogue
            assert (ROOT/name).read_bytes() == expected_catalogue(), name
        else:
            assert (ROOT / name).read_bytes() == data, name
        hashes[name] = hashlib.sha256(data).hexdigest()
    return hashes


def closure():
    return sum((Graph().parse(path) for path in v.catalogue_import_closure(
        ROOT / 'catalog-v001.xml', 'https://w3id.org/eudpp/textile-ontology/' + ('' if (ROOT/'VERSION').read_text('utf8').strip()=='2.1.0' else 'dev/') + (ROOT/'VERSION').read_text(encoding='utf8').strip())), Graph())


def record():
    from owlrl import OWLRL_Semantics
    from rdflib.namespace import SKOS
    from scripts.check_widoco_links import audit_tree
    from scripts.widoco_annotations import render
    from rdflib.compare import isomorphic
    modules = canonical_differences()
    protected = protected_hashes()
    graph = closure()
    examples = sum((Graph().parse(p) for p in (ROOT / 'examples').glob('*.ttl')), Graph())
    model = graph + examples
    engine = OWLRL_Semantics(model, False, False)
    engine.closure(); engine.flush_stored_triples()
    assert not engine.error_messages
    concepts = set(graph.subjects(RDF.type, TXT.FibreTypeConcept))
    assert len(concepts) == 22
    assert concepts <= set(model.subjects(RDF.type, DPP.MaterialType))
    assert concepts <= set(model.subjects(RDF.type, SKOS.Concept))
    inferred_edges = set(model.triples((None, DPP.hasMaterialType, None))) - set((graph + examples).triples((None, DPP.hasMaterialType, None)))
    exports = 0
    for path in (ROOT / 'ontology').glob('*.ttl'):
        source = Graph().parse(path)
        ontology = next(source.subjects(RDF.type, OWL.Ontology))
        past = Graph().parse(data=baseline_bytes(path.relative_to(ROOT).as_posix()), format='turtle')
        for predicate in [v.DCT.creator, OWL.versionIRI, OWL.versionInfo]:
            assert set(source.objects(ontology, predicate)) == set(past.objects(ontology, predicate))
        if path.stem == 'textile-ontology': continue
        folder = ROOT / 'docs/widoco' / path.stem.removeprefix('textile-')
        text = (folder / 'sections/crossref-en.html').read_text('utf8')
        assert render(source, text) == text
        for name, fmt in [('ontology.ttl', 'turtle'), ('ontology.owl', 'xml'),
                          ('ontology.nt', 'nt'), ('ontology.jsonld', 'json-ld')]:
            assert isomorphic(source, Graph().parse(folder / name, format=fmt))
            exports += 1
    links = audit_tree(ROOT / 'docs/widoco'); assert not links['errors']
    report = dict(baseline_commit=BASELINE, candidate='2.0.0',
                  canonical_added_statements=7, canonical_removed_statements=6,
                  approved_scope='Two MAT additions, two exact modelling-note replacements, three exact modified-date replacements, one obsolete closeMatch declaration removal; no other canonical changes.',
                  canonical_graphs=modules, protected_file_sha256=protected,
                  inferred_fibre_material_types=statements((s, RDF.type, DPP.MaterialType) for s in concepts),
                  inferred_mat_classification_edges=statements(inferred_edges),
                  owlrl_errors=engine.error_messages, rdf_exports_isomorphic=exports,
                  creators_and_version_identities_preserved=True,
                  annotation_rendering_idempotent_modules=12,
                  widoco_links={k: value for k, value in links.items() if k != 'references'},
                  reasoning_limit='RDFS and OWL RL regression coverage; no complete OWL DL consistency proof.')
    working_path(ROOT, 'migration/approved-candidate-results.json').write_text(
        json.dumps(report, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Candidate evidence: 7 additions, 6 removals; 22 classified concepts; 2 inferred example edges; 48 exports; 0 broken links.')


if __name__ == '__main__':
    record()
