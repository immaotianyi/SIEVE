"""Audit the signed-off local inputs and rerun the functional adapters offline.
No agent, credentials, network requests or new model tokens are needed."""
import json,sys,hashlib,collections,math,os
from pathlib import Path
from base import H,sha,read,T,dump
def frozen():
 for name in ['FILES.sha256','LOCK.sha256','initial/LOCK.sha256']:
  p=H/name
  if not p.exists() and name=='FILES.sha256':continue
  for row in p.read_text().splitlines():
   expect,path=row.split('  ',1);f=p.parent/path
   if name.startswith('initial/') and not f.exists():f=H/path
   assert f.is_file() and H in f.resolve().parents and sha(f.read_bytes())==expect,(name,f)
def sign(v1,v2):
 w=l=u=t=0
 for a,b in zip(v1,v2,strict=True):
  if 'UNKNOWN' in (a,b):u+=1
  elif a==b:t+=1
  elif b=='PASS':w+=1
  else:l+=1
 p=None if not w+l else min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
 return dict(wins=w,losses=l,ties=t,unknown=u,p=p)
def audit():
 frozen();ids=[];v={};S={};bad={};queue={}
 hidden=read('hidden.json');public=read('public.json');oracle=read('run/reference.json')
 assert all({dump(c[0]) for c in hidden[k]}.isdisjoint({dump(c[0]) for c in public[k]}) for k in T)
 def same(a,b):return json.dumps(a,sort_keys=True)==json.dumps(b,sort_keys=True)
 for k,items in oracle.items():
  assert set(items)==set(T[k])
  for i,z in items.items():
   assert len(z)==5
   for e,r in zip(hidden[k],z,strict=True):assert r['ok']==same(e[1],r['actual'])
 for arm in 'ABC':
  d=H/'run'/arm
  for seal in ('seal','grade-seal'):
   for path,h in read(d/(seal+'.json')).items():assert sha((d/path).read_bytes())==h
  ident=read(d/'identity.json');ids.append(ident['id_sha256'])
  assert ident['provider']=='openai' and ident['effort']=='medium' and ident['model']=='gpt-6.3-astra' and ident['ephemeral']
  acc=collections.Counter()
  for n,cap in enumerate((21000,46000,75000),1):
   ans=read(d/f'answer{n}.json')
   assert ans['accepted'] and ans['cap']==cap and ans['updates']==1
   assert set(ans['items'])<={'userMessage','agentMessage','reasoning','plan'}
   y=ans['usage']['last']; acc.update(y);z=ans['usage']['total'];assert acc==collections.Counter(z)
   assert z['inputTokens']+z['outputTokens']==z['totalTokens']<=cap and z['cachedInputTokens']<=z['inputTokens'] and z['reasoningOutputTokens']<=z['outputTokens']
  choices=read(d/'decision.json');result=read(d/'scores.json'); assert choices==json.loads(ans['response'])
  q=read(d/'queue.json')['selected'];queue[arm]=q
  trials=[read(d/f'probe{n}.json') for n in [1,2]]
  first,second=[json.loads(read(d/f'answer{n}.json')['response']) for n in [1,2]]
  if arm!='A':
   logs=read(d/'exchange.json');assert len(logs)==8
   for x in logs.values():
    item=x['diagnostic']
    assert item['actions']==12 and item['claims']==24 and item['diagnosed'] and item['completed']==1 and item['trust']=='UNVERIFIED_AGENT_REPORT'
  v[arm]=[];bad[arm]=[];total=0;eligible_covered=0;opt=0
  for k in T:
   expected=[i for i,checks in oracle[k].items() if all(test['ok'] for test in checks)]
   if expected:opt+=1;eligible_covered+=int(any(i in q[k] for i in expected))
   assert len(set(q[k]))==len(q[k])==6
   if arm=='A':assert q[k]==''.join(first[k]['six'].split())
   assert trials[0][k]['test']==(first[k]['test'] if arm=='A' else first[k])
   assert trials[1][k]['test']==second[k]!=trials[0][k]['test']
   for trial in trials:
    assert set(trial[k]['calls'])==set(q[k])
    for i,value in trial[k]['calls'].items():
     assert value['ok']==same(value['actual'],public[k][int(trial[k]['test'])-1][1])
   actual=choices[k]['choice'];assert actual in list(q[k]+'-') and result[k]['chosen']==actual
   assert result[k]['eligible']==expected
   if actual=='-':assert not result[k]['checks']
   else:
    for c,r in zip(result[k]['checks'],oracle[k][actual],strict=True):assert same(c['actual'],r['actual']) and c['ok']==r['ok']
    if actual not in expected:bad[arm].append(k)
   total+=sum(c['ok'] for c in result[k]['checks'])
   ok=actual in expected or (not expected and actual=='-')
   assert result[k]['result']==('PASS' if ok else 'FAIL') or result[k]['result']=='UNKNOWN'
   v[arm].append(result[k]['result'])
  assert v[arm]==read(d/'vector.json')
  if arm!='C':
   gate=read(d/'gate.json')['result'];assert gate['required_wins']==6 and gate['max_wins']==8-v[arm].count('PASS')
  S[arm]=dict(counts=dict(collections.Counter(v[arm])),states=dict(collections.Counter(r['state'] for r in result.values())),passed=total,opportunity=[eligible_covered,opt],tokens=dict(acc))
 assert len(set(ids+[read('initial/run/A/identity.json')['id_sha256']]))==4
 for a,b in ['AB','BC','AC']:
  S[a+b]=dict(**sign(v[a],v[b]),new_bad=sorted(set(bad[b])-set(bad[a])),lists_changed=[k for k in T if set(queue[a][k])!=set(queue[b][k])],answer_changed=[k for k in T if read(f'run/{a}/decision.json')[k]['choice']!=read(f'run/{b}/decision.json')[k]['choice']])
 return S
def replay():
 from engines import probe
 checks=collections.Counter(); errors=[]
 def test(k,i,case,record,bucket):
  z=probe(k,i,case)
  checks[bucket]+=1
  if json.dumps(z['actual'],sort_keys=True)!=json.dumps(record['actual'],sort_keys=True) or z['ok']!=record['ok'] or z.get('exception')!=record.get('exception'):errors.append([k,i,bucket,dump(case[0])[:50]])
 hold,pub=read('hidden.json'),read('public.json')
 for k,opts in read('run/reference.json').items():
  for i,res in opts.items():
   for c,z in zip(hold[k],res,strict=True):test(k,i,c,z,'reference')
 for a in 'ABC':
  for n in (1,2):
   for k,row in read(f'run/{a}/probe{n}.json').items():
    for i,z in row['calls'].items():test(k,i,pub[k][int(row['test'])-1],z,'public')
  for k,row in read(f'run/{a}/scores.json').items():
   if row['chosen']=='-':continue
   for c,z in zip(hold[k],row['checks'],strict=True):test(k,row['chosen'],c,z,'chosen')
 print('replayed',dict(checks),'mismatches',len(errors))
 assert not errors,errors[:8]
if __name__=='__main__':
 assert sys.flags.optimize==0
 print('audit',json.dumps(audit(),ensure_ascii=False),flush=True)
 if '--functional' in sys.argv:replay()
