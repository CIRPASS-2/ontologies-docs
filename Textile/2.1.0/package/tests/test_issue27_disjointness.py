"""Issue 27: exact cumulative delta and discriminating OWL RL consequences."""
from itertools import combinations
from scripts import release_metadata as release
from pathlib import Path
import subprocess

import pytest
from owlrl import DeductiveClosure, OWLRL_Semantics
from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection
from rdflib.compare import isomorphic

from migration import issue27_disjointness as delta
from migration import issue28_process_types as issue28
from migration import phase4_contract as p4
from scripts.validate_public import catalogue_import_closure

ROOT = Path(__file__).resolve().parents[1]
D, S = delta.DUR, delta.STR
T = Namespace('https://w3id.org/eudpp/textile-core#')
A = Namespace('https://w3id.org/eudpp/textile-assessment#')
E = Namespace('urn:issue27:')
PAIR = frozenset((D.ObservedDegradationPhenomenon, D.ObservedPerformanceParameter))


def baseline(path):
    return subprocess.check_output(['git', 'show', delta.BASELINE + ':' + path], cwd=ROOT)


def graph(path, prior=False):
    return (Graph().parse(data=baseline(path).decode(), format='turtle') if prior
            else Graph().parse(ROOT/path))


def closure(module, prior=False):
    result = Graph()
    for path in catalogue_import_closure(ROOT/'catalog-v001.xml',
                                       'https://w3id.org/eudpp/textile-' + module):
        result += graph(path.relative_to(ROOT).as_posix(), prior)
    return result


def disjoint_lists(g):
    return sorted(tuple(map(str, Collection(g, g.value(node, OWL.members))))
                  for node in g.subjects(RDF.type, OWL.AllDisjointClasses))


def disjoint_pairs(g):
    result = {frozenset((a, b)) for a, b in g.subject_objects(OWL.disjointWith)}
    for node in g.subjects(RDF.type, OWL.AllDisjointClasses):
        result.update(frozenset(pair) for pair in
                      combinations(Collection(g, g.value(node, OWL.members)), 2))
    return result


def overlaps(g, subject):
    types = set(g.objects(subject, RDF.type))
    return {pair for pair in disjoint_pairs(g) if pair <= types}


def test_exact_delta_preserves_issue26_and_every_other_canonical_axiom():
    for path in sorted(ROOT.glob('ontology/textile-*.ttl')):
        rel = path.relative_to(ROOT).as_posix()
        old = graph(rel, prior=True)
        assert isomorphic(graph(rel), release.expected_graph(issue28.expected_graph(delta.expected_graph(old, rel), rel), rel)), rel
        assert path.read_bytes() == release.expected_bytes(issue28.expected_bytes(delta.expected_bytes(baseline(rel), rel), rel), rel), rel
        # All hierarchies, imports and class definitions outside the four
        # approved annotation literals remain protected by the exact delta.
        for predicate in (RDFS.subClassOf, OWL.imports):
            named = lambda g: {(s, o) for s, o in g.subject_objects(predicate)
                               if isinstance(s, URIRef) and isinstance(o, URIRef)}
            assert named(old) == named(graph(rel)), rel


@pytest.mark.parametrize('module', ['durability', 'structure', 'indicator',
                                   'assessment', 'ontology'])
def test_only_the_approved_disjoint_pair_is_added_and_all_lists_are_retained(module):
    old, current = closure(module, prior=True), closure(module)
    assert disjoint_lists(old) == disjoint_lists(current)
    assert disjoint_pairs(current) == disjoint_pairs(old) | {PAIR}
    assert not (disjoint_pairs(old) - disjoint_pairs(current))
    assert delta.AXIOM in current
    assert (D.PillingResistance, RDFS.subClassOf, D.SurfacePerformanceParameter) in current
    assert (D.SurfacePerformanceParameter, RDFS.subClassOf, D.ObservedPerformanceParameter) in current
    assert (D.Pilling, RDFS.subClassOf, D.ObservedDegradationPhenomenon) in current


@pytest.fixture(scope='module', params=['durability', 'assessment', 'ontology'])
def model(request):
    return request.param, closure(request.param)


