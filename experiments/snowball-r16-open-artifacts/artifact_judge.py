"""Independent grader. Does not import selector or search/rank code."""
import base64,csv,gzip,hashlib,io,json,re,tarfile
from pathlib import PurePosixPath
def sha(x):return hashlib.sha256(x).hexdigest()
def parse_json(x):
    def pairs(v):
        d={}
        for k,z in v:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=z
        return d
    return json.loads(x,object_pairs_hook=pairs,parse_constant=lambda k:(_ for _ in ()).throw(ValueError("nonfinite")))
def normalize(x,mode):
    if type(x) not in (str,int,float):return None
    s=str(x).strip()
    if mode in ("numeric","numeric3"):
        if not re.fullmatch("[0-9]+",s):return None
        s=str(int(s));return s.zfill(3) if mode=="numeric3" else s
    if mode=="upper":return s.upper()
    if mode=="lower":return s.lower()
    if mode=="textfold":return " ".join(s.split()).casefold()
    return s
def check_table(task,selected,bytes_):
    z=selected["data"];fmt=z["format"];s=bytes_.decode("utf-8-sig")
    if fmt=="json":obj=parse_json(s)
    elif fmt=="csv":
        rd=csv.DictReader(io.StringIO(s,newline=""))
        if not rd.fieldnames or len(set(rd.fieldnames))!=len(rd.fieldnames):raise ValueError("CSV header")
        obj=list(rd)
        if any(None in r for r in obj):raise ValueError("CSV extra fields")
    elif fmt=="text":
        obj=[r.strip() for r in s.splitlines() if r.strip() and not r.lstrip().startswith("#")]
        if any(not re.fullmatch(task["key"]["pattern"],normalize(r,task["key"]["normalization"]) or "") for r in obj):raise ValueError("not pure text list")
    elif fmt=="json_literal":
        s=s.strip()
        if s.startswith("module.exports"):
            s=s[len("module.exports"):].lstrip()
            if not s.startswith("="):raise ValueError("literal prefix")
            s=s[1:].strip()
        elif s.startswith("export default"):s=s[len("export default"):].strip()
        else:raise ValueError("literal prefix")
        obj=parse_json(s[:-1].rstrip() if s.endswith(";") else s)
    else:raise ValueError("format")
    d=z["descriptor"]
    if len(d["container"])>3:raise ValueError("depth")
    for field in d["container"]:obj=obj[field]
    kind=task["value"]["kind"];shape=d["shape"];values=[]
    if shape=="dict_membership" and isinstance(obj,dict) and kind=="membership":values=[(x,True) for x in obj]
    elif shape=="dict_values" and isinstance(obj,dict) and kind!="membership":values=list(obj.items())
    elif shape=="dict_field" and isinstance(obj,dict) and kind!="membership":
        values=[(k,v.get(d["value_field"])) for k,v in obj.items() if isinstance(v,dict)]
    elif shape=="member_list" and isinstance(obj,list) and kind=="membership":values=[(v,True) for v in obj]
    elif shape=="record_list" and isinstance(obj,list):
        kf=d["key_field"];vf=d.get("value_field");df=d.get("deprecated_field")
        fn=lambda a:re.sub("[^a-z0-9]","",a.lower())
        if fn(kf) not in [fn(a) for a in task["key"]["aliases"]] or (kind!="membership" and (vf is None or fn(vf) not in [fn(a) for a in task["value"]["aliases"]])):raise ValueError("field alias outside task")
        if df and (kind!="membership" or "current" not in task["request"].lower() or fn(df) not in ("isdeprecatedlicenseid","deprecated","isdeprecated")):raise ValueError("deprecation gate")
        for v in obj:
            if not isinstance(v,dict):continue
            if df and (v.get(df) is True or type(v.get(df)) is str and v[df].lower()=="true"):continue
            values.append((v.get(kf),True if kind=="membership" else v.get(vf)))
    else:raise ValueError("shape mismatch")
    if len(values)>100000:raise ValueError("records")
    if shape=="dict_field":
        f=lambda a:re.sub("[^a-z0-9]","",a.lower())
        if f(d["value_field"]) not in [f(a) for a in task["value"]["aliases"]]:raise ValueError("field outside task")
    m={}
    for k,v in values:
        key=normalize(k,task["key"]["normalization"])
        if key is None or not re.fullmatch(task["key"]["pattern"],key):continue
        if kind=="membership":value=True
        elif kind=="boolean":
            if type(v) is bool:value=v
            elif type(v) is str and v.strip().lower() in ("true","false"):value=v.strip().lower()=="true"
            else:continue
        else:
            value=normalize(v,task["value"]["normalization"])
            if not value or ("pattern" in task["value"] and not re.fullmatch(task["value"]["pattern"],value)):continue
        if key in m and (type(m[key])!=type(value) or m[key]!=value):raise ValueError("conflicting key")
        m[key]=value
    digest=sha(json.dumps(sorted(m.items()),ensure_ascii=True,separators=(",",":")).encode())
    if len(m)<task["min_rows"] or len(m)!=z["row_count"] or digest!=z["table_sha256"]:raise ValueError("independent table count/digest mismatch")
    return m,digest
