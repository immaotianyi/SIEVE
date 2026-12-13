import hashlib,json,subprocess,sys
from pathlib import Path
from judge import grade
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def load(n):return json.loads((HERE/n).read_text())
C=load("execution-contract.json");T=load("tasks.json");J=load("judge-cases.json");P=load("source-pin.json");catalog=C["catalog"]
selector=ROOT/"sieve_live/complete_research_r15.py";adapter=ROOT/"sieve_live/authorized_runtime_r15.py"
def emit(marker,obj):print(marker+"_BEGIN");print(json.dumps(obj,ensure_ascii=True,separators=(",",":")));print(marker+"_END",flush=True)
def arm(t,policy,cache,ledger,ordinal=0,forced_route=None):
    q={"task":t,"pin":P,"catalog":catalog,"policy":policy,"ledger":ledger,"cache":cache,"ordinal":ordinal}
    if forced_route:q["forced_route"]=forced_route
    try:
        p=subprocess.run([sys.executable,"-B",str(selector)],input=json.dumps(q),capture_output=True,text=True,timeout=180,check=True)
        a=json.loads(p.stdout);newcache=a.pop("cache")
        g=grade(t,a,J["cases"][t["id"]],P,catalog,adapter)
        for v in a.get("evidence",{}).values():v.pop("bytes_b64",None)
        a["judge"]=g;a["forced_route"]=forced_route;a["ordinal"]=ordinal
        return a,newcache
    except Exception as e:
        return {"task":t["id"],"domain":t["domain"],"policy":policy,"forced_route":forced_route,"status":"INVALID","attempts":None,"critical":["selector/runner exception; attempted costs unknown"],"error":str(e)[:300],"judge":{"status":"UNKNOWN","critical":["runner exception"],"rows":[{"case":x["case"],"status":"UNKNOWN"} for x in J["cases"][t["id"]]]}},cache
if ".".join(map(str,sys.version_info[:3]))!=P["version"]:
    emit("R15_RUN_BLOCKER",{"reason":"runtime mismatch","actual":sys.version,"required":P["version"]});raise SystemExit(1)
mode=sys.argv[1]
if mode=="calibration":
    a=[]
    for t in [t for t in T if t["split"]=="calibration"]:
        for route in C["calibration"]["routes"]:
            x,_=arm(t,"calibration",{}, {},forced_route=route);a.append(x);emit("R15_CAL_ARM",x)
    emit("R15_CAL_SUMMARY",{"rows":len(a),"attempts":sum(x["attempts"] for x in a if x["attempts"] is not None),"unknown_cost_arms":sum(x["attempts"] is None for x in a),"status":[{"task":x["task"],"route":x["forced_route"],"outcome":x["judge"]["status"]} for x in a]})
elif mode=="evaluation":
    ledger=load("calibration-ledger.json")
    if ledger["status"]!="FROZEN_INDEPENDENT_CALIBRATION" or ledger["contract"]!=C["id"]:raise ValueError("unqualified ledger")
    caches={"incumbent":{},"challenger":{}}
    for i,t in enumerate([t for t in T if t["split"]=="evaluation"],1):
        order=["incumbent","challenger"] if i%2 else ["challenger","incumbent"]
        for v in order:
            x,caches[v]=arm(t,v,caches[v],ledger["contexts"],ordinal=i);emit("R15_EVAL_ARM",x)
else:raise ValueError("unknown mode")
