"""Standalone audit. Add --functional for local execution of the actual adapters."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
from summarize import tables

DATA=Path(__file__).resolve().parent
ROOT=DATA.parents[1]
def read(file):return json.loads(file.read_bytes())
def sums(manifest):
    for line in manifest.read_text().splitlines():
        digest, path=line.split('  ',1)
        f=manifest.parent/path
        assert manifest.parent in f.resolve().parents and f.is_file() and not f.is_symlink(),f
        assert hashlib.sha256(f.read_bytes()).hexdigest()==digest, f
def main():
    if sys.flags.optimize:raise SystemExit('Run without -O')
    assert sys.argv[1:] in ([],['--functional'])
    full=bool(sys.argv[1:])
    for f in ['SHA256SUMS','review/SHA256SUMS','npm-abc/FILES.sha256','flash-max/FILES.sha256','flash-low/LOCK.sha256','single/LOCK.sha256']:
        sums(DATA/f)
    env=dict(os.environ,SIEVE_ROOT=str(ROOT),PYTHONDONTWRITEBYTECODE='1')
    def run(path,*args):
        f=DATA/path
        subprocess.run([sys.executable,'-B',str(f),*args],cwd=f.parent,env=env,check=True)
    for q in ['brief.json','environment.json','catalog.txt','metrics.json','engines.py','harness.py','public.json','hidden.json','design.py','exchange.mjs']:
        assert len({(DATA/a/q).read_bytes() for a in ('astra','flash-max','flash-low','single')})==1,q
    keys=set()
    for a in 'ABC':
        old=DATA/'astra/run'/a
        keys.add(read(old/'identity.json')['id_sha256'])
        for study in ['flash-max','flash-low','single']:
            d=DATA/study/'run'/a
            rec=read(d/'answer1.json')
            end=read(d/'final-usage.json')
            keys.add(end['sessionFingerprint'])
            assert rec['sessionFingerprint']==end['sessionFingerprint']
            assert end['model']==rec['observed'] and end['tokenUsage']==rec['usage']['components']
            assert end['calls']==1 and end['toolCalls']==0 and end['observedEnd']=='idle'
            if study!='single':
                assert not rec['accepted'] and rec['usage']['total']>21000
                assert (old/'request1.json').read_bytes()==(d/'request1.json').read_bytes()
                for key in ('scores.json','identity.json','answer1.json','answer2.json','answer3.json'):
                    assert read(DATA/study/'history'/a/key)==read(old/key)
        assert (DATA/'flash-max/run'/a/'outbound1.txt').read_bytes()==(DATA/'flash-low/run'/a/'outbound1.txt').read_bytes()
    assert len(keys)==12
    for f,text in tables().items():assert (DATA/f).read_text()==text,f
    run('astra/verify.py',*sys.argv[1:])
    for study in ('flash-max','flash-low'):run(study+'/replay_flash.py')
    run('single/verify_decisions.py',*sys.argv[1:])
    if full:run('flash-max/check_old_options.py')
    print('OK: SHA-256, 12 session fingerprints, matched F02 inputs, results, decisions and paired outcomes.')
if __name__=='__main__':main()
