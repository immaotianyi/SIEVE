"""Isolated process. Original and diagnostic rules see identical bytes and costs."""
import ast
import hashlib
import os
import sys
import sysconfig

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, '..', 'r38-runtime-reference'))
sys.path.insert(0, os.path.join(ROOT, '..', '..'))
import predictor as original
from sieve_live import keyword_evidence as candidate


def extract(inputs, old, reference, added, receipts):
    if sys.version_info[:3] != (3, 12, 16):
        raise ValueError('requires CPython 3.12.16')
    tasks = old['tasks'] + added
    rows, files = [], []
    modules = original.MODULES + ('difflib',)
    for name in modules:
        manual = original.read(os.path.join(inputs, name + '.rst'))
        receipt = receipts[name]
        original.check_manual(manual, receipt, name, old['docs']['commit'])
        path = 'json/__init__.py' if name == 'json' else name+'.py'
        data = original.read(os.path.join(sysconfig.get_path('stdlib'), path))
        sha = hashlib.sha256(data).hexdigest()
        if name in original.MODULES:
            r = [x for x in reference['channels'] if x['module'] == name]
            if r[0]['blob'] != receipt['blob'] or r[1]['sha256'] != sha:
                raise ValueError('stale R38 material')
        files.append(dict(module=name, doc_blob=receipt['blob'], source_sha256=sha,
                          path=path, doc_bytes=len(manual), source_bytes=len(data),
                          manual_cached=name in original.MODULES))
        text, tree = manual.decode('utf-8'), ast.parse(data)
        for task_id, module, fn, key, *_ in tasks:
            if name != module:
                continue
            d, s = original.document(text, fn, key), original.source(tree, fn, key)
            a = original.combine(d[0], s[0])
            doc, src = candidate.manual(text, fn, key), candidate.source(tree, fn, key)
            b = original.combine(doc[0], src[0])
            rows.append(dict(id=task_id, baseline=a, diagnostic=b, original_doc=d,
                             original_source=s, manual=doc, source=src))
    if set(sys.modules).intersection(modules):
        raise ValueError('target imported')
    lookup = {r['id']: r for r in rows}
    if len(lookup) != len(tasks) or len(rows) != len(tasks):
        raise ValueError('incorrect row count')
    ordered = [lookup[t[0]] for t in tasks]
    for before, now in zip(reference['rows'], ordered):
        if (before['id'],before['answer'],before['manual'],before['source']) != (
                now['id'],now['baseline'],now['original_doc'],now['original_source']):
            raise ValueError('baseline divergence')
    return dict(files=files, rows=ordered, target_imports=0)


if __name__ == '__main__':
    print(repr(extract(*ast.literal_eval(sys.stdin.read()))))
