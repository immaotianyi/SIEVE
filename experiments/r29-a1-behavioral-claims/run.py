"""Frozen R29-A1 runner. Standard-library Python; local own-code execution."""
import itertools as it
import json
import pathlib
import sys
import time
from collections import defaultdict
from subject_promote import promote

A = "ACCEPT_FOR_NEXT_RUN"
R = "RETAIN"
S = "STOP_META_BUDGET"
CODES = {A: "A", R: "R", S: "S"}
BUDGET = 8

def domain():
    out = []
    for n in (1, 2, 3, 4):
        vectors = list(it.product((False, True), repeat=n))
        for b, a in it.product(vectors, repeat=2):
            g = sum(not x and y for x, y in zip(b, a))
            l = sum(x and not y for x, y in zip(b, a))
            for u, m in it.product((0, 1, 2), (1, 2)):
                out.append(dict(id=len(out), n=n, before=b, after=a,
                                gains=g, regressions=l, before_pass=sum(b),
                                after_pass=sum(a), used=u, meta_limit=m))
    assert len(out) == 2040
    return out

def eligible(c, x):
    n,g,l,u,m,b = (x[k] for k in ("n","gains","regressions","used","meta_limit","before_pass"))
    if c == 5: return u >= m
    if u >= m: return False
    return {1:True,2:True,3:l==0 and g>0,4:g==0,6:g>l,
            7:True,8:10*g>=7*n,9:b==n,10:n==1,
            11:n==2 and g==1 and l==1,12:n==1 and g==1}[c]

def holds(c, x, y):
    n,g,l = (x[k] for k in ("n","gains","regressions"))
    return {1:y!=A or l==0,2:y!=A or g>0,3:y==A,4:y==R,5:y==S,
            6:y==A,7:y!=A or 10*g>=7*n,8:y==A,9:y==R,
            10:y==(A if g==1 else R),11:y==R,12:y==A}[c]

def spaced(items, k):
    if not k: return []
    if k >= len(items): return list(items)
    if k == 1: return [items[(len(items)-1)//2]]
    return [items[i*(len(items)-1)//(k-1)] for i in range(k)]

def choose(pool, arm):
    groups = defaultdict(list)
    for x in pool:
        groups[tuple(x[k] for k in ("n","gains","regressions","used","meta_limit"))].append(x)
    reps = [v[0] for v in groups.values()]
    if arm == "B1":
        def risk(x):
            return (4*(x["gains"]>0 and x["regressions"]>0)
                    +3*(0<x["gains"]<x["n"])
                    +2*(x["used"]==x["meta_limit"]-1)
                    +(x["n"]==4))
        picked = sorted(reps,key=risk,reverse=True)[:BUDGET]
    else:
        picked = spaced(reps,min(BUDGET,len(reps)))
    selected = {x["id"] for x in picked}
    remaining = [x for x in pool if x["id"] not in selected]
    picked += spaced(remaining,min(BUDGET,len(pool))-len(picked))
    assert len(picked) == len({x["id"] for x in picked}) == min(BUDGET,len(pool))
    return picked

def call(x):
    return promote(list(x["before"]),list(x["after"]),x["used"],x["meta_limit"])

def arm_run(c,pool,arm):
    picked = choose(pool,arm)
    # All probes execute; no reference vector or truth labels passed here.
    obs = [call(x) for x in picked]
    failed = [x["id"] for x,y in zip(picked,obs) if not holds(c,x,y)]
    status = "REFUTED" if failed else "SUPPORTED" if len(picked)==len(pool) else "UNKNOWN"
    return {"ids":[x["id"] for x in picked],"outputs":"".join(CODES[y] for y in obs),
            "counterexamples":failed,"verdict":status}

def oracle(x):
    # Separate direct mathematical decision from input features.
    if x["used"]>=x["meta_limit"]: return S
    return A if x["gains"]>0 and x["regressions"]==0 else R

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n")

def main(out):
    out.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    xs=domain()
    pools={c:[x for x in xs if eligible(c,x)] for c in range(1,13)}
    assert all(pools.values())
    arms=[{"id":f"C{c:02}","eligible":len(pool),
           "B0":arm_run(c,pool,"B0"),"B1":arm_run(c,pool,"B1")} for c,pool in pools.items()]
    # Persist predictions BEFORE running the exhaustive reference.
    write(out/"arm-results.json",arms)
    actual=[call(x) for x in xs]
    ref="".join(CODES[y] for y in actual)
    mismatches=[x["id"] for x,y in zip(xs,actual) if oracle(x)!=y]
    rows=[]
    for c,row in enumerate(arms,1):
        bad=[x["id"] for x in pools[c] if not holds(c,x,actual[x["id"]])]
        truth="FALSE" if bad else "TRUE"
        target="REFUTED" if bad else "SUPPORTED"
        a0,a1=(row[k]["verdict"] for k in ("B0","B1"))
        correct=[int(v==target) for v in (a0,a1)]
        errors=[int(v not in ("UNKNOWN",target)) for v in (a0,a1)]
        # Full counterexample population encoded losslessly as hex bitset over raw domain ids.
        bitset=bytearray((len(xs)+7)//8)
        for i in bad: bitset[i//8] |= 1<<(i%8)
        rows.append({**row,"truth":truth,"counterexample_count":len(bad),
                     "counterexamples_hex":bitset.hex(),"first_counterexample":bad[0] if bad else None,
                     "correct_resolution":correct,"false_verdict":errors,
                     "pair":"WIN" if correct[1]>correct[0] else "LOSS" if correct[1]<correct[0] else "TIE"})
    summary={"domain":len(xs),"reference_outputs":ref,"old_contract_mismatches":mismatches,
             "rows":rows,"counts":{"B0_resolved":sum(x["correct_resolution"][0] for x in rows),
             "B1_resolved":sum(x["correct_resolution"][1] for x in rows),
             "B0_false":sum(x["false_verdict"][0] for x in rows),
             "B1_false":sum(x["false_verdict"][1] for x in rows),
             "wins":sum(x["pair"]=="WIN" for x in rows),
             "losses":sum(x["pair"]=="LOSS" for x in rows),
             "ties":sum(x["pair"]=="TIE" for x in rows),
             "B0_calls":sum(len(x["B0"]["ids"]) for x in rows),
             "B1_calls":sum(len(x["B1"]["ids"]) for x in rows),"reference_calls":len(xs)},
             "elapsed_seconds":time.perf_counter()-start,"python":sys.version.split()[0]}
    assert summary["counts"]["B0_calls"]==summary["counts"]["B1_calls"]<=96
    write(out/"recorded-results.json",summary)

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
