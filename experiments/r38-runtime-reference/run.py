"""R38 reproducible recorder. Sealing and scoring are separate invocations."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
FROZEN = '4d11fe9603a4567b9275bc58e487adcbfae84ac35fa00cfddf36efa2a0fc98d0'
FILES = ['contract.json', 'predictor.py', 'oracle.py', 'run.py']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def contract():
    raw = (ROOT/'contract.json').read_bytes()
    if digest(raw) != FROZEN:
        raise ValueError('contract changed')
    return json.loads(raw)


def hashes():
    return {name: digest((ROOT/name).read_bytes()) for name in FILES}


def record(path, data):
    with path.open('x', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')


def indexed(rows, tasks):
    if [r['id'] for r in rows] != [q[0] for q in tasks]:
        raise ValueError('changed, reordered, duplicate or missing row')
    return rows


def seal(inputs):
    c = contract()
    receipts = json.loads((inputs/'receipts.json').read_bytes())
    args = (str(inputs), c['tasks'], c['docs']['commit'], receipts)
    output = subprocess.check_output([sys.executable, '-I', '-S', '-B', str(ROOT/'predictor.py')],
                                     input=repr(args), text=True, timeout=12)
    data = ast.literal_eval(output)
    indexed(data['rows'], c['tasks'])
    data.update(code=hashes(), schema='SIEVE-R38-PREDICTIONS-1')
    record(ROOT/'predictions.json', data)


def authenticate(raw, expected):
    if digest(raw) != expected:
        raise ValueError('prediction seal changed')
    bundle = json.loads(raw)
    if bundle['code'] != hashes():
        raise ValueError('implementation changed')
    return bundle


def run_reference(expected):
    c = contract()
    frozen = authenticate((ROOT/'predictions.json').read_bytes(), expected)
    indexed(frozen['rows'], c['tasks'])
    if len(frozen['channels']) != 8 or not all(r['verified'] for r in frozen['channels']):
        raise ValueError('incomplete acquisition')
    raw = subprocess.check_output([sys.executable, '-I', '-S', '-B', str(ROOT/'oracle.py')],
                                  cwd=ROOT, stdin=subprocess.DEVNULL, timeout=12)
    evidence = json.loads(raw)
    indexed(evidence['rows'], c['tasks'])
    record(ROOT/'observed.json', dict(evidence, prediction_sha256=expected))


def grade(answer, ref):
    if 'UNKNOWN' in (answer, ref):
        return 'UNKNOWN'
    if answer not in ('YES', 'NO') or ref not in ('YES', 'NO'):
        raise ValueError('invalid decision')
    return 'PASS' if answer == ref else 'FAIL'


def score(folder, expected):
    c = contract()
    p = authenticate((ROOT/'predictions.json').read_bytes(), expected)
    r = json.loads((ROOT/'observed.json').read_bytes())
    if r['prediction_sha256'] != expected or r['python'] != p['python']:
        raise ValueError('reference binding')
    a, b = (indexed(x['rows'], c['tasks']) for x in (p, r))
    for task, x, y in zip(c['tasks'], a, b):
        if task[1:4] != [x['module'], x['function'], x['keyword']] or y['keyword'] != x['keyword']:
            raise ValueError('wrong task')
    scores = [grade(x['answer'], y['observed']) for x, y in zip(a, b)]
    complete = (len(p['channels']) == 8 and all(x['verified'] for x in p['channels']) and
                all(y['control'] == 'OK' and y['observed'] != 'UNKNOWN' for y in b))
    summary = dict(reference_feasible=complete, coverage_passed=complete and all(x == 'PASS' for x in scores),
                   counts={k:scores.count(k) for k in ['PASS', 'UNKNOWN', 'FAIL']}, outcomes=scores,
                   prediction_sha256=expected, observations_sha256=digest((ROOT/'observed.json').read_bytes()),
                   independent_semantic_acceptance=False, promotion='NONE', business='CLOSED')
    record(folder/'scores.json', summary)
    record(folder/'outcomes.json', scores)
    print(json.dumps(summary))


if __name__ == '__main__':
    action, arg = sys.argv[1:]
    if action == 'seal':
        seal(Path(arg).resolve())
    elif action == 'observe':
        run_reference(arg)
    elif action == 'score':
        score(ROOT, arg)
    else:
        raise ValueError('use seal INPUT_DIR, observe SHA256 or score SHA256')
