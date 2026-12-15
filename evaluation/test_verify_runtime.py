from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import verify_runtime as verify
from verify_runtime import A,B,C


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hashes,cls.data = verify.read_archive()

    def reject(self, path, *parts):
        data = deepcopy(self.data)
        obj = data[path]
        for k in parts[:-2]:
            obj = obj[k]
        obj[parts[-2]] = parts[-1]
        with self.assertRaises(ValueError):
            verify.replay(self.hashes, data)

    def test_clean(self):
        result = verify.replay(self.hashes,self.data)
        self.assertEqual((result['files'], result['cases']), (28,14))
        self.assertEqual(result['groups']['regression']['unknown_ids'], ['K8'])
        self.assertEqual(result['groups']['additional']['unknown_ids'], ['N2'])

    def test_manifest(self):
        with TemporaryDirectory() as d:
            path = Path(d)/verify.MANIFEST
            path.parent.mkdir(parents=True)
            path.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                verify.read_archive(Path(d))

    def test_seal(self):
        self.reject(B+'observed.json','seal','0'*64)
        self.reject(A+'observed.json','prediction_sha256','0'*64)

    def test_rows(self):
        self.reject(B+'observed.json','rows',0,'id','N2')
        self.reject(B+'predictions.json','rows',self.data[B+'predictions.json']['rows'][:-1])

    def test_grades(self):
        self.reject(B+'scores.json','additional','diagnostic','outcomes',1,'PASS')
        self.reject(A+'scores.json','counts','UNKNOWN',0)

    def test_error_attribution(self):
        self.reject(B+'observed.json','rows',1,'error',"unexpected keyword argument 'other'")
        self.reject(A+'observed.json','rows',1,'error','ValueError')
        self.reject(A+'observed.json','rows',1,'observed','YES')

    def test_evidence(self):
        self.reject(A+'predictions.json','channels',0,'verified',False)
        self.reject(B+'predictions.json','files',0,'source_sha256','f'*64)
        self.reject(B+'predictions.json','rows',0,'manual',1,None)
        self.reject(B+'predictions.json','rows',0,'diagnostic','NO')

    def test_controls(self):
        self.reject(B+'observed.json','rows',0,'control',False)
        self.reject(A+'observed.json','rows',0,'control','FAILED')

    def test_authority_and_thresholds(self):
        self.reject(A+'scores.json','business','OPEN')
        self.reject(B+'scores.json','promotion','ALLOWED')
        self.reject(B+'headroom.json','required_wins',4)


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.records = verify.read_archive(
            verify.ROOT, verify.TRANSFER_MANIFEST, verify.TRANSFER_PIN)
        cls.commit = verify.read_archive()[1][A+'contract.json']['docs']['commit']

    def reject(self, name, *parts):
        records = deepcopy(self.records)
        obj = records[C+name+'.json']
        for k in parts[:-2]:
            obj = obj[k]
        obj[parts[-2]] = parts[-1]
        with self.assertRaises(ValueError):
            verify.replay_transfer(self.manifest, records, self.commit)

    def test_all_cohorts(self):
        summary = verify.replay_all()
        self.assertEqual((summary['files'], summary['cases']), (37,22))
        self.assertEqual(summary['groups']['transfer'], dict(
            baseline=4, diagnostic=4, gained=['T1','T2'], lost=['T7','T8'],
            unknown_ids=['T5','T6','T7','T8'], improved_modules=1, transfer_passed=False))

    def test_transfer_manifest(self):
        with TemporaryDirectory() as d:
            path = Path(d)/verify.TRANSFER_MANIFEST
            path.parent.mkdir(parents=True)
            path.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                verify.read_archive(Path(d),verify.TRANSFER_MANIFEST,verify.TRANSFER_PIN)

    def test_receipts(self):
        self.reject('predictions','channels',1,'manual','path','Doc/library/pprint.rst')
        self.reject('predictions','channels',0,'manual','commit','0'*40)
        self.reject('predictions','binding','runner','0'*64)
        self.reject('observed','seal','0'*64)

    def test_swapped_row_or_bad_control(self):
        self.reject('predictions','rows',3,'keyword','sort_keys')
        self.reject('observed','rows',4,'id','T6')
        self.reject('observed','rows',5,'error',"unexpected keyword argument 'different'")
        self.reject('observed','rows',6,'control',False)

    def test_transfer_attribution(self):
        self.reject('scores','changed_modules',2)
        self.reject('scores','lost',[])
        self.reject('scores','modules','heapq','lost_pass',[])
        self.reject('predictions','rows',6,'diagnostic','answer','YES')

    def test_transfer_verdict(self):
        self.reject('scores','transfer_passed',True)
        self.reject('scores','gates','preserved',True)
        self.reject('headroom','required_wins',4)
        self.reject('decision','promotion','ALLOWED')
        self.reject('decision','business','OPEN')


if __name__ == '__main__':
    unittest.main()
