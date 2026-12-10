"""Regression checks for Common documentation migration and Git attributes."""
from pathlib import Path
import subprocess
from rdflib import Graph, Namespace, URIRef, OWL, RDF
from rdflib.namespace import DCTERMS
from scripts import fix_widoco_common_provenance as fix

ROOT = Path(__file__).resolve().parents[1]


def test_common_replacement_provenance_is_not_a_prior_version():
    text = (ROOT/'docs/widoco/common/index-en.html').read_text(encoding='utf8')
    assert '<dt>Replaces ontology:</dt>' in text
    # Common's first public release has replacement provenance, not an
    # invented earlier Common release. Check both rendered and RDF provenance.
    canonical = Graph().parse(ROOT/'ontology/textile-common.ttl')
    common = URIRef('https://w3id.org/eudpp/textile-common')
    current = URIRef(str(common) + '/2.1.0')
    assert set(canonical.objects(common, OWL.versionIRI)) == {current}
    assert not list(canonical.objects(common, OWL.priorVersion))
    assert set(canonical.objects(common, DCTERMS.replaces)) == {URIRef(fix.OLD)}
    assert '<dt>Previous version:</dt>' not in text
    assert str(current) in text and fix.OLD in text
    provenance = Graph().parse(ROOT/'docs/widoco/common/provenance/provenance-en.ttl')
    prov = Namespace('http://www.w3.org/ns/prov#')
    assert set(provenance.subjects(RDF.type, prov.Entity)) == {current}
    assert not list(provenance.triples((None, prov.wasRevisionOf, None)))
    connector = (ROOT/'docs/widoco/connector/index-en.html').read_text(encoding='utf8')
    assert '<dt>Previous version:</dt>' in connector and fix.OLD in connector
    connector_provenance = Graph().parse(ROOT/'docs/widoco/connector/provenance/provenance-en.ttl')
    connector_current = URIRef('https://w3id.org/eudpp/textile-connector/2.1.0')
    assert set(connector_provenance.objects(connector_current, prov.wasRevisionOf)) == {URIRef(fix.OLD)}


def test_git_attributes_preserve_new_rdf_bytes():
    result = subprocess.check_output(['git', 'check-attr', 'text', '--',
        'ontology/textile-common.ttl', 'compat/textile-connector.ttl'], cwd=ROOT, text=True)
    assert result.count('text: unset') == 2
