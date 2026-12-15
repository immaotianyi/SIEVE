"""Offline replay (temporary private local sessions, network adapters excluded)."""
import argparse,sys,os,tempfile,pathlib,shutil,subprocess,json,hashlib
h=pathlib.Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('sieve',type=pathlib.Path,help='Local pinned SIEVE checkout at d61af96')
s=p.parse_args().sieve.resolve()
assert sys.flags.optimize==0
assert all((h/n).exists() for n in ['run','ref','snap'])
for row in (h/'FILES.sha256').read_text().splitlines():
 expected,f=row.split('  ',1);v=h/f
 assert h in v.resolve().parents and hashlib.sha256(v.read_bytes()).hexdigest()==expected,f
print('checked package hashes',flush=True)
env=dict(os.environ,SIEVE_ROOT=str(s),PYTHONDONTWRITEBYTECODE='1')
env.pop('NODE_OPTIONS',None)
with tempfile.TemporaryDirectory() as d:
 dst=pathlib.Path(d)/'copy'
 shutil.copytree(h,dst,ignore=shutil.ignore_patterns('run','private','__pycache__'))
 for what in ['run','analyze']:
  subprocess.run([sys.executable,'-B',str(dst/(what+'.py'))],env=env,check=True,cwd=dst)
 for f in (h/'run').glob('*.json'):
  if f.name.endswith('-seal.json'):continue
  def canonical(file):
   o=json.loads(file.read_bytes())
   if file.stem in ('A','B','C'):
    for r in o.values():r.pop('local_ms')
   if file.stem=='summary':
    for a in 'ABC':o[a].pop('local_ms')
   return o
  assert canonical(f)==canonical(dst/'run'/f.name),f.name
print('MATCH: all rosters, observations, forecasts, evaluations, gates, and sensitivity results. Timing excluded.')
