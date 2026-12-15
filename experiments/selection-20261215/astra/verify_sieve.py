"""Optionally rerun SIEVE scheduling, comparison gating and Exchange on the recorded probes."""
from pathlib import Path
import tempfile,os,sys,shutil,subprocess,json
original=Path(__file__).resolve().parent
if __name__=='__main__':
 assert sys.flags.optimize==0
 if len(sys.argv)>1:
  root=Path(sys.argv[1]).resolve()
  with tempfile.TemporaryDirectory() as tmp:
   bench=Path(tmp)/'evidence'
   shutil.copytree(original,bench,ignore=shutil.ignore_patterns('private','empty','schemas','__pycache__'))
   (bench/'private').mkdir(mode=0o700);(bench/'empty').mkdir()
   subprocess.run([sys.executable,'-B',str(bench/'verify_sieve.py')],env=dict(os.environ,SIEVE_ROOT=str(root)),check=True,cwd=bench)
 else:
  if not os.environ.get('SIEVE_ROOT'):raise SystemExit('Please specify the path to SIEVE')
  from harness import *
  validate()
  for a in 'ABC':
   d=H/'run'/a
   assert brief(a)==read(d/'request1.json')
   sel,menu=extract(a,json.loads(read(d/'answer1.json')['response']))
   assert sel==read(d/'queue.json')['selected']
   logs=[]
   for n in (1,2):
    logs.append(read(d/f'probe{n}.json'))
    assert feedback(sel,menu,logs[-1],n+1)==read(d/f'request{n+1}.json')
   if a!='A':
    receipts=read(d/'exchange.json')
    for k in T:
     assert shortlist(k,a)==read(d/'queue.json')['records'][k]
     begin(a,k,sel[k]);assert end(a,k,sel[k],logs)==receipts[k]
   if a!='C':
    x=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(d/'vector.json')],cwd=ROOT,capture_output=True)
    assert dict(code=x.returncode,result=json.loads(x.stdout))==read(d/'gate.json')
  print('Matched all nine outbound prompts, 16 SIEVE queues, 16 Exchange receipts and two outcome gates.')
