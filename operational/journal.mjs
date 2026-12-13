// Local private POSIX journal. Trusted same-UID operator, not an authenticated audit service.
import { mkdir, lstat, open, readdir, realpath, link, unlink, readFile } from "node:fs/promises";
import { constants } from "node:fs";
import { resolve, join } from "node:path";
import { hostname } from "node:os";
import { createHash, randomUUID, createPublicKey } from "node:crypto";

const MAX_EVENTS=2000, MAX_RECORD=524288, MAX_TOTAL=33554432;
const ZERO="0".repeat(64);
const hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
const plain=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const keys=(x,k)=>plain(x)&&Object.keys(x).sort().join(",")===k.split(",").sort().join(",");
function canon(x){
 if(x===null||typeof x==="boolean"||typeof x==="string")return JSON.stringify(x);
 if(typeof x==="number"&&Number.isFinite(x))return JSON.stringify(x);
 if(Array.isArray(x))return "["+x.map(canon).join(",")+"]";
 if(plain(x))return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}";
 throw Error("non-JSON value");
}
const same=(a,b)=>canon(a)===canon(b);
const digest=x=>createHash("sha256").update(canon(x)).digest("hex");
const filename=n=>String(n).padStart(8,"0")+".json";
function privateStat(s,dir){
 if((dir?!s.isDirectory():!s.isFile())||s.uid!==process.getuid()||(s.mode&0o077)!==0)throw Error("not a private owned "+(dir?"directory":"regular file"));
}
async function root(path){
 const a=resolve(path);privateStat(await lstat(a),true);
 return await realpath(a);
}
async function readPrivate(path,cap=MAX_RECORD){
 const before=await lstat(path);privateStat(before,false);
 const f=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
 try{
  const s=await f.stat();privateStat(s,false);
  if(s.dev!==before.dev||s.ino!==before.ino||s.size>cap)throw Error("record identity or size cap");
  const b=Buffer.alloc(s.size+1);let n=0;
  while(n<b.length){const x=await f.read(b,n,b.length-n,n);if(x.bytesRead===0)break;n+=x.bytesRead;}
  if(n!==s.size||(await f.stat()).size!==s.size)throw Error("record size changed");
  return b.subarray(0,n);
 }finally{await f.close();}
}
async function syncDir(dir){const d=await open(dir,constants.O_RDONLY|constants.O_DIRECTORY);try{await d.sync();}finally{await d.close();}}
async function writeNew(path,bytes){
 const f=await open(path,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);
 try{await f.writeFile(bytes);await f.sync();}finally{await f.close();}
}
async function readJournal(path){
 const dir=await root(path),names=await readdir(dir);
 if(names.some(n=>!/^([0-9]{8}\.json|\.lock|\.seal-lock)$/.test(n)))throw Error("unexpected or interrupted journal entry; manual review");
 const files=names.filter(n=>/^[0-9]{8}\.json$/.test(n)).sort();
 if(!files.length||files.length>MAX_EVENTS)throw Error("missing genesis or journal limit");
 let prev=ZERO,total=0;const events=[];
 for(let i=0;i<files.length;i++){
  if(files[i]!==filename(i+1))throw Error("missing or reordered event");
  const bytes=await readPrivate(join(dir,files[i]));total+=bytes.length;if(total>MAX_TOTAL)throw Error("journal total cap");
  const e=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
  if(!keys(e,"seq,prev,type,payload,hash")||e.seq!==i+1||e.prev!==prev||typeof e.type!=="string"||!plain(e.payload)||!hex(e.hash)||digest({seq:e.seq,prev:e.prev,type:e.type,payload:e.payload})!==e.hash)throw Error("journal chain mismatch");
  events.push(e);prev=e.hash;
 }
 return {dir,events,head:prev,total,locked:names.includes(".lock"),recovery_locked:names.includes(".seal-lock")};
}
async function append(snapshot,type,payload){
 if(snapshot.events.length>=MAX_EVENTS)throw Error("journal event cap");
 const body={seq:snapshot.events.length+1,prev:snapshot.head,type,payload};
 const e={...body,hash:digest(body)},bytes=Buffer.from(JSON.stringify(e)+"\n");
 if(bytes.length>MAX_RECORD||snapshot.total+bytes.length>MAX_TOTAL)throw Error("journal record or total cap");
 const temp=join(snapshot.dir,".pending-"+randomUUID()),dest=join(snapshot.dir,filename(body.seq));
 // Publication is exclusive. A crash leaving a pending file is a stop condition, never a retry.
 await writeNew(temp,bytes);
 await link(temp,dest);
 await syncDir(snapshot.dir);
 await unlink(temp);
 await syncDir(snapshot.dir);
 const committed=JSON.parse(bytes.toString("utf8"));
 snapshot.events.push(committed);snapshot.head=committed.hash;snapshot.total+=bytes.length;
 return committed;
}
async function acquire(dir,name=".lock"){
 const token={pid:process.pid,host:hostname(),nonce:randomUUID()};
 const bytes=Buffer.from(JSON.stringify(token)+"\n");
 await writeNew(join(dir,name),bytes);
 await syncDir(dir);
 return {token,bytes,name};
}
async function release(dir,lock){
 const path=join(dir,lock.name),bytes=await readPrivate(path,4096);
 if(!bytes.equals(lock.bytes))throw Error("lock ownership changed");
 await unlink(path);await syncDir(dir);
}
async function withLock(path,fn){
 const dir=await root(path);
 if((await readdir(dir)).includes(".seal-lock"))throw Error("recovery quarantine; no writer");
 let lock;
 try{lock=await acquire(dir);}catch(e){if(e.code==="EEXIST")throw Error("ledger busy or interrupted; no acquisition");throw e;}
 try{return await fn(dir);}finally{await release(dir,lock);}
}
const MAX_SESSION_CALLS=128;
function reviewerKey(value){
 if(value===null)return null;
 if(typeof value!=="string"||value.length>128||!/^[A-Za-z0-9+/]+={0,2}$/.test(value))throw Error("invalid reviewer public key");
 const raw=Buffer.from(value,"base64");
 const key=createPublicKey({key:raw,format:"der",type:"spki"});
 if(key.asymmetricKeyType!=="ed25519"||key.export({format:"der",type:"spki"}).toString("base64")!==value)throw Error("reviewer must be canonical Ed25519 SPKI");
 return key;
}
async function createLedger(path,genesis){
 const dir=resolve(path);await mkdir(dir,{mode:0o700});const actual=await root(dir);
 return withLock(actual,async()=>{
  const s={dir:actual,events:[],head:ZERO,total:0};
  await append(s,"GENESIS",genesis);
  return s.head;
 });
}
async function init(path,sessionLimit=MAX_SESSION_CALLS,reviewer=null){
 if(!Number.isSafeInteger(sessionLimit)||sessionLimit<1||sessionLimit>MAX_SESSION_CALLS)throw Error("invalid session request limit");
 reviewerKey(reviewer);
 return createLedger(path,{schema:"SIEVE-OPS-JOURNAL-2",scope:"R12_INFRA_PILOT",policy:"BASELINE_ONLY",promotion:"NONE",human_approval:"NOT_GIVEN",ledger_id:randomUUID(),session_external_cap:sessionLimit,reviewer_public_key:reviewer});
}
async function staleSeal(path,expectedHead,sealFn){
 const dir=await root(path),lock=JSON.parse((await readPrivate(join(dir,".lock"),4096)).toString("utf8"));
 if(!keys(lock,"pid,host,nonce")||lock.host!==hostname()||!Number.isSafeInteger(lock.pid)||lock.pid<=0||typeof lock.nonce!=="string")throw Error("lock owner uncertain; manual review");
 try{process.kill(lock.pid,0);throw Error("writer may still be alive");}catch(e){if(e.code!=="ESRCH")throw e;}
 const s=await readJournal(dir);
 if(!hex(expectedHead)||s.head!==expectedHead)throw Error("expected head mismatch");
 // Never remove the stale lock. This is a permanent forensic quarantine, not resumption.
 await acquire(dir,".seal-lock");
 const after=await readJournal(dir);
 if(after.head!==expectedHead)throw Error("head changed during recovery; quarantine retained");
 return sealFn(after,lock);
}
export {init,createLedger,readJournal,append,withLock,staleSeal,canon,same,digest,hex,keys,privateStat,reviewerKey,MAX_SESSION_CALLS};
