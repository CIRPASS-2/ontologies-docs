"""Exact Issue 29 Example 02 correction after the approved cumulative baseline."""
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import XSD

from migration import issue28_process_types

BASELINE = 'c1ba7ea857ecc4e029573ef0687ef2095ee3664b'
EXAMPLE = 'examples/example-02-structure-v1.1.2.ttl'
EX = Namespace('https://example.org/eu-dpp-textile/')
CON = Namespace('https://w3id.org/eudpp/textile-connector#')
SUBJECT = EX['value-surface-density']
OLD = Literal('145', datatype=XSD.decimal)
NEW = Literal('0.145', datatype=XSD.decimal)
ANCHOR = (b'ex:value-surface-density\n'
          b'    a txtcon:QuantitativeValue ;\n'
          b'    txtcon:numericValue "145"^^xsd:decimal ;')


def expected_graph(base, path):
    if path != EXAMPLE:
        return base
    g = base + Graph()
    assert set(g.objects(SUBJECT, CON.numericValue)) == {OLD}, path
    g.remove((SUBJECT, CON.numericValue, OLD))
    g.add((SUBJECT, CON.numericValue, NEW))
    return g


def expected_bytes(raw, path):
    if path != EXAMPLE:
        return raw
    assert raw.count(ANCHOR) == 1, path
    return raw.replace(ANCHOR, ANCHOR.replace(b'"145"', b'"0.145"'))


def cumulative_bytes(raw, path):
    return expected_bytes(issue28_process_types.cumulative_bytes(raw, path), path)
