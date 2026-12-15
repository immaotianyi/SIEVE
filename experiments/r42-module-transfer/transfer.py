"""Independent stages for the frozen R42 diagnostic. Always run with -I -S -B."""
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
    HERE / 'contract.json': '2334417a2935f503f6834d552a19b78854f84e06cc03ef076bd326402de8e695',
    R38 / 'contract.json': '4d11fe9603a4567b9275bc58e487adcbfae84ac35fa00cfddf36efa2a0fc98d0',
    R38 / 'predictor.py': '0caa54ea88aa938d22625ebda27df92f0dbea1b7a8f6215740fdfcf419181ea8',
    ROOT / 'sieve_live/keyword_evidence.py': 'f82a9d80e1ffe79c8fb7c29adb5c2ce7c14f146ae8f8415a858182d214ef9c55',
    R39 / 'observe.py': '683c7bbbedf8280b8bdc06859914679b5430af862d1314eece8e1033377a1358',
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path, expected=None):
    data = path.read_bytes()
    if expected is not None and sha256(data).hexdigest() != expected:
        raise ValueError('digest mismatch: ' + path.name)
    return json.loads(data)


def save(name, value):
    with (HERE / name).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')


def binding():
    for path, expected in PINS.items():
        if digest(path) != expected:
            raise ValueError('changed input: ' + path.name)
    return {'runner': digest(HERE / 'transfer.py'), 'contract': PINS[HERE / 'contract.json']}


CASES = read(HERE / 'contract.json', PINS[HERE / 'contract.json'])['cases']
MODULES = list(dict.fromkeys(row[1] for row in CASES))
IDS = [row[0] for row in CASES]


