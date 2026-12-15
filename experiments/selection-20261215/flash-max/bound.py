from follow import *
def stop(a,rec):
 d=path(a)
 assert not rec['accepted'] and rec['usage']['total']>rec['cap']
 save(d/'disposition.json',dict(reason='BUDGET_STOP',total=rec['usage']['total'],checkpoint=rec['cap'],accepted=False,completed_tasks=0,adoption='NONE'))
 save(d/'seal.json',{x.name:sha(x.read_bytes()) for x in sorted(d.glob('*.json'))})
 save(d/'vector.json',[None]*len(T))
 if a!='C':
  gate=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(d/'vector.json')],cwd=ROOT,capture_output=True)
  assert gate.returncode==2 and json.loads(gate.stdout)['state']=='BLOCKED_INCOMPLETE_BASELINE'
  save(d/'gate.json',dict(code=gate.returncode,result=json.loads(gate.stdout)))
 save(d/'grade-seal.json',{x.name:sha(x.read_bytes()) for x in sorted(d.glob('*.json'))})
 print(a,'over cap; no grades',flush=True)
def latest(a):
 answers=sorted(path(a).glob('answer*.json'))
 if answers:return read(answers[-1])
 return {}
def mainloop():
 run.validate();run.ask=ask
 for a in 'ABC':
  if (path(a)/'grade-seal.json').exists():continue
  if latest(a).get('accepted')==False:
   stop(a,latest(a));continue
  try:
   if not (path(a)/'seal.json').exists():run.do_arm(a)
   run.accept(a)
  except AssertionError:
   r=latest(a)
   if r.get('accepted')==False and r.get('usage',{}).get('total')>r.get('cap'):stop(a,r)
   else:raise
if __name__=='__main__':mainloop()
