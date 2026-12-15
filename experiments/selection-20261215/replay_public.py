"""Additional offline replay using the public SIEVE source at eb79984 (Python 3.14, Node 24).
Replays only shared modules. This does not reproduce the d61af96-only R46 archive.
Run only in a trusted checkout, python3 -B replay_public.py /path/to/clean/r37.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

DATA=Path(__file__).resolve().parent
PUBLIC="eb79984501391cdc29e15a47e04f24c76c26e988"

def read(file):
    return json.loads(file.read_bytes())

def manifest(d,name):
    for line in (d/name).read_text().splitlines():
        digest,path=line.split('  ',1)
        assert d in (d/path).resolve().parents
        assert hashlib.sha256((d/path).read_bytes()).hexdigest()==digest, path

def clean(file):
    x=read(file)
    if file.stem in ('A','B','C'):
        for row in x.values():row.pop('local_ms')
    if file.stem=='summary':
        for a in 'ABC':x[a].pop('local_ms')
    return x

def run(source):
    assert sys.flags.optimize==0
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()==PUBLIC
    assert not subprocess.check_output(['git','status','--porcelain'],cwd=source)
    for d,m in [('review','SHA256SUMS'),('npm-abc','FILES.sha256'),('astra','FILES.sha256')]:
        manifest(DATA/d,m)
    env=dict(os.environ,SIEVE_ROOT=str(source),PYTHONDONTWRITEBYTECODE='1')
    env.pop('NODE_OPTIONS',None)
    def py(cwd,script,*args):
        return subprocess.check_output([sys.executable,'-B',str(script),*args],env=env,cwd=cwd)
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp).resolve()
        for d in ['review','npm-abc','astra']:
            shutil.copytree(DATA/d,base/d,ignore=shutil.ignore_patterns('__pycache__','private',*(['run'] if d=='npm-abc' else [])))
        d=base/'review'
        for script,target in [('select_pool','selection'),('sensitivity','sensitivity')]:
            py(source,d/(script+'.py'))
            assert read(d/(target+'.json'))==read(DATA/'review'/(target+'.json'))
        # The diagnostic pins the core via git show. Check the matching public blob here.
        script=d/'diagnostic.py'
        pin="git='d61af96cf6b64fa03fc82552c5b940b1e0e2ec70'"
        assert script.read_text().count(pin)==1
        script.write_text(script.read_text().replace(pin,"git='"+PUBLIC+"'"))
        py(source,script)
        assert read(d/'diagnostic.json')==read(DATA/'review/diagnostic.json')
        print('Review rankings, sensitivity and category diagnostic match.')
        d=base/'npm-abc'
        for name in ['FREEZE','SNAP','PROTOCOL']:manifest(d,name+'.sha256')
        (d/'private').mkdir(mode=0o700)
        py(d,'tests.py')
        for a in 'ABC':
            for stage in ['policy','score']:py(d,stage+'.py',a)
            seals={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (d/'run').glob(a+'*.json')}
            (d/'run'/(a+'-seal.json')).write_text(json.dumps(seals))
        py(d,'analyze.py')
        for f in (DATA/'npm-abc/run').glob('*.json'):
            if not f.name.endswith('-seal.json'):assert clean(f)==clean(d/'run'/f.name),f.name
        print('npm: all recorded outputs except timing and seals match.')
        d=base/'astra'
        manifest(d,'LOCK.sha256')
        (d/'private').mkdir(mode=0o700)
        (d/'empty').mkdir(exist_ok=True)
        sys.path.insert(0,str(d))
        os.environ['SIEVE_ROOT']=str(source)
        from harness import T,brief,extract,feedback,shortlist,begin,end
        for arm in 'ABC':
            r=d/'run'/arm
            assert brief(arm)==read(r/'request1.json')
            sel,menu=extract(arm,json.loads(read(r/'answer1.json')['response']))
            assert sel==read(r/'queue.json')['selected']
            logs=[read(r/f'probe{i}.json') for i in (1,2)]
            for j,p in enumerate(logs,2):assert feedback(sel,menu,p,j)==read(r/f'request{j}.json')
            if arm!='A':
                for k in T:
                    assert shortlist(k,arm)==read(r/'queue.json')['records'][k]
                    begin(arm,k,sel[k])
                    assert end(arm,k,sel[k],logs)==read(r/'exchange.json')[k]
        print('F02: 9 prompts, 16 queues and 16 Exchange records match.')
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
