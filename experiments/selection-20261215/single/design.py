from base import *
import inspect
sys.path.insert(0,str(ROOT/'desf-preprod'))
from desf import core
D,_=core.frozen()
MET=read('metrics.json')['metrics']
BR=read('brief.json')
PUB=read('public.json')
def challenger():
 src=inspect.getsource(core.review_queue)
 pattern="for x in out if x['lane']=='community'"
 assert src.count(pattern)==1
 env=vars(core).copy()
 exec(compile(src.replace(pattern,"for x in out"),'<C: count all reserved seats>','exec'),env)
 return env['review_queue']
def rows(k):
 return [dict(**row,**MET[row['project']],id=i,repo=row['project']+'#'+i) for i,row in T[k].items()]
def shortlist(k,arm):
 if arm=='A':return []
 r=core.priority(rows(k),D['priority_weights'])
 return (core.review_queue if arm=='B' else challenger())(r,6,D['discovery_quotas'])
def obj(d):return dict(type='object',properties=d,required=list(d),additionalProperties=False)
def enum(xs):return dict(type='string',enum=list(xs))
def brief(arm):
 intro="""You own eight backend selection decisions for a local evidence-review CLI. Select one existing adapter per job that actually passes ALL unseen acceptance cases, or '-' only if no route in the entire 8-option pool can do so. Routes cannot be modified. You have three decisions: choose a six-option shortlist and first public test per job, choose a second different public test after observing results, then submit final choices with a brief engineering risk note. Only shortlisted routes may be submitted. Your two test selections run the actual six adapters on the same fixture. Tests are limited evidence. Inspect observed failures, consider which real API semantics best match the spec, and look for counterexamples. Popularity is no proof of functionality. No real adoption or approval. No other tools. Your cap is cumulative 21000,46000,75000 server tokens at checkpoints including system, cached history, inputs, reasoning and outputs. Keep replies compact. Local environment: macOS ARM, Python3.14, Node24, ruby2.6, Perl5.34, jq1.7, pandas3.0, stdlib SQLite3.50 and CLI3.51. For each job the 4 test menu labels below are numbered 1,2,3,4 in order. Fields after method are family, preset relevance (0-10), project stars/forks/watchers, not quality grades.\n"""
 if arm=='A':intro+='Use your independent engineering checklist. Choose exactly 6 different lowercase candidate letters per task as a single six-character string, highest priority first. Do not use spaces or separators. Choose test using one digit as a string.\n'
 else:intro+='The fixed SIEVE queue already selected six routes for each job by category, community, relevance and exploration. Only these six may be probed or submitted. Choose your first test for each queue independently as a single digit string.\n'
 schema={}
 for k in T:
  prompt,opts=BR[k]
  intro+=k+' '+prompt+' Menu '+dump(opts)+'\n'
  for r in rows(k):
   intro+=r['id']+' '+r['method']+' | '+r['category']+' '+str(r['relevance'])+' '+'/'.join(str(r[f]) for f in ('stars','forks','subscribers'))+'\n'
  if arm!='A':intro+='Queue '+','.join(x['repo'][-1]+'('+x['lane']+')' for x in shortlist(k,arm))+'\n'
  schema[k]=obj({'six':{'type':'string'},'test':enum('1234')}) if arm=='A' else enum('1234')
 return dict(prompt=intro,schema=obj(schema))
def extract(arm,first):
 sel={};probe={}
 for k in T:
  ids=''.join(first[k]['six'].split()) if arm=='A' else ''.join(x['repo'][-1] for x in shortlist(k,arm))
  assert len(ids)==len(set(ids))==6 and set(ids)<=set(T[k]),(k,ids)
  sel[k]=ids;probe[k]=first[k]['test'] if arm=='A' else first[k]
 return sel,probe
def feedback(selection,first,log,n):
 s='Your requested runtime checks, with expected results. Every listed pass is an exact match; each other value is the actual mismatching output or an adapter error.\n'
 schema={}
 for k,obs in log.items():
  idx=obs['test']
  x,y=PUB[k][int(idx)-1]
  s+=k+' test '+idx+' input='+dump(x)+' expected='+dump(y)+'\n'
  s+=' '.join(i+':'+('pass' if z['ok'] else dump(z['actual'])[:130]) for i,z in obs['calls'].items())+'\n'
  schema[k]=enum([v for v in '1234' if v!=first[k]]) if n==2 else obj({'choice':enum(selection[k]+'-'),'note':dict(type='string')})
 if n==2:s+='For each task choose one different test from the original 1-4 menu. Prioritize the riskiest untested requirement.'
 else:s+='Choose one shortlisted adapter per task, or - to decline. Use both rounds of actual evidence and your judgment of unseen edge cases. Include a concise note in Chinese naming the key evidence and any remaining risk, within 60 Chinese characters. No more tools.'
 return dict(prompt=s,schema=obj(schema))
