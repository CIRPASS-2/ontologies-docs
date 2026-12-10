"""Phase 4 source-pinned cumulative graph authorization."""
from pathlib import Path
from functools import lru_cache
import hashlib
import subprocess
import io
import tarfile
from xml.etree import ElementTree as ET
from rdflib import Graph, BNode, URIRef, Literal, RDF, RDFS, OWL
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SH, XSD
from rdflib.collection import Collection
from migration import integration_contract as p1
from migration import public_records as records
from scripts import release_metadata as release
from migration import phase3_preflight as p3
from migration import issue26_scope as issue26
from migration import issue27_disjointness as issue27
from migration import issue28_process_types as issue28

ROOT=Path(__file__).resolve().parents[1]
BASE='ce6d4a9b74c0abb70d86e93a3d2cce22f140a0d2'
SOURCE='ca4b58bb96bfa9e1854fc6d246f2ccd908c4f143'
OLD='integration-2026-11.2'
VERSION='integration-2026-11.3'
ASSESS='ontology/textile-assessment.ttl'
SHAPES='shacl/textile-quantitative-shapes.ttl'
PROFILE='shacl/profiles/textile-assessed-aspect-targets.ttl'
SOURCE_HASHES={ASSESS:'fb6612d8feb3f73aa1a0642edbdbf02a72919b8f6f8a7bc6b4670f78902093bd',SHAPES:'7cf7c333c2b64185d3220490588a3ea4bece7fc383889ec4aad757597214c284',PROFILE:'549efab46741c5288c4167d455f1dd4eb62ea2eae615c96a25fb9b9fd9924e4c'}
ASS=URIRef('https://w3id.org/eudpp/textile-assessment')
PREFIX=str(ASS)+'#'
PROPERTIES=('resultForAssessedAspect','isRepresentedByProductEvent','hasParameterConcept','awardedScoreValue','hasAssessmentOutcome')
SETTING=URIRef('https://w3id.org/eudpp/textile-shacl#MeasurementParameterSettingShape')
AWARD=URIRef('https://w3id.org/eudpp/textile-shacl#AwardedScoreValueShape')
EVENT=URIRef('https://w3id.org/eudpp/textile-event-mireot')

# This authorization is independent of the candidate manifest and checksums.
UNCHANGED_SHACL = (
    'shacl/textile-soc-shapes.ttl',
    'shacl/profiles/textile-soc-complete-report.ttl',
)
REC_SHAPES = 'shacl/textile-recyclability-shapes.ttl'
APPROVED_SHACL = frozenset((SHAPES, PROFILE, REC_SHAPES, *UNCHANGED_SHACL))
ISSUE20_RECORDS = (
    *(f'docs/decisions/TXT-DEC-{n:03}.md' for n in range(11, 16)),
    *(f'docs/ISSUE20_POINT{n}_IMPLEMENTATION.md' for n in range(1, 7)),
    'examples/example-12-assessed-aspects-v2.1.0-dev.ttl',
    'examples/example-13-assessment-product-event-v2.1.0-dev.ttl',
    'examples/example-14-parameter-values-v2.1.0-dev.ttl',
    'examples/example-15-awarded-points-v2.1.0-dev.ttl',
    'examples/example-16-assessment-outcomes-v2.1.0-dev.ttl',
    'examples/example-17-assessment-times-v2.1.0-dev.ttl',
)

def blob(commit,path):
    if commit == SOURCE:
        return records.source_blob(commit, path, ROOT)
    return subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT)

def source_graph(path):
    raw=blob(SOURCE,path)
    p1.require(hashlib.sha256(raw).hexdigest()==SOURCE_HASHES[path],'Issue 20 source bytes changed: '+path)
    return p1.parse_turtle(raw.decode('utf8'),path)

def old_graph(path):
    return p1.parse_turtle(blob(BASE,path).decode('utf8'),path)

def subgraph(graph,subject):
    """Copy all subject triples and recursively include anonymous structures."""
    result=Graph(); pending=[subject]; seen=set()
    while pending:
        item=pending.pop()
        if item in seen: continue
        seen.add(item)
        for triple in graph.triples((item,None,None)):
            result.add(triple)
            if isinstance(triple[2],BNode): pending.append(triple[2])
    return result

