from shared import *
import concurrent.futures as cf
def manifest(row):
 p=row['pkg'];name=key(p)
 b,l=fetch('https://registry.npmjs.org/'+p.replace('/','%2f')+'/latest',2**21)
 m=json.loads(b) if b else {}
 assert not m or m['name']==p
 r=m.get('repository') or {};url=r.get('url','') if isinstance(r,dict) else r
 z=re.search(r'github\.com[:/]([\w.-]+/[\w.-]+)',url)
 owner=z[1].removesuffix('.git') if z else row['repo']
 mini={k:m[k] for k in ('name','version','main','exports','types','typings','gypfile','license','repository') if k in m}
 for k in ('dependencies','peerDependencies','optionalDependencies'):mini[k]=list(m.get(k) or {})
 mini['scripts']=[s for s in ('preinstall','install','postinstall') if s in (m.get('scripts') or {})]
 mini['dist']={k:m.get('dist',{}).get(k) for k in ('tarball','integrity','unpackedSize')}
 # JSON key order in exports matters
 d=H/'snap';d.mkdir(exist_ok=True)
 with (d/(name+'.json')).open('x') as f: json.dump(mini,f,ensure_ascii=False)
 return p,owner,l
with cf.ThreadPoolExecutor(8) as pool:data=list(pool.map(manifest,P))
put('manifest-log.json',data)
print('HTTP',collections.Counter(x[-1][-1]['code'] for x in data),flush=True)
out={}; logs=[]
for i in range(0,len(P),20):
 block=data[i:i+20]; q='query {'+' '.join('r%d:repository(owner:"%s",name:"%s"){nameWithOwner stargazerCount forkCount watchers{totalCount} isArchived defaultBranchRef{target{oid}}}'%(j,*r.split('/')) for j,(_,r,_) in enumerate(block))+'}'
 for _ in range(2):
  start=time.monotonic()
  x=subprocess.run(['gh','api','graphql','-f','query='+q],capture_output=True)
  a=json.loads(x.stdout or '{}')
  logs.append(dict(start=i,rc=x.returncode,errors=a.get('errors',[]),ms=round((time.monotonic()-start)*1000),bytes=len(x.stdout)))
  if a.get('data'):break
 for j,(p,r,_) in enumerate(block):
  m=(a.get('data') or {}).get('r'+str(j)) or {}
  out[p]=dict(repo=m.get('nameWithOwner',r),stars=m.get('stargazerCount'),forks=m.get('forkCount'),subscribers=m.get('watchers',{}).get('totalCount'),sha=((m.get('defaultBranchRef') or {}).get('target') or {}).get('oid'),archived=m.get('isArchived'),maintained=None,adoption=None)
put('github.json',out);put('github-log.json',logs)
print('github',len(out),sum(r['stars']!=None for r in out.values()),'missing',[p for p,m in out.items() if m['stars']==None])
