"""Public reference compatibility, historical proof inputs and external reports."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from rdflib.compare import to_isomorphic

ROOT = Path(__file__).resolve().parents[1]
BASELINE = '2b22df878f4b5bac0e39137efef7415bcd38f2cb'
SPEC_SHA256 = 'bcff462e1365c1d1b0184e16248fe0d69cb9d52e50bf4d766dcd642aa172250a'


def specification(root=None):
    raw = ((Path(root) if root is not None else ROOT)/'migration/public-records.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != SPEC_SHA256:
        raise ValueError('Public record transition specification changed')
    return json.loads(raw)


def pointer_bytes(relative, root=None):
    record = specification(root)['records'][relative]
    if not record['pointer']:
        raise ValueError('Not a public reference page: ' + relative)
    destination = record['replacement'].removeprefix('docs/')
    return (f'# {Path(relative).stem}: Public modelling reference\n\n'
            f'The maintained [modelling explanation](../{destination}) describes '
            'this project rationale and its limits. This reference is distinct '
            'from scientific source evidence.\n').encode('utf8')


def original_bytes(relative, root=None):
    root = Path(root) if root is not None else ROOT
    raw = subprocess.check_output(['git', 'show', BASELINE + ':' + relative], cwd=root)
    record = specification(root)['records'][relative]
    if hashlib.sha256(raw).hexdigest() != record['sha256']:
        raise ValueError('Historical record bytes changed: ' + relative)
    return raw


def current_record_matches(relative, original, root=None):
    root = Path(root) if root is not None else ROOT
    record = specification(root)['records'].get(relative)
    if record is None:
        return (root/relative).is_file() and (root/relative).read_bytes() == original
    if hashlib.sha256(original).hexdigest() != record['sha256']:
        return False
    if record['pointer']:
        return (root/relative).is_file() and (root/relative).read_bytes() == pointer_bytes(relative, root)
    return not (root/relative).exists()


def verify_transition(root=None):
    """Compose the exact approved document transition with historical contracts."""
    root = Path(root) if root is not None else ROOT
    for relative in specification(root)['records']:
        if not current_record_matches(relative, original_bytes(relative, root), root):
            raise ValueError('Unauthorized public record transition: ' + relative)


def source_blob(commit, relative, root=None):
    """Exact normative bytes from public inputs or reachable cumulative history."""
    root = Path(root) if root is not None else ROOT
    record = specification(root)['sources'][commit][relative]
    if 'fixture' in record:
        raw = (root/record['fixture']).read_bytes()
    else:
        raw = subprocess.check_output(['git', 'show', BASELINE + ':' + record['baseline_path']], cwd=root)
    if hashlib.sha256(raw).hexdigest() != record['sha256']:
        raise ValueError('Historical source bytes changed: ' + relative)
    return raw


def source_graph_matches(commit, relative, graph, root=None):
    """Whole-graph isomorphism fingerprint of the original approved source."""
    record = specification(root)['sources'][commit][relative]
    return str(to_isomorphic(graph).graph_digest()) == record['graph_digest']


def output_path(root, relative):
    """Route only retired working records outside the public tree.

    Historical report tools can seed their inputs from reachable Git history.
    Neither current validation nor this path resolver uses a private archive.
    """
    root = Path(root).resolve()
    relative = Path(relative).as_posix()
    record = specification(root)['records'].get(relative)
    if record is None or record['pointer']:
        return root/relative
    directory = Path(os.environ.get('TEXTILE_WORKING_RECORDS',
                     str(Path(tempfile.gettempdir())/'cirpass-textile-working-records'/BASELINE))).resolve()
    if directory.is_relative_to(root):
        raise ValueError('Working records directory must be outside the public repository')
    target = (directory/relative).resolve()
    if not target.is_relative_to(directory):
        raise ValueError('Working record path escapes its output directory')
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(original_bytes(relative, root))
    return target
