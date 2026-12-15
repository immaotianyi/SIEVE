import ast
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sieve_live import stdlib_binding as binding
from sieve_live._stdlib_exports import snapshot

SIMPLE = 'def merge(*items, reverse=False): pass\n'
STAR = 'from _heapq import *\n'
QUERIES = [('merge', 'reverse'), ('merge', 'sorted')]


def classify(code, module='heapq'):
    answers, _ = binding.assess(module,ast.parse(code),QUERIES)
    return [a[0] for a in answers]


class Controls(unittest.TestCase):
    def test_actual_shadow(self):
        pair = ast.parse('def bisect_left(a, bad=None): pass\nfrom _bisect import *')
        answers, receipt = binding.assess('bisect',pair,[('bisect_left','bad')])
        self.assertEqual(answers[0][0], 'UNKNOWN')
        self.assertEqual(receipt['collisions'], {'bisect_left': True})

    def test_public_and_explicit(self):
        self.assertEqual(snapshot({'a':1,'_b':2}), ('public',['a']))
        self.assertEqual(snapshot({'a':1,'_b':2,'__all__':['_b']}), ('__all__', ['_b']))

    def test_uncertain_namespace(self):
        for case in [{'__getattr__':1},{'__dir__':1},{'__all__':['missing']},
                     {'__all__':'a'}, {'__all__':[42]}, {'__all__':None}]:
            with self.assertRaises(ValueError):
                snapshot(case)

    def test_mixed_queries_and_original_ast(self):
        tree = ast.parse(SIMPLE+STAR)
        original = ast.dump(tree,include_attributes=True)
        with patch.object(binding,'probe',return_value={'names':['not_merge']}) as p:
            rows, info = binding.assess('heapq',tree,QUERIES)
            self.assertEqual([r[0] for r in rows],['YES','NO'])
            self.assertEqual(info['star_lines'],[2])
            p.assert_called_once_with('heapq')
        self.assertEqual(ast.dump(tree,include_attributes=True),original)

    def test_unsupported_wildcards(self):
        with patch.object(binding,'probe') as p:
            for stmt in ['from ._heapq import *','from other import *',STAR+'from missing import *']:
                self.assertEqual(classify(SIMPLE+stmt),['UNKNOWN']*2)
            self.assertEqual(classify(SIMPLE+STAR,'unknown'),['UNKNOWN']*2)
            p.assert_not_called()

    def test_explicit_bindings(self):
        with patch.object(binding,'probe') as p:
            for extra in ['merge = 3', 'del merge', SIMPLE,'from other import x as merge',
                          'if cond:\n merge = other','try: pass\nexcept Exception as merge: pass',
                          'globals()["merge"] = other','exec(code)']:
                self.assertEqual(classify(SIMPLE+STAR+extra),['UNKNOWN']*2,extra)
            if sys.version_info >= (3,10):
                self.assertEqual(classify(SIMPLE+STAR+'match x:\n case merge: pass'),['UNKNOWN']*2)
            p.assert_not_called()

    def test_unobserved(self):
        with patch.object(subprocess,'check_output',side_effect=subprocess.TimeoutExpired('x',5)):
            self.assertEqual(classify(SIMPLE+STAR),['UNKNOWN']*2)
        for value in [b'{}', b'invalid', b'null']:
            with patch.object(subprocess,'check_output',return_value=value):
                self.assertEqual(classify(SIMPLE+STAR),['UNKNOWN']*2)

    def test_decorator_and_forwarding(self):
        with patch.object(binding,'probe') as p:
            self.assertEqual(classify('@replace\n'+SIMPLE+STAR),['UNKNOWN']*2)
            self.assertEqual(classify('def merge(**kw): pass\n'+STAR),['UNKNOWN']*2)
            p.assert_not_called()

    def test_original_behavior(self):
        with patch.object(binding,'probe') as p:
            self.assertEqual(classify(SIMPLE),['YES','NO'])
            self.assertEqual(classify('def other(): pass'),['UNKNOWN']*2)
            p.assert_not_called()
