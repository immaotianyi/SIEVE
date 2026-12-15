"""Only talks to Codex via local ephemeral app-server. No benchmark execution."""
from client import Runner,MODEL,H
import time,os,json,hashlib,sys
def record(p,x):
 tmp=p.with_suffix('.writing')
 with tmp.open('x') as f:json.dump(x,f,ensure_ascii=False,indent=1)
 assert not p.exists();tmp.rename(p)
def wait(f):
 for _ in range(2100):
  if (H/'run'/'stop').exists():raise RuntimeError('harness stopped')
  if f.exists():return json.loads(f.read_bytes())
  time.sleep(.2)
 raise TimeoutError('request timeout')
def loop():
 root=H/'run'; seen=set()
 for j,arm in enumerate('ABC'):
  here=root/arm
  first=wait(here/'request1.json')
  if j: assert (root/'ABC'[j-1]/'gate.json').exists()
  s=Runner()
  try:
   info=s.start()
   assert info['model']==MODEL and info['effort']=='medium' and info['ephemeral'] and info['id_sha256'] not in seen
   seen.add(info['id_sha256']);record(here/'identity.json',info)
   before=0
   for idx,limit in enumerate([21000,46000,75000],1):
    req=first if idx==1 else wait(here/f'request{idx}.json')
    assert set(req)=={'prompt','schema'} and len(req['prompt'])<20000
    a=s.turn(req['prompt'],req['schema'])
    met=a['usage'];tot=met['total'];n=tot['totalTokens']
    good=n<=limit and n==tot['inputTokens']+tot['outputTokens'] and n-before==met['last']['totalTokens'] and a['updates']==1
    a.update(accepted=good,cap=limit)
    record(here/f'answer{idx}.json',a)
    assert good,'over cap / usage unverified'
    before=n
    print(arm,idx,n,flush=True)
  finally:s.close()
if __name__=='__main__':loop()
