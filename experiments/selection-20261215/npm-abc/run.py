from shared import *
assert not (H/'run').exists()
for manifest in ['FREEZE','SNAP','PROTOCOL']:
 for line in (H/(manifest+'.sha256')).read_text().splitlines():
  digest,f=line.split('  ',1)
  assert sha((H/f).read_bytes())==digest,f
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()=='d61af96cf6b64fa03fc82552c5b940b1e0e2ec70'
(H/'private').mkdir(exist_ok=True,mode=0o700)
subprocess.run([sys.executable,'-B',str(H/'tests.py')],check=True)
for arm in 'ABC':
 for stage in ['policy','score']:
  subprocess.run([sys.executable,'-B',str(H/(stage+'.py')),arm],check=True)
  print(arm,stage,'sealed',flush=True)
 if arm!='C':assert (H/'run'/(arm+'-preflight.json')).is_file()
 put('run/'+arm+'-seal.json',{p.name:sha(p.read_bytes()) for p in (H/'run').glob(arm+'*.json')})