def replace(g,s,p,old,new):
    p1.require((s,p,old) in g,'Transition precondition failed: '+str(s)+' '+str(p))
    g.remove((s,p,old));g.add((s,p,new))

def version(g,iri):
    for predicate in (OWL.versionIRI,OWL.versionInfo):
        values=list(g.objects(iri,predicate));p1.require(len(values)==1,'Version header cardinality')
        old=values[0]
        new=URIRef(str(old).replace(OLD,VERSION)) if isinstance(old,URIRef) else Literal(str(old).replace(OLD,VERSION),lang=old.language,datatype=old.datatype)
        p1.require(new!=old,'Version identity precondition')
        replace(g,iri,predicate,old,new)
    prior=list(g.objects(iri,OWL.priorVersion))
    p1.require(len(prior)<=1,'Version predecessor cardinality')
    if prior:g.remove((iri,OWL.priorVersion,prior[0]))
    g.add((iri,OWL.priorVersion,URIRef(str(iri)+'/dev/'+OLD)))
    for old in list(g.objects(iri,DCTERMS.bibliographicCitation)):
        p1.require(OLD in str(old),'Version citation precondition')
        replace(g,iri,DCTERMS.bibliographicCitation,old,Literal(str(old).replace(OLD,VERSION),lang=old.language))

@lru_cache(maxsize=1)
def expected_graphs():
    old=p3.expected_graphs()
    for path,expected in old.items():
        p1.require(isomorphic(expected,old_graph(path)),'Committed Phase 3 graph mismatch: '+path)
    result={}
    for path in old:
        g=old_graph(path); iri=URIRef('https://w3id.org/eudpp/'+Path(path).stem)
        version(g,iri);result[path]=g
    g=result[ASSESS]; src=source_graph(ASSESS)
    for local in PROPERTIES:
        subject=URIRef(PREFIX+local)
        p1.require(not list(g.triples((subject,None,None))),'Property already present: '+local)
        g+=subgraph(src,subject)
    execution=URIRef(PREFIX+'AssessmentExecution')
    for pred in (RDFS.comment,RDFS.seeAlso):
        for obj in src.objects(execution,pred):
            if pred==RDFS.seeAlso or str(obj).startswith('Execution timing may be stated directly'):
                g.add((execution,pred,obj))
    old_comment=Literal('Quantitative results, parameter settings and thresholds use txtcon:QuantitativeValue and SI Digital Framework units through the Textile Common pattern.',lang='en')
    new_comment=Literal('Quantitative results, quantitative parameter settings and thresholds use txtcon:QuantitativeValue and SI Digital Framework units through the Textile Common pattern; categorical parameter settings use SKOS concepts.',lang='en')
    replace(g,ASS,RDFS.comment,old_comment,new_comment)
    replace(g,ASS,DCTERMS.modified,Literal('2026-10-27',datatype=XSD.date),Literal('2026-11-16',datatype=XSD.date))
    p1.require((ASS,OWL.imports,URIRef('https://w3id.org/eudpp/textile-common')) in g and (ASS,OWL.imports,EVENT) not in g,'Assessment import reconciliation precondition')
    g.add((ASS,OWL.imports,EVENT))
    return result

def expected_shapes():
    g=old_graph(SHAPES); source=source_graph(SHAPES)
    before=subgraph(g,SETTING)
    for triple in before:g.remove(triple)
    g+=subgraph(source,SETTING);g+=subgraph(source,AWARD)
    iri=URIRef('https://w3id.org/eudpp/textile-shacl/quantitative')
    replace(g,iri,OWL.versionIRI,URIRef(str(iri)+'/dev/'+OLD),URIRef(str(iri)+'/dev/'+VERSION))
    replace(g,iri,OWL.priorVersion,URIRef(str(iri)+'/2.0.0'),URIRef(str(iri)+'/dev/'+OLD))
    g.add((URIRef('https://w3id.org/eudpp/textile-shacl#PositiveValueShape'), SH.targetObjectsOf, URIRef('https://w3id.org/eudpp/textile-recyclability#hasReferenceMaterialMassValue')))
    return g

