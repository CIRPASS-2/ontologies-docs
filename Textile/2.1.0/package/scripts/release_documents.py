"""Separate canonical RDF downloads from complete documentation rendering."""
import hashlib
import json
import re
from html import escape
from pathlib import Path
from rdflib import Graph, URIRef, Literal, RDF, RDFS, OWL
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS
from scripts.build_textile_complete import MODULES, INVENTORY, build
from scripts.widoco_annotations import Anchors, render
from scripts.check_widoco_links import audit_tree


def source_path(root, module):
    return root/('compat/textile-connector.ttl' if module == 'connector' else
                 'ontology/textile-ontology.ttl' if module == 'complete' else 'ontology/textile-' + module + '.ttl')


def rendering_source(root, module):
    if module == 'complete':
        raw, _ = build(root)
        return Graph().parse(data=raw, format='turtle'), hashlib.sha256(raw).hexdigest()
    path = source_path(root, module)
    return Graph().parse(path), hashlib.sha256(path.read_bytes()).hexdigest()


def sync_complete_provenance(root, canonical, rendering_hash):
    from scripts.release_metadata import DATE
    folder = Path(root)/'docs/widoco/complete/provenance'
    ontology = URIRef('https://w3id.org/eudpp/textile-ontology')
    version = canonical.value(ontology, OWL.versionIRI)
    title = str(canonical.value(ontology, DCTERMS.title))
    creators = sorted(canonical.objects(ontology, DCTERMS.creator), key=str)
    digest = hashlib.sha256(source_path(Path(root), 'complete').read_bytes()).hexdigest()
    note = ('Canonical download SHA-256: '+digest+'. Temporary rendering input SHA-256: '+rendering_hash+
            '. The rendering input is not distributed RDF; the visualization documents the twelve modules.')
    rows = ['@prefix prov: <http://www.w3.org/ns/prov#> .',
            '@prefix dc: <http://purl.org/dc/terms/> .',
            '@prefix foaf: <http://xmlns.com/foaf/0.1/> .', '@prefix : <> .',
            '<../index-en.html> a prov:Entity ;',
            '    dc:title '+Literal('Complete reference documentation of '+title).n3()+' ;',
            '    dc:created '+Literal(DATE).n3()+' ;',
            '    dc:provenance '+Literal(note).n3()+' ;',
            '    prov:wasDerivedFrom '+version.n3()+' ;']
    for module in MODULES:
        graph = Graph().parse(Path(root)/f'ontology/textile-{module}.ttl')
        owner = URIRef('https://w3id.org/eudpp/textile-'+module)
        rows.append('    prov:wasDerivedFrom '+graph.value(owner, OWL.versionIRI).n3()+' ;')
    rows.append('    dc:references '+canonical.value(ontology, OWL.priorVersion).n3()+' ;')
    rows.append('    prov:wasAttributedTo <https://github.com/dgarijo/Widoco/>, <http://www.essepuntato.it/lode/> ;')
    rows.append('    prov:wasAttributedTo '+', '.join(':agent'+str(i) for i in range(len(creators)))+' .')
    rows += [':agent'+str(i)+' a prov:Agent ; foaf:name '+Literal(str(name)).n3()+' .'
             for i, name in enumerate(creators)]
    (folder/'provenance-en.ttl').write_text('\n'.join(rows)+'\n', encoding='utf8', newline='\n')
    page = folder/'provenance-en.html'
    text = page.read_text('utf8').replace('CIRPASS Textile Ontology \u2014 complete reference', title)
    marker = '<!-- BEGIN rendering provenance -->'
    text = re.sub(re.escape(marker)+r'.*?<!-- END rendering provenance -->\n?', '', text, flags=re.S)
    block = marker+'<p>'+escape(note)+'</p><!-- END rendering provenance -->\n'
    page.write_text(text.replace('</body>', block+'</body>'), encoding='utf8', newline='\n')


