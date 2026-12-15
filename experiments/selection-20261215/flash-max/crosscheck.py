from base import *
from design import *
from engines import probe
from send import envelope
from verify_local import decode
def check():
 old=H.parent/'functional'
 counters=collections.Counter()
 for track in ['A','B','C']:
  d=H/'run'/track
  if not (d/'grade-seal.json').exists():continue
  for seal in ['seal','grade-seal']:
   for f,h in read(d/(seal+'.json')).items():assert sha((d/f).read_bytes())==h
  first=decode(read(d/'answer1.json')['raw'],1,track)
  sel,menu=extract(track,first)
  assert sel==read(d/'queue.json')['selected']
  prior=0
  for step,cap in enumerate((21000,46000,75000),1):
   rec=read(d/f'answer{step}.json')
   z=rec['usage']
   assert prior<z['total']==sum(z['components'].values())==z['cost_check']==z['daily_check']<=cap
   assert rec['accepted'] and rec['tool_calls']==0 and rec['observed']['model']=='deepseek-flash' and z['calls']==step
   prior=z['total']
   q=brief(track) if step==1 else feedback(sel,menu,read(d/f'probe{step-1}.json'),step)
   assert q==read(d/f'request{step}.json')
   assert envelope(track,step,q)==(d/f'outbound{step}.txt').read_text()
   if step==1:assert q==read(old/'run'/track/'request1.json')
   if step==3:assert decode(rec['raw'],step,track)==read(d/'decision.json')
  for k in T:
   if track!='A':
    assert read(d/'queue.json')['records'][k]==shortlist(k,track)
    assert sel[k]==read(old/'run'/track/'queue.json')['selected'][k]
   for step in (1,2):
    pr=read(d/f'probe{step}.json')[k]
    for i in sel[k]:
     current=probe(k,i,PUB[k][int(pr['test'])-1])
     assert current['actual']==pr['calls'][i]['actual'] and current['ok']==pr['calls'][i]['ok']
     counters['public']+=1
   score=read(d/'scores.json')[k]
   assert score['chosen']==read(d/'decision.json')[k]['choice']
   if score['chosen']!='-':
    assert score['chosen'] in sel[k] and len(score['checks'])==5
    for j,inp in enumerate(read('hidden.json')[k]):
     z=probe(k,score['chosen'],inp)
     assert z['actual']==score['checks'][j]['actual'] and z['ok']==score['checks'][j]['ok']
     counters['chosen']+=1
   assert score['eligible']==read(old/'run'/track/'scores.json')[k]['eligible']
  counters['arms']+=1
 return dict(counters)
if __name__=='__main__':print(check())
