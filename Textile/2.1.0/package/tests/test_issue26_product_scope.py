"""Issue 26: exact scope delta, module imports and discriminating inference."""
import subprocess
from scripts import release_metadata as release
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from rdflib import Graph, Namespace, RDF, RDFS, OWL
from rdflib.collection import Collection
from rdflib.compare import isomorphic
from owlrl import DeductiveClosure, RDFS_Semantics, OWLRL_Semantics

from migration import issue26_scope as scope
from migration import issue27_disjointness as issue27
from migration import issue28_process_types as issue28
from migration import issue29_fabric_mass as issue29

ROOT = Path(__file__).resolve().parents[1]
T, D = scope.TXT, scope.DPP
A = Namespace('https://w3id.org/eudpp/textile-assessment#')
I = Namespace('https://w3id.org/eudpp/textile-indicator#')
R = Namespace('https://w3id.org/eudpp/textile-recyclability#')
REP = Namespace('https://w3id.org/eudpp/textile-repairability#')
SOC = Namespace('https://w3id.org/eudpp/textile-soc#')
AM = Namespace('https://w3id.org/eudpp/textile-associated-materials#')
CTX = Namespace('https://w3id.org/eudpp/textile-context#')
PRC = Namespace('https://w3id.org/eudpp/textile-process#')
DUR = Namespace('https://w3id.org/eudpp/textile-durability#')
EX = Namespace('urn:issue26:')


def baseline(path):
    return subprocess.check_output(['git', 'show', scope.BASELINE + ':' + path], cwd=ROOT)


def closure(entry='https://w3id.org/eudpp/textile-ontology'):
    routes = {x.attrib['name']: x.attrib['uri'] for x in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    result, active, seen = Graph(), set(), set()

    def visit(iri):
        path = routes[iri]
        assert path not in active, 'Cyclic import: ' + path
        if path in seen:
            return
        active.add(path)
        graph = Graph().parse(ROOT/path)
        for target in graph.objects(None, OWL.imports):
            visit(str(target))
        active.remove(path)
        seen.add(path)
        result.__iadd__(graph)

    visit(entry)
    return result


def test_exact_delta_from_verified_integration_candidate():
    for path in sorted(ROOT.glob('ontology/textile-*.ttl')):
        rel = path.relative_to(ROOT).as_posix()
        old = Graph().parse(data=baseline(rel).decode(), format='turtle')
        assert isomorphic(Graph().parse(path), release.expected_graph(issue28.expected_graph(issue27.expected_graph(scope.expected_graph(old, rel), rel), rel), rel)), rel
        assert path.read_bytes() == release.expected_bytes(issue28.cumulative_bytes(baseline(rel), rel), rel), rel
    assert (ROOT/scope.EXAMPLE).read_bytes() == scope.expected_example(baseline(scope.EXAMPLE))


def test_core_external_examples_and_shapes_preserved():
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', scope.BASELINE, '--',
        'dependencies', 'mireot', 'migration/core-sources', 'migration/historical',
        'ontology/textile-core.ttl', 'ontology/graphwise-ontology', 'examples', 'shacl'],
        cwd=ROOT, text=True).splitlines()
    for path in paths:
        if path != scope.EXAMPLE:
            actual, expected = (ROOT/path).read_bytes(), release.preserved_bytes(issue29.expected_bytes(baseline(path), path), path)
            if path.startswith('ontology/graphwise-ontology/'):
                # This preserved reference area uses Git's normal CRLF checkout.
                actual = actual.replace(b'\r\n', b'\n')
                expected = expected.replace(b'\r\n', b'\n')
            assert actual == expected, path


@pytest.mark.parametrize('module', ['assessment', 'durability', 'indicator', 'context'])
def test_individual_module_imports_are_acyclic_and_include_textile_core(module):
    graph = closure('https://w3id.org/eudpp/textile-' + module)
    assert (T.TextileProduct, RDFS.subClassOf, D.Product) in graph
    assert (T.TextileFibre, RDF.type, OWL.Class) in graph


@pytest.fixture(scope='module')
def network():
    return closure()