def repair_header_links(root, module):
    """LODE references its ontology-header node without emitting its anchor."""
    if module != 'complete':
        return
    folder = Path(root)/'docs/widoco'/module
    index = folder/'index-en.html'
    text = index.read_text('utf8')
    if 'id="ontology-metadata"' not in text:
        if text.count('<div class="head">') != 1:
            raise ValueError('Expected one WIDOCO metadata header')
        text = text.replace('<div class="head">', '<div class="head" id="ontology-metadata">', 1)
    canonical = Graph().parse(source_path(Path(root), module))
    ontology = URIRef('https://w3id.org/eudpp/textile-ontology')
    title = str(canonical.value(ontology, DCTERMS.title))
    text = text.replace('CIRPASS Textile Ontology \u2014 complete reference', title)
    subtitle = '<p>Complete reference documentation of the canonical Textile Ontology network.</p>'
    if subtitle not in text:
        text = text.replace('</h1>', '</h1>\n' + subtitle, 1)
    imports = '<dt>Imports:</dt>\n' + ''.join(
        '<dd><a href="'+escape(str(value), quote=True)+'">'+escape(str(value))+'</a></dd>'
        for value in sorted(canonical.objects(ontology, OWL.imports), key=str)) + '\n'
    text = re.sub(r'<dt>(?:Source|Imports):</dt>.*?(?=<dt>Download serialization)', imports, text, flags=re.S)
    replacement = ('<dt>Download serialization (canonical network entry point):</dt>'
                   '<dd>All four RDF downloads represent ontology/textile-ontology.ttl: '
                   '28 triples and twelve direct module imports. The complete reference '
                   'documents their 911 Textile-defined resources. Its temporary merged '
                   'rendering input is not distributed as RDF.</dd>')
    text = re.sub(r'<dt>Download serialization[^<]*</dt>(?:<dd>All four RDF downloads.*?</dd>)?',
                  replacement, text, flags=re.S)
    index.write_text(text, encoding='utf8', newline='\n')
    sync_complete_provenance(root, canonical, rendering_source(root, 'complete')[1])
    crossref = folder/'sections/crossref-en.html'
    text = crossref.read_text('utf8')
    text = re.sub(r'href="#[^"]+"( title="https://w3id.org/eudpp/textile-ontology")',
                  r'href="#ontology-metadata"\1', text)
    text = re.sub(r'(href="#ontology-metadata"[^>]*>[^<]+</a>)\s*<sup class="type-ep" title="external property">ep</sup>',
                  r'\1 <sup title="ontology">ontology</sup>', text)
    crossref.write_text(text, encoding='utf8', newline='\n')
    # Keep module-level modelling annotations visible without manufacturing
    # additional ontology headers in the temporary rendering graph.
    description = folder/'sections/description-en.html'
    text = description.read_text('utf8')
    marker = '<!-- BEGIN canonical module ontology annotations -->'
    text = re.sub(re.escape(marker) + r'.*?<!-- END canonical module ontology annotations -->\n?',
                  '', text, flags=re.S).rstrip() + '\n'
    rows = [marker, '<h3>Module ontology annotations</h3>',
            '<p>The following annotations are copied from the canonical module headers. Their RDF remains in the individual module downloads.</p>']
    for slug in MODULES:
        graph = Graph().parse(Path(root)/f'ontology/textile-{slug}.ttl')
        owner = URIRef('https://w3id.org/eudpp/textile-' + slug)
        rows.append(f'<h4><a href="../{slug}/index-en.html">{escape(slug)}</a></h4>')
        for predicate in (DCTERMS.description, RDFS.comment, SKOS.definition,
                          URIRef('https://w3id.org/eudpp/textile-connector#modellingNote')):
            for value in sorted(graph.objects(owner, predicate), key=str):
                rows.append('<p>' + escape(str(value)) + '</p>')
    rows.append('<!-- END canonical module ontology annotations -->')
    description.write_text(text + '\n'.join(rows) + '\n', encoding='utf8', newline='\n')


