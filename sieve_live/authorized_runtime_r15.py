"""Only own adapters invoking installed stdlib. No fetched upstream source is executed."""
import ast,base64,csv,hmac,hashlib,io,json,sys,urllib.parse
def run(s,x):
    ident=s["id"]
    if ident=="csv.reader":return list(csv.reader(io.StringIO(x["text"],newline=""),strict=True))
    if ident=="csv.DictReader":return list(csv.DictReader(io.StringIO(x["text"],newline=""),strict=True))
    if ident in ("base64.b16","base64.b64","base64.b32","base64.b32hex","base64.urlsafe"):
        names={"base64.b16":("b16encode","b16decode"),"base64.b64":("b64encode","b64decode"),"base64.b32":("b32encode","b32decode"),"base64.b32hex":("b32hexencode","b32hexdecode"),"base64.urlsafe":("urlsafe_b64encode","urlsafe_b64decode")}[ident]
        b=bytes.fromhex(x["hex"]);out=getattr(base64,names[0])(b)
        return {"encoded":out.decode("ascii"),"decoded_hex":getattr(base64,names[1])(out).hex()}
    if ident=="urllib.parse.urlsplit":
        a=urllib.parse.urlsplit(x["uri"])
        return {"scheme":a.scheme,"authority":a.netloc,"path":a.path,"query":a.query,"fragment":a.fragment}
    if ident=="urllib.parse.urlparse":
        a=urllib.parse.urlparse(x["uri"])
        return {"scheme":a.scheme,"authority":a.netloc,"path":a.path,"params":a.params,"query":a.query,"fragment":a.fragment}
    if ident=="urllib.parse.urljoin":return urllib.parse.urljoin(x["base"],x["relative"])
    if ident in ("hmac.digest","hmac.new"):
        algorithm=s.get("algorithm")
        if algorithm not in ("sha224","sha256","sha512"):raise ValueError("digest outside allowed task")
        key,msg=bytes.fromhex(x["key_hex"]),bytes.fromhex(x["message_hex"]);n=x["tag_bytes"]
        out=hmac.digest(key,msg,algorithm) if ident=="hmac.digest" else hmac.new(key,msg,algorithm).digest()
        if not isinstance(n,int) or n<1 or n>len(out):raise ValueError("invalid truncation")
        return out[:n].hex()
    if ident=="hashlib.sha256":return hashlib.sha256(bytes.fromhex(x["hex"])).hexdigest()
    if ident=="json.loads":return json.loads(x["text"])
    if ident=="ast.literal_eval":return ast.literal_eval(x["text"])
    raise ValueError("unknown authorized adapter")
if __name__=="__main__":
    q=json.load(sys.stdin);out=[]
    for x in q["inputs"]:
        try:out.append({"ok":True,"actual":run(q["selected"],x)})
        except Exception as e:out.append({"ok":False,"error":type(e).__name__+": "+str(e)[:250]})
    print(json.dumps({"python":".".join(map(str,sys.version_info[:3])),"rows":out},ensure_ascii=True,allow_nan=False))
