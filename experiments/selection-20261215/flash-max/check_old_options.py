from base import *
from engines import probe
from design import shortlist
def run():
 cases=read('hidden.json')
 q={a:read(f'history/{a}/queue.json')['selected'] for a in 'ABC'}
 z={}
 for k in T:
  opts={}
  for i in T[k]:
   r=[probe(k,i,c) for c in cases[k]]
   opts[i]=sum(x['ok'] for x in r)
  eligible=[i for i,v in opts.items() if v==5]
  assert eligible==read('history/A/scores.json')[k]['eligible']
  for a in 'BC':assert q[a][k]==''.join(i['repo'][-1] for i in shortlist(k,a))
  z[k]=dict(passed=opts,eligible=eligible,fixed_queue={a:q[a][k] for a in 'BC'},qualified_available={a:len(set(eligible)&set(q[a][k])) for a in 'BC'})
 return z
if __name__=='__main__':
 z=run()
 if (H/'control.json').exists():assert read('control.json')==z
 else:save('control.json',z)
 print('64 adapters × 5 cases match historical eligibility. This check makes no Flash selection.')
