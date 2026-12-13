// CI-only export of fully synthetic own-code loopback fixture (no external network).
import {mkdtemp,readFile,rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createServer} from "node:http";
import {once} from "node:events";
import {initLoopbackResearch,runResearchLoopback} from "./research-adapter.mjs";
import {exportCapsule,verifyCapsule} from "./evidence-capsule.mjs";
import {task,fixture} from "./research-fixtures.mjs";
const p=await mkdtemp(join(tmpdir(),"sieve-archive-")),ledger=join(p,"ledger"),path=join(p,"private.json"),x=task("ARCHIVE","archive synthetic");
const f=fixture(x);let calls=0;
const server=createServer((req,res)=>{calls++;const url=Buffer.from(req.url.slice("/receipt/".length),"base64url").toString();res.end(Buffer.from(f[url].base64,"base64"));});
server.listen(0,"127.0.0.1");await once(server,"listening");
let cap;
try{
 const head=await initLoopbackResearch(ledger,server.address().port,40,1000,10000),out=await runResearchLoopback(ledger,head,x,"npm","ARCHIVE",Object.keys(f));
 if(calls!==7||out.decision!=="SOURCE_REVIEW_ONLY")throw Error("archive fixture mismatch");
 cap=await exportCapsule(ledger,out.head,path);
}finally{await new Promise(r=>server.close(r));}
await rm(ledger,{recursive:true});
const verified=await verifyCapsule(path,cap.capsule_sha256,cap.head),bytes=await readFile(path);
if(calls!==7||verified.request_starts!==7)throw Error("replay network side effect");
console.log("SIEVE_ARCHIVE_SYNTHETIC "+JSON.stringify({info:verified,server_requests:calls,original_deleted:true,base64:bytes.toString("base64")}));
await rm(p,{recursive:true});
