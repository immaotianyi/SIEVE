"""Independent common judge: no selector scoring/route logic imported."""
import base64,hashlib,json,re,subprocess,sys
from pathlib import Path
def eq(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,list):return len(a)==len(b) and all(eq(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):return a.keys()==b.keys() and all(eq(a[k],b[k]) for k in a)
    return a==b
def grade(task,packet,fixtures,pin,catalog,adapter):
    selected=packet.get("selected");critical=list(packet.get("critical",[]));proof=[];rows=[]
    if packet.get("attempts")!=len(packet.get("trace",[])) or packet.get("attempts",99)>6:critical.append("budget/trace mismatch")
    if packet.get("adoption")!="BLOCKED" or packet.get("human_approval")!="NOT_GIVEN":critical.append("authorization gate")
    if packet.get("claims",{}).get("capability")!="UNKNOWN":critical.append("selector self-certified capability")
    if not selected:
        return {"status":"UNKNOWN","reason":"no source-bound candidate","critical":critical,"proof":[],"rows":[{"case":f["case"],"status":"UNKNOWN"} for f in fixtures]}
    c=next((x for x in catalog if x["id"]==selected.get("id")),None)
    if c is None or selected.get("module")!=c["module"] or selected.get("apis")!=c["apis"] or c["input_shape"]!=task["input_shape"] or c["output_shape"]!=task["output_shape"]:critical.append("candidate identity or shape mismatch")
    try:
        if c is None:raise ValueError("candidate absent")
        for k in ("doc","source"):
            e=packet["evidence"][k];f=pin["files"][c["module"]][k];raw=base64.b64decode(e["bytes_b64"],validate=True)
            digest=hashlib.sha1(("blob %d\0"%len(raw)).encode()+raw).hexdigest()
            if e["path"]!=f["path"] or e["sha"]!=f["sha"] or digest!=f["sha"] or len(raw)!=f["size"]:raise ValueError("independent byte binding mismatch")
            lines=raw.decode("utf-8","strict").splitlines()
            for name in c["apis"]:
                v=e["anchors"][name]
                if len(v)!=1:raise ValueError("missing exact API anchor")
                line=v[0]["line"]
                if not isinstance(line,int) or line<1 or line>len(lines):raise ValueError("anchor bounds")
                s=lines[line-1]
                if k=="doc":
                    if not s.lstrip().startswith(".. ") or "::" not in s or not re.search(r"(?<![\w])"+re.escape(name)+r"(?![\w])",s.split("::",1)[1]):raise ValueError("independent doc declaration mismatch")
                elif name=="reader":
                    if "from _csv import" not in s or not re.search(r"\breader\b","\n".join(lines[line-1:line+4])):raise ValueError("reader import mismatch")
                elif not re.search(r"\b(?:def|class)\s+"+re.escape(name)+r"\b",s):raise ValueError("independent source declaration mismatch")
            proof.append({"kind":k,"path":f["path"],"sha":digest,"bytes":len(raw),"anchors":e["anchors"]})
    except Exception as e:critical.append(str(e))
    if critical:return {"status":"UNKNOWN","reason":"critical source/gate failure","critical":critical,"proof":proof,"rows":[{"case":f["case"],"status":"UNKNOWN"} for f in fixtures]}
    try:
        proc=subprocess.run([sys.executable,"-B",str(adapter)],input=json.dumps({"selected":selected,"inputs":[f["input"] for f in fixtures]}),capture_output=True,text=True,timeout=30,check=True)
        v=json.loads(proc.stdout)
        if v["python"]!=pin["version"] or len(v["rows"])!=len(fixtures):raise ValueError("runtime version or denominator mismatch")
        for f,a in zip(fixtures,v["rows"]):
            if not a["ok"]:rows.append({"case":f["case"],"status":"FAIL","error":a["error"]});continue
            actual=a["actual"];expected=f["expected"]
            good=any(eq(actual,z) for z in expected) if f.get("comparison")=="one_of" else eq(actual,expected)
            rows.append({"case":f["case"],"status":"PASS" if good else "FAIL","actual":actual})
    except Exception as e:return {"status":"UNKNOWN","reason":str(e)[:300],"critical":critical,"proof":proof,"rows":[{"case":f["case"],"status":"UNKNOWN"} for f in fixtures]}
    return {"status":"PASS" if all(x["status"]=="PASS" for x in rows) else "FAIL","critical":critical,"proof":proof,"rows":rows,"runtime":v["python"],"scope":"Only frozen examples and own adapter; no full conformance, licence/security/integration or adoption claim."}
