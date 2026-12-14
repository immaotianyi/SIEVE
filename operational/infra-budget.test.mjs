import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp,rm,readFile,writeFile,mkdir,readdir,stat } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { generateKeyPairSync,sign } from "node:crypto";
import { init,audit,configure,policyMessage,runJournaled,ENGINE } from "./guarded.mjs";
import { append,canon } from "./journal.mjs";

const task=(api,id="T",path=null)=>({id,split:"evaluation",context:"known-official-runtime-document",doc_hint:path,allowed_apis:[api]});
const meta=id=>({run_id:id,revision:"a".repeat(40),engine:ENGINE});
const empty=async()=>({items:[],total_count:0,incomplete_results:false});
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-budget-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
function keypair(){const k=generateKeyPairSync("ed25519");return {...k,encoded:k.publicKey.export({format:"der",type:"spki"}).toString("base64")};}
function authorization(msg,key){return {message:msg,signature:sign(null,Buffer.from(canon(msg)),key).toString("base64")};}
test("immutable cumulative cap across distinct tasks and modes; no recredit or partial admission",async t=>{
 const p=await temp(t),d=join(p,"ledger");let head=await init(d,4),n=0;
 const tr=async()=>{n++;return empty();},fail=async()=>{n++;throw Error("offline failure");};
 for(const [i,symbol] of ["BudgetA","BudgetB"].entries()){
  const out=await runJournaled(d,head,task(symbol),meta("B"+i),"default",tr);head=out.head;assert.equal(out.actual_external_calls,1);
 }
 const blocked=await runJournaled(d,head,task("BudgetC"),meta("B2"),"default",tr);
 assert.equal(blocked.preflight.decision,"HOLD_SESSION_BUDGET");assert.equal(blocked.actual_external_calls,0);assert.equal(blocked.head,head);
 head=(await configure(d,head,"TRANSFER_OPT_IN")).head;
 for(const [i,symbol] of ["BudgetD","BudgetE"].entries()){
  const out=await runJournaled(d,head,task(symbol,"T","doc/api/globals.md"),meta("X"+i),"transfer",fail);head=out.head;assert.equal(out.actual_external_calls,1);
 }
 const exhausted=await runJournaled(d,head,task("BudgetF","T","doc/api/globals.md"),meta("X2"),"transfer",fail);
 assert.equal(exhausted.preflight.decision,"HOLD_SESSION_BUDGET");assert.equal(exhausted.actual_external_calls,0);assert.equal(exhausted.head,head);
 const v=await audit(d,head);assert.equal(v.session_external_cap,4);assert.equal(v.remaining_external_calls,0);assert.equal(v.charged_reservations,4);assert.equal(n,4);
 await assert.rejects(init(d,128),/EEXIST/);
 console.log("SIEVE_SESSION_BUDGET "+JSON.stringify({cap:v.session_external_cap,charged:v.charged_reservations,remaining:v.remaining_external_calls,blocked_dispatches:0,transport_invocations:n}));
});
test("v1 historical ledger audit works but acquisition/config cannot reset unknown cumulative budget",async t=>{
 const p=await temp(t),d=join(p,"old");await mkdir(d,{mode:0o700});
 const s={dir:d,events:[],head:"0".repeat(64),total:0};
 await append(s,"GENESIS",{schema:"SIEVE-OPS-JOURNAL-1",scope:"R12_INFRA_PILOT",policy:"BASELINE_ONLY",promotion:"NONE",human_approval:"NOT_GIVEN"});
 const v=await audit(d,s.head);assert.equal(v.legacy_read_only,true);assert.equal(v.remaining_external_calls,null);
 let n=0;await assert.rejects(runJournaled(d,s.head,task("BudgetA"),meta("OLD"),"default",async()=>{n++;return empty();}),/legacy ledger read-only/);
 await assert.rejects(configure(d,s.head,"TRANSFER_OPT_IN"),/legacy/);assert.equal(n,0);
});
test("signed local review bound to ledger, exact head and policy; permanent revoke cannot be reversed",async t=>{
 const p=await temp(t),d=join(p,"ledger"),other=join(p,"other"),k=keypair(),wrong=keypair();
 let head=await init(d,8,k.encoded),otherHead=await init(other,8,k.encoded);
 const req=await policyMessage(d,head,"TRANSFER_OPT_IN"),auth=authorization(req.message,k.privateKey);
 assert.equal(req.signing_payload_utf8,canon(req.message));
 await assert.rejects(configure(d,head,"TRANSFER_OPT_IN"),/signed policy/);
 await assert.rejects(configure(d,head,"TRANSFER_OPT_IN",authorization(req.message,wrong.privateKey)),/signature/);
 await assert.rejects(configure(other,otherHead,"TRANSFER_OPT_IN",auth),/authorization/);
 await assert.rejects(configure(d,head,"BASELINE_ONLY",auth),/authorization/);
 const old=head;head=(await configure(d,head,"TRANSFER_OPT_IN",auth)).head;
 assert.equal((await audit(d,head)).review_authority,"LEDGER_PINNED_ED25519_LOCAL_TRIAL");
 await assert.rejects(configure(d,head,"TRANSFER_OPT_IN",auth),/authorization/);
 await assert.rejects(configure(d,old,"TRANSFER_OPT_IN",auth),/expected head mismatch/);
 const revoke=authorization((await policyMessage(d,head,"TRANSFER_REVOKED")).message,k.privateKey);
 head=(await configure(d,head,"TRANSFER_REVOKED",revoke)).head;
 assert.equal((await audit(d,head)).policy,"TRANSFER_REVOKED");
 const reenable=authorization((await policyMessage(d,head,"TRANSFER_OPT_IN")).message,k.privateKey);
 await assert.rejects(configure(d,head,"TRANSFER_OPT_IN",reenable),/revoked/);
 let n=0;await assert.rejects(runJournaled(d,head,task("BudgetA","T","doc/api/globals.md"),meta("REVOKED"),"transfer",async()=>{n++;return empty();}),/disabled/);
 const normal=await runJournaled(d,head,task("BudgetB"),meta("BASE"),"default",async()=>{n++;return empty();});
 assert.equal(n,1);assert.equal((await audit(d,normal.head)).policy,"TRANSFER_REVOKED");
 console.log("SIEVE_SIGNED_REVIEW "+JSON.stringify({wrong_key_rejected:true,cross_ledger_rejected:true,replay_rejected:true,revoked:true,reenable_rejected:true,scope:"LOCAL_TRIAL_ONLY"}));
});
test("unsigned pilot explicitly marked; terminal revocation distinct from reversible disable",async t=>{
 const p=await temp(t),d=join(p,"ledger");let head=await init(d,4);
 assert.equal((await audit(d,head)).review_authority,"UNAUTHENTICATED_LOCAL_TRIAL");
 head=(await configure(d,head,"TRANSFER_OPT_IN")).head;
 head=(await configure(d,head,"BASELINE_ONLY")).head;
 head=(await configure(d,head,"TRANSFER_OPT_IN")).head;
 head=(await configure(d,head,"TRANSFER_REVOKED")).head;
 await assert.rejects(configure(d,head,"TRANSFER_OPT_IN"),/revoked/);
 assert.equal((await audit(d,head)).policy,"TRANSFER_REVOKED");
});
test("real CLI accepts external public key and signed policy file, refuses unsigned changes and replays",async t=>{
 const p=await temp(t),d=join(p,"ledger"),pub=join(p,"key.txt"),signed=join(p,"signed.json"),k=keypair();
 await writeFile(pub,k.encoded+"\n");
 function cli(args){return spawnSync(process.execPath,["operational/infra-cli.mjs",...args],{encoding:"utf8",timeout:12000});}
 function ok(x){assert.ifError(x.error);assert.equal(x.status,0,x.stderr);return JSON.parse(x.stdout);}
 function no(x,re){assert.ifError(x.error);assert.notEqual(x.status,0);assert.match(x.stderr,re);}
 let head=ok(cli(["init",d,"4",pub])).head;
 assert.equal(ok(cli(["verify",d,head])).session_external_cap,4);
 const m=ok(cli(["policy-message",d,head,"TRANSFER_OPT_IN"]));
 await writeFile(signed,JSON.stringify(authorization(m.message,k.privateKey)));
 no(cli(["configure",d,head,"TRANSFER_OPT_IN"]),/signed policy/);
 head=ok(cli(["configure",d,head,"TRANSFER_OPT_IN",signed])).head;
 no(cli(["configure",d,head,"TRANSFER_OPT_IN",signed]),/authorization/);
 assert.equal(ok(cli(["verify",d,head])).policy,"TRANSFER_OPT_IN");
});
// Keep the original in-process timing on Linux. On macOS resource.setrlimit
// applies only to a disposable child, before exec. The 1024-byte cap allows
// RUN_START (~812 bytes) and both request records but truncates RUN_FINISH.
function faultChild(method, dir, head, phase) {
 const worker=[process.execPath,"operational/infra-rlimit-worker.mjs",dir,head,phase];
 const options={encoding:"utf8",timeout:12000};
 if(method==="prlimit")return spawnSync(worker[0],worker.slice(1),options);
 const launcher=`
import os, resource, sys
cap = 256 if sys.argv[-1] == "before" else 1024
resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))
os.execv(sys.argv[1], sys.argv[1:] + ["inherited"])
`;
 return spawnSync("python3",["-I","-B","-c",launcher,...worker],options);
}
async function checkFileLimit(t,method){
 const p=await temp(t),results=[];
 for(const phase of ["before","after"]){
  const d=join(p,phase),head=await init(d,4);
  const child=faultChild(method,d,head,phase);
  assert.ifError(child.error);assert.equal(child.status,42,child.stdout+"\n"+child.stderr);
  const line=child.stdout.split("\n").find(x=>x.startsWith("SIEVE_RLIMIT "));assert.ok(line);const result=JSON.parse(line.slice("SIEVE_RLIMIT ".length));
  assert.equal(result.code,"EFBIG");assert.equal(result.calls,phase==="before"?0:1);
  const names=await readdir(d),numbered=names.filter(x=>/^[0-9]{8}\.json$/.test(x)).sort(),events=[];
  for(const file of numbered)events.push(JSON.parse(await readFile(join(d,file),"utf8")));
  const charged=events.filter(e=>e.type==="REQUEST_RESERVED").length,finishes=events.filter(e=>e.type==="RUN_FINISH").length;
  assert.equal(charged,phase==="before"?0:1);assert.equal(finishes,0);
  assert.ok(names.some(x=>x.startsWith(".pending-")));
  await assert.rejects(audit(d),/unexpected or interrupted/);
  let additional=0;await assert.rejects(runJournaled(d,head,task("BudgetG"),meta("RETRY"),"default",async()=>{additional++;return empty();}),/unexpected or interrupted/);assert.equal(additional,0);
  results.push({method,phase,os_error:result.code,dispatches:result.calls,persisted_reservations:charged,finished_runs:finishes,additional_dispatches:additional,partial_file_preserved:true});
 }
 console.log("SIEVE_OS_WRITE_FAULTS "+JSON.stringify(results));
}

test("actual OS file-size limit failure before dispatch and after reservation fails closed",
 t=>checkFileLimit(t,process.platform==="linux"?"prlimit":"inherited"));
if(process.platform==="linux"){
 test("POSIX inherited size limit also fails closed before dispatch and after reservation",
  t=>checkFileLimit(t,"inherited"));
}
