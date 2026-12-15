from shared import *
from policy import roster,core,pick,check
from score import grade,truth
import math,itertools
def pairs(a,b):
 w=l=t=u=0
 for x,y in zip(a,b,strict=True):
  if 'UNKNOWN' in (x,y):u+=1
  elif x==y:t+=1
  elif y=='PASS':w+=1
  else:l+=1
 p=min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
 return dict(win=w,loss=l,tie=t,unresolved=u,exact_sign_p=p if w+l else None)
def usable(e):
 return {'unresolved':'UNKNOWN','larger':'PASS','correct_empty':'PASS','optimal':'PASS','false_positive':'FAIL','miss':'FAIL'}[e['decision']]
def calc():
 g=get('github.json')
 logs={p:l for p,r,l in get('manifest-log.json')}
 summary={};U={};V={};F={}
 for arm in 'ABC':
  dec=get('run/'+arm+'.json');res=get('run/'+arm+'-evaluation.json')
  for name,h in get('run/'+arm+'-seal.json').items():assert sha((H/'run'/name).read_bytes())==h
  assert all(grade(t,dec[k])==res[k] for k,t in T.items())
  rr=list(res.values())
  assert all(len(x['rows'])==6 for x in dec.values())
  assert all(x['session']['diagnosed'] for x in dec.values()) if arm!='A' else True
  q=[x for row in dec.values() for x in row['rows']]
  assert len(q)==72
  assert len(set(x['repo'] for x in q))==72
  U[arm]=[usable(res[k]) for k in T];V[arm]=[res[k]['outcome'] for k in T]
  assert V[arm]==get('run/'+arm+'-vector.json')
  F[arm]=[k for k in T if res[k]['decision']=='false_positive']
  summary[arm]=dict(grade=collections.Counter(V[arm]),disposition=collections.Counter(x['decision'] for x in rr),qualified=collections.Counter(U[arm]),pool_recall=[sum(x['discovered'] for x in rr if not x['unknown']),sum(len(x['eligible']) for x in rr if not x['unknown'])],categories=sum(x['categories'] for x in rr),local_bytes=sum(x['local_bytes'] for x in q),manifest_bytes=sum(logs[x['pkg']][-1]['bytes'] for x in q),local_ms=round(sum(x['local_ms'] for x in dec.values()),3),claims=collections.Counter(v for x in q for v in x['states'].values()),events=sum(x['charged'] for x in dec.values()),archived=sum(x['archived'] for x in q),triage_accept=[sum(x['decision'] in ['larger','optimal'] for x in rr),sum(bool(x['eligible']) and not x['unknown'] for x in rr)])
 for a,b in ['AB','BC','AC']:
  summary[a+b]=dict(primary=pairs(V[a],V[b]),qualified=pairs(U[a],U[b]),new_false_positives=sorted(set(F[b])-set(F[a])))
 mlog=sum(logs.values(),[]); tlog=sum([get('ref/'+key(r['pkg'])+'.json')['fetch'] for r in P],[])+get('duplicate.json')['fetch']
 for name,log in [('registry',mlog),('archives',tlog),('github',get('github-log.json'))]:
  summary[name]=dict(attempts=len(log),bytes=sum(x['bytes'] for x in log),ms=sum(x['ms'] for x in log),http=collections.Counter(x.get('code',x.get('rc')) for x in log))
 summary['categories_available']=sum(len({r['category'] for r in t['rows']}) for t in T.values())
 summary['sensitivity']={}
 details=[]
 for k,t in T.items():
  seeds={}
  for i in range(1500):
   seed='sensitivity-'+str(i)
   x=min((g[r['pkg']]['repo'] for r in t['rows']),key=lambda x:core.digest([seed,x]))
   seeds.setdefault(x,seed)
   if len(seeds)==10:break
  assert len(seeds)==10
  for x,s in seeds.items():
   notes=[]
   for a in 'BC':
    q=roster(k,a,g,s)
    assert q[-1]['repo']==x
    rows=[{**r,**check(get('snap/'+key(r['pkg'])+'.json'),t)} for r in q]
    z=grade(t,dict(choice=pick(rows),rows=rows));z['members']=[r['pkg'] for r in rows]
    notes.append(z)
   b,c=notes
   details.append(dict(task=k,seed=s,explore=x,B=b,C=c,category_gain=c['categories']-b['categories'],choice_changed=b['choice']!=c['choice'],members_changed=set(b['members'])!=set(c['members'])))
 summary['sensitivity']=dict(primary=pairs(*[[n[a]['outcome'] for n in details] for a in 'BC']),qualified=pairs(*[[usable(n[a]) for n in details] for a in 'BC']),categories=collections.Counter(str(n['category_gain']) for n in details),choices=sum(n['choice_changed'] for n in details),members=sum(n['members_changed'] for n in details),by_task={k:collections.Counter(n['B']['decision']+' to '+n['C']['decision'] for n in details if n['task']==k) for k in T})
 for k in ['primary','qualified']:summary['sensitivity'][k].pop('exact_sign_p')
 return summary,details
if __name__=='__main__':
 s,d=calc()
 put('run/summary.json',s);put('run/sensitivity.json',d)
 print(json.dumps(s,ensure_ascii=False))
