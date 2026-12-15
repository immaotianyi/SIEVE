"""Offline R38/R39 record verifier. Never imports a predictor or invokes a target."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from posixpath import normpath
import re

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'experiments/r40-replay/manifest.json'
PIN = '548a53b8efe03ad0e23178979418ef86ad080b04dab4ab24a8c11223b1053a47'
A = 'experiments/r38-runtime-reference/'
B = 'experiments/r39-forwarding/'


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def read_archive(root=ROOT):
    def verified(relative, expected):
        file = root / relative
        check(file.is_file() and not file.is_symlink(), 'not an archived file: '+relative)
        data = file.read_bytes()
        check(sha256(data).hexdigest() == expected, 'digest mismatch: '+relative)
        return data
    manifest = json.loads(verified(MANIFEST, PIN))
    data = {}
    for name, expected in manifest.items():
        raw = verified(name, expected)
        if name.endswith('.json'):
            data[name] = json.loads(raw)
    return manifest, data


def answer(doc, source):
    for label, span, *_ in (doc, source):
        check(label in ('YES','NO','UNKNOWN'), 'decision vocabulary')
        if label != 'UNKNOWN':
            check(isinstance(span, list) and len(span) == 2 and
                  all(type(n) is int for n in span) and 0 < span[0] <= span[1], 'unbound declaration')
    return doc[0] if doc[0] == source[0] else 'UNKNOWN'


def observation(row, key, original):
    if original:
        check(row['control'] == 'OK' and row['keyword'] == key, 'control or keyword mismatch')
        success = 'result_type' in row and 'error' not in row
        if not success:
            check(row.get('error') == 'TypeError', 'wrong error type')
        message = row.get('message', '')
        reasons = ['unexpected keyword argument']
    else:
        check(row['control'] is True, 'additional control failed')
        success = 'error' not in row
        # R39 retained the message only. TypeError is attested by the recorder,
        # so its original exception class cannot be inferred anew here.
        message = row.get('error', '')
        reasons = ['unexpected keyword argument', 'multiple values for keyword argument']
    if not success:
        check(any(message.endswith(f"{reason} '{key}'") for reason in reasons),
              'unattributed keyword error')
    actual = 'YES' if success else 'NO'
    check(row['observed'] == actual, 'observation disagrees with call record')
    return actual


def grade(prediction, actual):
    if prediction == 'UNKNOWN':
        return 'UNKNOWN'
    return 'PASS' if actual == prediction else 'FAIL'


def check_headroom(values, record):
    n = len(values)
    needed = (7*n+9)//10
    available = n-values.count('PASS')
    check(record == dict(n=n, required_wins=needed, max_wins=available,
                         state='BLOCKED_PROMOTION_UNREACHABLE') and available < needed, 'wrong headroom')


def check_inputs(data, manifest):
    a,b = data[A+'predictions.json'],data[B+'predictions.json']
    for prefix,p in [(A,a),(B,b)]:
        check(p['target_imports'] == 0, 'prediction isolation')
        for name, expected in p['code'].items():
            check(manifest.get(normpath(prefix+name)) == expected, 'code digest mismatch')
        check(data[prefix+'scores.json']['promotion'] == 'NONE', 'promotion changed')
    current = data[B+'observed.json']
    orig = data[A+'observed.json']
    scores = data[A+'scores.json']
    check(orig['prediction_sha256'] == scores['prediction_sha256'] == b['original'] ==
          manifest[A+'predictions.json'], 'original prediction seal')
    check(current['seal'] == manifest[B+'predictions.json'] and
          b['contract'] == manifest[B+'contract.json'], 'additional prediction seal')
    check(scores['observations_sha256'] == manifest[A+'observed.json'], 'original observation seal')
    check(len(a['channels']) == 8 and len(b['files']) == 5, 'channel denominator')
    files = {item['module']:item for item in b['files']}
    check(set(files) == {'base64','statistics','textwrap','json','difflib'}, 'module inventory')
    used = set()
    for record in a['channels']:
        module, route = record['module'], record['route']
        item = files[module]
        check(record['verified'] is True and item['manual_cached'] is True, 'unverified receipt')
        if route == 'manual':
            check(record['blob'] == item['doc_blob'] and record['bytes'] == item['doc_bytes'] and
                  record['commit'] == data[A+'contract.json']['docs']['commit'], 'manual mismatch')
        else:
            check(route == 'installed_source' and record['sha256'] == item['source_sha256'] and
                  record['bytes'] == item['source_bytes'], 'source mismatch')
        used.add((module, route))
    check(len(used) == 8, 'duplicate receipt')
    fresh = data[B+'new-manual.json']
    check(fresh['blob'] == files['difflib']['doc_blob'] and
          fresh['bytes'] == files['difflib']['doc_bytes'] and
          fresh['commit'] == data[A+'contract.json']['docs']['commit'], 'new manual mismatch')
    for item in files.values():
        check(re.fullmatch('[a-f0-9]{64}',item['source_sha256']) and
              re.fullmatch('[a-f0-9]{40}',item['doc_blob']), 'invalid source identity')


def replay(manifest, data):
    check_inputs(data, manifest)
    tasks = data[A+'contract.json']['tasks'] + data[B+'contract.json']['new_tasks']
    p = data[A+'predictions.json']['rows']
    q = data[B+'predictions.json']['rows']
    observed = data[A+'observed.json']['rows'] + data[B+'observed.json']['rows']
    ids = [f'K{i}' for i in range(1,9)] + [f'N{i}' for i in range(1,7)]
    check([t[0] for t in tasks] == ids and len(p) == 8 and len(q) == len(observed) == 14,
          'task denominator')
    old,new = [],[]
    for i,(task,x,y) in enumerate(zip(tasks,q,observed)):
        name, module, function, key = task[:4]
        check(name == x['id'] == y['id'], 'row substitution')
        before = answer(x['original_doc'],x['original_source'])
        after = answer(x['manual'],x['source'])
        check(before == x['baseline'] and after == x['diagnostic'], 'unsupported prediction')
        if i < 8:
            inherited = p[i]
            check([inherited[k] for k in ('id','module','function','keyword')] == task[:4] and
                  inherited['manual'] == x['original_doc'] and inherited['source'] == x['original_source']
                  and before == inherited['answer'], 'baseline drift')
        actual = observation(y,key,i<8)
        old.append(grade(before,actual))
        new.append(grade(after,actual))
    a,b = data[A+'scores.json'],data[B+'scores.json']
    check(a['outcomes'] == old[:8] == data[A+'outcomes.json'] and
          a['counts'] == {k:old[:8].count(k) for k in ('PASS','FAIL','UNKNOWN')}, 'original grades')
    check(a['coverage_passed'] is False and a['business']=='CLOSED' and
          a['independent_semantic_acceptance'] is False, 'scope escalation')
    check(old[8:] == data[B+'additional-baseline.json'], 'additional grades')
    check_headroom(old[:8],data[A+'headroom.json'])
    check_headroom(old[8:],data[B+'headroom.json'])
    recovered = [ids[i] for i in range(8) if old[i]=='UNKNOWN' and new[i]=='PASS']
    losses = [ids[i] for i in range(8) if old[i]=='PASS' and new[i]!='PASS']
    check(recovered == b['recovered_ids'] == ['K5','K7'] and losses == b['losses'] == [], 'recovery claims')
    summary = {}
    for group, s in [('regression',slice(0,8)),('additional',slice(8,None))]:
        summary[group] = {}
        for arm, vec in [('baseline',old[s]),('diagnostic',new[s])]:
            check(b[group][arm] == dict(counts=dict(Counter(vec)),outcomes=vec), 'changed scores')
            summary[group][arm] = vec.count('PASS')
        summary[group]['unknown_ids'] = [i for i,g in zip(ids[s],new[s]) if g=='UNKNOWN']
    check('FAIL' not in new and b['diagnostic_passed'] is True and
          all(v is True for v in b['gates'].values()), 'diagnostic verdict')
    return dict(files=len(manifest),cases=len(tasks),groups=summary,
                promotion='NONE',scope='ARCHIVED_RECORD_CONSISTENCY_ONLY')


if __name__ == '__main__':
    print(json.dumps(replay(*read_archive()),sort_keys=True))
