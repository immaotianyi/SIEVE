import json,hashlib,urllib.request
from pathlib import Path
p=Path(__file__).resolve().parent
c=json.loads((p/"hmac-excerpt-contract.json").read_text())
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
out={"url":c["url"],"attempt":1}
try:
    with urllib.request.build_opener(NoRedirect()).open(c["url"],timeout=20) as r: b=r.read(c["limit"]+1);out["http"]=r.status
    out["bytes"]=len(b);out["sha256"]=hashlib.sha256(b).hexdigest()
    if len(b)!=c["bytes"] or out["sha256"]!=c["sha256"]: raise ValueError("reference digest/size mismatch")
    lines=b.decode("utf-8","strict").splitlines()
    hits=[i for i,s in enumerate(lines) if s.strip().startswith("4.2.") and "Test Case 1" in s]
    # RFC 4231 section titles may differ. Bound exact complete reference lines if necessary.
    if len(lines)>600: raise ValueError("line cap")
    out["lines"]=lines;out["status"]="BOUND"
except Exception as e: out["status"]="UNKNOWN";out["error"]=str(e)
print("R15_HMAC_BEGIN");print(json.dumps(out));print("R15_HMAC_END")