def test_dual_and_range_induced_membership_conflict(model):
    _, base = model
    g = base + Graph()
    g.add((E.dual, RDF.type, D.Pilling))
    g.add((E.dual, RDF.type, D.PillingResistance))
    g.add((E.rangeTarget, RDF.type, D.Pilling))
    g.add((E.fabric, D.hasObservedPerformanceParameter, E.rangeTarget))
    DeductiveClosure(OWLRL_Semantics).expand(g)
    assert (E.dual, RDF.type, D.ObservedPerformanceParameter) in g
    assert PAIR in overlaps(g, E.dual)
    assert (E.rangeTarget, RDF.type, D.ObservedPerformanceParameter) in g
    assert PAIR in overlaps(g, E.rangeTarget)


def test_separate_aspects_and_existing_examples_remain_compatible(model):
    module, base = model
    g = base + Graph()
    g.add((E.fabric, RDF.type, T.Fabric))
    g.add((E.fabric, D.hasObservedPerformanceParameter, E.resistance))
    g.add((E.fabric, D.hasObservedDegradationPhenomenon, E.pilling))
    g.add((E.resistance, RDF.type, D.PillingResistance))
    g.add((E.pilling, RDF.type, D.Pilling))
    g.add((E.resistance, D.hasDegradationExpression, E.pilling))
    g.parse(ROOT/'examples/example-04-durability-v1.1.2.ttl')
    if module != 'durability':
        g.add((E.inspection, RDF.type, A.AssessmentExecution))
        g.add((E.inspection, A.assessesProduct, E.fabric))
        g.add((E.inspection, A.producesResult, E.result))
        g.add((E.result, RDF.type, A.MeasurementResult))
        g.add((E.result, A.resultForAssessedAspect, E.pilling))
    if module == 'ontology':
        g.parse(ROOT/'examples/example-12-assessed-aspects-v2.1.0-dev.ttl')
    DeductiveClosure(OWLRL_Semantics).expand(g)
    assert (E.resistance, RDF.type, D.ObservedPerformanceParameter) in g
    assert (E.resistance, RDF.type, D.ObservedDegradationPhenomenon) not in g
    assert (E.pilling, RDF.type, D.ObservedDegradationPhenomenon) in g
    assert (E.pilling, RDF.type, D.ObservedPerformanceParameter) not in g
    assert not list(g.subjects(RDF.type, OWL.Nothing))
    for pair in disjoint_pairs(g):
        left, right = tuple(pair)
        assert not set(g.subjects(RDF.type, left)) & set(g.subjects(RDF.type, right))
    if module != 'durability':
        assert (E.result, RDF.type, A.AssessmentResult) in g
        for subject in (E.result, E.inspection):
            assert (subject, RDF.type, D.ObservedPerformanceParameter) not in g
            assert (subject, RDF.type, D.ObservedDegradationPhenomenon) not in g
    if module == 'ontology':
        example = Namespace('https://example.org/eu-dpp-textile/issue20-point1/')
        assert (example['pilling-001'], RDF.type, D.ObservedPerformanceParameter) not in g
        assert (example['pilling-result-001'], A.resultForAssessedAspect,
                example['pilling-001']) in g


@pytest.mark.parametrize('fault', ['missing_pair', 'extra_pair', 'changed_hierarchy',
                                   'old_annotation', 'lost_issue26_scope'])
def test_cumulative_guard_rejects_unapproved_mutations(fault):
    path = 'ontology/textile-durability.ttl'
    g = graph(path)
    assert isomorphic(p4.restore_phase3(g, path), p4.old_graph(path))
    if fault == 'missing_pair':
        g.remove(delta.AXIOM)
    elif fault == 'extra_pair':
        g.add((D.ObservedDegradationPhenomenon, OWL.disjointWith, D.Durability))
    elif fault == 'changed_hierarchy':
        g.add((D.PillingResistance, RDFS.subClassOf, S.TextileStructureCharacteristic))
    elif fault == 'old_annotation':
        from rdflib import Literal
        subject, predicate, old, new = delta.ANNOTATIONS[path][0]
        g.remove((subject, predicate, Literal(new, lang='en')))
        g.add((subject, predicate, Literal(old, lang='en')))
    else:
        g.remove((D.hasExternalDamage, RDFS.domain, T.TextileProduct))
        g.add((D.hasExternalDamage, RDFS.domain, delta.issue26_scope.DPP.Product))
    with pytest.raises(p4.p1.ContractError, match='Unauthorized Phase 4 graph'):
        p4.restore_phase3(g, path)
