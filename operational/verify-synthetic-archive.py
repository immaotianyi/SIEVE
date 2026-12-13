# Independent stdlib digest checks of the intentionally synthetic archived capsule.
import base64, hashlib, json, sys
from pathlib import Path
root=Path(__file__).resolve().parent.parent
contract=json.loads((root/"operational/infra-evidence-readback-contract.json").read_bytes())
data=(root/contract["archive_path"]).read_bytes()
def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
assert len(data)==contract["expected_bytes"] and sha(data)==contract["expected_sha256"]
o=json.loads(data); assert data==canonical(o)+b"\n"
assert o["head"]==contract["expected_ledger_head"] and o["scope"]=="PRIVATE_LOOPBACK_ONLY"
events=o["events"]; assert len(events)==contract["expected_events"]
prev="0"*64; responses=0
for i,e in enumerate(events,1):
    assert e["seq"]==i and e["prev"]==prev
    assert sha(canonical({k:v for k,v in e.items() if k!="hash"}))==e["hash"]
    prev=e["hash"]
    if e["type"]=="RESEARCH_RESPONSE":
        r=e["payload"]["receipt"]; b=base64.b64decode(r["base64"],validate=True)
        assert base64.b64encode(b).decode()==r["base64"] and len(b)==r["bytes"]
        assert sha(b)==r["sha256"]
        assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==r["blob"]
        responses+=1
assert prev==o["head"] and responses==contract["expected_responses"]
expected_paths=["operational/evidence-capsule.mjs","operational/journal.mjs","operational/research-adapter.mjs","operational/research-transport.mjs","sieve_live/connector_review.mjs","sieve_live/general_research_r13_v2.mjs","sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs"]
assert [x["path"] for x in o["runtime"]["files"]]==expected_paths
for entry in o["runtime"]["files"]: assert sha((root/entry["path"]).read_bytes())==entry["sha256"]
assert events[0]["payload"]["transport"]=="LOOPBACK_ONLY" and events[1]["payload"]["task"]["domain"]=="synthetic-fixture"
assert events[-1]["payload"]["report"]["adoption"]=="BLOCKED"
print("SIEVE_ARCHIVE_PYTHON_VERIFY "+json.dumps({"sha256":sha(data),"bytes":len(data),"head":prev,"events":len(events),"response_hashes":responses,"runtime_files":len(expected_paths),"source_ledger_required":False,"scope":"SYNTHETIC_ONLY"},separators=(",",":")))
