// Private, portable, non-executable research evidence. No restore/resume or public export.
import {readFile,lstat,realpath,open,link,unlink} from "node:fs/promises";
import {constants} from "node:fs";
import {dirname,basename,resolve,relative,isAbsolute} from "node:path";
import {fileURLToPath} from "node:url";
import {createHash,randomUUID} from "node:crypto";
import {readJournal,withLock,canon,same,digest,hex,keys,privateStat} from "./journal.mjs";
import {ENGINE,replayResearchEvents} from "./research-adapter.mjs";

const MAX_PACKAGE=8*1024*1024,MAX_EVENTS=2000,MAX_EVENT=524288;
const ROOT=fileURLToPath(new URL("../",import.meta.url));
const CODE=["operational/evidence-capsule.mjs","operational/journal.mjs","operational/research-adapter.mjs","operational/research-transport.mjs","sieve_live/connector_review.mjs","sieve_live/general_research_r13_v2.mjs","sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs"];
const sha=b=>createHash("sha256").update(b).digest("hex");
async function codeManifest(){
 const out=[];
 for(const p of CODE){const file=new URL("../"+p,import.meta.url);if(!(await lstat(file)).isFile())throw Error("runtime source not regular");const b=await readFile(file);out.push({path:p,sha256:sha(b)});}
 return {engine:ENGINE,node:process.version,files:out};
}
function outsideRepo(path){
 const rel=relative(ROOT,path);
 if(rel===""||(!isAbsolute(rel)&&rel!==".."&&!rel.startsWith("../")))throw Error("private evidence path must be outside repository");
}
async function privateParent(path){
 const p=resolve(path),d=await realpath(dirname(p));privateStat(await lstat(d),true);
 outsideRepo(d);return resolve(d,basename(p));
}
async function readPrivateBounded(path,cap=MAX_PACKAGE){
 const p=await privateParent(path),before=await lstat(p);privateStat(before,false);
 if(before.size>cap)throw Error("capsule byte limit");
 const f=await open(p,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
 try{
  const s=await f.stat();privateStat(s,false);if(s.ino!==before.ino||s.dev!==before.dev||s.size!==before.size)throw Error("capsule identity changed");
  const b=Buffer.alloc(s.size+1);let n=0;
  while(n<b.length){const q=await f.read(b,n,b.length-n,n);if(!q.bytesRead)break;n+=q.bytesRead;}
  if(n!==s.size||(await f.stat()).size!==s.size)throw Error("capsule size changed");
  return b.subarray(0,n);
 }finally{await f.close();}
}
async function writePrivateExclusive(path,bytes){
 if(bytes.length>MAX_PACKAGE)throw Error("capsule byte limit");
 const p=await privateParent(path),d=dirname(p),tmp=resolve(d,".capsule-pending-"+randomUUID());
 const f=await open(tmp,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600);
 try{await f.writeFile(bytes);await f.sync();}finally{await f.close();}
 // No overwrite. Failed publication may leave a private forensic temp file.
 await link(tmp,p);
 const dir=await open(d,constants.O_RDONLY|constants.O_DIRECTORY);
 try{await dir.sync();await unlink(tmp);await dir.sync();}finally{await dir.close();}
 return p;
}
function verifyChain(events,expected){
 if(!hex(expected)||!Array.isArray(events)||events.length<1||events.length>MAX_EVENTS)throw Error("invalid capsule chain denominator");
 let prev="0".repeat(64);
 for(let i=0;i<events.length;i++){
  const e=events[i];
  if(!keys(e,"seq,prev,type,payload,hash")||e.seq!==i+1||e.prev!==prev||typeof e.type!=="string"||!hex(e.hash)||Buffer.byteLength(canon(e))>MAX_EVENT||digest({seq:e.seq,prev:e.prev,type:e.type,payload:e.payload})!==e.hash)throw Error("capsule chain mismatch");
  prev=e.hash;
 }
 if(prev!==expected)throw Error("capsule expected ledger head mismatch");
}
function archiveScope(g){
 if(g.transport==="OFFLINE_FIXTURE_BYTES_ONLY")return "SYNTHETIC_FIXTURE_ONLY";
 if(g.transport==="LOOPBACK_ONLY")return "PRIVATE_LOOPBACK_ONLY";
 throw Error("public/unclassified evidence export not authorized");
}
async function inspectCapsule(obj,expectedHead){
 if(!keys(obj,"schema,classification,scope,head,runtime,events")||obj.schema!=="SIEVE-PRIVATE-RESEARCH-CAPSULE-1"||obj.classification!=="PRIVATE_LOCAL_ONLY"||obj.head!==expectedHead)throw Error("capsule header mismatch");
 verifyChain(obj.events,expectedHead);
 if(obj.scope!==archiveScope(obj.events[0].payload))throw Error("capsule scope mismatch");
 if(!same(obj.runtime,await codeManifest()))throw Error("capsule runtime identity mismatch; use exact archived source and Node version");
 const state=await replayResearchEvents(obj.events);
 if(state.pending||state.sealed||state.completed===0)throw Error("capsule requires completed runs, not resumable/interrupted state");
 return {scope:obj.scope,head:obj.head,event_count:obj.events.length,completed:state.completed,charged:state.spent,request_starts:state.request_starts,halted:state.halted,semantic_credit:"NOT_MEASURED",adoption:"BLOCKED",human_approval:"NOT_GIVEN",resumable:false};
}
async function exportCapsule(ledger,expectedHead,destination){
 if(!hex(expectedHead))throw Error("external expected ledger head required");
 // Keep source locked during read/replay. Exports are data, never an executable new ledger.
 return withLock(ledger,async dir=>{
  const j=await readJournal(dir);if(j.head!==expectedHead)throw Error("expected head mismatch");
  const obj={schema:"SIEVE-PRIVATE-RESEARCH-CAPSULE-1",classification:"PRIVATE_LOCAL_ONLY",scope:archiveScope(j.events[0].payload),head:j.head,runtime:await codeManifest(),events:j.events};
  const info=await inspectCapsule(obj,expectedHead),b=Buffer.from(canon(obj)+"\n");
  await writePrivateExclusive(destination,b);
  return {...info,capsule_sha256:sha(b),capsule_bytes:b.length};
 });
}
async function loadCapsule(path,expectedHash,expectedHead){
 if(!hex(expectedHash)||!hex(expectedHead))throw Error("external capsule digest and ledger head required");
 const b=await readPrivateBounded(path);if(sha(b)!==expectedHash)throw Error("capsule expected digest mismatch");
 const obj=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(b));
 if(!b.equals(Buffer.from(canon(obj)+"\n")))throw Error("noncanonical capsule encoding");
 const info=await inspectCapsule(obj,expectedHead);
 return {info:{...info,capsule_sha256:expectedHash,capsule_bytes:b.length},obj};
}
async function verifyCapsule(path,expectedHash,expectedHead){return (await loadCapsule(path,expectedHash,expectedHead)).info;}
export {exportCapsule,verifyCapsule,loadCapsule,codeManifest,readPrivateBounded,writePrivateExclusive};
