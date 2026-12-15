from design import *
from engines import probe
def validate():
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()=='d61af96cf6b64fa03fc82552c5b940b1e0e2ec70'
 for s in (H/'LOCK.sha256').read_text().splitlines():
  h,p=s.split('  ',1);assert sha((H/p).read_bytes())==h,p
def ask(arm,idx,obj):
 d=H/'run'/arm;d.mkdir(mode=0o700,parents=True,exist_ok=True)
 tmp=d/'ask.tmp'
 save(tmp,obj);tmp.rename(d/f'request{idx}.json')
 print('awaiting',arm,idx,flush=True)
 for _ in range(1900):
  if (d/f'answer{idx}.json').exists():break
  time.sleep(.4)
 v=read(d/f'answer{idx}.json')
 assert v['accepted'] and v['usage']['total']['totalTokens']<=[21000,46000,75000][idx-1]
 z=json.loads(v['response']);assert set(z)==set(T)
 return z
def exchange(arm,k,cmd,payload):
 d=H/'private'/(arm+'-'+k)
 return json.loads(subprocess.check_output(['node',str(H/'exchange.mjs'),str(ROOT),str(d),cmd],input=dump(payload).encode()))
def begin(arm,k,sel):
 req=[dict(id=i+'_'+name,statement=i+' '+T[k][i]['method']+' — '+st) for i in sel for name,st in [('capability','passes both requested functional probes'),('licence','licensing confirmed for deployment'),('security','independent security review passed'),('integration','end-to-end integration verified')]]
 return exchange(arm,k,'start',dict(task_id=arm+'-'+k,question=BR[k][0],max_actions=12,requirements=req,review_note=None))
def end(arm,k,sel,logs):
 acts=[];claims=[];flags={}
 for i in sel:
  ok=all(x[k]['calls'][i]['ok'] for x in logs)
  flags[i]=core.normalize_claims({'capability':'VERIFIED' if ok else 'FAILED'})
  supporting=[];negative=[]
  for j,x in enumerate(logs):
   v=x[k]['calls'][i]
   (supporting if v['ok'] else negative).append(dict(locator=f'run/{arm}/probe{j+1}.json {k}.{i} #{sha(dump(v).encode())}',strength='E4',action_index=len(acts)))
   acts.append(dict(kind='TEST',outcome='OK'))
  for key,value in flags[i].items():
   claims.append(dict(id=i+'_'+key,state={'VERIFIED':'SUPPORTED_REPORTED','FAILED':'CONTRADICTED_REPORTED','UNKNOWN':'UNKNOWN'}[value],evidence=supporting if key=='capability' else [],counterevidence=negative if key=='capability' else []))
 return dict(verification=flags,diagnostic=exchange(arm,k,'finish',dict(task_id=arm+'-'+k,actions=acts,claims=claims,stop_reason='COMPLETED')))
def do_arm(a):
 first=ask(a,1,brief(a));sel,menu=extract(a,first)
 d=H/'run'/a
 save(d/'queue.json',dict(selected=sel,records={k:shortlist(k,a) for k in T}))
 budgets={k:core.Budget(12) for k in T}
 if a!='A':
  for k in T:begin(a,k,sel[k])
 logs=[];ids=menu
 for j in (1,2):
  obs={}
  for k,letters in sel.items():
   assert ids[k] in list('1234') and (j==1 or ids[k]!=menu[k])
   calls={}
   for i in letters:
    if a!='A':assert budgets[k].reserve(f'{k}-{i}-{ids[k]}')
    calls[i]=probe(k,i,PUB[k][int(ids[k])-1])
   obs[k]=dict(test=ids[k],calls=calls)
  save(d/f'probe{j}.json',obs);logs.append(obs)
  if j==2 and a!='A':
   receipts={}
   for k in T:
    assert len(budgets[k].events)==12
    receipts[k]=end(a,k,sel[k],logs)
   save(d/'exchange.json',receipts)
  ids=ask(a,j+1,feedback(sel,menu,obs,j+1))
 assert all(ids[k]['choice'] in list(sel[k]+'-') for k in T)
 save(d/'decision.json',ids)
 save(d/'seal.json',{x.name:sha(x.read_bytes()) for x in sorted(d.glob('*.json'))})
 print(a,'sealed',flush=True)
def accept(arm):
 d=H/'run'/arm
 choices=read(d/'decision.json')
 hidden=read('hidden.json')
 if not (H/'run'/'reference.json').exists():
  grid={k:{i:[probe(k,i,c) for c in hidden[k]] for i in T[k]} for k in T}
  save('run/reference.json',grid)
 ref=read('run/reference.json')
 rpt={}
 for k in T:
  i=choices[k]['choice']
  eligible=[m for m,values in ref[k].items() if all(v['ok'] for v in values)]
  real=[] if i=='-' else [probe(k,i,c) for c in hidden[k]]
  valid=not real or [(v['ok'],v['actual']) for v in real]==[(v['ok'],v['actual']) for v in ref[k][i]]
  issue=any(v.get('exception') in ['FileNotFoundError','TimeoutExpired','AssertionError','ImportError','ModuleNotFoundError','PermissionError','NameError','AttributeError'] for row in ref[k].values() for v in row)
  state='unknown' if not valid or issue else ('miss' if eligible else 'correct_reject') if i=='-' else 'success' if all(v['ok'] for v in real) else 'bad_pick'
  result='UNKNOWN' if state=='unknown' else 'PASS' if state in ('correct_reject','success') else 'FAIL'
  rpt[k]=dict(eligible=eligible,chosen=i,checks=real,state=state,passed=sum(v['ok'] for v in real),result=result)
 save(d/'scores.json',rpt)
 save(d/'vector.json',[rpt[k]['result'] for k in T])
 if arm!='C':
  z=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(d/'vector.json')],cwd=ROOT,capture_output=True)
  assert z.returncode in (0,2)
  save(d/'gate.json',dict(code=z.returncode,result=json.loads(z.stdout)))
 save(d/'grade-seal.json',{x.name:sha(x.read_bytes()) for x in sorted(d.glob('*.json'))})
 print(arm,'graded',flush=True)
if __name__=='__main__':
 validate()
 try:
  for a in 'ABC':
   do_arm(a);accept(a)
 except BaseException:
  (H/'run'/'stop').touch()
  raise
