"""Reproduce R46 in distinct, sealed stages. Run with python3 -I -S -B."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys
import sysconfig
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R38 = HERE.parent / 'r38-runtime-reference'
R39 = HERE.parent / 'r39-forwarding'
PINS = {
    HERE/'contract.json': '4406e2485be4df0ee2d6f0792510bc911d82d502db9a0176c630a2888bfe6fb9',
    ROOT/'sieve_live/stdlib_binding.py': 'ad1d91303cebd7a0fd26a64e4c75fe4f42086ef4fec00c38ff06af71046cd2a9',
    ROOT/'sieve_live/_stdlib_exports.py': 'a56d01dac8f5944021c9aa0ac3ff6a99a9f737098945cdb5c8f58520b40fb6ab',
    ROOT/'sieve_live/keyword_evidence.py': 'f82a9d80e1ffe79c8fb7c29adb5c2ce7c14f146ae8f8415a858182d214ef9c55',
    R38/'predictor.py': '0caa54ea88aa938d22625ebda27df92f0dbea1b7a8f6215740fdfcf419181ea8',
    R39/'observe.py': '683c7bbbedf8280b8bdc06859914679b5430af862d1314eece8e1033377a1358',
}
DOC_COMMIT = '0fb18b02c8ad56299d6a2910be0bab8ad601ef24'
MODULES = ['dis','tokenize','bisect']


def read(path, pin=None):
    data = path.read_bytes()
    if pin is not None and sha256(data).hexdigest() != pin:
        raise ValueError('changed ' + path.name)
    return json.loads(data)


def save(filename, result):
    with (HERE/filename).open('x') as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write('\n')


def code():
    for path, pin in PINS.items():
        if sha256(path.read_bytes()).hexdigest() != pin:
            raise ValueError('changed ' + path.name)
    return sha256((HERE/'trial.py').read_bytes()).hexdigest()


CASES = read(HERE/'contract.json',PINS[HERE/'contract.json'])['cases']
IDS = [r[0] for r in CASES]


def seal(directory):
    sys.path[:0] = [str(ROOT),str(R38)]
    import predictor
    from sieve_live import keyword_evidence as old
    from sieve_live import stdlib_binding as new
    if set(MODULES).intersection(sys.modules):
        raise ValueError('target already loaded')
    receipts = read(directory/'receipts.json')
    inputs, rows = [], []
    for module in MODULES:
        raw = predictor.read(directory/(module+'.rst'))
        receipt = receipts[module]
        predictor.check_manual(raw,receipt,module,DOC_COMMIT)
        start = time.monotonic_ns()
        source = predictor.read(Path(sysconfig.get_path('stdlib'))/(module+'.py'))
        tree = ast.parse(source)
        elapsed = (time.monotonic_ns()-start)//1000
        cases = [r for r in CASES if r[1]==module]
        queries = [(r[2],r[3]) for r in cases]
        original = [old.source(tree,*q) for q in queries]
        recovered, evidence = new.assess(module,tree,queries)
        inputs.append(dict(module=module,manual=receipt,source_sha256=sha256(source).hexdigest(),
                           source_bytes=len(source),read_parse_us=elapsed,export_probe=evidence))
        for case, a, b in zip(cases,original,recovered):
            uid, _, fn, key, _ = case
            d = old.manual(raw.decode(), fn, key)
            rows.append(dict(id=uid,module=module,function=fn,keyword=key,manual=d,
                             strict=a,bounded=b,baseline=predictor.combine(d[0],a[0]),
                             diagnostic=predictor.combine(d[0],b[0])))
    if set(MODULES).intersection(sys.modules) or [r['id'] for r in rows]!=IDS:
        raise ValueError('prediction isolation or denominator')
    return dict(code=code(),channels=inputs,rows=rows,target_imports=0,python=sys.version)


def observe():
    import bisect
    import dis
    from io import BytesIO
    import tokenize
    sys.path.insert(0,str(R39))
    from observe import check

    def instructions(fn, **kwargs):
        return list(dis.get_instructions(fn, **kwargs))

    def identity(x):
        return x

    probes = [
        ('W1', instructions, lambda:(identity,), 'show_caches', True),
        ('W2', instructions, lambda:(identity,), 'width', 80),
        ('W3', tokenize.detect_encoding, lambda:(BytesIO(b'x=1\n').readline,), 'encoding', 'utf-8'),
        ('W4', tokenize.untokenize, lambda:([(1,'x'),(0,'')],), 'errors', 'strict'),
        ('W5', bisect.bisect_left, lambda:([1,3],2), 'key', None),
        ('W6', bisect.insort_right, lambda:([1,3],2), 'lo', 0)]
    if [(r[0],r[3]) for r in probes] != [(c[0],c[3]) for c in CASES]:
        raise ValueError('probe drift')
    return [check(*p) for p in probes]


def grades(predicted, observed, method):
    if ([r['id'] for r in predicted]!=IDS or [r['id'] for r in observed]!=IDS):
        raise ValueError('case count or order')
    vector = []
    for case, p, o in zip(CASES,predicted,observed):
        if case[:4]!=[p[k] for k in ('id','module','function','keyword')]:
            raise ValueError('wrong probe')
        answer, label = p[method],o['observed']
        if {answer,label}-{'YES','NO','UNKNOWN'} or (not o['control'] and label!='UNKNOWN'):
            raise ValueError('invalid grade')
        vector.append('UNKNOWN' if 'UNKNOWN' in (answer,label) else
                      'PASS' if answer==label else 'FAIL')
    return vector


def report(p, outcomes):
    rows = p['rows']
    before, after = (grades(rows,outcomes,arm) for arm in ('baseline','diagnostic'))
    if [c['module'] for c in p['channels']] != MODULES:
        raise ValueError('channel order')
    exports = {c['module']: c['export_probe'] or {} for c in p['channels']}
    gained, dropped, groups = [], [], set()
    for row,a,b in zip(rows,before,after):
        if a=='PASS' and b!='PASS':
            dropped.append(row['id'])
        if a!='PASS' and b=='PASS':
            gained.append(row['id'])
            groups.add(row['module'])
    def checked(r,collision):
        e = exports[r['module']]
        return (e.get('status')=='OBSERVED' and e['collisions'].get(r['function']) is collision)
    gates = dict(all_references=all(o['control'] and o['observed']!='UNKNOWN' for o in outcomes),
                 directions={'YES','NO'} <= {r['diagnostic'] for r in rows},
                 no_errors='FAIL' not in after, preserved=not dropped,
                 two_modules={'dis','tokenize'} <= groups,
                 noncollision_evidence=all(checked(r,False) for r in rows if r['id'] in gained),
                 shadows=all(checked(r,True) and r['diagnostic']=='UNKNOWN' for r in rows[4:]))
    return dict(baseline=before,diagnostic=after,gained=gained,lost=dropped,
                ties=sum(a==b for a,b in zip(before,after)),gates=gates,
                diagnostic_passed=all(gates.values()),promotion='NONE')


def main(stage, arg):
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError('requires -I -S -B')
    if stage in ('seal','observe','_reference') and (sys.platform!='linux'
            or sys.implementation.name!='cpython' or sys.version_info[:3]!=(3,12,16)):
        raise ValueError('requires Linux CPython 3.12.16')
    pin = code()
    if stage=='seal':
        save('predictions.json', seal(Path(arg)))
        return
    if stage=='_reference':
        print(json.dumps(observe()))
        return
    p = read(HERE/'predictions.json',arg)
    if p['code']!=pin or p['target_imports']!=0:
        raise ValueError('changed predictor')
    if stage=='observe':
        import subprocess
        if (HERE/'observed.json').exists():
            raise FileExistsError('observations already stored')
        raw = subprocess.check_output([sys.executable,'-I','-S','-B',__file__,'_reference','-'],
                                      stdin=subprocess.DEVNULL,timeout=15)
        save('observed.json',dict(seal=arg,rows=json.loads(raw)))
        return
    obs = read(HERE/'observed.json')
    if obs['seal']!=arg:
        raise ValueError('wrong seal')
    vector = grades(p['rows'],obs['rows'],'baseline')
    if stage=='baseline':
        save('baseline.json',vector)
        return
    sys.path.insert(0,str(ROOT))
    from sieve_live.outcome_headroom import outcome_headroom
    if vector!=read(HERE/'baseline.json') or read(HERE/'headroom.json')!=outcome_headroom(vector):
        raise ValueError('baseline or preflight mismatch')
    scores = report(p,obs['rows'])
    if stage=='score':
        save('scores.json',scores)
    elif stage!='verify' or scores!=read(HERE/'scores.json'):
        raise ValueError('invalid stage or changed scores')
    print(json.dumps(scores))


if __name__ == '__main__':
    main(*sys.argv[1:])
