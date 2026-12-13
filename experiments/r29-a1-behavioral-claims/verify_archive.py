"""Verify and recover exact native output files without running the experiment."""
import base64,hashlib,json,pathlib,zlib
root=pathlib.Path(__file__).resolve().parent
r=json.loads((root/"summary.json").read_text())
for a in r["raw_artifacts"]:
    raw=zlib.decompress(base64.b64decode((root/a["path"]).read_text().strip(),validate=True))
    assert len(raw)==a["decoded_length"]
    assert hashlib.sha256(raw).hexdigest()==a["sha256"]
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==a["git_blob"]
    print(a["path"],"VERIFIED",len(raw))