def predict(directory):
    sys.path[:0] = [str(R38), str(ROOT)]
    import predictor as old
    from sieve_live import keyword_evidence as new

    pin = read(R38 / 'contract.json')['docs']['commit']
    receipts = read(directory / 'receipts.json')
    rows, files = [], []
    for module in MODULES:
        receipt = receipts[module]
        manual = old.read(directory / (module + '.rst'))
        old.check_manual(manual, receipt, module, pin)
        start = time.monotonic_ns()
        source = old.read(Path(sysconfig.get_path('stdlib')) / (module + '.py'))
        tree = ast.parse(source)
        files.append(dict(module=module, manual=receipt, source_sha256=sha256(source).hexdigest(),
                          source_bytes=len(source), read_parse_us=(time.monotonic_ns()-start)//1000))
        for uid, name, fn, _, key, _ in CASES:
            if name != module:
                continue
            row = dict(id=uid, module=name, function=fn, keyword=key)
            for method, doc, src in [('baseline', old.document, old.source),
                                     ('diagnostic', new.manual, new.source)]:
                a, b = doc(manual.decode(), fn, key), src(tree, fn, key)
                row[method] = dict(manual=a, source=b, answer=old.combine(a[0], b[0]))
            rows.append(row)
    if set(sys.modules).intersection(MODULES):
        raise ValueError('target imported')
    if [r['id'] for r in rows] != IDS:
        raise ValueError('case order')
    return dict(rows=rows, channels=files, target_imports=0, python=sys.version.split()[0])


def oracle():
    # This process receives no predictions, input receipts, or previous observations.
    import calendar
    import heapq
    import plistlib
    import pprint
    sys.path.insert(0, str(R39))
    from observe import check

    calls = {('pprint', 'pformat'): pprint.pformat, ('plistlib', 'dumps'): plistlib.dumps,
             ('calendar', 'month'): calendar.month,
             ('heapq', 'merge'): lambda *a, **kw: list(heapq.merge(*a, **kw))}
    return [check(uid, calls[name, fn], lambda: json.loads(json.dumps(args)), key, val)
            for uid, name, fn, args, key, val in CASES]


def grades(predictions, observations, method):
    if any([r['id'] for r in rows] != IDS for rows in [predictions, observations]):
        raise ValueError('missing, duplicate or reordered rows')
    out = []
    for p, obs in zip(predictions, observations):
        answer, actual = p[method]['answer'], obs['observed']
        if {answer, actual} - {'YES', 'NO', 'UNKNOWN'}:
            raise ValueError('invalid decision')
        if obs['control'] is not True and actual != 'UNKNOWN':
            raise ValueError('label without control')
        out.append('UNKNOWN' if 'UNKNOWN' in (answer, actual)
                   else 'PASS' if answer == actual else 'FAIL')
    return out


def compare(before, after, predictions, observations):
    wins, losses, modules = [], [], {}
    for name in MODULES:
        indices = [i for i, row in enumerate(CASES) if row[1] == name]
        gained = [IDS[i] for i in indices if before[i] != 'PASS' and after[i] == 'PASS']
        lost = [IDS[i] for i in indices if before[i] == 'PASS' and after[i] != 'PASS']
        wins.extend(gained)
        losses.extend(lost)
        modules[name] = dict(new_pass=gained, lost_pass=lost,
                             baseline=sum(before[i] == 'PASS' for i in indices),
                             diagnostic=sum(after[i] == 'PASS' for i in indices))
    count = sum(bool(m['new_pass']) for m in modules.values())
    checks = dict(references_complete=all(o['control'] and o['observed'] != 'UNKNOWN'
                                          for o in observations),
                  both_directions={'YES','NO'} <= {p['diagnostic']['answer'] for p in predictions},
                  no_false_definite='FAIL' not in after, preserved=not losses,
                  at_least_two_modules=count >= 2)
    return dict(baseline=before, diagnostic=after, modules=modules, gained=wins,
                lost=losses, changed_modules=count, ties=sum(x == y for x, y in zip(before, after)),
                gates=checks, transfer_passed=all(checks.values()), promotion='NONE')


def main(action, arg):
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError('run with -I -S -B')
    pins = binding()
    if action in ('seal', 'observe', '_reference') and (
            sys.version_info[:3] != (3, 12, 16) or sys.implementation.name != 'cpython'
            or sys.platform != 'linux'):
        raise ValueError('requires Linux CPython 3.12.16')
    if action == 'seal':
        save('predictions.json', dict(binding=pins, **predict(Path(arg))))
        return
    if action == '_reference':
        print(json.dumps(oracle()))
        return
    p = read(HERE / 'predictions.json', arg)
    if p['binding'] != pins or [r['id'] for r in p['rows']] != IDS:
        raise ValueError('prediction binding')
    if action == 'observe':
        import subprocess
        if (HERE / 'observed.json').exists():
            raise FileExistsError('observations already recorded')
        cmd = [sys.executable, '-I', '-S', '-B', __file__, '_reference', '-']
        data = subprocess.check_output(cmd, stdin=subprocess.DEVNULL, timeout=15)
        save('observed.json', dict(rows=json.loads(data), seal=arg))
        return
    ref = read(HERE / 'observed.json')
    if ref['seal'] != arg:
        raise ValueError('unbound observations')
    before = grades(p['rows'], ref['rows'], 'baseline')
    if action == 'baseline':
        save('baseline.json', before)
        return
    sys.path.insert(0, str(ROOT))
    from sieve_live.outcome_headroom import outcome_headroom
    if read(HERE/'baseline.json') != before or read(HERE/'headroom.json') != outcome_headroom(before):
        raise ValueError('incorrect baseline or missing preflight')
    after = grades(p['rows'], ref['rows'], 'diagnostic')
    result = compare(before, after, p['rows'], ref['rows'])
    if action == 'report':
        save('scores.json', result)
    elif action != 'verify' or read(HERE / 'scores.json') != result:
        raise ValueError('invalid action or score mismatch')
    print(json.dumps(result))


if __name__ == '__main__':
    main(*sys.argv[1:])
