"""Recover only declarations with observed non-colliding exports on the recorded build."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys
import sysconfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.verify_runtime import replay_all, answer, grade
from sieve_live import keyword_evidence as strict
from sieve_live.stdlib_binding import assess


def run():
    if not (sys.flags.isolated and sys.flags.no_site and sys.platform == 'linux'
            and sys.version_info[:3] == (3, 12, 16)):
        raise ValueError('requires isolated Linux CPython 3.12.16')
    replay_all()
    source = HERE.parent / 'r42-module-transfer'
    p = json.loads((source / 'predictions.json').read_bytes())
    obs = json.loads((source / 'observed.json').read_bytes())['rows']
    before = json.loads((source / 'scores.json').read_bytes())['diagnostic']
    rows, receipts = [], []
    for channel in p['channels']:
        module = channel['module']
        data = (Path(sysconfig.get_path('stdlib')) / (module+'.py')).read_bytes()
        if sha256(data).hexdigest() != channel['source_sha256']:
            raise ValueError('source drift')
        tree = ast.parse(data)
        records = [r for r in p['rows'] if r['module'] == module]
        queries = [(r['function'],r['keyword']) for r in records]
        current = [strict.source(tree,*q) for q in queries]
        if current != [r['diagnostic']['source'] for r in records]:
            raise ValueError('original evidence drift')
        answers, proof = assess(module,tree,queries)
        if proof is not None:
            receipts.append(proof)
        for row, result in zip(records,answers):
            label = answer(row['diagnostic']['manual'],result)
            index = len(rows)
            if row['id'] != obs[index]['id']:
                raise ValueError('row order')
            rows.append(dict(id=row['id'], source=result, prediction=label,
                             before=before[index], after=grade(label,obs[index]['observed'])))
    if len(rows)!=8 or any(s['module'] in sys.modules for s in p['channels']):
        raise ValueError('invalid denominator or imported target')
    recovered = [r['id'] for r in rows if r['before'] != 'PASS' and r['after'] == 'PASS']
    unknown = [r['id'] for r in rows if r['after'] == 'UNKNOWN']
    lost = [r['id'] for r in rows if r['before'] == 'PASS' and r['after'] != 'PASS']
    wrong = [r['id'] for r in rows if r['after'] == 'FAIL']
    ok = (not lost and not wrong and recovered == ['T7','T8'] and unknown == ['T5','T6']
          and len(receipts) == 1 and receipts[0].get('collisions') == {'merge': False})
    return dict(rows=rows,receipts=receipts,unknown=unknown,lost=lost,wrong=wrong,recovered=recovered,
                regression_passed=ok,scope='DISCLOSED_R42_ONLY',promotion='NONE')


if __name__ == '__main__':
    print(json.dumps(run(),indent=2))
