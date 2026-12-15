"""Replay D01 from the frozen records. No model, network or credentials."""
import collections, json, os, re, subprocess, sys
from pathlib import Path
from base import H, ROOT, T, sha, read

def check(full=False):
    assert sys.flags.optimize == 0
    if full:
        from send import question, probe, PUB
    for line in (H/'LOCK.sha256').read_text().splitlines():
        digest, name = line.split('  ',1)
        assert sha((H/name).read_bytes()) == digest, name
    probes = read('public-results.json')
    blocked = read('hidden.json')
    reference = read('run/reference.json') if (H/'run/reference.json').exists() else {}
    n = collections.Counter()
    def test(k,i,c,z,group):
        assert z['ok'] == (json.dumps(c[1],sort_keys=True) == json.dumps(z['actual'],sort_keys=True))
        if full:
            new = probe(k,i,c)
            for key in ['actual','ok','exception']:
                assert new.get(key)==z.get(key),(k,i,group,key)
        n[group]+=1
    for k in T:
        for j in (1,3):
            for i in T[k]:
                test(k,i,read('public.json')[k][j-1],probes[k][str(j)][i],'public')
        for i in T[k]:
            if reference:
                for c,z in zip(blocked[k],reference[k][i],strict=True):
                    test(k,i,c,z,'reference')
    inputs=set()
    sessions=set()
    for a in 'ABC':
        d=H/'run'/a
        for f in ('seal','grade-seal'):
            for key,digest in read(d/(f+'.json')).items():
                assert sha((d/key).read_bytes())==digest
        q=read(d/'request1.json')
        if full:assert q==question(a,probes)
        assert q['prompt']==(d/'outbound1.txt').read_text()
        inputs.add(re.sub('allowed=[a-h]+','allowed=',q['prompt']))
        rec=read(d/'answer1.json')
        u=rec['usage']
        end=read(d/'final-usage.json')
        assert rec['observed']==end['model']==dict(provider='deepseek-official',model='deepseek-flash',reasoningEffort='low')
        assert rec['sessionFingerprint']==end['sessionFingerprint']
        sessions.add(end['sessionFingerprint'])
        assert rec['agentPreset']=='chat' and rec['header_count']==end['calls']==u['calls']==1
        assert rec['tool_calls']==end['toolCalls']==0
        assert end['tokenUsage']==u['components'] and sum(end['tokenUsage'].values())==u['total']==u['daily_check']==u['cost_check']==rec['message_usage']['totalTokens']
        assert rec['cap']==75000
        v=read(d/'vector.json')
        if a!='C':
            gate=read(d/'gate.json')
            if full:
                x=subprocess.run([sys.executable,'-B','-m','sieve_live.preflight',str(d/'vector.json')],cwd=ROOT,capture_output=True)
                assert dict(code=x.returncode,result=json.loads(x.stdout))==gate
        if not rec['accepted']:
            assert v==[None]*8 and not (d/'scores.json').exists()
            assert rec['reason']==('BUDGET_STOP' if u['total']>75000 else 'INVALID_RESPONSE')
            continue
        assert u['total']<=75000 and not rec['reason']
        raw=rec['raw'].strip()
        if raw.startswith('```'):raw=raw.split('\n',1)[1][:-3].strip()
        assert json.loads(raw)==rec['response'] and set(rec['response'])==set(T)
        scores=read(d/'scores.json')
        assert [scores[k]['result'] for k in T]==v
        for k in T:
            s=scores[k]
            i=rec['response'][k]
            assert i==s['chosen']==read(d/'decision.json')[k]['choice'] and i in list(q['allowed'][k]+'-')
            goods=[m for m in T[k] if all(x['ok'] for x in reference[k][m])]
            assert goods==s['eligible']
            if i!='-':
                for c,z in zip(blocked[k],s['checks'],strict=True):
                    test(k,i,c,z,'chosen')
            else:assert s['checks']==[]
            assert s['passed']==sum(z['ok'] for z in s['checks'])
            assert s['result']==('PASS' if i in goods or (not goods and i=='-') else 'FAIL')
        print(a, u['total'],v.count('PASS'),sum(s['passed'] for s in scores.values()))
    assert len(inputs)==1 and len(sessions)==3
    print('D01', 'rerun' if full else 'audit', dict(n))

if __name__=='__main__':check('--functional' in sys.argv)
