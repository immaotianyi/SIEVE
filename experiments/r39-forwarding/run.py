"""Two stages separated by a public SHA-256 checkpoint. Never overwrite evidence."""
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'r38-runtime-reference'
SCOPE = '05a20475cdd2268b7eb66b8634abbadbccb9850c9a5f1acaa077689db32f64ee'
OLD_SEAL = '7cde1c16716b6b926c061b0a2def645c3e9a098e704abba66c0fc1851a332cc7'
OLD_OBS = 'b84fd93010f8930459312141c00aaace0c81ee2810f6fe0b7b3f892a3ba3773f'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path, expected=None):
    if expected and digest(path) != expected:
        raise ValueError('content changed: ' + path.name)
    return json.loads(path.read_bytes())


def save(name, data):
    with (ROOT/name).open('x', encoding='utf8') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write('\n')


def code():
    paths = ['run.py','extract.py','observe.py','../../sieve_live/keyword_evidence.py',
             '../r38-runtime-reference/predictor.py','../r38-runtime-reference/contract.json']
    return {p:digest(ROOT/p) for p in paths}


def isolated(name, payload=None):
    return subprocess.check_output([sys.executable,'-I','-S','-B',str(ROOT/name)],
                                   text=True, input=payload or '', timeout=15)


def tasks():
    old = read(OLD/'contract.json')
    new = read(ROOT/'contract.json', SCOPE)['new_tasks']
    return old,new


def seal(inputs):
    old,new = tasks()
    reference = read(OLD/'predictions.json', OLD_SEAL)
    if digest(OLD/'predictor.py') != reference['code']['predictor.py']:
        raise ValueError('baseline changed')
    request = (str(inputs),old,reference,new,read(inputs/'receipts.json'))
    result = ast.literal_eval(isolated('extract.py',repr(request)))
    result.update(code=code(), contract=SCOPE, original=OLD_SEAL)
    save('predictions.json', result)


def outcomes(rows, refs, key):
    if len(rows) != len(refs) or not rows:
        raise ValueError('incomplete')
    vector = []
    for r, s in zip(rows, refs):
        if r['id'] != s['id'] or {r[key], s['observed']} - {'YES','NO','UNKNOWN'}:
            raise ValueError('identity or vocabulary mismatch')
        vector.append('UNKNOWN' if 'UNKNOWN' in (r[key],s['observed'])
                      else 'PASS' if r[key] == s['observed'] else 'FAIL')
    return vector


def verify(expected):
    p = read(ROOT/'predictions.json',expected)
    old,new = tasks()
    if (p['code'] != code() or p['contract'] != SCOPE or p['original'] != OLD_SEAL
            or [x['id'] for x in p['rows']] != [x[0] for x in old['tasks']+new]):
        raise ValueError('prediction binding')
    return p


def score(expected):
    p = verify(expected)
    fresh = read(ROOT/'observed.json')
    if fresh['seal'] != expected:
        raise ValueError('wrong reference')
    old = read(OLD/'observed.json',OLD_OBS)['rows']
    a,b = p['rows'][:8],p['rows'][8:]
    new = fresh['rows']
    summary = {}
    for name, rows, ref in [('regression',a,old), ('additional',b,new)]:
        summary[name]={}
        for key in ('baseline','diagnostic'):
            v = outcomes(rows, ref, key)
            summary[name][key] = dict(outcomes=v,counts=dict(Counter(v)))
    before = summary['regression']['baseline']['outcomes']
    after = summary['regression']['diagnostic']['outcomes']
    if before != read(OLD/'outcomes.json'):
        raise ValueError('frozen grades changed')
    recovery = [x['id'] for x,u,v in zip(a,before,after) if u=='UNKNOWN' and v=='PASS']
    losses = [x['id'] for x,u,v in zip(a,before,after) if u=='PASS' and v!='PASS']
    more = summary['additional']['diagnostic']['outcomes']
    gates = dict(recovered=bool(recovery), original_passes_preserved=not losses,
                 no_false_decisions='FAIL' not in after+more,
                 references_complete=all(x['control'] and x['observed']!='UNKNOWN' for x in new),
                 both_directions={'YES','NO'} <= {r['diagnostic'] for r in b})
    summary.update(recovered_ids=recovery, losses=losses, gates=gates,
                   diagnostic_passed=all(gates.values()), promotion='NONE',
                   scope='shared-input regression and additional calls only')
    save('scores.json', summary)
    save('additional-baseline.json',summary['additional']['baseline']['outcomes'])
    print(json.dumps(summary))


if __name__ == '__main__':
    action, arg = sys.argv[1:]
    if action == 'seal':
        seal(Path(arg).resolve())
    elif action == 'observe':
        verify(arg)
        save('observed.json',dict(rows=json.loads(isolated('observe.py')),seal=arg))
    elif action == 'score':
        score(arg)
    else:
        raise ValueError('seal INPUT_DIR, observe SHA256 or score SHA256')
