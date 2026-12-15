"""Offline diagnostic only. Run from the SIEVE checkout using the provided sibling JSON files."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import inspect, json, sys, subprocess
here=Path(__file__).resolve().parent
git='d61af96cf6b64fa03fc82552c5b940b1e0e2ec70'
p=Path('desf-preprod/desf/core.py')
if p.read_bytes()!=subprocess.check_output(['git','show',git+':'+str(p)]):
    raise ValueError('pinned core required')
sys.path.insert(0,str(p.parents[1].resolve()))
from desf import core
assert sha256((here/'diagnostic-plan.json').read_bytes()).hexdigest()=='881ffd0c0c7c2766c9f3365517417f31c321c6fd242d3cf75d276c803b6243c0'
contract,_=core.frozen()
a=json.loads((here/'selection.json').read_bytes())
rows=a['ranked']
seeds=json.loads((here/'sensitivity.json').read_bytes())['all_explore_choices']
src=inspect.getsource(core.review_queue)
pattern="for x in out if x['lane']=='community'"
assert src.count(pattern)==1
env=vars(core).copy()
exec(compile(src.replace(pattern,"for x in out"),'<local coverage diagnostic>','exec'),env)
candidate=env['review_queue']
def check(seed):
    args=(rows,6,contract['discovery_quotas'],seed)
    old,new=core.review_queue(*args),candidate(*args)
    if seed=='DESF-0.3.1':assert old==a['queue']
    assert old[-2:]==new[-2:] and len(old)==len(new)==6
    assert all(Counter(r['lane'] for r in q)=={'community':4,'explore':1,'relevance':1} for q in (old,new))
    def members(q):return set(r['repo'] for r in q)
    def classes(q):return sorted(set(r['category'] for r in q))
    assert len(members(old))==len(members(new))==6
    return dict(seed=seed,explore=old[-1]['repo'],before=classes(old),after=classes(new),added=sorted(members(new)-members(old)),removed=sorted(members(old)-members(new)))
base=check('DESF-0.3.1')
cases=[check('diagnostic-'+str(v['seed'])) for v in seeds.values()]
assert len({r['explore'] for r in cases})==len(rows)
result={'default':base,'all_identities':cases,'gains':sum(len(r['after'])>len(r['before']) for r in cases),'losses':sum(len(r['after'])<len(r['before']) for r in cases),'unchanged_lists_by_membership':sum(not r['added'] for r in cases),'full_before':sum(len(r['before'])==5 for r in cases),'full_after':sum(len(r['after'])==5 for r in cases),'quality':'UNKNOWN','promotion':'NONE'}
(here/'diagnostic.json').write_text(json.dumps(result,indent=2)+'\n')
print({k:v for k,v in result.items() if k!='all_identities'})
print([(r['explore'],r['added'],r['removed']) for r in cases if r['added']])
