import csv, io, json, sys, tomllib, datetime, math
def typed(v):
    if isinstance(v, bool): return {"type":"bool","value":str(v).lower()}
    if isinstance(v, int): return {"type":"integer","value":str(v)}
    if isinstance(v, float):
        return {"type":"float","value":str(v)}
    if isinstance(v,str): return {"type":"string","value":v}
    if isinstance(v, datetime.datetime): return {"type":"datetime" if v.tzinfo else "datetime-local","value":v.isoformat()}
    if isinstance(v, datetime.date): return {"type":"date-local","value":v.isoformat()}
    if isinstance(v, datetime.time): return {"type":"time-local","value":v.isoformat()}
    if isinstance(v, list): return [typed(x) for x in v]
    if isinstance(v,dict): return {k:typed(x) for k,x in v.items()}
    raise ValueError("unsupported typed value")
def equal(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,dict):
        if set(a)!=set(b): return False
        if set(a)=={"type","value"} and a["type"]==b["type"]=="datetime":
            x=datetime.datetime.fromisoformat(a["value"].replace("Z","+00:00"))
            y=datetime.datetime.fromisoformat(b["value"].replace("Z","+00:00"))
            return x.tzinfo is not None and y.tzinfo is not None and x==y
        if set(a)=={"type","value"} and a["type"]==b["type"]=="float":
            x,y=float(a["value"]),float(b["value"])
            return (math.isnan(x) and math.isnan(y)) or x==y
        return all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b
def evaluate(mode,raw,expected):
    if mode=="date-controls":
        tag=lambda v,t="datetime":{"type":t,"value":v}
        z=tag("1987-07-05T17:45:00Z")
        checks=[equal(z,tag("1987-07-05T17:45:00+00:00")),equal(z,tag("1987-07-05T19:45:00+02:00")),not equal(z,tag("1987-07-05T17:45:01Z")),not equal(z,tag("1987-07-05T17:45:00","datetime-local")),not equal(z,tag("1987-07-05T17:45:00"))]
        return {"match":all(checks),"checks":checks}
    if mode=="csv":
        rows=list(csv.DictReader(io.StringIO(raw,newline=""),strict=True))
        return {"match":rows==expected,"actual":rows if rows!=expected else None}
    if mode=="toml-invalid":
        try: tomllib.loads(raw)
        except tomllib.TOMLDecodeError: return {"match":True}
        return {"match":False,"reason":"accepted invalid input"}
    result=typed(tomllib.loads(raw))
    return {"match":equal(result,expected),"actual":result if not equal(result,expected) else None}
q=json.load(sys.stdin)
try: print(json.dumps(evaluate(q["mode"],q["raw"],q.get("expected")),ensure_ascii=True))
except Exception as e: print(json.dumps({"unknown":True,"reason":type(e).__name__+": "+str(e)}))
