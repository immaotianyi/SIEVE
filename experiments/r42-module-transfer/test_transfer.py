"""Synthetic controls only. No calls to the four target APIs."""
from pathlib import Path
import tempfile
import unittest

import transfer as t


class Controls(unittest.TestCase):
    def setUp(self):
        self.p = [dict(id=i, baseline={'answer':'UNKNOWN'}, diagnostic={'answer':answer})
                  for i, answer in zip(t.IDS, ['YES','NO'] * 4)]
        self.o = [dict(id=p['id'], observed=p['diagnostic']['answer'], control=True)
                  for p in self.p]

    def compare(self):
        return t.compare(t.grades(self.p, self.o, 'baseline'),
                         t.grades(self.p, self.o, 'diagnostic'), self.p, self.o)

    def test_bound_code_and_dataset(self):
        t.binding()
        self.assertEqual((len(set(t.IDS)),len(set(t.MODULES))), (8,4))

    def test_two_recoveries_same_module(self):
        for p in self.p[2:]:
            p['baseline'] = p['diagnostic'].copy()
        self.assertEqual(self.compare()['changed_modules'], 1)
        self.assertFalse(self.compare()['transfer_passed'])
        self.p[2]['baseline']['answer'] = 'UNKNOWN'
        self.assertTrue(self.compare()['transfer_passed'])

    def test_incomplete_references(self):
        self.o[0].update(control=False, observed='UNKNOWN')
        self.assertFalse(self.compare()['transfer_passed'])
        self.o[0]['observed'] = 'YES'
        with self.assertRaises(ValueError):
            self.compare()

    def test_wrong_definite(self):
        self.p[0]['diagnostic']['answer'] = 'NO'
        self.assertFalse(self.compare()['transfer_passed'])

    def test_lost_answer(self):
        self.p[0]['baseline']['answer'] = 'YES'
        self.p[0]['diagnostic']['answer'] = 'UNKNOWN'
        self.assertEqual(self.compare()['lost'], ['T1'])
        self.assertFalse(self.compare()['transfer_passed'])

    def test_single_direction(self):
        for p in self.p[1::2]:
            p['diagnostic']['answer'] = 'UNKNOWN'
        self.assertFalse(self.compare()['transfer_passed'])

    def test_missing_duplicated_permuted(self):
        for rows in [self.o[:-1], self.o[:1]+self.o[:-1], self.o[::-1]]:
            with self.assertRaises(ValueError):
                t.grades(self.p, rows, 'baseline')

    def test_seal_and_alphabet(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / 'data'
            p.write_text('{}')
            pin = t.digest(p)
            p.write_text('[]')
            with self.assertRaises(ValueError):
                t.read(p, pin)
        self.o[0]['observed'] = 'MAYBE'
        with self.assertRaises(ValueError):
            self.compare()
