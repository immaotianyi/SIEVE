"""Bounded open-artifact selection. Does not receive independent expected keys."""
import base64,csv,gzip,hashlib,io,json,re,sys,tarfile,time,urllib.request,urllib.parse
from pathlib import Path,PurePosixPath
ROUTES=("npm","github")
LIM={"attempts":12,"compressed":3500000,"expanded":16000000,"members":3000,"member":1200000,"files":40,"parse":5000000,"records":100000}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):return None
OP=urllib.request.build_opener(NoRedirect())
def sha(b):return hashlib.sha256(b).hexdigest()
def fieldnorm(s):return re.sub(r"[^a-z0-9]","",s.lower())
def norm(v,k):
    if not isinstance(v,(str,int,float)) or type(v) is bool:return None
    s=str(v).strip()
    if k=="numeric":return str(int(s)) if re.fullmatch(r"[0-9]+",s) else None
    if k=="numeric3":return str(int(s)).zfill(3) if re.fullmatch(r"[0-9]+",s) else None
    if k=="upper":return s.upper()
    if k=="lower":return s.lower()
    if k=="textfold":return " ".join(s.split()).casefold()
    return s
def jsonstrict(b):
    def pairs(ps):
        out={}
        for k,v in ps:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def identity(n,v):
    return isinstance(n,str) and re.fullmatch(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*",n) and isinstance(v,str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.+-]+)?",v)
def safeurl(u,hosts):
    x=urllib.parse.urlsplit(u)
    return x.scheme=="https" and x.hostname in hosts and not x.username and not x.password and x.port in (None,443) and not x.fragment
def tarfiles(b):
    with gzip.GzipFile(fileobj=io.BytesIO(b)) as g:raw=g.read(LIM["expanded"]+1)
    if len(raw)>LIM["expanded"]:raise ValueError("expanded archive cap")
    out={};seen=set()
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as t:
        for i,m in enumerate(t):
            if i>=LIM["members"]:raise ValueError("archive member cap")
            n=m.name;parts=PurePosixPath(n).parts
            if not parts or parts[0]!="package" or n.startswith("/") or "\\" in n or "\x00" in n or ".." in parts or n in seen:raise ValueError("unsafe/duplicate archive path")
            seen.add(n)
            if m.isdir():continue
            if not m.isfile() or m.issparse():raise ValueError("nonregular archive member")
            if m.size<=LIM["member"]:
                f=t.extractfile(m)
                if f is None:raise ValueError("member unavailable")
                v=f.read(LIM["member"]+1)
                if len(v)!=m.size:raise ValueError("member length")
                out[n]=v
    return out,len(seen),len(raw)
def decode(b,path,task):
    s=b.decode("utf-8-sig","strict")
    suffix=PurePosixPath(path).suffix.lower()
    if suffix==".json":return jsonstrict(s),"json"
    if suffix==".csv":
        rd=csv.DictReader(io.StringIO(s,newline=""))
        if not rd.fieldnames or len(set(rd.fieldnames))!=len(rd.fieldnames):raise ValueError("CSV header")
        a=list(rd)
        if len(a)>LIM["records"] or any(None in z for z in a):raise ValueError("CSV records")
        return a,"csv"
    if suffix==".txt" and task["value"]["kind"]=="membership":
        a=[x.strip() for x in s.splitlines() if x.strip() and not x.lstrip().startswith("#")]
        if not a or any(not re.fullmatch(task["key"]["pattern"],norm(x,task["key"]["normalization"]) or "") for x in a):raise ValueError("not a pure membership list")
        return a,"text"
    if suffix==".js":
        m=re.fullmatch(r"\s*(?:module\.exports\s*=|export\s+default)\s*([\s\S]*?)\s*;?\s*",s)
        if not m:raise ValueError("not a strict inert JSON literal")
        return jsonstrict(m.group(1)),"json_literal"
    raise ValueError("unsupported data format")
def fields(a):
    counts={}
    for x in a[:64]:
        if isinstance(x,dict):
            for k in x:
                if isinstance(k,str):counts[k]=counts.get(k,0)+1
    return sorted(counts,key=lambda k:(-counts[k],k))
def aliases(keys,names):
    out=[]
    for n in names:
        for k in keys:
            if fieldnorm(k)==fieldnorm(n) and k not in out:out.append(k)
    return out[:6]
