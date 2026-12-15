import ast
import unittest
import json

import predictor as p
import run
from oracle import classify, invoke, CASES


class ReferenceGuards(unittest.TestCase):
    def test_manual_identity(self):
        r = dict(path='Doc/library/x.rst', commit='rev', repo='python/cpython', bytes=1, blob=p.blob(b'x'))
        p.check_manual(b'x', r, 'x', 'rev')
        for key in r:
            with self.assertRaises(ValueError):
                p.check_manual(b'x', dict(r, **{key:None}), 'x', 'rev')
        with self.assertRaises(ValueError):
            p.check_manual(b'y', r, 'x', 'rev')

    def test_manual_absent_or_duplicate(self):
        one = '.. function:: f(a, *, b=1)\n'
        self.assertEqual(p.document(one, 'f', 'b'), ['YES', [1,1]])
        for text in ('', one*2, one.replace('f(', 'af('), '.. function:: f(a[, b])'):
            self.assertEqual(p.document(text, 'f', 'b')[0], 'UNKNOWN')

    def test_manual_wrapped(self):
        self.assertEqual(p.document('X\n.. function:: f(x, *,\n    y=True)\n', 'f', 'y'), ['YES', [2,3]])

    def test_forwarding_and_positional_only(self):
        for signature, key, expected in [('x, /, y', 'x', 'NO'), ('x, **kw', 'y', 'UNKNOWN'),
                                         ('x, /, **kw', 'x', 'UNKNOWN'), ('*, y', 'y', 'YES')]:
            code = ast.parse(f'def f({signature}): pass')
            self.assertEqual(p.source(code, 'f', key)[0], expected)
            self.assertEqual(p.document(f'.. function:: f({signature})', 'f', key)[0], expected)

    def test_decorators_missing_redefined(self):
        for code in ('def g(x): pass', '@wrapper\ndef f(x): pass', 'def f(x): pass\ndef f(y): pass'):
            self.assertEqual(p.source(ast.parse(code),'f','x')[0], 'UNKNOWN')

    def test_disagreement(self):
        for doc in ('YES','NO','UNKNOWN'):
            for src in ('YES','NO','UNKNOWN'):
                self.assertEqual(p.combine(doc,src), doc if doc == src else 'UNKNOWN')

    def test_mutation(self):
        raw = json.dumps({'code':run.hashes()}).encode()
        run.authenticate(raw,run.digest(raw))
        with self.assertRaises(ValueError):
            run.authenticate(raw+b' ',run.digest(raw))
        stale = b'{"code":{}}'
        with self.assertRaises(ValueError):
            run.authenticate(stale,run.digest(stale))

    def test_denominator(self):
        tasks = run.contract()['tasks']
        rows = [dict(id=x[0]) for x in tasks]
        for bad in (rows[:-1], rows[::-1], [rows[0]]*len(rows), rows+[rows[0]]):
            with self.assertRaises(ValueError):
                run.indexed(bad, tasks)

    def test_controls_and_error_attribution(self):
        self.assertEqual(classify(TypeError("got an unexpected keyword argument 'y'"), 'x'), 'UNKNOWN')
        self.assertEqual(classify(ValueError("unexpected keyword argument 'x'"), 'x'), 'UNKNOWN')
        self.assertEqual(classify(TypeError("unexpected keyword argument 'x'"), 'x'), 'NO')
        self.assertEqual(invoke('t', lambda x:x, (), 'x', 1)['observed'], 'UNKNOWN')
        self.assertEqual(invoke('t', lambda x=0:x, (), 'x', 1)['observed'], 'YES')

    def test_oracle_inputs_only(self):
        # Compare definitions and literal arguments. No target function is called.
        tasks=run.contract()['tasks']
        self.assertEqual(len(CASES),len(tasks))
        for row, (i, fn, args, key, value) in zip(tasks, CASES):
            self.assertEqual([i,fn.__module__,fn.__name__,key],row[:4])
            self.assertEqual(args,ast.literal_eval('('+row[4]+',)'))
            self.assertEqual(value,ast.literal_eval(row[5]))

    def test_unknown_and_fail_are_distinct(self):
        self.assertEqual(run.grade('UNKNOWN','NO'), 'UNKNOWN')
        self.assertEqual(run.grade('NO','UNKNOWN'), 'UNKNOWN')
        self.assertEqual(run.grade('YES','NO'), 'FAIL')
        self.assertEqual(run.grade('NO','NO'), 'PASS')


if __name__ == '__main__':
    unittest.main()
