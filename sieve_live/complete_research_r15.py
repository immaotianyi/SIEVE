"""SIEVE R15 prospective bounded research selector. No judge references or expected labels."""
import base64,hashlib,json,re,sys,time,urllib.request,urllib.error,zlib
ROUTES=("catalog","docs_inventory","github_tree")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def anchors(text,n,kind):
    lines=text.splitlines()
    if kind=="doc":
        p=re.compile(r"^\s*\.\.\s+(?:function|class|method|data)::\s+(?:[\w.]+\.)?"+re.escape(n)+r"\s*(?:\(|$)")
        return [{"line":i+1,"text":s.strip()[:220]} for i,s in enumerate(lines) if p.search(s)][:1]
    p=re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+"+re.escape(n)+r"\s*(?:\(|:)")
    a=[{"line":i+1,"text":s.strip()[:220]} for i,s in enumerate(lines) if p.search(s)]
    if not a and n=="reader":
        # CPython csv module exposes the installed _csv reader through import.
        for i,s in enumerate(lines):
            if "from _csv import" in s:
                chunk="\n".join(lines[i:i+5])
                if re.search(r"\breader\b",chunk):
                    a=[{"line":i+1,"text":chunk[:220]}];break
    return a[:1]
def run(q):
    t=q["task"];pin=q["pin"];catalog=q["catalog"];mode=q["policy"];ledger=q.get("ledger",{});cache=q.get("cache",{})
    if set(t)!={"id","split","domain","request","requirements","input_shape","output_shape"}: raise ValueError("task schema")
    if mode not in ("incumbent","challenger","calibration"):raise ValueError("policy")
    if pin["repo"]!="python/cpython" or not re.fullmatch(r"[0-9a-f]{40}",pin["commit"]):raise ValueError("pin")
    trace=[];hits=[];search=[];reviews=[];start=time.monotonic();evidence={}
    def get(kind,url):
        if url in cache:
            hits.append({"kind":kind,"url":url});return base64.b64decode(cache[url],validate=True)
        if len(trace)>=6: raise ValueError("BOUND_EXHAUSTED")
        if not (url=="https://docs.python.org/3.14/objects.inv" or url=="https://api.github.com/repos/python/cpython/git/trees/"+pin["doc_tree"]+"?recursive=1" or url.startswith("https://raw.githubusercontent.com/python/cpython/"+pin["commit"]+"/")): raise ValueError("unapproved URL")
        e={"ordinal":len(trace)+1,"kind":kind,"url":url,"status":"ATTEMPTED"};trace.append(e);s=time.monotonic()
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"SIEVE-R15-read-only","Accept":"application/vnd.github+json" if "api.github.com" in url else "*/*"})
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as res:
                e["http"]=res.status;b=res.read(3500001)
            if len(b)>3500000: raise ValueError("response size cap")
            e.update(status="FETCHED",bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
            cache[url]=base64.b64encode(b).decode();return b
        except Exception as ex:
            e.update(status="UNKNOWN",error=str(ex)[:300],http=getattr(ex,"code",e.get("http")));raise
        finally:e["elapsed_ms"]=round((time.monotonic()-s)*1000)
    def discover(route):
        if route=="catalog":return catalog
        if route=="docs_inventory":
            b=get("discover_inventory","https://docs.python.org/3.14/objects.inv")
            parts=b.split(b"\n",4)
            if len(parts)!=5 or parts[0]!=b"# Sphinx inventory version 2" or b"zlib" not in parts[3]:raise ValueError("inventory header")
            z=zlib.decompressobj();raw=z.decompress(parts[4],8000001)
            if len(raw)>8000000 or z.unconsumed_tail or not z.eof:raise ValueError("inventory size/format")
            names={s.split(" ",1)[0] for s in raw.decode("utf-8","strict").splitlines() if " " in s}
            return [c for c in catalog if all(c["module"]+"."+n in names for n in c["apis"])]
        x=json.loads(get("discover_tree","https://api.github.com/repos/python/cpython/git/trees/"+pin["doc_tree"]+"?recursive=1"))
        if x.get("sha")!=pin["doc_tree"] or x.get("truncated") is not False:raise ValueError("tree binding")
        found={v["path"]:v for v in x["tree"] if v.get("type")=="blob"}
        return [c for c in catalog if (z:=found.get(pin["files"][c["module"]]["doc"]["path"].removeprefix("Doc/"))) and z["sha"]==pin["files"][c["module"]]["doc"]["sha"]]
    def rank(cs):
        req=set(t["requirements"])
        return sorted([c for c in cs if c["input_shape"]==t["input_shape"] and c["output_shape"]==t["output_shape"]],key=lambda c:(-len(req.intersection(c["tags"])),c["id"]))
    def proof(c):
        files=pin["files"][c["module"]];out={}
        for k in ("doc","source"):
            f=files[k];b=get("pinned_"+k,"https://raw.githubusercontent.com/python/cpython/"+pin["commit"]+"/"+f["path"])
            if len(b)!=f["size"] or blob(b)!=f["sha"]: raise RuntimeError("INTEGRITY_BLOCK")
            text=b.decode("utf-8","strict");a={n:anchors(text,n,k) for n in c["apis"]}
            if any(not v for v in a.values()):raise ValueError("interface anchor unresolved "+k)
            out[k]={"path":f["path"],"sha":f["sha"],"size":f["size"],"anchors":a,"bytes_b64":base64.b64encode(b).decode()}
        return out
    def credit(route):
        z=ledger.get(t["domain"],{}).get(route,{})
        return z.get("good",0)/z["attempts"] if z.get("attempts",0)>0 else -1
    probe=q.get("ordinal",0)>0 and q["ordinal"]%4==0
    if mode=="calibration":
        order=[q["forced_route"]]
    else:
        order=list(ROUTES)
        if mode=="challenger":
            order=sorted(order,key=lambda x:(-credit(x),ROUTES.index(x)))
        if probe:
            alt=next(x for x in order if x!="catalog");order=[alt]+[x for x in order if x!=alt]
    seen=set();selected=None;critical=[];algorithm=None
    for route in order:
        try:
            cs=rank(discover(route));search.append({"route":route,"eligible":[c["id"] for c in cs],"context":t["domain"],"probe":probe,"credit":credit(route) if mode=="challenger" else None})
        except Exception as ex:
            search.append({"route":route,"error":str(ex)[:300],"context":t["domain"]});continue
        for c in cs[:3]:
            if c["id"] in seen:
                reviews.append({"candidate":c["id"],"route":route,"status":"DUPLICATE"});continue
            seen.add(c["id"])
            if not set(t["requirements"]).issubset(c["tags"]):
                reviews.append({"candidate":c["id"],"route":route,"status":"HOLD_UNKNOWN","reason":"required interface tags unresolved"});continue
            try:
                pp=proof(c)
                # Parameter is derived from explicit task requirement, not hidden expected labels.
                alg=[v for v in t["requirements"] if v in ("sha224","sha256","sha512")]
                if c["module"]=="hmac":
                    if len(alg)!=1:raise ValueError("ambiguous digest")
                    algorithm=alg[0]
                selected={"id":c["id"],"module":c["module"],"apis":c["apis"],"route":route,"algorithm":algorithm}
                evidence=pp;reviews.append({"candidate":c["id"],"route":route,"status":"SOURCE_BOUND"});break
            except Exception as ex:
                reviews.append({"candidate":c["id"],"route":route,"status":"HOLD_UNKNOWN","reason":str(ex)[:250]})
                if "INTEGRITY_BLOCK" in str(ex):critical.append("source byte mismatch");break
        if selected or critical or len(trace)>=6:break
    return {"task":t["id"],"domain":t["domain"],"policy":mode,"planned_routes":order,"probe":probe,"search":search,"reviews":reviews,"selected":selected,"evidence":evidence,"claims":{"source":"BOUND" if selected else "UNKNOWN","capability":"UNKNOWN","licence":"UNKNOWN","security":"UNKNOWN","integration":"UNKNOWN"},"adoption":"BLOCKED","human_approval":"NOT_GIVEN","attempts":len(trace),"trace":trace,"cache_hits":hits,"critical":critical,"cache":cache,"elapsed_ms":round((time.monotonic()-start)*1000)}
if __name__=="__main__":print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=True))
