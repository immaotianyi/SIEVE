"""Independent official-data referee acquisition. No candidate discovery."""
import csv,hashlib,io,json,re,urllib.request,urllib.error,datetime
from html.parser import HTMLParser
from pathlib import Path
HERE=Path(__file__).resolve().parent
C=json.loads((HERE/"contract.json").read_text())
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
OP=urllib.request.build_opener(NoRedirect())
def emit(tag,x):
    print(tag+"_BEGIN");print(json.dumps(x,ensure_ascii=True,separators=(",",":")));print(tag+"_END",flush=True)
def keynorm(x,kind):
    s=str(x).strip()
    if kind=="numeric":return str(int(s)) if re.fullmatch(r"[0-9]+",s) else ""
    if kind=="numeric3":return str(int(s)).zfill(3) if re.fullmatch(r"[0-9]+",s) else ""
    if kind=="upper":return s.upper()
    if kind=="lower":return s.lower()
    if kind=="textfold":return " ".join(s.split()).casefold()
    return s
def normfield(s):return re.sub(r"[^a-z0-9]","",s.lower())
def column(rows,aliases):
    if not rows:raise ValueError("no data rows")
    keys=rows[0].keys()
    for a in aliases:
        found=[k for k in keys if k is not None and normfield(k)==normfield(a)]
        if len(found)==1:return found[0]
        if len(found)>1:raise ValueError("ambiguous header "+a)
    raise ValueError("missing required column "+str(aliases)+" in "+str(list(keys)))
class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr":self.row=[];self.cell=None
        if tag in ("td","th") and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()));self.cell=None
        if tag=="tr" and self.row is not None:
            self.rows.append(self.row);self.row=None;self.cell=None
def eligible_nonreserved(s):return bool(s) and not re.match(r"(?i)^(unassigned|reserved|private use|unallocated)(?:\b|$)",s.strip())
def extract(src,b):
    t=b.decode("utf-8-sig","strict");ident=src["id"];rows=[];fields=[];bad=0
    if src["format"]=="csv":
        rdr=csv.DictReader(io.StringIO(t,newline=""));raw=list(rdr)
        if ident=="HTTP":
            a=column(raw,["Value"]);z=column(raw,["Description"]);fields=[a,z]
            for i,r in enumerate(raw,2):
                k,v=(r.get(a) or "").strip(),(r.get(z) or "").strip()
                if re.fullmatch(r"[1-5][0-9]{2}",k) and eligible_nonreserved(v):rows.append({"key":k,"value":v,"line":i})
                else:bad+=1
        elif ident=="MIME":
            a=column(raw,["Template"]);fields=[a]
            for i,r in enumerate(raw,2):
                k=(r.get(a) or "").strip().lower()
                if re.fullmatch(r"image/[a-z0-9][a-z0-9.+_-]*",k):rows.append({"key":k,"value":True,"line":i})
                else:bad+=1
        elif ident=="DNS":
            a=column(raw,["Value"]);z=column(raw,["TYPE"]);fields=[a,z]
            for i,r in enumerate(raw,2):
                k,v=(r.get(a) or "").strip(),(r.get(z) or "").strip()
                if re.fullmatch(r"[0-9]{1,5}",k) and int(k)<=65535 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*",v) and eligible_nonreserved(v):rows.append({"key":str(int(k)),"value":v,"line":i})
                else:bad+=1
        elif ident=="PROTOCOL":
            a=column(raw,["Decimal"]);z=column(raw,["Keyword"]);fields=[a,z]
            for i,r in enumerate(raw,2):
                k,v=(r.get(a) or "").strip(),(r.get(z) or "").strip()
                if re.fullmatch(r"[0-9]{1,3}",k) and int(k)<=255 and eligible_nonreserved(v):rows.append({"key":str(int(k)),"value":v,"line":i})
                else:bad+=1
        else:raise ValueError("unexpected CSV")
    elif ident=="SPDX":
        obj=json.loads(t);raw=obj["licenses"];fields=["licenses[].licenseId","licenses[].isDeprecatedLicenseId","licenses[].isOsiApproved"]
        for i,r in enumerate(raw):
            k=r.get("licenseId");dep=r.get("isDeprecatedLicenseId");osi=r.get("isOsiApproved")
            if isinstance(k,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]{1,100}",k) and type(dep) is bool:rows.append({"key":k,"deprecated":dep,"osi":osi,"index":i})
            else:bad+=1
    elif ident=="EXCEPTIONS":
        obj=json.loads(t);raw=obj["exceptions"];fields=["exceptions[].licenseExceptionId","exceptions[].isDeprecatedLicenseId"]
        for i,r in enumerate(raw):
            k=r.get("licenseExceptionId");dep=r.get("isDeprecatedLicenseId")
            if isinstance(k,str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]{1,100}",k) and type(dep) is bool:rows.append({"key":k,"deprecated":dep,"index":i})
            else:bad+=1
    elif ident=="UN":
        parser=Tables();parser.feed(t);raw=parser.rows;cols=None;fields=[]
        for i,r in enumerate(raw):
            n=[normfield(x) for x in r]
            if all(x in n for x in ["isoalpha2code","isoalpha3code","m49code"]):
                cols=tuple(n.index(x) for x in ["isoalpha2code","isoalpha3code","m49code"]);fields=[r[j] for j in cols];continue
            if cols is None or max(cols)>=len(r):continue
            a,z,m=(r[j] for j in cols)
            if re.fullmatch(r"[A-Z]{2}",a) and re.fullmatch(r"[A-Z]{3}",z) and re.fullmatch(r"[0-9]{3}",m):rows.append({"alpha2":a,"alpha3":z,"numeric":m,"html_row":i})
            else:bad+=1
        if not fields:raise ValueError("UN required header absent")
    elif ident=="LANG":
        raw=t.splitlines();fields=["bibliographic code (column 0)","ISO 639-1 (column 2)"]
        for i,s in enumerate(raw,1):
            cols=s.split("|")
            if len(cols)>=3 and re.fullmatch(r"[a-z]{3}",cols[0]) and re.fullmatch(r"[a-z]{2}",cols[2]):rows.append({"key":cols[0],"value":cols[2],"line":i})
            else:bad+=1
    else:raise ValueError("unknown reference")
    return rows,fields,len(raw),bad
