from base import *
import uuid
b=Path.home()/'.codex/skills/deepseek-harness/scripts/bridge.py'
pr=H/'private'
def bridge(ep,tag=None,body=None,**args):
 cmd=[sys.executable,'-B',str(b),'POST' if body is not None else 'GET',ep]
 if body is not None:
  f=pr/(tag+'-body.json')
  if f.exists():
   old=read(f)
   if {k:v for k,v in old.items() if k!='requestId'}!=body:raise ValueError('request body mismatch')
  else:save(f,{'requestId':'sieve-f02-'+str(uuid.uuid4()),**body})
  cmd+=['--body-file',str(f)]
 for k,v in args.items():cmd+=['--query',f'{k}={v}']
 p=subprocess.run(cmd,capture_output=True,timeout=50)
 raw=p.stdout or p.stderr
 try:d=json.loads(raw)
 except:raise RuntimeError(ep+' transport code '+str(p.returncode)+' '+str(raw[:150]))
 if not d.get('ok'):raise RuntimeError(ep+' '+str(d.get('error',{}).get('code'))+' '+str(d.get('error',{}).get('message'))[:190])
 x=d['value']
 if tag and not (pr/(tag+'-result.json')).exists():save(pr/(tag+'-result.json'),x)
 return x
def workspace():
 dest=(H.parent/'flash-agent').resolve()
 ws=bridge('/workspaces')['items']
 eq=[i for i in ws if dest==Path(i['path']).resolve()]
 if eq:return eq[0]['workspaceId']
 assert not any(dest in Path(i['path']).resolve().parents or Path(i['path']).resolve() in dest.parents for i in ws)
 assert bridge('/capabilities')['capabilities']['workspaces']['create']
 assert dest.is_dir() and not list(dest.iterdir())
 w=bridge('/workspaces/create','workspace',{'path':str(dest),'title':'SIEVE · Flash 功能对照'})['workspace']
 assert w['path']==str(dest)
 return w['workspaceId']
def new(a):
 path=pr/('new-'+a+'-result.json')
 if path.exists():return read(path)['task']
 wid=workspace()
 task=bridge('/tasks/create','new-'+a,dict(workspaceId=wid,taskId='sieve-flash-low-d01-1215-'+a.lower(),title='Flash Low · 单轮 '+a,objective='独立评估八项本地技术方案',acceptanceCriteria='仅按当前请求返回 JSON',agentPreset='chat'))['task']
 assert task['workspaceId']==wid
 return task
def inspect_session(t):
 return next(x for x in bridge('/sessions',workspaceId=t['workspaceId'])['items'] if x['sessionId']==t['sessionId'])
def values(t):return inspect_session(t)['projections']['values']
if __name__=='__main__':
 t=new(sys.argv[1]);x=inspect_session(t);v=x['projections']['values']
 print(t['taskId'],t['agentPreset'],t.get('status'),x['blank'],v.get('modelSelection'),v.get('tokenUsage'),v.get('agentPreset'))
 print({k:v.get('contextTimeline',{}).get(k) for k in ('model','provider','reasoningEffort')})