def expected_catalogue():
    original=blob(BASE,'catalog-v001.xml').replace(('/dev/'+OLD).encode(),('/dev/'+VERSION).encode())
    anchor=b'  <uri name="https://w3id.org/eudpp/MAT"'
    routes=(b'  <uri name="https://w3id.org/eudpp/LCA" uri="dependencies/current-core/lca.owl" />\n'
            b'  <uri name="https://w3id.org/eudpp/LCA/3.1" uri="dependencies/current-core/lca.owl" />\n')
    p1.require(original.count(anchor)==1,'Unexpected catalogue anchor')
    return original.replace(anchor,routes+anchor,1)

@lru_cache(maxsize=1)
def verify_phase3_snapshot():
    checks=blob(BASE,'SHA256SUMS').decode('utf8').splitlines()
    entries=dict(line.split('  ',1)[::-1] for line in checks)
    p1.require(len(entries)==869,'Phase 3 checksum inventory changed')
    raw=subprocess.check_output(['git','archive','--format=tar',BASE],cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as tar:
        members={m.name:m for m in tar if m.isfile() and m.name in entries}
        p1.require(set(members)==set(entries),'Phase 3 archive inventory mismatch')
        data={name:tar.extractfile(member).read() for name,member in members.items()}
    for name,digest in entries.items():
        p1.require(hashlib.sha256(data[name]).hexdigest()==digest,'Phase 3 checksum mismatch: '+name)
    catalog=ET.fromstring(data['catalog-v001.xml'])
    routes={x.attrib['name']:x.attrib['uri'] for x in catalog}
    queue=['https://w3id.org/eudpp/textile-ontology/dev/'+OLD];seen=set()
    while queue:
        iri=queue.pop();p1.require(iri in routes,'Unmapped Phase 3 import: '+iri)
        path=routes[iri];p1.require(path in data,'Missing Phase 3 closure member: '+path)
        if path in seen:continue
        seen.add(path)
        graph=Graph().parse(data=data[path].decode('utf8'),format='xml' if path.endswith('.owl') else 'turtle')
        queue.extend(map(str,graph.objects(None,OWL.imports)))
    p1.require(len(seen)==20,'Phase 3 closure changed')
    return len(entries),len(seen)

def restore_phase3(graph,path):
    expected=expected_graphs()
    p1.require(path in expected, 'Unauthorized Phase 4 graph: '+path)
    target=expected[path]
    if path == 'ontology/textile-recyclability.ttl':
        target=issue13_expected_graph(target)
    if path == 'ontology/textile-process.ttl':
        target=issue17_expected_graph(issue14_expected_graph(target))
    if path == 'ontology/textile-core.ttl':
        target=issue15_expected_graph(target)
    target=issue28.expected_graph(issue27.expected_graph(issue26.expected_graph(target,path),path),path)
    if (ROOT/'VERSION').read_text('utf8').strip() == release.VERSION:
        target = release.expected_graph(target, path)
    p1.require(isomorphic(graph,target),'Unauthorized Phase 4 graph: '+path)
    return old_graph(path)

def issue13_expected_graph(base):
    """Apply the owner-approved issue 13 delta to the Phase 4 expectation."""
    g = base + Graph()
    ns = 'https://w3id.org/eudpp/textile-recyclability#'
    note = URIRef('https://w3id.org/eudpp/textile-connector#modellingNote')
    declaration = URIRef(ns + 'hasRecycledContentDeclaration')
    product = URIRef('https://w3id.org/eudpp#Product')
    material = URIRef('https://w3id.org/eudpp#MaterialOfComposition')
    p1.require((declaration, RDFS.domain, product) in g, 'Issue 13 domain precondition')
    g.remove((declaration, RDFS.domain, product))
    union, members = BNode(), BNode()
    g.add((declaration, RDFS.domain, union)); g.add((union, RDF.type, OWL.Class))
    g.add((union, OWL.unionOf, members)); Collection(g, members, [product, material])
    comments = {
      'hasRecycledContentDeclaration': ('Relates a product to a recycled-content declaration.', 'Relates a product or a material constituent to a recycled-content declaration concerning that subject.'),
      'hasRecycledContentMassFractionValue': ('Relates a recycled-content declaration to a quantitative mass fraction expressed using the shared textile value pattern.', 'Relates a recycled-content declaration to the recycled mass fraction relative to the declared product or material constituent reference mass, according to the applicable methodology, using the shared textile value pattern.'),
      'hasRecycledMaterialMassValue': ('Relates a recycled-content declaration to the absolute mass of recycled material included in the product.', 'Relates a recycled-content declaration to the absolute mass of recycled material included in the declared product or material constituent, according to the applicable methodology.'),
      'preConsumerRecycledContent': ('Recycled material recovered from waste generated before a product reaches the consumer.', 'Recycled material originating from pre-consumer textile waste generated at the retailer stage by discarding unsold textile products, as distinguished from industrial production waste in the JRC textile terminology.'),
    }
    for term, (old, new) in comments.items():
        replace(g, URIRef(ns + term), RDFS.comment, Literal(old, lang='en'), Literal(new, lang='en'))
    notes = {
      'preConsumerRecycledContent': 'This source category uses the JRC textile waste terminology; it must not be equated automatically with pre-consumer terminology in other methodologies. It identifies recycled-input origin, whereas the textile waste source scheme identifies the stage at which waste is generated.',
    }
    material_property = URIRef(ns + 'hasReferenceMaterialMassValue')
    p1.require(not list(g.triples((material_property, None, None))), 'Issue 13 material property precondition')
    for predicate, value in (
        (RDF.type, OWL.ObjectProperty),
        (RDFS.label, Literal('has reference material mass value', lang='en')),
        (DCTERMS.source, URIRef('https://w3id.org/eudpp/textile-ontology')),
        (RDFS.comment, Literal('Relates a recycled-content declaration to the reference mass of the material constituent to which the declaration applies, according to the applicable methodology.', lang='en')),
        (RDFS.domain, URIRef(ns + 'RecycledContentDeclaration')),
        (RDFS.isDefinedBy, URIRef('https://w3id.org/eudpp/textile-recyclability')),
        (RDFS.range, URIRef('https://w3id.org/eudpp/textile-connector#QuantitativeValue')),
        (URIRef('https://w3id.org/eudpp/textile-connector#sourceLocator'), Literal('Issue 13, project-approved material-level declaration extension.', lang='en')),
        (URIRef('https://w3id.org/eudpp/textile-connector#sourceType'), URIRef('https://w3id.org/eudpp/textile-connector#projectDecision')),
    ):
        g.add((material_property, predicate, value))
    for term, value in notes.items():
        triple = (URIRef(ns + term), note, Literal(value, lang='en'))
        p1.require(triple not in g, 'Issue 13 note precondition')
        g.add(triple)
    return g


def issue14_expected_graph(base):
    """Apply the owner-approved issue 14 process changes to Phase 4."""
    g = base + Graph()
    ns = 'https://w3id.org/eudpp/textile-process#'
    common = 'https://w3id.org/eudpp/textile-connector#'
    reuse = URIRef(ns + 'ReuseProcess')
    note = URIRef(common + 'modellingNote')
    directive = URIRef('https://eur-lex.europa.eu/eli/dir/2008/98/oj')
    replace(g, reuse, RDFS.comment,
        Literal('End-of-life or post-use process enabling a textile product to be used again without major material transformation.', lang='en'),
        Literal('Process in which a textile product or component that is not waste is used again for the same purpose for which it was conceived.', lang='en'))
    g.add((reuse, DCTERMS.references, directive))
    g.add((reuse, DCTERMS.bibliographicCitation, Literal('Directive 2008/98/EC, Article 3(13), definition of reuse.', lang='en')))
    g.add((reuse, note, Literal('The legal definition follows Directive 2008/98/EC Article 3(13); the cited JRC Preparatory Study supplies textile-domain context. This local adaptation may affect interpretation of existing instances; no instances are automatically reclassified.', lang='en')))
    prep = URIRef(ns + 'PreparingForReuseProcess')
    p1.require(not list(g.triples((prep, None, None))), 'Issue 14 class precondition')
    for predicate, value in (
        (RDF.type, OWL.Class),
        (RDFS.label, Literal('Preparing for reuse process', lang='en')),
        (DCTERMS.source, URIRef('https://susproc.jrc.ec.europa.eu/product-bureau/sites/default/files/2025-12/Textile-Prep-Study_3rd-Milestone_20251212.pdf')),
        (DCTERMS.source, URIRef('https://w3id.org/eudpp/textile-ontology')),
        (DCTERMS.references, directive),
        (RDFS.comment, Literal('Recovery process consisting of checking, cleaning or repairing a textile product or component that has become waste so that it can be reused without any other pre-processing.', lang='en')),
        (RDFS.isDefinedBy, URIRef('https://w3id.org/eudpp/textile-process')),
        (RDFS.subClassOf, URIRef(ns + 'EndOfLifeProcess')),
        (note, Literal('Directive 2008/98/EC Article 3(16) supplies the legal distinction. The JRC discusses preparing for reuse as a textile waste-management pathway. Representing it as a dedicated Textile process class is a project modelling decision, not an enacted ESPR DPP requirement.', lang='en')),
        (URIRef(common + 'sourceLocator'), Literal('JRC Preparatory Study, Section 9.2.6.1, printed page 145, lines 4049-4053.', lang='en')),
        (URIRef(common + 'sourceType'), URIRef(common + 'projectDecision')),
    ):
        g.add((prep, predicate, value))
    return g


def issue15_expected_graph(base):
    """Apply only the four approved study-scope comment replacements."""
    g = base + Graph()
    ns = "https://w3id.org/eudpp/textile-core#"
    changes = {'ReusableTextileAbsorbentHygieneProduct': ('Reusable textile absorbent hygiene product considered a technical textile and excluded from scope.', 'Reusable textile absorbent hygiene product considered a technical textile and excluded from the JRC Textile Preparatory Study scope.'), 'TextileCleaningProduct': ('Textile cleaning product considered a technical textile and excluded from scope because its function differs from apparel.', 'Textile cleaning product considered a technical textile and excluded from the JRC Textile Preparatory Study scope because its function differs from apparel.'), 'defaultStudyScopeStatus': ('Annotation property used on product-type classes to document their default status with respect to a study or regulatory modelling scope.', 'Annotation property used on product-type classes to document their default status with respect to the JRC Textile Preparatory Study scope; it does not determine the legal DPP scope of an individual product.'), 'StudyScopeStatusConcept': ('SKOS concept used to indicate whether a textile product type is included in, excluded from, or otherwise qualified with respect to a study or regulatory modelling scope.', 'SKOS concept used to indicate whether a textile product type is included in or excluded from the JRC Textile Preparatory Study scope; it does not establish legal DPP scope.')}
    for term, (old, new) in changes.items():
        replace(g, URIRef(ns + term), RDFS.comment, Literal(old, lang="en"), Literal(new, lang="en"))
    return g


def issue17_expected_graph(base):
    """Add only the approved issue 17 care-symbol resources."""
    delta = Graph().parse(data='@prefix dcterms: <http://purl.org/dc/terms/> .\n@prefix owl: <http://www.w3.org/2002/07/owl#> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n@prefix txtprc: <https://w3id.org/eudpp/textile-process#> .\n@prefix txtcon: <https://w3id.org/eudpp/textile-connector#> .\ntxtprc:CareSymbolConcept a owl:Class ;\n    rdfs:label "Care symbol concept"@en ;\n    dcterms:source <https://w3id.org/eudpp/textile-ontology> ;\n    dcterms:references <https://www.iso.org/standard/74401.html> ;\n    rdfs:comment "Controlled concept representing a textile care-labelling symbol for a prescribed care treatment or condition, rather than a care method or executed operation."@en ;\n    rdfs:isDefinedBy <https://w3id.org/eudpp/textile-process> ;\n    rdfs:subClassOf skos:Concept ;\n    txtcon:sourceLocator "Issue 17; ISO 3758:2023, care labelling code."@en ;\n    txtcon:sourceType txtcon:projectDecision .\n\ntxtprc:hasCareSymbol a owl:ObjectProperty ;\n    rdfs:label "has care symbol"@en ;\n    dcterms:source <https://w3id.org/eudpp/textile-ontology> ;\n    rdfs:comment "Relates a textile care instruction to a care symbol concept representing one of its prescribed treatments or conditions."@en ;\n    rdfs:domain txtprc:TextileCareInstruction ;\n    rdfs:range txtprc:CareSymbolConcept ;\n    rdfs:isDefinedBy <https://w3id.org/eudpp/textile-process> ;\n    txtcon:sourceLocator "Issue 17, instruction-to-symbol modelling extension."@en ;\n    txtcon:sourceType txtcon:projectDecision .\n\ntxtprc:CareSymbolScheme a skos:ConceptScheme ;\n    rdfs:label "Care symbol scheme"@en ;\n    skos:prefLabel "Care symbol scheme"@en ;\n    dcterms:source <https://w3id.org/eudpp/textile-ontology> ;\n    dcterms:references <https://www.iso.org/standard/74401.html> ;\n    rdfs:comment "Pilot controlled vocabulary of selected care-symbol concepts informed by ISO 3758:2023; it does not cover the complete standard."@en ;\n    rdfs:isDefinedBy <https://w3id.org/eudpp/textile-process> ;\n    skos:hasTopConcept txtprc:normalWashMaximum70C, txtprc:flatDripDrying ;\n    txtcon:sourceLocator "Issue 17; ISO 3758:2023, care labelling code."@en ;\n    txtcon:sourceType txtcon:projectDecision .\n\ntxtprc:normalWashMaximum70C a skos:Concept, txtprc:CareSymbolConcept ;\n    rdfs:label "Normal wash at maximum 70 degrees Celsius"@en ;\n    skos:prefLabel "Normal wash at maximum 70 degrees Celsius"@en ;\n    dcterms:source <https://w3id.org/eudpp/textile-ontology> ;\n    dcterms:references <https://www.iso.org/obp/ui?_escaped_fragment_=iso%3Agrs%3A7000%3A3096>, <https://www.iso.org/standard/74401.html> ;\n    rdfs:comment "Care-symbol concept representing a normal washing treatment with a maximum temperature of 70 degrees Celsius; informed by ISO 7000 registration 3096."@en ;\n    rdfs:isDefinedBy <https://w3id.org/eudpp/textile-process> ;\n    skos:inScheme txtprc:CareSymbolScheme ;\n    skos:topConceptOf txtprc:CareSymbolScheme ;\n    txtcon:sourceLocator "Issue 17; ISO 7000 registration 3096, registered 2011-10-16; ISO 3758:2023."@en ;\n    txtcon:sourceType txtcon:projectDecision .\n\ntxtprc:flatDripDrying a skos:Concept, txtprc:CareSymbolConcept ;\n    rdfs:label "Flat drip drying"@en ;\n    skos:prefLabel "Flat drip drying"@en ;\n    dcterms:source <https://w3id.org/eudpp/textile-ontology> ;\n    dcterms:references <https://www.iso.org/obp/ui?_escaped_fragment_=iso%3Agrs%3A7000%3A3101>, <https://www.iso.org/standard/74401.html> ;\n    rdfs:comment "Care-symbol concept representing flat drip drying in a natural drying process; informed by ISO 7000 registration 3101."@en ;\n    rdfs:isDefinedBy <https://w3id.org/eudpp/textile-process> ;\n    skos:inScheme txtprc:CareSymbolScheme ;\n    skos:topConceptOf txtprc:CareSymbolScheme ;\n    txtcon:sourceLocator "Issue 17; ISO 7000 registration 3101, registered 2011-10-16; ISO 3758:2023."@en ;\n    txtcon:sourceType txtcon:projectDecision .\n\n', format="turtle")
    g = base + Graph()
    for triple in delta:
        p1.require(triple not in g, "Issue 17 precondition")
        g.add(triple)
    return g


def validate():
    if not __debug__:raise p1.ContractError('Optimized Python disables required assertions')
    from scripts import generate_common_connector as compat
    from scripts.validate_public import catalogue_import_closure, package_files
    p3.verify_issue16_source();p3.verify_phase2b_commit();phase3_checksums,phase3_closure=verify_phase3_snapshot()
    releasing = (ROOT/'VERSION').read_text('utf8').strip() == release.VERSION
    current_version = release.VERSION if releasing else VERSION
    p1.require((ROOT/'VERSION').read_bytes()==(current_version+'\n').encode(),'Package version changed')
    catalogue = release.expected_catalogue(expected_catalogue()) if releasing else expected_catalogue()
    p1.require((ROOT/'catalog-v001.xml').read_bytes()==catalogue,'Catalogue transition mismatch')
    expected=expected_graphs()
    p1.require({p.relative_to(ROOT).as_posix() for p in (ROOT/'ontology').glob('textile-*.ttl')}==set(expected),'Canonical document inventory changed')
    for path,g in expected.items():
        if path == 'ontology/textile-recyclability.ttl':
            g = issue13_expected_graph(g)
        if path == 'ontology/textile-process.ttl':
            g = issue17_expected_graph(issue14_expected_graph(g))
        if path == 'ontology/textile-core.ttl':
            g = issue15_expected_graph(g)
        g=issue28.expected_graph(issue27.expected_graph(issue26.expected_graph(g,path),path),path)
        if releasing:
            g = release.expected_graph(g, path)
        actual=p1.parse_turtle((ROOT/path).read_text(encoding='utf8'),path)
        p1.require(isomorphic(actual,g),'Unauthorized canonical RDF difference (Phase 4): '+path)
    actual_shacl={path.relative_to(ROOT).as_posix()
                  for path in (ROOT/'shacl').rglob('*.ttl') if path.is_file()}
    p1.require(actual_shacl==APPROVED_SHACL,
               'Unauthorized SHACL document inventory: '+repr(sorted(actual_shacl ^ APPROVED_SHACL)))
    p1.require(hashlib.sha256((ROOT/REC_SHAPES).read_bytes()).hexdigest() == 'ef0e012ed597614185b0b60a74f67b020214dc656d4ed8a0e33c811aaef4b49c', 'Unauthorized recyclability SHACL bytes')
    for path in UNCHANGED_SHACL:
        p1.require((ROOT/path).read_bytes()==blob(BASE,path),
                   'Protected SHACL bytes changed: '+path)
    for path in ISSUE20_RECORDS:
        expected_record=blob(SOURCE,path)
        if path==issue26.EXAMPLE:expected_record=issue26.expected_example(expected_record)
        p1.require(records.current_record_matches(path, expected_record, ROOT),
                   'Approved issue 20 source record changed: '+path)
    records.verify_transition(ROOT)
    actual=p1.parse_turtle((ROOT/SHAPES).read_text(encoding='utf8'),SHAPES)
    p1.require(isomorphic(actual,expected_shapes()),'Unauthorized quantitative SHACL graph')
    source_graph(PROFILE)
    p1.require((ROOT/PROFILE).read_bytes()==blob(SOURCE,PROFILE),'Optional profile changed')
    public_script='scripts/validate_public.py'
    expected_loader=blob(BASE,public_script).replace(('/dev/'+OLD).encode(),('/dev/'+VERSION).encode())
    old_note = b"   else: state='PARTIAL';notes.append('Historical modelling or domain-motivation reference remains in the ontology; no independently identified external source relationship is inferred.')"
    new_note = b"   elif iri in {'https://w3id.org/eudpp/textile-process#'+name for name in ('CareSymbolConcept','CareSymbolScheme','hasCareSymbol','normalWashMaximum70C','flatDripDrying')}:\n    state='PARTIAL';notes.append('Issue 17 project modelling decision; ISO references are retained in ontology annotations and are not projected as external source evidence.')\n   else: state='PARTIAL';notes.append('Historical modelling or domain-motivation reference remains in the ontology; no independently identified external source relationship is inferred.')"
    p1.require(expected_loader.count(old_note) == 1, 'Issue 17 traceability generator precondition')
    expected_loader = expected_loader.replace(old_note, new_note)
    if releasing:
        expected_loader = release.expected_public_loader(expected_loader)
    p1.require((ROOT/public_script).read_bytes()==expected_loader,'Public profile selection changed')
    common=p1.parse_turtle((ROOT/p3.COMMON_PATH).read_text(encoding='utf8'),p3.COMMON_PATH)
    connector=p1.parse_turtle((ROOT/'compat/textile-connector.ttl').read_text(encoding='utf8'),'compat/textile-connector.ttl')
    p1.require((ROOT/'compat/textile-connector.ttl').read_text(encoding='utf8')==compat.render(common),'Connector generation mismatch')
    terms,triples=compat.verify(common,connector)
    prior=URIRef(str(compat.CONNECTOR)+'/dev/'+OLD)
    expected_prior = URIRef(str(compat.CONNECTOR)+'/2.0.0') if releasing else prior
    p1.require(set(connector.objects(compat.CONNECTOR,OWL.priorVersion))=={expected_prior},'Connector predecessor mismatch')
    # Restore the independently authorized .2 header for its existing strict
    # 14-triple verifier; no expectation is obtained from the generator.
    restored=(release.restore_graph(connector, 'compat/textile-connector.ttl') if releasing else connector)+Graph()
    subject=compat.CONNECTOR
    for pred,new,old in ((OWL.versionIRI,URIRef(str(subject)+'/dev/'+VERSION),URIRef(str(subject)+'/dev/'+OLD)),
                         (OWL.versionInfo,Literal('Version '+VERSION),Literal('Version '+OLD)),
                         (OWL.priorVersion,prior,URIRef(str(subject)+'/dev/integration-2026-11.1'))):
        replace(restored,subject,pred,new,old)
    p3.verify_connector_header(restored)
    protected=['dependencies','mireot','migration/core-sources','migration/historical']
    names=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE,'--',*protected],cwd=ROOT,text=True).splitlines()
    package=set(package_files(ROOT));names=[name for name in names if name in package]
    expected_names=set(subprocess.check_output(['git','ls-tree','-r','--name-only',BASE,'--',*protected],cwd=ROOT,text=True).splitlines())
    expected_names={name for name in expected_names if '/graphwise-ontology/' not in name}
    actual_names={name for name in package if any(name==area or name.startswith(area+'/') for area in protected)}
    lca='dependencies/current-core/lca.owl'
    lca_hash='39a523d6ef6202a1247359a4cf4c151e4b0aee42046c1b5c3b6bcef7a2b3c71b'
    p1.require(actual_names==expected_names | {lca},'Protected source inventory changed')
    p1.require(hashlib.sha256((ROOT/lca).read_bytes()).hexdigest()==lca_hash,'LCA source bytes changed')
    sums='dependencies/current-core/SHA256SUMS'
    base_lines=blob(BASE,sums).decode('utf8').splitlines()
    expected_sums=sorted(base_lines+[lca_hash+'  lca.owl'],key=lambda line:line.split('  ',1)[1])
    for name in names:
        expected_bytes=('\n'.join(expected_sums)+'\n').encode() if name==sums else blob(BASE,name)
        if name == 'mireot/dpp-textile-mireot.ttl':
            old = p1.parse_turtle(expected_bytes.decode('utf8'), name)
            source = Graph().parse(ROOT/'dependencies/current-core/p_dpp.owl')
            prop = URIRef('https://w3id.org/eudpp#commodityCode')
            source_triples = set(source.triples((prop, None, None)))
            p1.require(len(source_triples) == 7 and not list(old.triples((prop, None, None))), 'Issue 15 MIREOT precondition')
            for triple in source_triples: old.add(triple)
            if releasing:
                old = release.expected_dpp_graph(old)
            actual = p1.parse_turtle((ROOT/name).read_text(encoding='utf8'), name)
            p1.require(isomorphic(actual, old), 'Protected DPP MIREOT graph changed beyond issue 15')
        else:
            p1.require((ROOT/name).read_bytes()==expected_bytes,'Protected file changed: '+name)
    legacy='migration/legacy-soc-attribution.json'
    p1.require((ROOT/legacy).read_bytes()==blob(BASE,legacy),'Protected file changed: '+legacy)
    for iri,n in [('https://w3id.org/eudpp/textile-assessment',8),('https://w3id.org/eudpp/textile-ontology',20),('https://w3id.org/eudpp/textile-common',2),('https://w3id.org/eudpp/textile-connector',2)]:
        p1.require(len(catalogue_import_closure(ROOT/'catalog-v001.xml',iri))==n,'Import closure mismatch: '+iri)
    from migration import phase2b_contract as phase2
    frozen,closure=phase2.check_frozen()
    return {'version':current_version,'canonical_graphs':len(expected),'issue9_annotation_added':14,'issue9_annotation_removed':14,'issue12_logical_removed':1,'compatibility_terms':terms,'compatibility_payload_triples':triples,'protected_files':len(names),'frozen_checksums':frozen,'historical_closure':closure,'phase3_checksums':phase3_checksums,'phase3_closure':phase3_closure}
