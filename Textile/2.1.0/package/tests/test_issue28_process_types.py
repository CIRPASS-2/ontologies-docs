"""Issue 28: exact restriction delta and bounded OWL RL entailment controls."""
from scripts import release_metadata as release
from pathlib import Path
import subprocess

import pytest
from owlrl import DeductiveClosure, OWLRL_Semantics
from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection
from rdflib.compare import isomorphic

from migration import issue28_process_types as delta
from migration import issue29_fabric_mass as issue29
from migration import phase4_contract as p4
from scripts.validate_public import catalogue_import_closure

ROOT = Path(__file__).resolve().parents[1]
P, REP, REC = delta.P, delta.REP, delta.REC
DPP = Namespace('https://w3id.org/eudpp#')
E = Namespace('urn:issue28:')
CASES = [case for cases in delta.RESTRICTIONS.values() for case in cases]
EXAMPLES = ['example-03-process-v1.1.2.ttl', 'example-09-repairability-v1.1.2.ttl',
            'example-11-textile-recyclability-v1.1.2.ttl', 'example-19-reuse-preparation.ttl']


def baseline(path):
    return subprocess.check_output(['git', 'show', delta.BASELINE + ':' + path], cwd=ROOT)


def closure(prior=False):
    result = Graph()
    for path in catalogue_import_closure(ROOT/'catalog-v001.xml',
                                       'https://w3id.org/eudpp/textile-ontology'):
        rel = path.relative_to(ROOT).as_posix()
        result += (Graph().parse(data=baseline(rel).decode(), format='turtle')
                   if prior else Graph().parse(path))
    return result


def test_exact_delta_preserves_all_other_canonical_axioms_and_earlier_corrections():
    for path in sorted(ROOT.glob('ontology/textile-*.ttl')):
        rel = path.relative_to(ROOT).as_posix()
        old = Graph().parse(data=baseline(rel).decode(), format='turtle')
        assert isomorphic(Graph().parse(path), release.expected_graph(delta.expected_graph(old, rel), rel)), rel
        assert path.read_bytes() == release.expected_bytes(delta.expected_bytes(baseline(rel), rel), rel), rel
    # Keep the independent earlier authorizations and strict WIDOCO assertions.
    for path in ['migration/issue26_scope.py', 'migration/issue27_disjointness.py',
                 'tests/test_migration_publication.py']:
        assert (ROOT/path).read_bytes() == release.preserved_bytes(baseline(path), path), path
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only',
        delta.BASELINE, '--', 'examples', 'shacl', 'mireot', 'dependencies'],
        cwd=ROOT, text=True).splitlines()
    for path in paths:
        assert (ROOT/path).read_bytes() == release.preserved_bytes(issue29.expected_bytes(baseline(path), path), path), path


def test_exactly_eight_process_class_hasvalue_patterns_are_replaced():
    old, current = closure(prior=True), closure()
    process_classes, pending = {P.TextileProcess}, [P.TextileProcess]
    while pending:
        for child in old.subjects(RDFS.subClassOf, pending.pop()):
            if isinstance(child, URIRef) and child not in process_classes:
                process_classes.add(child)
                pending.append(child)
    found = set()
    for node, filler in old.subject_objects(OWL.hasValue):
        if filler in process_classes:
            found.update((owner, old.value(node, OWL.onProperty), filler)
                         for owner in old.subjects(RDFS.subClassOf, node))
    assert found == set(CASES) and len(found) == 8
    assert not [(s, p, o) for s, p, o in current if o in process_classes
                and (p, RDF.type, OWL.ObjectProperty) in current]
    assert not [node for node, value in current.subject_objects(OWL.hasValue)
                if value in process_classes]
    for head in current.objects(None, OWL.oneOf):
        assert not process_classes.intersection(Collection(current, head))
    for owner, prop, filler in CASES:
        nodes = [node for node in current.objects(owner, RDFS.subClassOf)
                 if (node, OWL.onProperty, prop) in current]
        assert len(nodes) == 1
        assert set(current.predicate_objects(nodes[0])) == {
            (RDF.type, OWL.Restriction), (OWL.onProperty, prop),
            (OWL.someValuesFrom, filler)}
        assert (filler, RDF.type, OWL.Class) in current


@pytest.fixture(scope='module', params=[True, False], ids=['baseline', 'corrected'])
def materialized(request):
    prior = request.param
    g = closure(prior)
    for index, (owner, prop, filler) in enumerate(CASES):
        subject, witness = E['subject' + str(index)], E['type' + str(index)]
        g.add((subject, RDF.type, owner))
        g.add((subject, prop, witness))
        g.add((witness, RDF.type, filler))
        # A fresh instance without an explicit value is deliberately retained.
        # OWL semantics requires an existential value; RL need not create it.
        g.add((E['implicit' + str(index)], RDF.type, owner))
        g.add((E['candidate' + str(index)], prop, witness))
    # An existential does not require uniqueness or constrain all values.
    g.add((E.subject0, P.executesProcessType, E.otherType))
    g.add((E.otherType, RDF.type, P.MechanicalRecyclingProcess))
    for name in EXAMPLES:
        g.parse(ROOT/'examples'/name)
    DeductiveClosure(OWLRL_Semantics).expand(g)
    return prior, g


