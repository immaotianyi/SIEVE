from send import *
def read_events(t,z):
 index=z;xs=[]
 for _ in range(60):
  data=bridge('/transcript',taskId=t['taskId'],sinceSeq=index,limit=200)
  ev=[u for u in data['items'] if u['sessionSeq']>index]
  if not ev:break
  index=max(u['sessionSeq'] for u in ev)
  xs+=ev
  if len(ev)<200 or index>=data['cursor']:break
 return xs,index
def finish(t,z):
 taskid=t['taskId'];xs=[];cur=z
 for count in range(120):
  events,cur=read_events(t,cur);xs+=events
  terminal=[x for x in xs if x.get('phase','').startswith('turn-') and x.get('phase') not in ['turn-start']]
  if terminal:
   assert terminal[-1]['phase']=='turn-completed',terminal[-1]['phase']
   break
  if any(x.get('kind')=='permission' for x in xs):raise RuntimeError('input required')
  # Only final state is retained. Bounded poll parameters contain no model output.
  tag='poll-'+str(uuid.uuid4())
  w=bridge('/tasks/wait',tag,dict(taskId=taskid,waitMs=25000,condition=dict(sinceSeq=cur,on=['turn-end','input-request'])))
  if w.get('timedOut'): print(taskid,'awaiting completion',count+1,flush=True)
 else:raise TimeoutError(taskid)
 return xs,cur
def get_usage(s):
 v=s['projections']['values'];m=v.get('contextTimeline') or {}
 total=v['tokenUsage']
 days=(v.get('contextActivity') or {}).get('days',{})
 return dict(components=total,total=sum(total.values()),daily_check=sum(row['tokens'] for row in days.values()),calls=sum(row['requests'] for row in days.values()),cost_check=sum(sum(p.values()) for models in (m.get('cost') or {}).values() for phases in models.values() for p in phases.values()))
if __name__=='__main__':
 t=new('A')
 xs,z=finish(t,-1)
 print('end',z)
 for x in xs:
  if x.get('role')=='assistant':print(x['text'][:320],str(x.get('usage'))[:370])
 print(get_usage(inspect_session(t)))
