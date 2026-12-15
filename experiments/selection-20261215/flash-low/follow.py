from collect import *
import harness as run
def parse(raw,k,n,arm):
 x=raw.strip()
 if x.startswith('```') and x.endswith('```'):x=x.split('\n',1)[1].rsplit('```',1)[0].strip()
 z=json.loads(x)
 assert set(z)==set(T)
 if n==1 and arm=='A':
  for key in z:z[key]['test']=str(z[key]['test'])
 elif n<3:z={key:str(v) for key,v in z.items()}
 if n==3:
  for key,sub in z.items():assert set(sub)=={'choice','note'} and type(sub['choice'])==str and type(sub['note'])==str
 return z
def ask(arm,n,req):
 file=path(arm)/f'answer{n}.json';task=start(arm,n,req)
 if file.exists():
  a=read(file);assert a['accepted'];return json.loads(a['response'])
 pre=read(path(arm)/f'answer{n-1}.json') if n>1 else {}
 events,cursor=finish(task,pre.get('sequence',-1))
 for _ in range(35):
  ss=inspect_session(task);usage=get_usage(ss)
  if not ss['running'] and usage['calls']>=n and usage['total']==usage['daily_check']==usage['cost_check']:break
  time.sleep(.6)
 status=bridge('/tasks/get',taskId=task['taskId'])['task']
 obs=status['observedConfig']
 messages=[x for x in events if x.get('role')=='assistant']
 assert len(messages)==1
 m=messages[0];raw=m['text']
 headers=[x.get('observedConfig',{}) for x in events if x.get('phase')=='request-header']
 calls=[x for x in events if x.get('phase')=='tool-call']
 assert all(obs.get(k)==v for k,v in expected.items()),obs
 assert usage['calls']==n and usage['total']==usage['daily_check']==usage['cost_check'] and usage['total']>0
 assert len(headers)==1 and all(headers[0].get(k)==v for k,v in expected.items())
 assert not calls and not m.get('interrupted') and status['lastTurn']['reason']=='completed'
 cap=[21000,46000,75000][n-1]
 evidence=dict(sessionFingerprint=sha(task['sessionId'].encode()),agentPreset=task['agentPreset'],observed={k:obs[k] for k in expected},message_usage=m.get('usage'),header_count=len(headers),tool_calls=len(calls),sequence=cursor,usage=usage,cap=cap,accepted=usage['total']<=cap,raw=raw)
 try:z=parse(raw,None,n,arm)
 except Exception:
  save(file,dict(**evidence,response=None,format_error=True))
  raise
 save(file,dict(**evidence,response=dump(z)))
 print(arm,n,usage['total'],'of',cap,'accepted',evidence['accepted'],flush=True)
 assert evidence['accepted']
 return z
def main():
 run.validate();run.ask=ask
 for a in 'ABC':
  if (path(a)/'grade-seal.json').exists():continue
  if not (path(a)/'seal.json').exists():run.do_arm(a)
  run.accept(a)
if __name__=='__main__':main()
