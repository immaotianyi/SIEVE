from pathlib import Path
import sys,os,json,hashlib,subprocess,time,collections,re
H=Path(__file__).resolve().parent
ROOT=Path(os.environ.get("SIEVE_ROOT",H/'../../outputs/SIEVE')).resolve()
def sha(x): return hashlib.sha256(x).hexdigest()
def put(name,d):
 p=H/name
 p.parent.mkdir(exist_ok=True,parents=True)
 with p.open("x",encoding="utf-8") as f:json.dump(d,f,ensure_ascii=False,indent=1,sort_keys=True)
def get(name):return json.loads((H/name).read_bytes())
T={}
for s in (H/'tasks.txt').read_text().splitlines():
 a=s.split()
 if a[0][1:].isupper() and a[0].startswith('@'):
  task=a[0][1:]; T[task]=dict(cap=int(a[1])*1024,types=int(a[2]),label=a[3],rows=[])
 else:
  T[task]['rows'].append(dict(pkg=a[0],repo=a[1],category=a[2],relevance=10-len(T[task]['rows'])))
P=[r for t in T.values() for r in t['rows']]
assert len(set(r['pkg'] for r in P))==len(P)==120 and all(len(t['rows'])==10 for t in T.values())
def key(p):return p.replace('/','+')
def fetch(url,limit):
 assert re.fullmatch(r'https://registry\.npmjs\.org/[a-zA-Z0-9@/._%+~-]+',url)
 log=[]
 for _ in range(2):
  start=time.monotonic()
  x=subprocess.run(['curl','-q','-sS','--max-time','23','--max-filesize',str(limit),'-w','\n%{http_code}',url],capture_output=True)
  b,_,code=x.stdout.rpartition(b'\n')
  log.append(dict(url=url,code=code.decode(),status=x.returncode,bytes=len(b),ms=round(1000*(time.monotonic()-start)),sha256=sha(b)))
  if x.returncode==0 and code==b'200':return b,log
 return None,log
