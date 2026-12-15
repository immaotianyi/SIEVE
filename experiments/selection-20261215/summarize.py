"""Compute comparison tables directly from the archived answers, never model self-reports."""
import csv, io, json
from pathlib import Path
from collections import Counter
H=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_bytes())
def tables():
    totals=[]; observations=[]; outcomes={}
    for study in ['astra','flash-max','flash-low','single']:
        for arm in 'ABC':
            d=H/study/'run'/arm
            r=sorted(d.glob('answer*.json'))
            last=load(r[-1])
            scores=load(d/'scores.json') if (d/'scores.json').exists() else {}
            if study=='astra':
                config=load(d/'identity.json')
                effort=config['effort']
                u=last['usage']['total']
                cached=u['cachedInputTokens']
                inputs,outputs=u['inputTokens'],u['outputTokens']
                ms=sum(load(p)['ms'] for p in r)
                tokens=[load(f)['usage']['total']['totalTokens'] for f in r]
            else:
                config=last['observed']
                effort=config['reasoningEffort']
                end=load(d/'final-usage.json')
                u=end['tokenUsage']
                ms=end['wallMs']
                cached=u['cacheReadTokens']
                outputs=u['outputTokens']
                inputs=sum(u.values())-outputs
                tokens=[load(f)['usage']['total'] for f in r]
            assert inputs+outputs==tokens[-1]
            status='GRADED' if scores else ('BUDGET_STOP' if tokens[-1]>last['cap'] else 'INVALID_RESPONSE')
            counts=Counter(v['result'] for v in scores.values())
            outcomes[study,arm]=scores
            totals.append(dict(study=study,arm=arm,model=config['model'],effort=effort,status=status,requests=len(r),
                checkpoint1=tokens[0],checkpoint2=tokens[1] if len(r)>1 else None,checkpoint3=tokens[2] if len(r)>2 else None,
                input_including_cache=inputs,cache_read_subset=cached,output_including_reasoning=outputs,total=tokens[-1],
                observed_ms=ms,tasks_passed=counts['PASS'] if scores else None,tasks_failed=counts['FAIL'] if scores else None,
                tasks_unknown=counts['UNKNOWN'] if scores else None,cases_passed=sum(v['passed'] for v in scores.values()) if scores else None))
            for k,v in scores.items():
                allowed=load(d/'request1.json')['allowed'][k] if study=='single' else load(d/'queue.json')['selected'][k]
                observations.append(dict(study=study,arm=arm,task=k,allowed=allowed,eligible=''.join(v['eligible']),
                    eligible_allowed=len(set(allowed)&set(v['eligible'])),choice=v['chosen'],state=v['state'],passed=v['passed'],result=v['result']))
    pairs=[]
    for study in ['astra','flash-max','flash-low','single']:
        for a,b in ['AB','BC']:
            x,y=outcomes[study,a],outcomes[study,b]
            c=Counter()
            for k in load(H/'astra/brief.json'):
                if k not in x or k not in y:c['missing']+=1;continue
                u,v=x[k]['result'],y[k]['result']
                c['unknown' if 'UNKNOWN' in (u,v) else 'tie' if u==v else 'win' if v=='PASS' else 'loss']+=1
            assert sum(c.values())==8
            pairs.append(dict(study=study,challenger=b,baseline=a,**{k:c[k] for k in ['win','loss','tie','unknown','missing']}))
    # Post-hoc information content of the two public checks, never a new score.
    ambiguity=[]
    public=load(H/'single/public-results.json')
    oracle=load(H/'single/run/reference.json')
    for arm in 'ABC':
        allowed=load(H/'single/run'/arm/'request1.json')['allowed']
        for k,ids in allowed.items():
            feasible=[i for i in ids if all(row[i]['ok'] for row in public[k].values())]
            good=[i for i in feasible if all(row['ok'] for row in oracle[k][i])]
            bad=[i for i in feasible if i not in good]
            ambiguity.append(dict(arm=arm,task=k,public_pass=''.join(feasible),
                                  also_hidden_pass=''.join(good),hidden_fail=''.join(bad),mixed=bool(good and bad)))
    def export(items):
        out=io.StringIO()
        writer=csv.DictWriter(out,fieldnames=list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)
        return out.getvalue()
    return {'ambiguity.csv':export(ambiguity),'results.csv':export(totals),'by-task.csv':export(observations),'pairs.csv':export(pairs),
        'results.json':json.dumps(dict(runs=totals,decisions=observations,pairs=pairs,ambiguity=ambiguity),ensure_ascii=False,indent=2)+'\n'}
if __name__=='__main__':
    for f,text in tables().items():assert (H/f).read_text()==text,f
    print('Summary files match individual responses and scores.')
