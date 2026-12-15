from shared import *
import tarfile,io,hashlib,base64
p='loglevelnext'
old=get('ref/'+p+'.json')
assert len(old['fetch'])==1 and old['proof'].get('line')==42
d=get('snap/'+p+'.json')['dist']
b,log=fetch(d['tarball'],16*2**20)
assert len(log)==1 and sha(b)==old['fetch'][0]['sha256']
a,h=d['integrity'].split('-',1)
assert base64.b64encode(hashlib.new(a,b).digest()).decode()==h
g=collections.defaultdict(list)
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as tf:
 for f in tf:
  if f.isfile():g[f.name].append([f.size,sha(tf.extractfile(f).read())])
dups={k:v for k,v in g.items() if len(v)>1}
put('duplicate.json',dict(fetch=log,files=len(g),duplicates=dups))
print(len(g),len(dups),all(len(set(x[1] for x in v))==1 for v in dups.values()),list(dups)[:3])
