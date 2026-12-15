from shared import *
def score(eligible,answer):
 ok={k:f['size'] for k,f in eligible.items() if f['eligible']==True}
 lost=[k for k,f in eligible.items() if f['eligible']==None]
 smallest=min(ok.values(),default=None)
 optimal=sorted(k for k,n in ok.items() if n==smallest)
 if lost:
  outcome,label='UNKNOWN','unresolved'
 elif answer==None:
  outcome,label=('FAIL','miss') if ok else ('PASS','correct_empty')
 elif answer not in ok:
  outcome,label='FAIL','false_positive'
 elif answer in optimal:
  outcome,label='PASS','optimal'
 else:
  outcome,label='FAIL','larger'
 return dict(outcome=outcome,decision=label,minimum=smallest,optimal=optimal,eligible=ok,unknown=lost,chosen_bytes=ok.get(answer),choice=answer)
def truth(t):
 return {r['pkg']:get('ref/'+key(r['pkg'])+'.json')['proof'] for r in t['rows']}
def grade(t,p):
 e=truth(t)
 a=score(e,p['choice'])
 rows=p['rows']
 return dict(**a,discovered=sum(e[x['pkg']]['eligible']==True for x in rows),categories=len(set(x['category'] for x in rows)))
def evaluate(pred):
 return {k:grade(t,pred[k]) for k,t in T.items()}
if __name__=='__main__':
 a=sys.argv[1]
 result=evaluate(get('run/'+a+'.json'))
 put('run/'+a+'-evaluation.json',result)
 v=[result[k]['outcome'] for k in T]
 put('run/'+a+'-vector.json',v)
 if a!='C':
  x=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(H/'run'/(a+'-vector.json'))],cwd=ROOT,capture_output=True)
  assert x.returncode in (0,2)
  put('run/'+a+'-preflight.json',{'rc':x.returncode,'answer':json.loads(x.stdout)})
