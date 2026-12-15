from base import *
def decode(raw,n,a):
 s=raw.strip()
 if s.startswith('```') and s.endswith('```'):s=s.split('\n',1)[1].rsplit('```',1)[0].strip()
 o=json.loads(s);assert set(o)==set(T)
 if n==1 and a=='A':
  for i in o:o[i]['test']=str(o[i]['test'])
 elif n<3:o={k:str(v) for k,v in o.items()}
 return o
def audit():
 for name in ('LOCK.sha256','FILES.sha256'):
  f=H/name
  if not f.exists() and name=='FILES.sha256':continue
  for line in f.read_text().splitlines():
   h,key=line.split('  ',1)
   assert H in (H/key).resolve().parents and sha((H/key).read_bytes())==h,key
 ids=set();cost=0
 for arm in 'ABC':
  d=H/'run'/arm
  if not (d/'grade-seal.json').exists():continue
  for name in ('seal','grade-seal'):
   for key,h in read(d/(name+'.json')).items():assert sha((d/key).read_bytes())==h
  old=0;previous={}
  for n,file in enumerate(sorted(d.glob('answer*.json')),1):
   rec=read(file);ident=rec['sessionFingerprint'];u=rec['usage'];t=u['components']
   if n==1:assert ident not in ids;ids.add(ident);who=ident
   assert who==ident and rec['observed']==dict(provider='deepseek-official',model='deepseek-flash',reasoningEffort='low')
   assert rec['tool_calls']==0 and rec['header_count']==1
   assert u['calls']==n and sum(t.values())==u['total']==u['daily_check']==u['cost_check']
   msg=rec.get('message_usage')
   if msg:
    assert u['total']-old==msg['totalTokens']
    for k,v in t.items():assert v-previous.get(k,0)==msg.get('inputTokens' if k=='uncachedInputTokens' else k)
   previous=t;old=u['total']
   assert rec['cap']==(21000,46000,75000)[n-1] and rec['accepted']==(u['total']<=rec['cap'])
   assert decode(rec['raw'],n,arm)==json.loads(rec['response'])
   if not rec['accepted']:assert not (d/f'request{n+1}.json').exists()
  if (d/'disposition.json').exists():
   assert not rec['accepted'] and read(d/'vector.json')==[None]*8 and not (d/'scores.json').exists()
   if arm!='C':assert read(d/'gate.json')['result']['state']=='BLOCKED_INCOMPLETE_BASELINE'
  else:assert rec['accepted'] and n==3 and (d/'scores.json').is_file()
  print(arm,'requests',n,'cumulative',old,'budget_pass',rec['accepted'])
  cost+=old
 print(len(ids),'separate sessions, token sum',cost)
 return len(ids)
if __name__=='__main__':
 assert sys.flags.optimize==0 and audit()==3
