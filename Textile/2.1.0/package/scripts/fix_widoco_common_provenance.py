"""Distinguish Common's first publication from replacement of Connector."""
from pathlib import Path
import re
from rdflib import Graph, URIRef, OWL
ROOT=Path(__file__).resolve().parents[1]
OLD='https://w3id.org/eudpp/textile-connector/2.0.0'

def main():
    graph=Graph().parse(ROOT/'ontology/textile-common.ttl')
    common=URIRef('https://w3id.org/eudpp/textile-common')
    prior=graph.value(common,OWL.priorVersion)
    base=ROOT/'docs/widoco/common'
    index=base/'index-en.html'
    text=index.read_text('utf8')
    pattern=r'<dt>Previous version:</dt>\s*<dd>.*?</dd>'
    replacement=('<dt>Previous version:</dt>\n<dd><a href="'+str(prior)+'">'+str(prior)+'</a></dd>') if prior else ''
    text=re.sub(pattern,lambda m:replacement,text,flags=re.S)
    marker='<dt>Replaces ontology:</dt>\n<dd><a href="'+OLD+'">'+OLD+'</a></dd>'
    if marker not in text:text=text.replace('<dt>Revision:</dt>',marker+'\n<dt>Revision:</dt>',1)
    index.write_text(text,encoding='utf8',newline='\n')
    path=base/'provenance/provenance-en.ttl';text=path.read_text('utf8')
    if prior:text=text.replace('prov:wasRevisionOf <'+OLD+'>','prov:wasRevisionOf <'+str(prior)+'>')
    else:text=re.sub(r'\s*prov:wasRevisionOf <[^>]+>;','',text)
    path.write_text(text,encoding='utf8',newline='\n')
    path=base/'provenance/provenance-en.html';text=path.read_text('utf8')
    if prior:text=text.replace('previous version '+OLD,'previous version '+str(prior))
    else:text=re.sub(r'<li>[^<]* is a revision of the previous version [^<]*</li>','',text)
    path.write_text(text,encoding='utf8',newline='\n')

if __name__=='__main__':main()