def nodes(x,path=(),depth=0):
    yield x,list(path)
    if depth<3 and isinstance(x,dict) and len(x)<=32:
        for k,v in sorted(x.items()):
            if isinstance(v,(dict,list)):yield from nodes(v,path+(k,),depth+1)
def table(n,d,t):
    shape=d["shape"];kf=d.get("key_field");vf=d.get("value_field");df=d.get("deprecated_field")
    if shape=="dict_membership":raw=((k,True) for k in n)
    elif shape=="dict_values":raw=n.items()
    elif shape=="dict_field":raw=((k,v.get(vf)) for k,v in n.items() if isinstance(v,dict))
    elif shape=="member_list":raw=((x,True) for x in n)
    elif shape=="record_list":
        raw=((x.get(kf),True if t["value"]["kind"]=="membership" else x.get(vf)) for x in n if isinstance(x,dict) and not (df and (x.get(df) is True or isinstance(x.get(df),str) and x[df].lower()=="true")))
    else:raise ValueError("descriptor shape")
    out={};dropped=0;kind=t["value"]["kind"]
    for i,(k,v) in enumerate(raw):
        if i>=LIM["records"]:raise ValueError("record cap")
        k=norm(k,t["key"]["normalization"])
        if k is None or not re.fullmatch(t["key"]["pattern"],k):dropped+=1;continue
        if kind=="membership":v=True
        elif kind=="boolean":
            if isinstance(v,str) and v.strip().lower() in ("true","false"):v=v.strip().lower()=="true"
            if type(v) is not bool:dropped+=1;continue
        else:
            v=norm(v,t["value"]["normalization"])
            if v is None or not v or ("pattern" in t["value"] and not re.fullmatch(t["value"]["pattern"],v)):dropped+=1;continue
        if k in out and out[k]!=v:raise ValueError("conflicting normalized key")
        out[k]=v
    return out,dropped
def descriptors(n,path,t):
    kind=t["value"]["kind"]
    if isinstance(n,dict):
        yield {"container":path,"shape":"dict_membership" if kind=="membership" else "dict_values"}
        if kind!="membership":
            for v in aliases(fields(list(n.values())),t["value"].get("aliases",[])):yield {"container":path,"shape":"dict_field","value_field":v}
    elif isinstance(n,list):
        if kind=="membership":yield {"container":path,"shape":"member_list"}
        ks=fields(n);kfs=aliases(ks,t["key"].get("aliases",[]))
        vfs=[None] if kind=="membership" else aliases(ks,t["value"].get("aliases",[]))
        dep=aliases(ks,["isDeprecatedLicenseId","deprecated","isDeprecated"]) if kind=="membership" and "current" in t["request"].lower() else []
        for k in kfs:
            for v in vfs:
                if k!=v:yield {"container":path,"shape":"record_list","key_field":k,"value_field":v,"deprecated_field":dep[0] if dep else None}
def mapdigest(m):return sha(json.dumps(sorted(m.items()),ensure_ascii=True,separators=(",",":")).encode())
def select_data(files,t):
    def excluded(path):
        n=PurePosixPath(path).name.lower();parts=[x.lower() for x in PurePosixPath(path).parts]
        return n in ("package.json","package-lock.json","npm-shrinkwrap.json","tsconfig.json","bower.json") or any(x in ("test","tests","example","examples","node_modules","__tests__","fixtures") for x in parts) or n.endswith(".schema.json")
    def rank(p):
        n=PurePosixPath(p).name.lower()
        return (0 if re.search(r"data|database|registry|codes|list|index|types|countries|licenses|exceptions|status|protocol",n) else 1,0 if n.endswith(".json") else 1,p)
    paths=sorted([p for p in files if not excluded(p) and PurePosixPath(p).suffix.lower() in (".json",".csv",".txt",".js")],key=rank)
    best=None;scans=[];used=0
    for path in paths[:LIM["files"]]:
        b=files[path]
        if used+len(b)>LIM["parse"]:break
        used+=len(b);record={"path":path,"bytes":len(b)}
        try:
            x,fmt=decode(b,path,t);num=0;maxrows=0;conflicts=0
            for idx,(n,loc) in enumerate(nodes(x)):
                if idx>=64:break
                for desc in descriptors(n,loc,t):
                    num+=1
                    try:m,drop=table(n,desc,t)
                    except ValueError:conflicts+=1;continue
                    size=len(m);maxrows=max(maxrows,size)
                    if size<t["min_rows"]:continue
                    z={"path":path,"member_sha256":sha(b),"member_bytes":len(b),"format":fmt,"descriptor":desc,"row_count":size,"dropped":drop,"table_sha256":mapdigest(m)}
                    rankkey=(-size,path,json.dumps(desc,sort_keys=True))
                    if best is None or rankkey<best[0]:best=(rankkey,z)
            record.update(status="SCANNED",descriptors=num,max_rows=maxrows,conflicts=conflicts)
        except Exception as e:record.update(status="UNSUPPORTED",reason=str(e)[:180])
        scans.append(record)
    return best[1] if best else None,{"eligible_files":len(paths),"parsed_bytes":used,"scans":scans}
