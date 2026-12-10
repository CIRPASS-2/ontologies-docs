"""Exact Issue 28 existential process-type delta after approved Issues 26/27."""
from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS

from migration import issue27_disjointness

BASELINE = 'ff55769c927159f7a653478af3b697e4bda01ec9'
P = Namespace('https://w3id.org/eudpp/textile-process#')
REP = Namespace('https://w3id.org/eudpp/textile-repairability#')
REC = Namespace('https://w3id.org/eudpp/textile-recyclability#')
RESTRICTIONS = {
    'ontology/textile-repairability.ttl': (
        (REP.TextileRepairEvent, P.executesProcessType, P.RepairProcess),
        (REP.TextileRefurbishmentEvent, P.executesProcessType, REP.RefurbishmentProcess),
        (REP.TextileRemanufacturingEvent, P.executesProcessType, REP.RemanufacturingProcess),
        (REP.TextileUpgradingEvent, P.executesProcessType, REP.UpgradeProcess),
    ),
    'ontology/textile-recyclability.ttl': (
        (REC.TextileMechanicalRecyclingEvent, P.executesProcessType, P.MechanicalRecyclingProcess),
        (REC.TextileChemicalRecyclingEvent, P.executesProcessType, P.ChemicalRecyclingProcess),
        (REC.MechanicalRecyclingRoute, REC.usesRecyclingProcessType, P.MechanicalRecyclingProcess),
        (REC.ChemicalRecyclingRoute, REC.usesRecyclingProcessType, P.ChemicalRecyclingProcess),
    ),
}
COMMENTS = {
    'ontology/textile-process.ttl': (
        (P.executesProcessType,
         'Relates a concrete textile process execution to the textile process type that it instantiates.',
         'Relates a concrete textile process execution to an individual representing its textile process type, classified by the appropriate textile process class. Use a process-type individual rather than an OWL process class IRI as the value.'),
    ),
    'ontology/textile-recyclability.ttl': (
        (REC.usesRecyclingProcessType,
         'Relates a recycling route to its principal recycling process type.',
         'Relates a recycling route to an individual representing its principal recycling process type, classified by the appropriate recycling process class. Use a process-type individual rather than an OWL process class IRI as the value.'),
    ),
}


def expected_graph(base, path):
    """Change eight restriction predicates and two comments; retain their context."""
    if path not in RESTRICTIONS and path not in COMMENTS:
        return base
    g = base + Graph()
    for owner, prop, filler in RESTRICTIONS.get(path, ()):
        nodes = [node for node in g.objects(owner, RDFS.subClassOf)
                 if (node, OWL.onProperty, prop) in g]
        assert len(nodes) == 1, (path, owner)
        node = nodes[0]
        assert set(g.predicate_objects(node)) == {
            (RDF.type, OWL.Restriction), (OWL.onProperty, prop),
            (OWL.hasValue, filler)}, (path, owner)
        g.remove((node, OWL.hasValue, filler))
        g.add((node, OWL.someValuesFrom, filler))
    for subject, old, new in COMMENTS.get(path, ()):
        assert set(g.objects(subject, RDFS.comment)) == {Literal(old, lang='en')}
        g.remove((subject, RDFS.comment, Literal(old, lang='en')))
        g.add((subject, RDFS.comment, Literal(new, lang='en')))
    return g


def expected_bytes(raw, path):
    """Authorize literal substitutions inside only the eight owning class blocks."""
    for owner, prop, filler in RESTRICTIONS.get(path, ()):
        prefixes = {str(P): 'txtprc', str(REP): 'txtrep', str(REC): 'txtrec'}
        def qname(iri):
            ns, local = str(iri).split('#')
            return prefixes[ns + '#'] + ':' + local
        start = raw.index((qname(owner) + ' a owl:Class ;').encode())
        end = raw.index(b'\n\n', start)
        block = raw[start:end]
        old = ('owl:hasValue ' + qname(filler) + ' ;').encode()
        assert block.count(old) == 1, (path, owner)
        assert block.count(('owl:onProperty ' + qname(prop)).encode()) == 1
        raw = raw[:start] + block.replace(old, old.replace(b'hasValue', b'someValuesFrom')) + raw[end:]
    for _, old, new in COMMENTS.get(path, ()):
        assert raw.count(old.encode()) == 1, path
        raw = raw.replace(old.encode(), new.encode())
    return raw


def cumulative_bytes(raw, path):
    return expected_bytes(issue27_disjointness.cumulative_bytes(raw, path), path)
