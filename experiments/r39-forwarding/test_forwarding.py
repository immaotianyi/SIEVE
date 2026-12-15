import ast
import sys
import unittest
from pathlib import Path
import run
import observe

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sieve_live.keyword_evidence import source, manual

SAMPLE = """class C:
 def __init__(self, fixed=1, option=2): pass
def f(**kw):
 obj = C(fixed=3, **kw)
 return obj.value()
"""


def detect(text, key='option'):
    return source(ast.parse(text), 'f', key)[0]


class Guards(unittest.TestCase):
    def test_positive_and_duplication(self):
        self.assertEqual(detect(SAMPLE), 'YES')
        self.assertEqual(detect(SAMPLE, 'fixed'), 'NO')
        self.assertEqual(detect(SAMPLE, 'missing'), 'NO')

    def test_ambiguous_target(self):
        for text in [SAMPLE.replace('obj = C(', 'obj = factory('),
                     SAMPLE.replace('f(**kw)', 'f(C, **kw)'),
                     SAMPLE.replace('obj = C(', 'obj = ns.C('),
                     SAMPLE+'\nC = other\n', SAMPLE+'\nfrom other import C\n',
                     SAMPLE.replace('obj = C(', 'obj = C(**x, ')]:
            self.assertEqual(detect(text), 'UNKNOWN')

    def test_no_branch_or_mutation(self):
        for change in ['kw.clear()', 'if flag: return None', 'kw = {}', 'del kw["option"]']:
            self.assertEqual(detect(SAMPLE.replace(' obj =', ' '+change+'\n obj =')), 'UNKNOWN')

    def test_no_inheritance_decorators_or_dynamic_constructor(self):
        for text in [SAMPLE.replace('class C:', 'class C(Base):'), '@d\n'+SAMPLE,
                     SAMPLE.replace(' def __init__',' @dec\n def __init__'),
                     SAMPLE.replace(' def __init__',' def __new__(cls): pass\n def __init__'),
                     SAMPLE.replace('option=2','**kwargs'), SAMPLE.replace('fixed=1','required, fixed=1')]:
            self.assertEqual(detect(text), 'UNKNOWN')

    def test_sibling_not_forwarded(self):
        self.assertEqual(detect(SAMPLE.replace('return obj.value()', 'return 0')), 'UNKNOWN')

    def test_multiline(self):
        s='.. function:: f(a, *, '+chr(92)+'\n                option=" [...]")\n'
        self.assertEqual(manual(s,'f','option'), ['YES',[1,2]])
        self.assertEqual(manual(s+s,'f','option')[0],'UNKNOWN')
        self.assertEqual(manual('.. function:: f(a,\n\n  b)','f','b')[0],'UNKNOWN')
        self.assertEqual(manual('.. function:: f(a, **kw)','f','q')[0],'UNKNOWN')

    def test_oracle_identity(self):
        self.assertEqual([x[:4] for x in run.tasks()[1]],[[i,f.__module__,f.__name__,key]
                         for i,f,_,key,_ in observe.cases()])

    def test_accounting(self):
        a = [{'id':'x','a':'YES'}]
        b = [{'id':'x','observed':'UNKNOWN'}]
        self.assertEqual(run.outcomes(a,b,'a'),['UNKNOWN'])
        for bad in [[], b*2, [dict(id='y',observed='YES')], [dict(id='x',observed='ok')]]:
            with self.assertRaises(ValueError):
                run.outcomes(a,bad,'a')


if __name__ == '__main__':
    unittest.main()