def test_context_union_preserves_process_branch_and_inverses(network):
    domain = network.value(CTX.hasContextObservation, RDFS.domain)
    target = network.value(CTX.observationOf, RDFS.range)
    assert domain == target
    assert list(Collection(network, network.value(domain, OWL.unionOf))) == [
        T.TextileProduct, PRC.TextileProcessExecution]
    assert (CTX.hasContextObservation, OWL.inverseOf, CTX.observationOf) in network
    assert (CTX.observationOf, OWL.inverseOf, CTX.hasContextObservation) in network
    assert (CTX.hasContextObservation, RDFS.range, CTX.TextileContextObservation) in network
    assert (CTX.observationOf, RDFS.domain, CTX.TextileContextObservation) in network


@pytest.mark.parametrize('semantics', [RDFS_Semantics, OWLRL_Semantics])
def test_context_products_processes_and_information_objects_stay_distinct(network, semantics):
    g = network + Graph()
    kinds = (T.TextileFibre, T.Yarn, T.Fabric, T.TextileApparel,
             PRC.TextileProcessExecution)
    for kind in kinds:
        name = str(kind).split('#')[-1]
        subject, observation = EX['context' + name], EX['observation' + name]
        g.add((subject, RDF.type, kind))
        if kind == PRC.TextileProcessExecution:
            g.add((subject, CTX.hasContextObservation, observation))
        else:
            g.add((observation, CTX.observationOf, subject))
    # A union commitment alone does not choose the product or process branch.
    g.add((EX.unknownSubject, CTX.hasContextObservation, EX.unknownObservation))
    g.add((EX.damageProduct, DUR.hasExternalDamage, EX.damage))
    g.add((EX.damageAssessment, A.assessesProduct, EX.damageProduct))
    g.add((EX.damageResult, A.resultOfAssessment, EX.damageAssessment))
    g.add((EX.damageObservation, CTX.observationOf, EX.damageProduct))
    DeductiveClosure(semantics).expand(g)
    for kind in kinds:
        name = str(kind).split('#')[-1]
        subject, observation = EX['context' + name], EX['observation' + name]
        assert (observation, RDF.type, CTX.TextileContextObservation) in g
        assert (observation, RDF.type, T.TextileProduct) not in g
        assert (observation, RDF.type, PRC.TextileProcessExecution) not in g
        assert (observation, RDF.type, A.AssessmentResult) not in g
        if kind == PRC.TextileProcessExecution:
            assert (subject, RDF.type, T.TextileProduct) not in g
        else:
            assert (subject, RDF.type, T.TextileProduct) in g
            if kind != T.TextileApparel:
                assert (subject, RDF.type, T.TextileApparel) not in g
        if semantics == OWLRL_Semantics:
            assert (subject, CTX.hasContextObservation, observation) in g
            assert (observation, CTX.observationOf, subject) in g
    assert (EX.damageProduct, RDF.type, T.TextileProduct) in g
    assert (EX.damage, RDF.type, DUR.ExternalDamage) in g
    assert (EX.damageResult, RDF.type, A.AssessmentResult) in g
    for node in (EX.damage, EX.damageObservation, EX.damageAssessment, EX.damageResult):
        assert (node, RDF.type, T.TextileProduct) not in g
    assert (EX.unknownSubject, RDF.type, T.TextileProduct) not in g
    assert (EX.unknownSubject, RDF.type, PRC.TextileProcessExecution) not in g


@pytest.mark.parametrize('semantics', [RDFS_Semantics, OWLRL_Semantics])
def test_each_specialized_property_infers_textile_scope(network, semantics):
    g = network + Graph()
    products = []
    for module, props in scope.SCOPES.items():
        ns = Namespace('https://w3id.org/eudpp/textile-' + module + '#')
        for name, predicate in props.items():
            product, other = EX[module + name], EX['value' + name]
            products.append(product)
            g.add((product, ns[name], other) if predicate == RDFS.domain else (other, ns[name], product))
    DeductiveClosure(semantics).expand(g)
    for product in products:
        assert (product, RDF.type, T.TextileProduct) in g
        assert (product, RDF.type, D.Product) in g
        assert (product, RDF.type, T.TextileApparel) not in g


