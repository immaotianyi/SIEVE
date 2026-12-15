"""Basic public contract test. Invoke from this folder with the submitted project directory."""
import json,sys,tempfile,subprocess
from pathlib import Path
root=Path(sys.argv[1]).resolve()
docs=[json.loads(x) for x in Path(__file__).with_name('sample.jsonl').read_text(encoding='utf-8').splitlines()]
known={d['id']:d for d in docs}
def run(s,commands):
 data=''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in commands)
 x=subprocess.run([sys.executable,'app.py',s],input=data,cwd=root,capture_output=True,encoding='utf-8',timeout=120)
 assert x.returncode==0,x.stderr[-500:]
 answers=[json.loads(line) for line in x.stdout.splitlines()]
 assert len(answers)==len(commands)
 for c,a in zip(commands,answers):
  if c['op']!='search':
   assert a.get('ok') is True
   if c['op']=='upsert':known.update({d['id']:d for d in c['docs']})
   if c['op']=='delete':
    for i in c['ids']:known.pop(i,None)
   continue
  found=a['hits'];assert type(found)==list and len(found)<=c['k']
  assert len(set(x['id'] for x in found))==len(found)
  for hit in found:
   d=known[hit['id']]
   assert type(hit['rev']) is int and hit['rev']==d['rev']
   assert 4<=len(hit['quote'])<=200 and hit['quote'] in d['body']
  print(c['q'],[x['id'] for x in found])
 return answers
def search(q):return dict(op='search',q=q,k=3)
with tempfile.TemporaryDirectory() as state:
 r=run(state,[dict(op='upsert',docs=docs),search('SYNC_411'),search('Finch 本地缓存满了怎么办？')])
 assert 's12' in [x['id'] for x in r[1]['hits']]
 change=dict(docs[-1],rev=2,body='设备遇到 SYNC_512 时，请先选择可用的同步区域。')
 r=run(state,[dict(op='upsert',docs=[change]),search('SYNC_512')])
 assert 's12' in [x['id'] for x in r[-1]['hits']]
 r=run(state,[search('SYNC_512'),dict(op='delete',ids=['s12']),search('SYNC_512')])
 assert 's12' in [x['id'] for x in r[0]['hits']]
 run(state,[search('SYNC_512')])
print('Public contract smoke passed. Hidden cases were not run.')
