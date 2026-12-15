import unittest
import trial


class Controls(unittest.TestCase):
    def setUp(self):
        fields = ('id','module','function','keyword')
        self.p = {'rows':[], 'channels':[]}
        self.obs = []
        for i,case in enumerate(trial.CASES):
            label = 'YES' if i%2==0 else 'NO'
            self.p['rows'].append(dict(zip(fields,case),baseline='UNKNOWN',
                                       diagnostic=label if i<4 else 'UNKNOWN'))
            self.obs.append(dict(id=case[0],control=True,observed=label))
        for module in trial.MODULES:
            collisions = {r[2]:module=='bisect' for r in trial.CASES if r[1]==module}
            self.p['channels'].append(dict(module=module,export_probe=dict(
                status='OBSERVED', collisions=collisions)))

    def passed(self):
        return trial.report(self.p,self.obs)['diagnostic_passed']

    def test_pins_and_positive(self):
        trial.code()
        self.assertTrue(self.passed())

    def test_disclosed_coverage(self):
        self.p['rows'][2]['diagnostic']=self.p['rows'][3]['diagnostic']='UNKNOWN'
        self.assertFalse(self.passed())

    def test_unknown_is_no_credit(self):
        self.assertEqual(trial.report(self.p,self.obs)['diagnostic'].count('PASS'),4)
        self.p['rows'][4]['diagnostic']='YES'
        self.assertFalse(self.passed())

    def test_collision_receipt(self):
        self.p['channels'][-1]['export_probe']=None
        self.assertFalse(self.passed())

    def test_recovery_receipt(self):
        self.p['channels'][0]['export_probe']['collisions']['get_instructions']=True
        self.assertFalse(self.passed())

    def test_failed_control_or_missing(self):
        self.obs[-1]['control']=False
        with self.assertRaises(ValueError):
            self.passed()
        self.obs.pop()
        with self.assertRaises(ValueError):
            self.passed()

    def test_wrong_definite(self):
        self.p['rows'][1]['diagnostic']='YES'
        self.assertFalse(self.passed())

    def test_missing_reference(self):
        self.obs[1]['observed']='UNKNOWN'
        self.assertFalse(self.passed())