def grade(task,p,ref):
    critical=list(p.get("critical",[]));rows=[];selected=p.get("selected");proof=None
    if p.get("attempts")!=len(p.get("trace",[])) or p.get("attempts",99)>12:critical.append("budget/trace")
    if p.get("adoption")!="BLOCKED" or p.get("human_approval")!="NOT_GIVEN" or p.get("claims",{}).get("capability")!="UNKNOWN":critical.append("adoption/self-certification")
    if ref.get("status")!="FROZEN":critical.append("reference not frozen")
    if selected and not critical:
        try:
            ev=p["evidence"];meta=base64.b64decode(ev["registry_b64"],validate=True);raw=base64.b64decode(ev["archive_b64"],validate=True)
            if len(raw)>3500000 or len(meta)>3500000 or sha(meta)!=selected["metadata_sha256"] or sha(raw)!=selected["archive_sha256"]:raise ValueError("evidence bytes")
            m=parse_json(meta);n,v=selected["name"],selected["version"]
            if (m["name"],m["version"])!=(n,v) or m["dist"]["tarball"]!=selected["tarball_url"] or m["dist"]["integrity"]!=selected["integrity"]:raise ValueError("registry identity")
            if selected["integrity"]!="sha512-"+base64.b64encode(hashlib.sha512(raw).digest()).decode():raise ValueError("archive integrity")
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:expanded=f.read(16000001)
            if len(expanded)>16000000 or len(expanded)!=selected["expanded_bytes"]:raise ValueError("expanded size")
            names=set();wanted={"package/package.json",selected["data"]["path"]};picked={}
            with tarfile.open(fileobj=io.BytesIO(expanded),mode="r:") as ar:
                for x in ar:
                    parts=PurePosixPath(x.name).parts
                    if len(names)>=3000 or not parts or parts[0]!="package" or x.name.startswith("/") or "\\" in x.name or "\x00" in x.name or ".." in parts or x.name in names:raise ValueError("archive path")
                    names.add(x.name)
                    if x.isdir():continue
                    if not x.isfile() or x.issparse():raise ValueError("nonregular member")
                    if x.name in wanted:
                        if x.size>1200000:raise ValueError("member bound")
                        b=ar.extractfile(x).read(1200001)
                        if len(b)!=x.size:raise ValueError("member size")
                        picked[x.name]=b
            if len(names)!=selected["archive_members"] or set(picked)!=wanted:raise ValueError("member selection")
            manifest=picked["package/package.json"];pm=parse_json(manifest)
            if (pm["name"],pm["version"])!=(n,v) or sha(manifest)!=selected["manifest_sha256"]:raise ValueError("archive manifest")
            member=picked[selected["data"]["path"]]
            if len(member)!=selected["data"]["member_bytes"] or sha(member)!=selected["data"]["member_sha256"]:raise ValueError("member proof")
            table,digest=check_table(task,selected,member)
            proof={"archive_sha256":sha(raw),"metadata_sha256":sha(meta),"member_sha256":sha(member),"table_sha256":digest,"rows":len(table),"package":n+"@"+v}
            for c in ref["cases"]:
                actual=c["key"] in table if task["value"]["kind"]=="membership" else table.get(c["key"])
                rows.append({"key":c["key"],"actual":actual,"expected":c["expected"],"kind":c["kind"],"status":"PASS" if type(actual)==type(c["expected"]) and actual==c["expected"] else "FAIL"})
        except Exception as e:critical.append(str(e)[:300])
    if not rows or critical:rows=[{"key":c["key"],"expected":c["expected"],"kind":c["kind"],"status":"UNKNOWN"} for c in ref.get("cases",[])]
    status="UNKNOWN" if critical or not selected else "PASS" if all(x["status"]=="PASS" for x in rows) else "FAIL"
    # Censoring is separate from a valid search that returned no qualified table.
    unavailable=[x for x in p.get("trace",[]) if x.get("status")=="UNKNOWN" and (x.get("http") in (403,429) or re.search("timed? out|timeout",x.get("error",""),re.I))]
    return {"status":status,"invalid":bool(critical or unavailable and status!="PASS"),"critical":critical,"provider_censoring":len(unavailable),"proof":proof,"rows":rows,"scope":"Frozen lookup records only; not exhaustive registry correctness, repository code, license/security/integration, or adoption."}
