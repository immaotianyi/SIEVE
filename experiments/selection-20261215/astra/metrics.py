from base import *
repos=sorted({row['project'] for v in T.values() for row in v.values()})
met={}; calls=[]
for st in range(0,len(repos),15):
 batch=repos[st:st+15]
 query='query {'+' '.join('r%d:repository(owner:"%s",name:"%s"){nameWithOwner stargazerCount forkCount watchers{totalCount} defaultBranchRef{target{oid}}}'%(i,*repo.split('/')) for i,repo in enumerate(batch))+'}'
 a=subprocess.run(['gh','api','graphql','-f','query='+query],capture_output=True)
 p=json.loads(a.stdout or b'{}');calls.append({'status':a.returncode,'size':len(a.stdout),'sha256':sha(a.stdout)})
 for i,name in enumerate(batch):
  z=(p.get('data') or {}).get('r'+str(i)) or {}
  met[name]=dict(stars=z.get('stargazerCount'),forks=z.get('forkCount'),subscribers=z.get('watchers',{}).get('totalCount'),maintained=None,adoption=None,canonical=z.get('nameWithOwner'),head=((z.get('defaultBranchRef') or {}).get('target') or {}).get('oid'))
save('metrics.json',dict(calls=calls,metrics=met))
print(len(met),[k for k,d in met.items() if not d['canonical']])
