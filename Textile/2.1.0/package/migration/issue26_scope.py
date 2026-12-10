"""Bounded Issue 26 delta over the integration candidate; no external changes."""
from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection

BASELINE = 'ffab758a2b65cefad46ee73cae32eb7944869fe8'
TXT = Namespace('https://w3id.org/eudpp/textile-core#')
DPP = Namespace('https://w3id.org/eudpp#')
SCOPES = {
    'assessment': {'assessesProduct': RDFS.range},
    'durability': {p: RDFS.domain for p in (
        'hasDurabilityAspect', 'hasObservedPerformanceParameter',
        'hasObservedDegradationPhenomenon', 'hasFailureMode', 'hasExternalDamage')},
    'indicator': {'concernsProduct': RDFS.range, 'isIndicatorOf': RDFS.range,
                  'hasIndicator': RDFS.domain},
    'recyclability': {'assessesRecyclabilityOf': RDFS.range,
                      'hasRecyclabilityAspect': RDFS.domain,
                      'hasRecyclabilityAssessment': RDFS.domain},
}
EXAMPLE = 'examples/example-17-assessment-times-v2.1.0-dev.ttl'
COMMENTS = {
    'durability': {
        'hasExternalDamage': (
            'Relates a textile product or product observation to external damage occurring during use.',
            'Relates a textile product to an external damage characteristic occurring during use. '
            'A concrete observation, assessment execution and assessment result are represented '
            'separately in the textile context and assessment modules.'),
    },
    'context': {
        'hasContextObservation': (
            'Relates a product or a concrete textile process execution to a context observation applying to it.',
            'Relates a textile product or a concrete textile process execution to a context observation applying to it.'),
        'observationOf': (
            'Relates a textile context observation to the product or process execution to which it applies.',
            'Relates a textile context observation to the textile product or textile process execution to which it applies.'),
    },
}


def expected_graph(base, path):
    """Apply explicit removals with preconditions; preserve every other triple."""
    module = path.removeprefix('ontology/textile-').removesuffix('.ttl')
    if module not in SCOPES and module != 'context':
        return base
    g = base + Graph()
    ns = Namespace('https://w3id.org/eudpp/textile-' + module + '#')
    for prop, predicate in SCOPES.get(module, {}).items():
        assert set(g.objects(ns[prop], predicate)) == {DPP.Product}, (path, prop)
        g.remove((ns[prop], predicate, DPP.Product))
        g.add((ns[prop], predicate, TXT.TextileProduct))
    if module == 'context':
        union = g.value(ns.hasContextObservation, RDFS.domain)
        assert set(g.objects(ns.observationOf, RDFS.range)) == {union}
        members = list(Collection(g, g.value(union, OWL.unionOf)))
        process = URIRef('https://w3id.org/eudpp/textile-process#TextileProcessExecution')
        assert members == [DPP.Product, process]
        cell = g.value(union, OWL.unionOf)
        g.remove((cell, RDF.first, DPP.Product))
        g.add((cell, RDF.first, TXT.TextileProduct))
    for prop, (old, new) in COMMENTS.get(module, {}).items():
        assert set(g.objects(ns[prop], RDFS.comment)) == {Literal(old, lang='en')}
        g.remove((ns[prop], RDFS.comment, Literal(old, lang='en')))
        g.add((ns[prop], RDFS.comment, Literal(new, lang='en')))
    if module in ('assessment', 'durability', 'indicator'):
        triple = (URIRef(str(ns)[:-1]), OWL.imports,
                  URIRef('https://w3id.org/eudpp/textile-core'))
        assert triple not in g, path
        g.add(triple)
    return g


def expected_example(raw):
    """Authorize only the explicit textile type and its namespace declaration."""
    assert raw.count(b'ex:product a dpp:Product .') == 1
    assert raw.count(b'@prefix txtass:') == 1
    return raw.replace(
        b'@prefix txtass:',
        b'@prefix txt: <https://w3id.org/eudpp/textile-core#> .\n@prefix txtass:'
    ).replace(b'ex:product a dpp:Product .', b'ex:product a txt:TextileProduct .')


def expected_bytes(raw, path):
    """Preserve byte guards, allowing only the literal Issue 26 edits."""
    if path == EXAMPLE:
        return expected_example(raw)
    module = path.removeprefix('ontology/textile-').removesuffix('.ttl')
    if module not in SCOPES and module != 'context':
        return raw
    prefix = {'assessment': 'txtass', 'durability': 'txtdur',
              'indicator': 'txtind', 'recyclability': 'txtrec', 'context': 'txtctx'}[module]
    for prop, predicate in SCOPES.get(module, {}).items():
        start = raw.index(f'{prefix}:{prop} a owl:ObjectProperty ;'.encode())
        end = raw.index(b'\n\n', start)
        block = raw[start:end]
        old = ('rdfs:' + ('domain' if predicate == RDFS.domain else 'range')
               + ' dpp:Product').encode()
        assert block.count(old) == 1, (path, prop)
        raw = raw[:start] + block.replace(old, old.replace(b'dpp:Product', b'txt:TextileProduct')) + raw[end:]
    if module == 'context':
        assert raw.count(b'rdf:first dpp:Product ;') == 1, path
        raw = raw.replace(b'rdf:first dpp:Product ;', b'rdf:first txt:TextileProduct ;')
        raw = b'@prefix txt: <https://w3id.org/eudpp/textile-core#> .\n' + raw
    for old, new in COMMENTS.get(module, {}).values():
        assert raw.count(old.encode()) == 1, path
        raw = raw.replace(old.encode(), new.encode())
    if module in ('assessment', 'durability', 'indicator'):
        assert raw.count(b'    owl:imports ') == 1, path
        raw = b'@prefix txt: <https://w3id.org/eudpp/textile-core#> .\n' + raw
        raw = raw.replace(b'    owl:imports ',
                          b'    owl:imports <https://w3id.org/eudpp/textile-core>,\n        ', 1)
    return raw
