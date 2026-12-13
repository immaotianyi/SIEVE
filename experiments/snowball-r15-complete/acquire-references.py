import json,hashlib,urllib.request,urllib.error,ssl,sys
from pathlib import Path
here=Path(__file__).resolve().parent
contract=json.loads((here/"reference-acquisition.json").read_text())
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect())
for x in contract["sources"]:
    out={"id":x["id"],"url":x["url"],"attempt":1}
    try:
        req=urllib.request.Request(x["url"],headers={"User-Agent":"SIEVE public standards reference check"})
        with opener.open(req,timeout=20) as res:
            out["http"]=res.status
            b=res.read(contract["max_bytes"]+1)
        out["bytes"]=len(b);out["sha256"]=hashlib.sha256(b).hexdigest()
        if len(b)>contract["max_bytes"]: raise ValueError("oversize")
        s=b.decode("utf-8","strict")
        lines=s.splitlines()
        out["line_count"]=len(lines)
        # Log only exact source lines of the sections needed for the independent judge.
        spans={
          "REF-CSV":[("2.  Definition of the CSV Format","3.  MIME Type Registration")],
          "REF-BINARY":[("10.  Test Vectors","11.  ISO C99 Implementation")],
          "REF-URI":[("5.4.  Reference Resolution Examples","6.  Normalization and Comparison"),("3.  Syntax Components","3.1.  Scheme")],
          "REF-HMAC":[("4.  Test Cases","5.  Security Considerations")],
          "REF-JSON":[("7.  Strings","8.  String and Character Issues"),("13.  Examples","14.  Security Considerations")]
        }[x["id"]]
        out["excerpts"]=[]
        for a,z in spans:
            starts=[i for i,l in enumerate(lines) if l.strip()==a]
            if not starts:
                out["excerpts"].append({"heading":a,"status":"HEADING_NOT_FOUND"});continue
            i=starts[-1];ends=[j for j,l in enumerate(lines) if j>i and l.strip()==z]
            j=ends[0] if ends else min(len(lines),i+350)
            if j-i>350: raise ValueError("excerpt length limit")
            out["excerpts"].append({"heading":a,"line_start":i+1,"line_end":j,"lines":lines[i:j]})
        out["status"]="BOUND"
    except Exception as e: out["status"]="UNKNOWN";out["error"]=str(e)
    print("R15_REFERENCE_BEGIN")
    print(json.dumps(out,ensure_ascii=True))
    print("R15_REFERENCE_END",flush=True)
