"""Offline checks: no access to a model, bridge, personal workspace or API."""
import sys,hashlib,json
from pathlib import Path
from verify_local import audit
from base import H,read,sha,T
def check():
 assert sys.flags.optimize==0
 assert audit()==3
 old=read('history/totals.json')
 for a in 'ABC':
  d=H/'run'/a
  q=read(d/'request1.json')
  assert sha((d/'request1.json').read_bytes())==old[a]['first_request_sha256']
  msg=(d/'outbound1.txt').read_text()
  assert msg.endswith(q['prompt'])
  for i in [1,2,3]:
   path='history/'+a+'/answer'+str(i)+'.json'
   x=read(path)['usage']['total']
   assert x['inputTokens']+x['outputTokens']==x['totalTokens']<= [21000,46000,75000][i-1]
   if i==3:assert x['totalTokens']==old[a]['total']
  ref=read('history/'+a+'/scores.json')
  for k,v in ref.items():
   assert len(v['checks'])==5 and v['result']=='PASS'
   for j,r in enumerate(v['checks']):
    assert r['ok'] and json.dumps(r['actual'],sort_keys=True)==json.dumps(read('hidden.json')[k][j][1],sort_keys=True)
  print(a,'historical pass',sum(v['passed'] for v in ref.values()),'of 40')
 print('Checked three session fingerprints, stage limits, historical observations and common first-round prompts.')
if __name__=='__main__':check()
