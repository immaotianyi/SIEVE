"""One-node counterfactuals on copies only. No source execution."""
import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import sysconfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE.parent / 'r38-runtime-reference')]
import predictor
from sieve_live import keyword_evidence as guarded
from evaluation.verify_runtime import replay_all


def profile(tree):
    return [guarded.source(tree, 'merge', key)[:2] for key in ('reverse', 'sorted')]


def run():
    if not (sys.flags.isolated and sys.flags.no_site and sys.platform == 'linux'
            and sys.version_info[:3] == (3, 12, 16)):
        raise ValueError('expected isolated Linux CPython 3.12.16')
    replay_all()
    frozen = json.loads((HERE.parent / 'r42-module-transfer/predictions.json').read_bytes())
    receipt, = [r for r in frozen['channels'] if r['module'] == 'heapq']
    original = predictor.read(Path(sysconfig.get_path('stdlib')) / 'heapq.py')
    if sha256(original).hexdigest() != receipt['source_sha256']:
        raise ValueError('unmatched local source')
    tree = ast.parse(original)
    records = frozen['rows'][-2:]
    old = [predictor.source(tree,'merge',r['keyword']) for r in records]
    strict = profile(tree)
    matched = all(r['baseline']['source'] == a and r['diagnostic']['source'][:2] == b
                  for r,a,b in zip(records,old,strict))
    changes = []
    for star in ast.walk(tree):
        if not isinstance(star, ast.ImportFrom) or not any(a.name == '*' for a in star.names):
            continue
        variant = deepcopy(tree)
        for node in ast.walk(variant):
            if isinstance(node, ast.ImportFrom) and node.lineno == star.lineno:
                # Replace the one statement by a no-op, keeping the enclosing block valid.
                for parent in ast.walk(variant):
                    for _, children in ast.iter_fields(parent):
                        if isinstance(children,list) and node in children:
                            children[children.index(node)] = ast.copy_location(ast.Pass(),node)
                break
        changes.append(dict(module=star.module,line=star.lineno,answers=profile(variant)))
    controls = {}
    for label, code in [
            ('possible_shadow','def merge(*items, reverse=False): pass\nfrom replacement import *'),
            ('rebind','def merge(*items, reverse=False): pass\nmerge = other'),
            ('decorator','@replacement\ndef merge(*items, reverse=False): pass')]:
        controls[label] = [r[0] for r in profile(ast.parse(code))]
    if 'heapq' in sys.modules:
        raise ValueError('unexpected target import')
    return dict(source_sha256=receipt['source_sha256'], matched=matched, old=old, guarded=strict,
                ablations=changes, paired_recovery=matched and len(changes)==1 and
                changes[0]['answers']==old and all(r[0]=='UNKNOWN' for r in strict),
                controls=controls, all_abstained=all(v == ['UNKNOWN']*2 for v in controls.values()),
                target_imports=0, promotion='NONE')


if __name__ == '__main__':
    print(json.dumps(run(),indent=2))
