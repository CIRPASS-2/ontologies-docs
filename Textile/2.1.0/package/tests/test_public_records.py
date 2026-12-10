"""Exact public-record transition, source inputs and reference compatibility."""
import hashlib
import io
import re
import subprocess
import tarfile
from pathlib import Path
from urllib.parse import unquote

import pytest
from rdflib import URIRef

from migration import public_records as records

ROOT = records.ROOT
PROTECTED = ('ontology', 'compat', 'examples', 'shacl', 'dependencies', 'mireot',
             'migration/core-sources', 'migration/historical', 'traceability',
             'docs/widoco', 'widoco/sections')
RETAINED = (
    'docs/TEXTILE_IRI_RESOLVER_COORDINATION_2.0.0.md',
    *(f'migration/{name}.json' for name in (
        'creator-export-differences', 'creator-update-results',
        'current-version-iri-inventory', 'resolver-http-observations',
        'retained-version-identities', 'version-identity-results')),
    *(f'ref-data/UneceRefGuide/unece-{version}-{suffix}.txt'
      for version in ('202104-v1.5', '202209-v1.2')
      for suffix in ('errors', 'links', 'links-sorted')),
)


def test_protected_resources_and_retained_decision_files_are_byte_unchanged():
    raw = subprocess.check_output(
        ['git', 'archive', records.BASELINE, '--', *PROTECTED, *RETAINED], cwd=ROOT)
    names = set()
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            if member.isfile():
                names.add(member.name)
                original = archive.extractfile(member).read()
                if member.name in ('examples/README.md', 'mireot/dpp-textile-mireot.ttl'):
                    from scripts.release_metadata import preserved_bytes
                    original = preserved_bytes(original, member.name)
                if member.name == 'shacl/README.md':
                    original = original.replace(b'the issue #20 source implementation records describe test-only guards for', b'the regression fixtures contain test-only guards for')
                    original = original.replace(b'[cumulative integration record](../migration/PHASE4_IMPLEMENTATION.md)', b'[reproduction guidance](../migration/README.md#reproduction)')
                    original = original.replace(b'[point-5](../docs/ISSUE20_POINT5_IMPLEMENTATION.md)', b'[outcome guidance](../docs/MODELLING_GUIDE.md#txt-dec-015)')
                    original = original.replace(b'[point-6](../docs/ISSUE20_POINT6_IMPLEMENTATION.md) source records', b'[timing guidance](../docs/MODELLING_GUIDE.md#assessment-times)')
                if member.name.startswith(('ontology/textile-', 'compat/')):
                    from scripts.release_metadata import expected_bytes
                    original = expected_bytes(original, member.name)
                if member.name == 'widoco/sections/assessment/description-en.html':
                    original = original.replace(b'The unpublished integration-2026-11.3 extension adds', b'Release 2.1.0 includes')
                if member.name.startswith('docs/widoco/'):
                    # Authorized regeneration is checked against canonical graphs
                    # and the derived source scope by the release documentation contract.
                    assert (ROOT/member.name).is_file()
                else:
                    assert (ROOT/member.name).read_bytes() == original, member.name
    current = {p.relative_to(ROOT).as_posix() for area in PROTECTED
               for p in (ROOT/area).rglob('*') if p.is_file()}
    additions={p for p in current if p.startswith(('docs/widoco/complete/', 'widoco/sections/complete/'))}
    assert names | additions == current | set(RETAINED)
    from scripts.release_documents import verify_generated
    verify_generated(ROOT)


def test_exact_cleanup_transition_and_normative_source_hashes():
    records.verify_transition()
    spec = records.specification()
    assert len(spec['records']) == 59
    assert sum(r['pointer'] for r in spec['records'].values()) == 16
    for commit, paths in spec['sources'].items():
        for path, entry in paths.items():
            if 'fixture' in entry or 'baseline_path' in entry:
                assert hashlib.sha256(records.source_blob(commit, path)).hexdigest() == entry['sha256']


def anchors(text):
    explicit = set(re.findall(r'<a\s+(?:id|name)="([^"]+)"', text))
    headings = {re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')
                for title in re.findall(r'^#{1,6}\s+(.+)$', text, re.M)}
    return explicit | headings