def test_old_fixed_class_iri_assertions_disappear_and_event_classifications_remain(materialized):
    prior, g = materialized
    for index, (owner, prop, filler) in enumerate(CASES):
        subject = E['subject' + str(index)]
        implicit = E['implicit' + str(index)]
        assert ((subject, prop, filler) in g) == prior
        assert ((implicit, prop, filler) in g) == prior
        assert (subject, prop, E['type' + str(index)]) in g
        if not prior:
            assert not list(g.objects(implicit, prop))
        if prop == P.executesProcessType:
            for kind in (P.TextileProcessExecution, DPP.ProductEvent):
                assert (subject, RDF.type, kind) in g
                assert (implicit, RDF.type, kind) in g
        else:
            assert (subject, RDF.type, REC.RecyclingRoute) in g
            assert (implicit, RDF.type, REC.RecyclingRoute) in g
        if not prior:
            # Existential subclass conditions are necessary, not sufficient.
            assert (E['candidate' + str(index)], RDF.type, owner) not in g
    assert (E.subject0, P.executesProcessType, E.otherType) in g


def test_examples_keep_typed_individuals_and_route_existence_is_not_a_closed_world_rule(materialized):
    prior, g = materialized
    repair = Namespace('https://example.org/textile-repair/')
    recycling = Namespace('https://example.org/textile-recyclability/')
    assert (repair.zipperRepairExecution, P.executesProcessType, repair.repairProcessType) in g
    assert (repair.repairProcessType, RDF.type, P.RepairProcess) in g
    assert (recycling.mechanicalRecyclingEvent, P.executesProcessType,
            recycling.mechanicalRecyclingProcessType) in g
    assert (recycling.mechanicalRecyclingProcessType, RDF.type, P.MechanicalRecyclingProcess) in g
    for subject in (repair.zipperRepairExecution, recycling.mechanicalRecyclingEvent):
        assert (subject, RDF.type, P.TextileProcessExecution) in g
        assert (subject, RDF.type, DPP.ProductEvent) in g
    assert ((repair.zipperRepairExecution, P.executesProcessType, P.RepairProcess) in g) == prior
    assert ((recycling.mechanicalRecyclingEvent, P.executesProcessType,
             P.MechanicalRecyclingProcess) in g) == prior
    assert (recycling.mechanicalRoute, RDF.type, REC.RecyclingRoute) in g
    assert ((recycling.mechanicalRoute, REC.usesRecyclingProcessType,
             P.MechanicalRecyclingProcess) in g) == prior
    if not prior:
        # Example 11 supplies the event's type individual, but not a route link.
        # Absence of a materialised route witness is not OWL inconsistency.
        assert not list(g.objects(recycling.mechanicalRoute, REC.usesRecyclingProcessType))
    assert not list(g.subjects(RDF.type, OWL.Nothing))


@pytest.mark.parametrize('fault', ['old_hasvalue', 'wrong_filler', 'universal',
                                   'cardinality', 'extra_superclass'])
def test_cumulative_contract_rejects_unapproved_restriction_changes(fault):
    path = 'ontology/textile-recyclability.ttl'
    g = Graph().parse(ROOT/path)
    assert isomorphic(p4.restore_phase3(g, path), p4.old_graph(path))
    node = next(n for n in g.objects(REC.MechanicalRecyclingRoute, RDFS.subClassOf)
                if (n, OWL.onProperty, REC.usesRecyclingProcessType) in g)
    if fault == 'old_hasvalue':
        g.remove((node, OWL.someValuesFrom, P.MechanicalRecyclingProcess))
        g.add((node, OWL.hasValue, P.MechanicalRecyclingProcess))
    elif fault == 'wrong_filler':
        g.remove((node, OWL.someValuesFrom, P.MechanicalRecyclingProcess))
        g.add((node, OWL.someValuesFrom, P.ChemicalRecyclingProcess))
    elif fault == 'universal':
        g.add((node, OWL.allValuesFrom, P.MechanicalRecyclingProcess))
    elif fault == 'cardinality':
        from rdflib import Literal
        g.add((node, OWL.cardinality, Literal(1)))
    else:
        g.add((REC.MechanicalRecyclingRoute, RDFS.subClassOf, REC.ChemicalRecyclingRoute))
    with pytest.raises(p4.p1.ContractError, match='Unauthorized Phase 4 graph'):
        p4.restore_phase3(g, path)
