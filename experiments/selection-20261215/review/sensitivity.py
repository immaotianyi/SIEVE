from pathlib import Path
import sys,json
from copy import deepcopy
here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path('desf-preprod').resolve()))
from desf import core
contract,_=core.frozen()
a=json.loads((here/'selection.json').read_bytes())
pool=a['ranked']
def run(rows,n=6,seed='DESF-0.3.1'):
    return core.review_queue(core.priority(rows,contract['priority_weights']),n,contract['discovery_quotas'],seed)
def ids(items):return [r['repo'] for r in items]
assert run(pool)==a['queue']
out={'intervals':{r['repo']:r['priority_interval'] for r in pool},'slots':{k:ids(run(pool,k)) for k in [6,7,8]}}
for field,edits in [('stars_only',{'stars':1000000}),('one_subscriber',{'subscribers':1}),('one_subscriber_one_more_fork',{'subscribers':1,'forks':2})]:
    x=deepcopy(pool)
    assert x[0]['repo']=='Virus-101/Repo-Scout'
    x[0].update(edits)
    out[field]=ids(run(x))
alternatives={}
for k in range(1000):
    r=run(pool,seed='diagnostic-'+str(k))
    name=next(i['repo'] for i in r if i['lane']=='explore')
    alternatives.setdefault(name,dict(seed=k,software=[i['repo'] for i in r if i['category']=='software'],distinct_categories=len(set(i['category'] for i in r))))
    if len(alternatives)==len(pool):break
out['all_explore_choices']=alternatives
out['choices_with_software']=sum(bool(x['software']) for x in alternatives.values())
out['choices_covering_five_classes']=sum(x['distinct_categories']==5 for x in alternatives.values())
(here/'sensitivity.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=1))
