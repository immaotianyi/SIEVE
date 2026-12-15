from shared import *
import inspect
sys.path.insert(0,str(ROOT/'desf-preprod'))
from desf import core
D,_=core.frozen()
def candidate():
 src=inspect.getsource(core.review_queue)
 old="for x in out if x['lane']=='community'"
 assert src.count(old)==1
 ctx=vars(core).copy()
 exec(compile(src.replace(old,"for x in out"),"<C: count every reserved seat>",'exec'),ctx)
 return ctx["review_queue"]
def roster(k,arm,metrics,seed='DESF-0.3.1'):
 rows=[{**r,**metrics[r['pkg']]} for r in T[k]['rows']]
 if arm=='A': return [{**r,'lane':'prior'} for r in rows[:6]]
 assert arm in ('B','C')
 rank=core.priority(rows,D['priority_weights']); index={r['repo']:r for r in rank}
 q=(core.review_queue if arm=='B' else candidate())(rank,6,D['discovery_quotas'],seed)
 return [{**index[r['repo']],**r} for r in q]
def target(x):
 if isinstance(x,str):return x
 if isinstance(x,list):return next((target(y) for y in x if target(y)),None)
 if isinstance(x,dict):
  if any(k.startswith('.') for k in x):return target(x.get('.'))
  for k,v in x.items():
   if k in {'node','node-addons','import','module-sync','default'}:return target(v)
def check(m,t):
 if not m.get('version'):return dict(ok=None,issues=['missing'],size=None,lic=None)
 issues=[]; unknown=[]
 lic=m.get('license')
 if not lic:unknown.append('license')
 elif lic not in ('MIT','ISC','BSD-2-Clause','BSD-3-Clause','Unlicense','0BSD','Apache-2.0'):issues.append('license')
 for k in ['peerDependencies','dependencies','optionalDependencies','scripts','gypfile']:
  if m.get(k):issues.append(k)
 dist=m.get('dist',{})
 if not dist.get('integrity'):unknown.append('integrity')
 n=dist.get('unpackedSize')
 if not isinstance(n,int) or n<0:unknown.append('size')
 elif n>t['cap']:issues.append('size')
 if t['types'] and not re.search(r'\.d\.(?:ts|mts|cts)$',str(m.get('types') or m.get('typings') or '')):issues.append('types')
 exp=m.get('exports')
 entry=target(exp) if exp is not None else m.get('main') or 'index.js'
 if entry and exp is None and not Path(entry).suffix:entry+='.js'
 if not entry or not re.search(r'\.(js|mjs|cjs)$',entry):issues.append('entry')
 return dict(ok=False if issues else None if unknown else True,issues=issues,unknown=unknown,size=n,lic=lic,entry=entry)
def pick(rows):
 return min(((r['size'],r['pkg']) for r in rows if r['ok'] is True),default=(None,None))[1]
def exchange(path,op,x):
 return json.loads(subprocess.check_output(['node',str(H/'exchange.mjs'),str(ROOT),str(path),op],input=json.dumps(x).encode()))
def task(k,arm,metrics,outdir):
 t=T[k];begin=time.perf_counter()
 q=roster(k,arm,metrics); assert len(set(x['pkg'] for x in q))==6
 sid=arm+'-'+k; d=outdir/sid; budget=core.Budget(6) if arm!='A' else None
 statements=dict(capability='Published manifest passes the static packaging checklist',licence='License identifier on the frozen list',security='Independent security review completed',integration='Real integration tests have passed')
 req=[dict(id=f"p{i}_{a}",statement=x['pkg']+' - '+text) for i,x in enumerate(q) for a,text in statements.items()]
 start=dict(task_id=sid,question=f"{t['label']} / Node 24, max {t['cap']} B, declarations {t['types']}. Apply ABC-01 to find the smallest candidate for further review.",requirements=req,max_actions=6,review_note=None)
 if budget:exchange(d,'start',start)
 result=dict(task_id=sid,actions=[],claims=[],stop_reason='COMPLETED')
 rows=[]; ledger=None
 for i,r in enumerate(q):
  p=r['pkg'];file=H/'snap'/(key(p)+'.json')
  if budget: assert budget.reserve(p)
  data=file.read_bytes();m=json.loads(data);c=check(m,t)
  status=lambda x:'UNKNOWN' if x==None else 'VERIFIED' if x else 'FAILED'
  flags={'capability':status(c['ok']),'licence':status(('license' not in c['issues']) if c['lic'] else None)}
  states=core.normalize_claims(flags) if budget else {**flags,'security':'UNKNOWN','integration':'UNKNOWN'}
  assert states['security']==states['integration']=='UNKNOWN'
  rows.append(dict(**r,**c,version=m.get('version'),local_bytes=len(data),manifest_sha256=sha(data),states=states))
  result['actions'].append(dict(kind='FETCH',outcome='OK' if m.get('version') else 'FAILED'))
  for a,v in states.items():
   l=[dict(locator='https://registry.npmjs.org/'+p.replace('/','%2f')+'/'+str(m.get('version'))+' sha256(reduced)='+sha(data),strength='E1',action_index=i)]
   result['claims'].append(dict(id=f'p{i}_{a}',state={'VERIFIED':'SUPPORTED_REPORTED','FAILED':'CONTRADICTED_REPORTED','UNKNOWN':'UNKNOWN'}[v],evidence=l if v=='VERIFIED' else [],counterevidence=l if v=='FAILED' else []))
 answer=pick(rows)
 if budget:
  assert len(budget.events)==6 and core.stop(6,6)=='STOP_BUDGET'
  ledger=exchange(d,'finish',result)
 return dict(choice=answer,rows=rows,session=ledger,charged=6,local_ms=round((time.perf_counter()-begin)*1000,3))
if __name__=='__main__':
 arm=sys.argv[1]; g=get('github.json');outdir=H/'private'/'sessions';outdir.mkdir(parents=True,exist_ok=True,mode=0o700)
 decisions={k:task(k,arm,g,outdir) for k in T}
 put('run/'+arm+'.json',decisions)
