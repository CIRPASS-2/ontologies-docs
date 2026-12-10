"""Option B keeps current version identity separate from preserved history."""
import hashlib
from pathlib import Path
import json
from xml.etree import ElementTree as ET
import pytest
from rdflib import Graph, RDF, OWL, URIRef, Literal
from rdflib.namespace import DCTERMS, XSD
from migration.correct_version_identities import MODULES, PREDICATES, REVISION_DATE, project
from migration.update_creators import semantic_digest
from scripts import validate_public as v

ROOT=v.ROOT
REPORT=json.loads((ROOT/'migration/version-identity-results.json').read_text('utf8'))


@pytest.mark.parametrize('row',REPORT['modules'],ids=lambda row:row['file'])
def test_exact_header_revision_and_catalogue_identity(row):
    from migration.mat_alignment import restore_frozen_graph
    original_ontology=URIRef(row['ontology_iri'])
    current_file=('ontology/textile-common.ttl' if row['file']=='ontology/textile-connector.ttl' else row['file'])
    graph=Graph().parse(ROOT/current_file)
    ontology=URIRef('https://w3id.org/eudpp/'+Path(current_file).stem)
    assert set(graph.subjects(RDF.type,OWL.Ontology))=={ontology}
    assert set(graph.objects(ontology,OWL.versionIRI))=={URIRef(str(ontology)+'/2.1.0')}
    frozen=restore_frozen_graph(graph,current_file)
    assert semantic_digest(project(frozen,original_ontology))==row['non_metadata_graph_sha256']
    assert set(REPORT['allowed_predicates'])==set(map(str,PREDICATES))
    for field in ('added','removed'):
        for subject,predicate,_ in Graph().parse(data='\n'.join(row[field]),format='turtle'):
            assert subject==original_ontology and predicate in PREDICATES
    changed=row['file'].removeprefix('ontology/textile-').removesuffix('.ttl') in MODULES
    if changed:
        assert set(frozen.objects(original_ontology,DCTERMS.modified))=={Literal(REVISION_DATE,datatype=XSD.date)}
        old_catalog=ROOT/'migration/historical/1.1.2/catalog-v001.xml'
        old={entry.attrib['name']:entry.attrib['uri'] for entry in ET.parse(old_catalog).getroot()}
        rel=old[str(original_ontology)+'/1.1.2']
        expected=json.loads((old_catalog.parent.parent/'inventory.json').read_text('utf8'))['files'][rel]
        assert hashlib.sha256((old_catalog.parent/rel).read_bytes()).hexdigest()==expected
    else:
        assert not row['added'] and not row['removed']
    assert set(graph.objects(ontology,OWL.priorVersion))==(set() if current_file=='ontology/textile-common.ttl' else {URIRef(str(ontology)+'/2.0.0')})
    catalog={entry.attrib['name']:entry.attrib['uri'] for entry in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    assert catalog[str(ontology)+'/2.1.0']==current_file
    assert str(ontology)+'/2.0.0' not in catalog
    assert str(ontology)+'/dev/integration-2026-11.2' not in catalog
    assert catalog[str(ontology)]==current_file


def test_si_mireot_retains_unchanged_identity_and_bytes():
    path=ROOT/'mireot/si-textile-mireot.ttl';graph=Graph().parse(path)
    ontology=URIRef('https://w3id.org/eudpp/textile-si-mireot')
    assert set(graph.objects(ontology,OWL.versionIRI))=={URIRef(str(ontology)+'/1.1.2')}
    historical=ROOT/'migration/historical/1.1.2/mireot/si-textile-mireot.ttl'
    assert path.read_bytes()==historical.read_bytes()


def test_all_runtime_version_iris_have_unique_catalogue_targets():
    identities={};versions={}
    catalog={entry.attrib['name']:entry.attrib['uri'] for entry in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    for area in ('ontology','mireot'):
        for path in (ROOT/area).glob('*.ttl'):
            graph=Graph().parse(path);ontology=next(graph.subjects(RDF.type,OWL.Ontology))
            version=graph.value(ontology,OWL.versionIRI)
            assert ontology not in identities and version not in versions
            identities[ontology]=path;versions[version]=path
            if path.name!='si-textile-mireot.ttl':
                current=area=='ontology' or path.name=='dpp-textile-mireot.ttl'
                assert str(version)==str(ontology)+('/2.1.0' if current else '/2.0.0')
                assert catalog[str(version)]==path.relative_to(ROOT).as_posix()
    assert len(identities)==len(versions)==20


def test_dpp_mireot_identity_is_distinct_from_the_historical_2_0_0_extract():
    import subprocess
    from rdflib.compare import graph_diff, to_isomorphic
    from scripts import release_metadata as release
    from migration.integration_contract import BASELINE
    ontology=URIRef(release.DPP_IRI)
    current_raw=(ROOT/release.DPP_PATH).read_bytes()
    historical_raw=subprocess.check_output(['git','show',BASELINE+':'+release.DPP_PATH],cwd=ROOT)
    current=Graph().parse(data=current_raw.decode('utf8'),format='turtle')
    historical=Graph().parse(data=historical_raw.decode('utf8'),format='turtle')
    assert len(current)==103 and len(historical)==96
    assert set(historical.objects(ontology,OWL.versionIRI))=={URIRef(release.DPP_IRI+'/2.0.0')}
    assert set(current.objects(ontology,OWL.versionIRI))=={URIRef(release.DPP_IRI+'/2.1.0')}
    assert set(current.objects(ontology,OWL.versionInfo))=={Literal('Version 2.1.0')}
    assert set(current.objects(ontology,DCTERMS.modified))=={Literal(release.DPP_DATE,datatype=XSD.date)}
    _,added,removed=graph_diff(to_isomorphic(current),to_isomorphic(historical))
    header={DCTERMS.modified,OWL.versionIRI,OWL.versionInfo}
    assert {p for s,p,_ in removed}==header and all(s==ontology for s,_,_ in removed) and len(removed)==3
    commodity=URIRef('https://w3id.org/eudpp#commodityCode')
    assert {t for t in added if t[0]!=ontology}=={t for t in current if t[0]==commodity}
    assert len(added)==3+7 and {p for s,p,_ in added if s==ontology}==header
    assert set(current.objects(ontology,OWL.imports))==set(historical.objects(ontology,OWL.imports))
    catalog={entry.attrib['name']:entry.attrib['uri'] for entry in ET.parse(ROOT/'catalog-v001.xml').getroot()}
    assert catalog[release.DPP_IRI]==catalog[release.DPP_IRI+'/2.1.0']==release.DPP_PATH
    assert release.DPP_IRI+'/2.0.0' not in catalog


def test_dpp_identity_transition_rejects_unapproved_headers():
    from scripts import release_metadata as release
    current=(ROOT/release.DPP_PATH).read_bytes()
    with pytest.raises(ValueError,match='DPP MIREOT header precondition'):
        release.expected_dpp_bytes(current)
    original=release.baseline_bytes(release.DPP_PATH)
    changed=original.replace(b'owl:versionInfo "Version 2.0.0 candidate"',b'owl:versionInfo "Version 2.0.1"')
    with pytest.raises(ValueError,match='DPP MIREOT header precondition'):
        release.expected_dpp_bytes(changed)
    graph=Graph().parse(data=original.decode('utf8'),format='turtle')
    graph.add((URIRef(release.DPP_IRI),OWL.versionIRI,URIRef(release.DPP_IRI+'/2.2.0')))
    with pytest.raises(ValueError,match='DPP MIREOT header precondition'):
        release.expected_dpp_graph(graph)
    with pytest.raises(ValueError,match='DPP catalogue route precondition'):
        release.expected_dpp_catalogue((ROOT/'catalog-v001.xml').read_bytes())