def run(q):
    t=q["task"];policy=q["policy"];ledger=q.get("ledger",{});cache=Path(q["cache_dir"]);cache.mkdir(parents=True,exist_ok=True)
    trace=[];hits=[];searches=[];reviews=[];critical=[];start=time.monotonic();seen=set();selected=None;evidence=None
    def get(kind,url,maxbytes=LIM["compressed"]):
        if not safeurl(url,{"registry.npmjs.org","api.github.com","raw.githubusercontent.com"}):raise ValueError("unapproved URL")
        k=cache/(sha(url.encode())+".bin")
        if k.exists():
            b=k.read_bytes()
            if len(b)>maxbytes:raise ValueError("cached byte cap")
            hits.append({"kind":kind,"url":url,"bytes":len(b),"sha256":sha(b)});return b
        if len(trace)>=LIM["attempts"]:raise ValueError("BOUND_EXHAUSTED")
        e={"ordinal":len(trace)+1,"kind":kind,"url":url,"status":"ATTEMPTED"};trace.append(e);s=time.monotonic()
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"SIEVE-R16-readonly","Accept":"application/vnd.github+json" if "api.github.com" in url else "*/*"})
            with OP.open(req,timeout=15) as res:e["http"]=res.status;b=res.read(maxbytes+1)
            if len(b)>maxbytes:raise ValueError("response byte cap")
            e.update(status="FETCHED",bytes=len(b),sha256=sha(b));k.write_bytes(b);return b
        except Exception as ex:
            e.update(status="UNKNOWN",error=str(ex)[:240],http=getattr(ex,"code",e.get("http")));raise
        finally:e["elapsed_ms"]=round((time.monotonic()-s)*1000)
    def discover(route):
        if route=="npm":
            u="https://registry.npmjs.org/-/v1/search?"+urllib.parse.urlencode({"text":t["query"],"size":8})
            obj=jsonstrict(get("npm_search",u));out=[]
            for i,z in enumerate(obj["objects"][:8]):
                x=z.get("package",{});out.append({"rank":i+1,"name":x.get("name"),"version":x.get("version"),"description":str(x.get("description") or "")[:500]})
            return out
        terms=" ".join('"'+x+'"' if " " in x else x for x in t["standard_terms"])
        u="https://api.github.com/search/repositories?"+urllib.parse.urlencode({"q":terms+" in:name,description,readme","per_page":8})
        obj=jsonstrict(get("github_search",u));out=[]
        for i,z in enumerate(obj["items"][:8]):
            out.append({"rank":i+1,"repo":z.get("full_name"),"branch":z.get("default_branch"),"description":str(z.get("description") or "")[:500],"private":z.get("private")})
        return out
    def score(c):
        name=str(c.get("name") or c.get("repo") or "").lower();desc=c["description"].lower()
        return 3*sum(x in name for x in t["standard_terms"])+sum(x in desc for x in t["standard_terms"])+int(bool(re.search(r"data|database|registry|json|codes|list",name+" "+desc)))
    def candidate_identity(route,c):
        if route=="npm":return c.get("name"),c.get("version")
        repo,branch=c.get("repo"),c.get("branch")
        if c.get("private") is not False or not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or not isinstance(branch,str) or not re.fullmatch(r"[A-Za-z0-9._/-]{1,150}",branch) or any(x==".." for x in branch.split("/")):raise ValueError("unsafe repository locator")
        u="https://raw.githubusercontent.com/"+repo+"/"+urllib.parse.quote(branch,safe="")+"/package.json"
        m=jsonstrict(get("branch_manifest_discovery",u,400000))
        if m.get("private") is True:raise ValueError("private/workspace root")
        return m.get("name"),m.get("version")
    def inspect(n,v):
        u="https://registry.npmjs.org/"+urllib.parse.quote(n,safe="")+"/"+urllib.parse.quote(v,safe="")
        mb=get("exact_registry_release",u);m=jsonstrict(mb)
        if m.get("name")!=n or m.get("version")!=v:raise RuntimeError("CRITICAL release identity mismatch")
        dist=m.get("dist") or {};tar=dist.get("tarball");sri=dist.get("integrity","")
        if not isinstance(tar,str) or not safeurl(tar,{"registry.npmjs.org"}) or not re.fullmatch(r"sha512-[A-Za-z0-9+/]+={0,2}",sri):raise ValueError("SHA512 published distribution unavailable")
        raw=get("published_tarball",tar)
        if base64.b64encode(hashlib.sha512(raw).digest()).decode()!=sri[7:]:raise RuntimeError("CRITICAL published tarball digest mismatch")
        files,entries,expanded=tarfiles(raw)
        manifest=files.get("package/package.json")
        if manifest is None:raise ValueError("package manifest missing")
        pm=jsonstrict(manifest)
        if pm.get("name")!=n or pm.get("version")!=v:raise RuntimeError("CRITICAL archive manifest identity mismatch")
        data,scan=select_data(files,t)
        if not data:return None,None,scan
        out={"name":n,"version":v,"metadata_url":u,"metadata_sha256":sha(mb),"tarball_url":tar,"integrity":sri,"archive_sha256":sha(raw),"archive_bytes":len(raw),"expanded_bytes":expanded,"archive_members":entries,"manifest_sha256":sha(manifest),"repository_metadata":m.get("repository"),"gitHead":m.get("gitHead"),"declared_license_registry":m.get("license"),"declared_license_manifest":pm.get("license"),"data":data}
        return out,{"registry_b64":base64.b64encode(mb).decode(),"archive_b64":base64.b64encode(raw).decode()},scan
    def credit(route):
        z=ledger.get(t["context"],{}).get(route,{})
        return z.get("good",0)/z["attempts"] if z.get("attempts",0)>0 and not z.get("invalid") else -1
    probe=q.get("ordinal",0)>0 and q["ordinal"]%4==0
    if policy=="calibration":order=[q["forced_route"]]
    else:
        order=list(ROUTES)
        if policy=="challenger":order.sort(key=lambda x:(-credit(x),ROUTES.index(x)))
        if probe:order=order[::-1]
    for route in order:
        try:
            candidates=discover(route)
            if policy=="challenger":candidates.sort(key=lambda c:(-score(c),c["rank"]))
            searches.append({"route":route,"candidates":candidates,"credit":credit(route) if policy=="challenger" else None,"probe":probe})
        except Exception as e:searches.append({"route":route,"error":str(e)[:250]});continue
        used=0
        for c in candidates:
            if used>=2 or len(trace)>=LIM["attempts"]:break
            used+=1;rec={"route":route,"discovery":c}
            try:
                n,v=candidate_identity(route,c)
                if not identity(n,v):raise ValueError("invalid or absent package identity")
                rec.update(name=n,version=v)
                if (n,v) in seen:rec["status"]="DUPLICATE";reviews.append(rec);continue
                seen.add((n,v));z,ev,scan=inspect(n,v);rec["scan"]=scan
                if z:
                    selected=z;selected["route"]=route;evidence=ev;rec["status"]="ARTIFACT_TABLE_BOUND";reviews.append(rec);break
                rec["status"]="HOLD_UNKNOWN";rec["reason"]="no typed table meeting public structural gates"
            except Exception as e:
                rec.update(status="HOLD_UNKNOWN",reason=str(e)[:250])
                if "CRITICAL" in str(e):critical.append(str(e)[:250])
            reviews.append(rec)
            if critical:break
        if selected or critical or len(trace)>=LIM["attempts"]:break
    return {"task":t["id"],"context":t["context"],"policy":policy,"planned_routes":order,"probe":probe,"searches":searches,"reviews":reviews,"selected":selected,"evidence":evidence,"claims":{"published_artifact":"BOUND" if selected else "UNKNOWN","repository_source":"UNKNOWN","capability":"UNKNOWN","licence_compatibility":"UNKNOWN","security":"UNKNOWN","integration":"UNKNOWN"},"adoption":"BLOCKED","human_approval":"NOT_GIVEN","attempts":len(trace),"trace":trace,"cache_hits":hits,"critical":critical,"elapsed_ms":round((time.monotonic()-start)*1000)}
if __name__=="__main__":print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=True,separators=(",",":")))