@pytest.mark.parametrize('semantics', [RDFS_Semantics, OWLRL_Semantics])
def test_fibres_yarns_fabrics_and_apparel_remain_valid_subjects(network, semantics):
    g = network + Graph()
    for kind in (T.TextileFibre, T.Yarn, T.Fabric, T.TextileApparel):
        product = EX[str(kind).split('#')[-1]]
        g.add((product, RDF.type, kind))
        for module, props in scope.SCOPES.items():
            ns = Namespace('https://w3id.org/eudpp/textile-' + module + '#')
            for name, predicate in props.items():
                value = EX[str(kind).split('#')[-1] + name]
                g.add((product, ns[name], value) if predicate == RDFS.domain else (value, ns[name], product))
    DeductiveClosure(semantics).expand(g)
    for kind in (T.TextileFibre, T.Yarn, T.Fabric, T.TextileApparel):
        product = EX[str(kind).split('#')[-1]]
        assert (product, RDF.type, T.TextileProduct) in g
        assert (product, RDF.type, D.Product) in g
        if kind != T.TextileApparel:
            assert (product, RDF.type, T.TextileApparel) not in g
    assert not list(g.subjects(RDF.type, OWL.Nothing))
    for left, right in g.subject_objects(OWL.disjointWith):
        assert not set(g.subjects(RDF.type, left)) & set(g.subjects(RDF.type, right))


def test_inverse_subproperty_and_apparel_commitments(network):
    g = network + Graph()
    g.add((EX.indicatorProduct, I.hasIndicator, EX.indicator))
    g.add((EX.recProduct, R.hasRecyclabilityAssessment, EX.recAssessment))
    g.add((EX.repairAssessment, REP.assessesRepairabilityOf, EX.apparel))
    DeductiveClosure(OWLRL_Semantics).expand(g)
    assert (EX.indicator, I.isIndicatorOf, EX.indicatorProduct) in g
    assert (EX.indicator, I.concernsProduct, EX.indicatorProduct) in g
    assert (EX.recAssessment, R.assessesRecyclabilityOf, EX.recProduct) in g
    assert (EX.recAssessment, A.assessesProduct, EX.recProduct) in g
    assert (EX.apparel, RDF.type, T.TextileApparel) in g
    assert (EX.apparel, RDF.type, T.TextileProduct) in g


@pytest.mark.parametrize('semantics', [RDFS_Semantics, OWLRL_Semantics])
def test_generic_soc_parts_materials_packaging_and_substances_are_not_textiles(network, semantics):
    g = network + Graph()
    # A non-textile component can itself be a product with nested reporting parts.
    g.add((EX.textile, RDF.type, T.TextileProduct))
    g.add((EX.textile, AM.hasNonTextileComponent, EX.component))
    g.add((EX.component, RDF.type, D.Product))
    g.add((EX.component, SOC.hasPart, EX.nestedPart))
    g.add((EX.part, SOC.isPartOfProduct, EX.genericProduct))
    g.add((EX.qualification, SOC.appliesToProduct, EX.component))
    g.add((EX.material, RDF.type, D.MaterialOfComposition))
    g.add((EX.material, R.hasRecycledContentDeclaration, EX.declaration))
    g.add((EX.textile, AM.hasPackagingMaterial, EX.packaging))
    g.add((EX.presence, RDF.type, SOC.TextileSubstanceOfConcernPresenceContext))
    g.add((EX.presence, D.isSubstancePresenceOf, EX.component))
    g.add((EX.presence, D.concernsSubstance, EX.substance))
    g.add((EX.chemical, RDF.type, AM.TextileChemicalSubstance))
    g.add((EX.associatedProduct, RDF.type, D.Product))
    g.add((EX.otherQualification, SOC.appliesToProduct, EX.associatedProduct))
    DeductiveClosure(semantics).expand(g)
    for node in (EX.component, EX.nestedPart, EX.part, EX.genericProduct,
                 EX.material, EX.declaration, EX.packaging, EX.substance, EX.chemical, EX.associatedProduct):
        assert (node, RDF.type, T.TextileProduct) not in g, node
        assert (node, RDF.type, T.TextileApparel) not in g, node


@pytest.mark.parametrize('fault', ['lost_scope', 'extra_import', 'extra_range'])
def test_exact_cumulative_guard_rejects_mutations(fault):
    from migration import phase4_contract as p4
    path = 'ontology/textile-assessment.ttl'
    graph = Graph().parse(ROOT/path)
    if fault == 'lost_scope':
        graph.remove((A.assessesProduct, RDFS.range, T.TextileProduct))
        graph.add((A.assessesProduct, RDFS.range, D.Product))
    elif fault == 'extra_import':
        graph.add((EX.ontology, OWL.imports, EX.other))
    else:
        graph.add((A.assessesProduct, RDFS.range, T.TextileApparel))
    with pytest.raises(p4.p1.ContractError, match='Unauthorized Phase 4 graph'):
        p4.restore_phase3(graph, path)