def samples(task,rows):
    ident=task["id"];membership=task["value"]["kind"]=="membership"
    if ident in ("C02","E04"):
        ordered=sorted(rows,key=lambda x:x["key"])
        full={x["key"] for x in rows}
        if len(full)!=len(rows):raise ValueError("duplicate official SPDX IDs")
        parity=0 if ident=="C02" else 1
        selected=ordered[parity::2]
        raw=[(x["key"],True,x) for x in selected if x["deprecated"] is False] if ident=="C02" else [(x["key"],x["osi"],x) for x in selected if type(x["osi"]) is bool]
    elif ident in ("C03","E06"):
        # Deduplicate exactly equal country tuples, reject inconsistent codes.
        unique={}; reverse={}
        for x in rows:
            a,z,m=x["alpha2"],x["alpha3"],x["numeric"]
            if a in unique and (unique[a]["alpha3"],unique[a]["numeric"])!=(z,m):raise ValueError("conflicting UN alpha2 "+a)
            if z in reverse and reverse[z]!=a:raise ValueError("conflicting UN alpha3 "+z)
            unique[a]=x;reverse[z]=a
        ordered=[unique[k] for k in sorted(unique)]
        selected=ordered[(0 if ident=="C03" else 1)::2];full=set(unique) if ident=="C03" else set(reverse)
        raw=[(x["alpha2"],x["alpha3"],x) for x in selected] if ident=="C03" else [(x["alpha3"],x["numeric"],x) for x in selected]
    elif ident=="E05":
        full={x["key"] for x in rows}
        if len(full)!=len(rows):raise ValueError("duplicate official exception IDs")
        raw=[(x["key"],True,x) for x in rows if x["deprecated"] is False]
    else:
        full={x["key"] for x in rows}
        raw=[(x["key"],x["value"],x) for x in rows]
    mapping={};orig={}
    for k,v,x in raw:
        k=keynorm(k,task["key"]["normalization"])
        if not re.fullmatch(task["key"]["pattern"],k):continue
        if not membership and task["value"]["kind"]=="text":
            v=keynorm(v,task["value"]["normalization"])
            if not v or ("pattern" in task["value"] and not re.fullmatch(task["value"]["pattern"],v)):continue
        if k in mapping and mapping[k]!=v:raise ValueError("ambiguous official key "+k)
        mapping[k]=v;orig[k]=x
    ks=sorted(mapping)
    if len(ks)<12:raise ValueError("insufficient valid reference rows")
    # Integer floor evenly spaced indices, includes both endpoints.
    ix=[i*(len(ks)-1)//11 for i in range(12)]
    out=[{"key":ks[i],"expected":mapping[ks[i]],"source_record":orig[ks[i]],"kind":"official"} for i in ix]
    if membership:
        prefix={"C02":"SIEVE-R16-ABSENT-LICENSE-","E01":"image/x-sieve-r16-absent-","E05":"SIEVE-R16-ABSENT-EXCEPTION-"}[ident]
        for i in range(1,4):
            k=prefix+str(i).zfill(4)
            if k in full or k in mapping or not re.fullmatch(task["key"]["pattern"],k):raise ValueError("negative-control collision")
            out.append({"key":k,"expected":False,"kind":"synthetic_absent_control","absence_checked_against_full_source":True})
    return {"eligible_unique":len(ks),"full_source_unique":len(full),"sampling_indices":ix,"cases":out,"case_count":len(out)}
if __name__=="__main__":
    snapshots={};acquired={}
    for s in C["sources"]:
        out={"id":s["id"],"url":s["url"],"attempts":1,"status":"UNKNOWN","time_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            req=urllib.request.Request(s["url"],headers={"User-Agent":"SIEVE research reference verifier/1.0","Accept":"*/*"})
            with OP.open(req,timeout=25) as res:
                out["http"]=res.status;b=res.read(3500001)
            out["bytes"]=len(b);out["sha256"]=hashlib.sha256(b).hexdigest()
            if len(b)>3500000:raise ValueError("response byte bound")
            rows,fields,n,bad=extract(s,b)
            out.update(status="BOUND",fields=fields,raw_rows=n,eligible_records=len(rows),rejected_or_nondata_rows=bad)
            acquired[s["id"]]=rows
        except Exception as e:out.update(status="UNKNOWN",error=str(e)[:500],http=getattr(e,"code",out.get("http")))
        snapshots[s["id"]]=out;emit("R16_REF_SOURCE",out)
    refs={x["id"]:x["ref"] for x in C["judge_only_references"]}
    for task in C["tasks"]:
        ident=task["id"];ref=refs[ident];out={"id":ident,"source":ref,"status":"UNKNOWN"}
        try:
            if ref not in acquired:raise ValueError("source unavailable")
            out.update(samples(task,acquired[ref]),source_sha256=snapshots[ref]["sha256"],status="FROZEN")
        except Exception as e:out.update(status="UNKNOWN",reason=str(e)[:500])
        emit("R16_REF_TASK",out)
