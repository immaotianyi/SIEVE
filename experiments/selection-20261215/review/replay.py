"""Reproduce local checks from the pinned SIEVE root, with no network requests."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

src = Path(__file__).resolve().parent
revision = 'd61af96cf6b64fa03fc82552c5b940b1e0e2ec70'
def get(p):
    return json.loads(p.read_bytes())
def cmd(*args, **kwargs):
    return subprocess.check_output(args, **kwargs)
def require(ok, message):
    if not ok:
        raise ValueError(message)

require(cmd('git','rev-parse','HEAD').decode().strip()==revision,'use the specified SIEVE revision')
require(not cmd('git','status','--porcelain','--untracked-files=no').strip(),'use a clean checkout')
with TemporaryDirectory(prefix='sieve-review-') as d:
    work = Path(d)
    for name in ('pool.json','metadata.json','diagnostic-plan.json'):
        shutil.copyfile(src/name,work/name)
    for stage, result in [('select_pool','selection'), ('sensitivity','sensitivity'), ('diagnostic','diagnostic')]:
        script=work/(stage+'.py')
        shutil.copyfile(src/script.name,script)
        cmd(sys.executable,'-B',script)
        require(get(work/(result+'.json'))==get(src/(result+'.json')),stage)
        print(stage,'OK')
    observed=json.loads(cmd('node','--input-type=module',input=(src/'paired.mjs').read_bytes(),env={**os.environ,'TMPDIR':d}))
    require(observed==get(src/'exchange-controls.json'),'Exchange controls')
    print('Exchange paired controls OK')
    gates=get(src/'gates.json')
    for condition in gates['preflight']:
        n, count=condition['n'],condition['passes']
        p=work/'baseline.json'
        if n==8:
            p=Path('experiments/r42-module-transfer/baseline.json')
        else:
            p.write_text(json.dumps(['PASS']*count+['UNKNOWN']*(n-count)))
        process=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',p],capture_output=True)
        require(dict(passes=count,exit=process.returncode,**json.loads(process.stdout))==condition,'preflight')
    require(json.loads(cmd('./sieve','--verify-evidence'))==gates['archive'],'archive')
    print('Headroom and archive OK')
    pairs=get(Path('experiments/snowball-r12-runtime/recorded-results.json'))['pairs']
    for arm,cost in get(src/'R12.json').items():
        rows=[p['arms'][arm] for p in pairs]
        require(all(sum(r[k] for r in rows)==cost[k] for k in ('acquisition','data_requests','total')),'R12 costs')
        require(sum(r['outcome']=='PASS' for r in rows)==cost['passed'],'R12 outcomes')
    print('R12 accounting OK')
