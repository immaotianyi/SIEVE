from pathlib import Path
import json,os,sys,hashlib,subprocess,collections,time
H=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('SIEVE_ROOT',H/'../../outputs/SIEVE')).resolve()
def sha(x):return hashlib.sha256(x).hexdigest()
def read(s):return json.loads((H/s).read_bytes())
def save(s,d):
 p=H/s;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('x') as f: json.dump(d,f,ensure_ascii=False,indent=1)
def dump(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False)
T={}
for line in (H/'catalog.txt').read_text().splitlines():
 if line.startswith('#'):continue
 if line.startswith('['):k=line.strip('[]');T[k]={};continue
 i,m,c,r,rel=line.split('|')
 T[k][i]=dict(method=m,category=c,project=r,relevance=int(rel))
assert len(T)==8 and all(''.join(t)=='abcdefgh' for t in T.values())
