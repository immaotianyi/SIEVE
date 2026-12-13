import json,subprocess,sys,tempfile
from pathlib import Path
from artifact_judge import grade
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def load(x):return json.loads((HERE/x).read_text())
C=load("contract.json");X=load("execution-contract.json");REF={x["id"]:x for x in load("reference-results.json")["tasks"]}
selector=ROOT/"sieve_live/open_artifact_r16.py"
def emit(tag,x):
    print(tag+"_BEGIN");print(json.dumps(x,ensure_ascii=True,separators=(",",":")));print(tag+"_END",flush=True)
def arm(t,policy,cache,ledger,ordinal=0,forced=None):
    q={"task":t,"policy":policy,"cache_dir":cache,"ledger":ledger,"ordinal":ordinal}
    if forced:q["forced_route"]=forced
    try:
        res=subprocess.run([sys.executable,"-B",str(selector)],input=json.dumps(q),capture_output=True,text=True,timeout=110,check=True)
        p=json.loads(res.stdout)
        g=grade(t,p,REF[t["id"]]);p.pop("evidence",None);p["judge"]=g;p["forced_route"]=forced
        return p
    except Exception as e:
        return {"task":t["id"],"context":t["context"],"policy":policy,"forced_route":forced,"attempts":None,"critical":["runner exception, actual cost unknown"],"error":str(e)[:300],"judge":{"status":"UNKNOWN","invalid":True,"critical":["runner exception"],"rows":[{"key":z["key"],"expected":z["expected"],"kind":z["kind"],"status":"UNKNOWN"} for z in REF[t["id"]]["cases"]]}}
mode=sys.argv[1]
if mode=="calibration":
    for t in (x for x in C["tasks"] if x["split"]=="calibration"):
        for route in X["routes"]:
            with tempfile.TemporaryDirectory() as cache:emit("R16_CAL_ARM",arm(t,"calibration",cache,{},forced=route))
elif mode=="evaluation":
    l=load("calibration-ledger.json")
    if l["status"]!="FROZEN_ACTUAL_CALIBRATION" or l["contract"]!=X["id"]:raise ValueError("ledger")
    with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
        caches={"incumbent":a,"challenger":b}
        for i,t in enumerate((x for x in C["tasks"] if x["split"]=="evaluation"),1):
            order=["incumbent","challenger"] if i%2 else ["challenger","incumbent"]
            for policy in order:emit("R16_EVAL_ARM",arm(t,policy,caches[policy],l["contexts"],ordinal=i))
else:raise ValueError("mode")
