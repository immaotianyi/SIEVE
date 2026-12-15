from shared import *
import base64,io,gzip,tarfile,tempfile,shutil,concurrent.futures as cf
from pathlib import PurePosixPath
def adjudicate(p,m,files,cap,types):
 # Node sees only a reduced package.json and empty placeholders, never code.
 with tempfile.TemporaryDirectory(dir=H/'private') as d:
  loc=Path(d)/'node_modules'/p
  loc.mkdir(parents=True)
  for n in files:
   if n=='package.json' or not n.endswith(('.js','.mjs','.cjs')):continue
   dest=loc/n
   assert loc in dest.resolve().parents
   dest.parent.mkdir(parents=True,exist_ok=True)
   dest.touch()
  (loc/'package.json').write_text(json.dumps({k:m[k] for k in ('name','type','main','exports') if k in m}))
  shutil.copy(H/'resolve.mjs',Path(d)/'resolve.mjs')
  js=json.loads(subprocess.check_output(['node','resolve.mjs',p],cwd=d,env={'PATH':os.environ['PATH']},stderr=subprocess.DEVNULL))
 reasons=[];size=sum(files.values())
 if m.get('license') not in ['MIT','BSD-3-Clause','Apache-2.0','ISC','BSD-2-Clause','Unlicense','0BSD']:reasons.append('license')
 for k in ['dependencies','peerDependencies','optionalDependencies']:
  if m.get(k):reasons.append(k)
 if m.get('gypfile') is True or set(m.get('scripts',{})).intersection(['postinstall','install','preinstall']):reasons.append('install')
 if size>cap:reasons.append('size')
 if not js['ok'] or js.get('path') not in files:reasons.append('entry')
 target=str(m.get('types') or m.get('typings') or '')
 typ=PurePosixPath(target).as_posix()
 type_ok=typ.endswith(('.d.ts','.d.cts','.d.mts')) and typ in files
 if types and not type_ok:reasons.append('types')
 return dict(eligible=not reasons,fail=reasons,size=size,license=m.get('license'),entry=js,type_path=typ,type_exists=type_ok,files=len(files),declared={k:len(m.get(k) or {}) for k in ['dependencies','peerDependencies','optionalDependencies']},hooks=[k for k in ['preinstall','install','postinstall'] if k in m.get('scripts',{})],gyp=m.get('gypfile')==True)
def readball(body,p,ver,sri,cap,types):
 assert any(alg in ('sha1','sha256','sha384','sha512') and base64.b64encode(hashlib.new(alg,body).digest()).decode()==exp for alg,exp in (s.split('-',1) for s in sri.split()))
 with gzip.GzipFile(fileobj=io.BytesIO(body)) as gz:
  block=gz.read(64*2**20+1)
  assert len(block)<=64*2**20
 files={};m=None
 with tarfile.open(fileobj=io.BytesIO(block),mode='r:') as tf:
  for f in tf:
   if not f.isfile():continue
   parts=PurePosixPath(f.name).parts
   assert not f.name.startswith('/') and '..' not in parts and len(parts)>1
   n='/'.join(parts[1:])
   assert n not in files and len(files)<50000
   files[n]=f.size
   if n=='package.json':
    assert f.size<2**21
    m=json.loads(tf.extractfile(f).read().decode('utf-8-sig'))
 assert m['name']==p and m['version']==ver
 result=adjudicate(p,m,files,cap,types)
 result.update(name=p,version=ver,tgz_sha256=sha(body),sri_verified=True)
 return result
def verify(pair):
 topic,p=pair
 t=T[topic];meta=get('snap/'+key(p)+'.json'); l=[]
 try:
  ds=meta['dist']
  b,l=fetch(ds['tarball'],16*2**20)
  if not b: raise IOError('No response')
  verdict=readball(b,p,meta['version'],ds['integrity'],t['cap'],t['types'])
 except Exception as e:
  verdict=dict(eligible=None,error=type(e).__name__,line=__import__('traceback').extract_tb(e.__traceback__)[-1].lineno)
 put('ref/'+key(p)+'.json',{'proof':verdict,'fetch':l})
 return verdict.get('error')
if __name__=='__main__':
 (H/'private').mkdir(mode=0o700,exist_ok=True)
 with cf.ThreadPoolExecutor(6) as ex:
  log=list(ex.map(verify,[(k,r['pkg']) for k,t in T.items() for r in t['rows']]))
 print('adjudicator completed',len(log),'unresolved',collections.Counter(log))
