from collect import *
import harness
def ask(a):
 d=path(a)
 if (d/'answer1.json').exists():return read(d/'answer1.json')
 t=new(a);q=read(d/'request1.json');tag='single-'+a
 assert question(a,read('public-results.json'))==q
 if not (pr/(tag+'-result.json')).exists():
  if not (pr/(tag+'-body.json')).exists():
   x=inspect_session(t);v=x['projections']['values']
   assert x['blank'] and not x['running'] and not sum(v['tokenUsage'].values())
   assert t['agentPreset']==v['agentPreset']=='chat'
   assert v['modelSelection']['next'] in (None,expected)
   config=(Path.home()/'.dsh/profiles/desktop/cordis.patch.yml').read_text()
   assert 'name: "@deepseek-ai/dsh-agent-default-model"\n  config:\n    provider: deepseek-official\n    model: deepseek-flash\n    reasoningEffort: low' in config
  receipt=bridge('/tasks/append',tag,dict(taskId=t['taskId'],kind='instruction',mode='queue',message=q['prompt']))
  assert receipt['accepted']
  print(a,'submitted',flush=True)
 events,seq=finish(t,-1)
 for i in range(35):
  s=inspect_session(t);u=get_usage(s)
  if not s['running'] and u['calls']==1 and u['total']==u['daily_check']==u['cost_check']:break
  time.sleep(.6)
 z=bridge('/tasks/get',taskId=t['taskId'])['task']
 m,=[x for x in events if x.get('role')=='assistant']
 hdr,=[x['observedConfig'] for x in events if x.get('phase')=='request-header']
 assert all(x.get(k)==val for k,val in expected.items() for x in [z['observedConfig'],hdr])
 assert not any(x.get('phase')=='tool-call' for x in events)
 assert z['lastTurn']['reason']=='completed' and not m.get('interrupted')
 assert u['calls']==1 and 0<u['total']==u['daily_check']==u['cost_check']==m['usage']['totalTokens']
 raw=m['text'];response=None;reason=None
 if u['total']>75000:reason='BUDGET_STOP'
 else:
  try:
   st=raw.strip()
   if st.startswith('```') and st.endswith('```'): st=st.split('\n',1)[1][:-3].strip()
   r=json.loads(st)
   assert set(r)==set(T) and all(r[k] in list(q['allowed'][k]+'-') for k in T)
   response=r
  except (ValueError,TypeError,AssertionError,IndexError):reason='INVALID_RESPONSE'
 body=dict(sessionFingerprint=sha(t['sessionId'].encode()),agentPreset='chat',observed={k:hdr[k] for k in expected},message_usage=m['usage'],header_count=1,tool_calls=0,sequence=seq,usage=u,cap=75000,accepted=not reason,reason=reason,raw=raw,response=response)
 save(d/'answer1.json',body);print(a,u['total'],reason,flush=True)
 return body
def main():
 harness.validate()
 for a in 'ABC':
  d=path(a)
  if (d/'grade-seal.json').exists():continue
  if a!='A':assert (path(chr(ord(a)-1))/'gate.json').exists()
  ans=ask(a)
  if ans['accepted']:
   ensure(d/'decision.json',{k:dict(choice=i) for k,i in ans['response'].items()})
  if not (d/'seal.json').exists():save(d/'seal.json',{f.name:sha(f.read_bytes()) for f in sorted(d.glob('*.json'))})
  if ans['accepted']:harness.accept(a)
  else:
   save(d/'vector.json',[None]*8)
   if a!='C':
    proc=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(d/'vector.json')],cwd=ROOT,capture_output=True)
    assert proc.returncode==2
    save(d/'gate.json',dict(code=2,result=json.loads(proc.stdout)))
   save(d/'grade-seal.json',{p.name:sha(p.read_bytes()) for p in sorted(d.glob('*.json'))})
if __name__=='__main__':main()