def sync_webvowl(root, module):
    """Correct display ownership for a view spanning several term namespaces."""
    root = Path(root)
    path = source_path(root, module)
    graph, rendering_hash = rendering_source(root, module)
    owners = {URIRef('https://w3id.org/eudpp/textile-' + m) for m in MODULES}
    owned = {str(s) for s, _, owner in graph.triples((None, RDFS.isDefinedBy, None)) if owner in owners}
    target = root/'docs/widoco'/module/'webvowl/data/ontology.json'
    data = json.loads(target.read_text('utf8'))
    # WIDOCO uses ontology issuance for this label; record the actual build date.
    from scripts.release_metadata import DATE
    for name in ('provenance/provenance-en.ttl', 'provenance/provenance-en.html'):
        provenance = root/'docs/widoco'/module/name
        text = provenance.read_text('utf8')
        text = re.sub(r'(prov:wasGeneratedAt ")[^"]+(")', lambda m:m[1]+DATE+m[2], text)
        text = re.sub(r'(The documentation was generated at )\d{4}-\d{2}-\d{2}', lambda m:m[1]+DATE, text)
        provenance.write_text(text, encoding='utf8', newline='\n')
    data['header']['sourceGraphSha256'] = rendering_hash
    if module == 'complete':
        data['header']['sourceGraphRole'] = 'Temporary documentation rendering input; not distributed RDF'
        data['header']['canonicalDownloadSha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    for row in data.get('classAttribute', []) + data.get('propertyAttribute', []):
        if row.get('iri') in owned and 'external' in row.get('attributes', []):
            row['attributes'].remove('external')
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    repair_header_links(root, module)


def verify_generated(root):
    root = Path(root)
    raw, scope = build(root)
    assert not (root/'docs/derived/textile-ontology-complete.ttl').exists()
    assert json.loads((root/INVENTORY).read_text('utf8')) == scope
    assert len(scope['sources']) == 12 and scope['defined_resources'] == 911
    assert len(scope['imported_ontologies']) == 7
    owners = {URIRef('https://w3id.org/eudpp/textile-' + m) for m in MODULES}
    coverage = {}
    for module in (*MODULES, 'connector', 'complete'):
        path = source_path(root, module)
        downloads = Graph().parse(path)
        source, rendering_hash = rendering_source(root, module)
        folder = root/'docs/widoco'/module
        assert (folder/'ontology.ttl').read_bytes() == path.read_bytes(), module
        for name, fmt in (('ontology.owl', 'xml'), ('ontology.nt', 'nt'), ('ontology.jsonld', 'json-ld')):
            assert isomorphic(downloads, Graph().parse(folder/name, format=fmt)), (module, name)
        ontology = next(source.subjects(RDF.type, OWL.Ontology))
        version = str(source.value(ontology, OWL.versionIRI))
        assert version in (folder/'index-en.html').read_text('utf8'), module
        crossref = (folder/'sections/crossref-en.html').read_text('utf8')
        assert render(source, crossref) == crossref, module
        for value in source.objects(None, URIRef('https://w3id.org/eudpp/textile-connector#modellingNote')):
            assert escape(str(value)) in crossref, (module, 'missing modelling note')
        anchors = Anchors()
        anchors.feed(crossref)
        terms = {s for s, _, owner in source.triples((None, RDFS.isDefinedBy, None)) if owner in owners}
        used = {}
        for term in terms:
            key = str(term) if str(term) in anchors.ids else str(term).rsplit('#', 1)[-1]
            assert key in anchors.ids, (module, 'missing resource', term)
            assert key not in used or used[key] == term, (module, 'ambiguous anchor', term, used.get(key))
            used[key] = term
        coverage[module] = len(terms)
        vowl = json.loads((folder/'webvowl/data/ontology.json').read_text('utf8'))
        assert vowl['header']['version'] == 'Version 2.1.0', module
        assert vowl['header']['sourceGraphSha256'] == rendering_hash, module
        if module == 'complete':
            assert len(downloads) == 28 and len(set(downloads.objects(None, OWL.imports))) == 12
            assert vowl['header']['canonicalDownloadSha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        classes = {row['id']: row for row in vowl.get('classAttribute', [])}
        kinds = {row['id']: row['type'] for row in vowl.get('property', [])}
        properties = {row.get('iri'): row for row in vowl.get('propertyAttribute', [])
                      if kinds.get(row['id']) in ('owl:objectProperty', 'owl:datatypeProperty')}
        for term in terms:
            row = properties.get(str(term))
            if row is not None:
                assert 'external' not in row.get('attributes', []), (module, term)
                for predicate, key in ((RDFS.domain, 'domain'), (RDFS.range, 'range')):
                    values = set(source.objects(term, predicate))
                    if len(values) == 1 and isinstance(next(iter(values)), URIRef) and key in row:
                        displayed = classes[row[key]].get('iri')
                        assert displayed == str(next(iter(values))), (module, term, key, displayed, values)
        for row in classes.values():
            if URIRef(row.get('iri', '')) in terms:
                assert 'external' not in row.get('attributes', []), (module, row.get('iri'))
        # Restriction edges are separate from the property's declared domain/range.
        from migration.issue28_process_types import RESTRICTIONS
        for path, cases in RESTRICTIONS.items():
            if module not in ('complete', Path(path).stem.removeprefix('textile-')):
                continue
            for owner, prop, filler in cases:
                assert any(row.get('iri') == str(prop) and kinds.get(row['id']) == 'owl:someValuesFrom'
                           and classes[row['domain']].get('iri') == str(owner)
                           and classes[row['range']].get('iri') == str(filler)
                           for row in vowl['propertyAttribute']), (module, owner, prop, filler)
    assert coverage['complete'] == 911
    complete_description = (root/'docs/widoco/complete/sections/description-en.html').read_text('utf8')
    for module in MODULES:
        graph = Graph().parse(root/f'ontology/textile-{module}.ttl')
        owner = URIRef('https://w3id.org/eudpp/textile-' + module)
        for value in graph.objects(owner, RDFS.comment):
            assert escape(str(value)) in complete_description, (module, 'missing module annotation')
    links = audit_tree(root/'docs/widoco')
    assert not links['errors'], links['errors'][:5]
    return dict(defined_resources=911, modules=12, graph_formats=56,
                coverage=coverage, html_files=links['html_files'])
