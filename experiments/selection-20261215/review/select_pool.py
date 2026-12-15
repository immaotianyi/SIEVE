from pathlib import Path
import sys,json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path('desf-preprod').resolve()))
from desf import core
contract,_=core.frozen()
rows=json.loads((here/'pool.json').read_bytes())
meta=json.loads((here/'metadata.json').read_bytes())['data']
for i,r in enumerate(rows):
    m=meta[f'r{i}']
    assert m['nameWithOwner']==r['repo'] and not m['isArchived']
    r.update(stars=m['stargazerCount'],forks=m['forkCount'],subscribers=m['watchers']['totalCount'],
             maintained=None,adoption=None,sha=m['defaultBranchRef']['target']['oid'],spdx=(m['licenseInfo'] or {}).get('spdxId'))
ranked=core.priority(rows,contract['priority_weights'])
q=core.review_queue(ranked,6,contract['discovery_quotas'])
assert len(set(x['repo'] for x in q))==6
(here/'selection.json').write_text(json.dumps(dict(ranked=ranked,queue=q),ensure_ascii=False,indent=2)+'\n')
print(json.dumps(q))
