"""Example 02: 145 g/m² expressed as a decimal value in structured kg/m²."""
from decimal import Decimal
from pathlib import Path
import subprocess

from rdflib import Graph, Literal, Namespace, RDF
from rdflib.compare import isomorphic
from rdflib.namespace import XSD

from migration import issue29_fabric_mass as delta

ROOT = Path(__file__).resolve().parents[1]
SI = Namespace('https://si-digital-framework.org/SI#')
UNITS = Namespace('https://si-digital-framework.org/SI/units/')
STR = Namespace('https://w3id.org/eudpp/textile-structure#')


def test_example02_surface_density_is_145_grams_per_square_metre_in_kilograms():
    raw = (ROOT/delta.EXAMPLE).read_bytes()
    old_raw = subprocess.check_output(
        ['git', 'show', delta.BASELINE + ':' + delta.EXAMPLE], cwd=ROOT)
    g = Graph().parse(data=raw.decode(), format='turtle')
    old = Graph().parse(data=old_raw.decode(), format='turtle')
    value = delta.SUBJECT
    assert (delta.EX['fabric-surface-density-001'], STR.hasCharacteristicValue, value) in g
    assert set(g.objects(value, delta.CON.numericValue)) == {
        Literal('0.145', datatype=XSD.decimal)}
    assert Decimal(str(g.value(value, delta.CON.numericValue))) * 1000 == Decimal('145')
    unit = g.value(value, delta.CON.hasMeasurementUnit)
    assert (unit, RDF.type, SI.UnitProduct) in g
    assert set(g.objects(unit, SI.hasLeftUnitTerm)) == {UNITS.kilogram}
    power = g.value(unit, SI.hasRightUnitTerm)
    assert (power, RDF.type, SI.UnitPower) in g
    assert set(g.objects(power, SI.hasUnitBase)) == {UNITS.metre}
    assert set(g.objects(power, SI.hasNumericExponent)) == {Literal('-2', datatype=XSD.short)}
    # Protect the complete unit subgraph, datatype and every other RDF fact/byte.
    assert isomorphic(g, delta.expected_graph(old, delta.EXAMPLE))
    assert raw == delta.expected_bytes(old_raw, delta.EXAMPLE)
