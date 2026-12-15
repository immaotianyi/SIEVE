from send import *
for a in 'ABC':
 d=path(a)
 assert (d/'grade-seal.json').exists()
 t=read(pr/f'new-{a}-result.json')['task']
 s=inspect_session(t)
 assert not s['running']
 v=s['projections']['values'];m=v.get('contextTimeline') or {}
 z=sorted(d.glob('answer*.json'))[-1]
 assert sum(v['tokenUsage'].values())==read(z)['usage']['total']
 cfg=v['modelSelection']['lastUsed']
 assert all(cfg[k]==val for k,val in expected.items())
 if not (d/'final-usage.json').exists():
  save(d/'final-usage.json',dict(model=cfg,tokenUsage=v['tokenUsage'],calls=m['timing']['calls'],wallMs=m['timing']['wallMs'],toolCalls=m['toolCalls'],sessionFingerprint=sha(t['sessionId'].encode()),observedEnd='idle'))
 tag='close-'+a
 if not (pr/(tag+'-result.json')).exists():
  r=bridge('/tasks/close',tag,dict(taskId=t['taskId']))
  assert r.get('status')=='closed'
 print(a,'closed; recorded',sum(v['tokenUsage'].values()))