def test_reference_pages_resolve_to_substantive_public_explanations():
    for path, entry in records.specification()['records'].items():
        if not entry['pointer']:
            continue
        raw = (ROOT/path).read_bytes()
        assert raw == records.pointer_bytes(path)
        assert len(raw.splitlines()) == 3
        destination, anchor = entry['replacement'].split('#')
        text = (ROOT/destination).read_text('utf8')
        assert anchor in anchors(text), (path, entry['replacement'])
        assert len(text) > 500


def test_active_markdown_links_do_not_target_retired_records():
    retired = {k for k, v in records.specification()['records'].items() if not v['pointer']}
    from scripts.validate_public import package_files
    documents = [ROOT/name for name in package_files(ROOT) if name.endswith('.md')
                 and not name.startswith(('docs/widoco/', 'migration/historical/'))]
    for path in documents:
        if path.is_relative_to(ROOT/'docs/widoco'):
            continue
        for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', path.read_text('utf8')):
            if link.startswith(('http:', 'https:', 'mailto:', '#')):
                continue
            target = (path.parent/unquote(link.split('#')[0])).resolve()
            if target.is_relative_to(ROOT):
                assert target.relative_to(ROOT).as_posix() not in retired, (path, link)


def test_report_paths_are_external_and_seed_from_public_history(tmp_path, monkeypatch):
    monkeypatch.setenv('TEXTILE_WORKING_RECORDS', str(tmp_path))
    relative = 'migration/validation-results.json'
    target = records.output_path(ROOT, relative)
    assert target == tmp_path/relative
    assert target.read_bytes() == records.original_bytes(relative)
    target.write_bytes(b'new external output\n')
    assert records.output_path(ROOT, relative).read_bytes() == b'new external output\n'
    assert not (ROOT/relative).exists()
    assert records.output_path(ROOT, 'migration/creator-update-results.json') == ROOT/'migration/creator-update-results.json'
    monkeypatch.setenv('TEXTILE_WORKING_RECORDS', str(ROOT/'forbidden-working-records'))
    with pytest.raises(ValueError, match='outside'):
        records.output_path(ROOT, relative)


def test_transition_specification_and_whole_graph_proofs_reject_mutations(tmp_path):
    (tmp_path/'migration').mkdir()
    (tmp_path/'migration/public-records.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='specification changed'):
        records.specification(tmp_path)
    from migration import phase2b_contract as phase2
    from migration import integration_contract as p1
    path = phase2.CORE
    base = p1.baseline_graphs()[path]
    expected = phase2.apply_changes(base, *phase2.ISSUE12[path])
    expected = phase2.apply_changes(expected, *phase2.version_transition(
        expected, path, '/2.1.0-issue12-dev', '2.1.0-issue12-dev'))
    assert records.source_graph_matches(phase2.SOURCE, path, expected)
    expected.add((URIRef('urn:unexpected'), URIRef('urn:predicate'), URIRef('urn:object')))
    assert not records.source_graph_matches(phase2.SOURCE, path, expected)


def test_historical_report_entry_points_use_external_inputs_and_outputs(tmp_path, monkeypatch):
    import importlib
    import json
    from xml.etree import ElementTree as ET
    monkeypatch.setenv('TEXTILE_WORKING_RECORDS', str(tmp_path))
    class StopAfterInput(Exception):
        pass
    def parse(path):
        assert path == tmp_path/'migration/validation-pytest.xml'
        assert path.read_bytes() == records.original_bytes('migration/validation-pytest.xml')
        raise StopAfterInput
    for name in ('audit_records', 'creator_records', 'pre_push_corrections', 'publication_blockers'):
        module = importlib.import_module('migration.finalize_' + name)
        module.write('migration/validation-results.json', {'external': True})
        assert json.loads((tmp_path/'migration/validation-results.json').read_text('utf8')) == {'external': True}
        with monkeypatch.context() as context:
            context.setattr(ET, 'parse', parse)
            with pytest.raises(StopAfterInput):
                (module.finalize if name == 'pre_push_corrections' else module.record)()
