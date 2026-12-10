"""Exact approved Issue 27 delta, composed after the unchanged Issue 26 delta."""
from rdflib import Graph, Literal, Namespace, OWL, RDFS, URIRef

from migration import issue26_scope

BASELINE = 'b61855944cf81a79cf74c258feb2838734a3ef52'
DUR = Namespace('https://w3id.org/eudpp/textile-durability#')
STR = Namespace('https://w3id.org/eudpp/textile-structure#')
NOTE = URIRef('https://w3id.org/eudpp/textile-connector#modellingNote')
AXIOM = (DUR.ObservedDegradationPhenomenon, OWL.disjointWith,
         DUR.ObservedPerformanceParameter)
ANNOTATIONS = {
    'ontology/textile-durability.ttl': (
        (URIRef(str(DUR)[:-1]), RDFS.comment,
         'ObservedDegradationPhenomenon is not declared disjoint with ObservedPerformanceParameter, because degradation phenomena such as pilling can also be handled as observed performance parameters in inspection contexts.',
         'ObservedDegradationPhenomenon is disjoint with ObservedPerformanceParameter. A degradation phenomenon may be an inspection or assessment target without being a performance characteristic. Represent the phenomenon and the characteristic used to assess resistance to it as separate individuals, even when they concern the same textile product.'),
        (DUR.SurfaceFailureMode, RDFS.comment,
         'Category of failure modes primarily affecting the textile surface. Borderline surface phenomena that are also assessed as performance parameters should remain under ObservedDegradationPhenomenon to preserve the module disjointness pattern.',
         'Category of failure modes primarily affecting the textile surface. Surface degradation phenomena used as inspection targets remain under ObservedDegradationPhenomenon and are not thereby observed performance parameters.'),
        (DUR.SurfaceFailureMode, NOTE,
         'This class is available for strict failure modes. Pilling and fuzzing/matting are intentionally kept as observed degradation phenomena when they are used as inspection parameters.',
         'This class is available for strict failure modes. Pilling and fuzzing/matting remain observed degradation phenomena when inspected or assessed; assessment-target use does not change their classification.'),
    ),
    'ontology/textile-structure.ttl': (
        (STR.TextileStructureCharacteristic, NOTE,
         'Structural characteristics are disjoint from observed performance parameters, degradation phenomena and failure modes. For example, pilling resistance is a structure/resistance characteristic, while pilling is an observed degradation phenomenon.',
         'Structural characteristics are disjoint from observed performance parameters, degradation phenomena and failure modes. For example, fabric mass per unit area is a structural characteristic; pilling resistance is an observed performance parameter, while pilling is an observed degradation phenomenon.'),
    ),
}
AXIOM_BYTES = (b'    owl:disjointWith txtdur:ObservedPerformanceParameter ;\n')
ANCHOR = (b'txtdur:ObservedDegradationPhenomenon a owl:Class ;\n')


def expected_graph(base, path):
    """Authorize one pair and four literal replacements, with exact preconditions."""
    if path not in ANNOTATIONS:
        return base
    g = base + Graph()
    for subject, predicate, old, new in ANNOTATIONS[path]:
        before, after = Literal(old, lang='en'), Literal(new, lang='en')
        assert (subject, predicate, before) in g, (path, subject, predicate)
        assert (subject, predicate, after) not in g, (path, subject, predicate)
        g.remove((subject, predicate, before))
        g.add((subject, predicate, after))
    if path == 'ontology/textile-durability.ttl':
        assert AXIOM not in g, path
        g.add(AXIOM)
    return g


def expected_bytes(raw, path):
    """Apply only Issue 27 to bytes already containing prior approved changes."""
    for _, _, old, new in ANNOTATIONS.get(path, ()):
        assert raw.count(old.encode()) == 1, path
        raw = raw.replace(old.encode(), new.encode())
    if path == 'ontology/textile-durability.ttl':
        assert raw.count(ANCHOR) == 1, path
        raw = raw.replace(ANCHOR, ANCHOR + AXIOM_BYTES)
    return raw


def cumulative_bytes(raw, path):
    """Compose Issue 27 after Issue 26 without changing its authorization."""
    return expected_bytes(issue26_scope.expected_bytes(raw, path), path)
