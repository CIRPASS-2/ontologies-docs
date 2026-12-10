"""Run pinned WIDOCO with catalogue-derived local mappings and external build inputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from rdflib import Graph, BNode, URIRef, Namespace, RDF, OWL

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_textile_complete import ROOT, OUTPUT, INVENTORY, write_input


def write_policy(root, destination):
    """Translate the existing catalogue; never resolve imports over HTTP."""
    root = Path(root).resolve()
    om = Namespace('http://jena.hpl.hp.com/schemas/2003/03/ont-manager#')
    graph = Graph()
    for prop in (om.publicURI, om.altURL):
        graph.add((prop, RDF.type, OWL.AnnotationProperty))
    for row in ET.parse(root/'catalog-v001.xml').getroot():
        path = (root/row.attrib['uri']).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('Invalid local catalogue target: '+str(path))
        node = BNode()
        graph.add((node, om.publicURI, URIRef(row.attrib['name'])))
        graph.add((node, om.altURL, URIRef(path.as_uri())))
    graph.serialize(destination, format='xml')


def generate(module, output, widoco, jaxb, root=ROOT):
    root = Path(root).resolve()
    output = Path(output).resolve()
    with tempfile.TemporaryDirectory(prefix='textile-widoco-') as name:
        temporary = Path(name).resolve()
        if temporary.is_relative_to(root):
            raise ValueError('Build directory must be outside the public repository')
        write_policy(root, temporary/'ont-policy.rdf')
        if module == 'complete':
            source = temporary/OUTPUT
            scope = write_input(source, root)
            (root/INVENTORY).write_text(json.dumps(scope, indent=2)+'\n', encoding='utf8', newline='\n')
        else:
            source = root/('compat/textile-connector.ttl' if module == 'connector'
                           else 'ontology/textile-'+module+'.ttl')
        subprocess.run(['java', '-Djava.awt.headless=true', '-cp',
                        str(Path(widoco).resolve())+';'+str(Path(jaxb).resolve()),
                        str(root/'scripts/OfflineWidoco.java'), str(source), str(output)],
                       cwd=temporary, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--widoco', type=Path, required=True)
    parser.add_argument('--jaxb', type=Path, required=True)
    args = parser.parse_args()
    generate(args.module, args.output, args.widoco, args.jaxb)
