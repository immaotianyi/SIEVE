import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, readFile, writeFile, unlink, symlink, chmod, readdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { createServer } from "node:http";
import { capture,queue,prepare } from "./feedback.mjs";
import { init,audit,configure,runJournaled,quarantine,effectiveReport,ENGINE } from "./guarded.mjs";
import { readJournal,digest } from "./journal.mjs";

const task=(api="AbortSignal.any",path=null,id="T")=>({id,split:"evaluation",context:"known-official-runtime-document",doc_hint:path,allowed_apis:[api]});
const meta=id=>({run_id:id,revision:"a".repeat(40),engine:ENGINE});
const empty=async()=>({items:[],total_count:0,incomplete_results:false});
async function fixture(t){const p=await mkdtemp(join(tmpdir(),"sieve-infra-"));t.after(()=>rm(p,{recursive:true,force:true}));const dir=join(p,"ledger"),head=await init(dir);return {p,dir,head};}
test("baseline falsification: legacy queue accepts changed observed task identity, and critical gap is target-local",()=>{
 const x=task(),r={id:x.id,split:x.split,context:x.context,attempts:0,trace:[],decision:"HOLD_UNKNOWN",selected:null,claims:{source_binding:"UNKNOWN",declared_interface:"UNKNOWN",capability:"UNKNOWN",licence:"UNKNOWN",security:"UNKNOWN",integration:"UNKNOWN"},integrity_failure:true,adoption:"BLOCKED",human_approval:"NOT_GIVEN"};
 const f=capture(x,r,meta("OLD"));
 const changed=structuredClone(f);changed.observed.id="OTHER";
 assert.doesNotThrow(()=>queue([changed]));
 assert.equal(prepare(task("URL.canParse"),[f],meta("NEXT")).decision,"RUN_BOUNDED");
 console.log("SIEVE_LEGACY_COUNTEREXAMPLES "+JSON.stringify({unbound_observed_id_accepted:true,critical_other_target_allowed:true}));
});
test("actual loopback socket sees persisted reservation before dispatch; audit replays request and feedback",async t=>{
 const {dir,head}=await fixture(t);let calls=0,serverObservation;
 const server=createServer(async(req,res)=>{try{calls++;serverObservation=await audit(dir);res.setHeader("Content-Type","application/json");res.end(JSON.stringify({items:[],total_count:0,incomplete_results:false}));}catch(e){res.statusCode=500;res.end("error");}});
 server.listen(0,"127.0.0.1");await once(server,"listening");t.after(()=>new Promise(r=>server.close(r)));
 const port=server.address().port;
 const out=await runJournaled(dir,head,task(),meta("LOOPBACK"),"default",async()=>{const r=await fetch("http://127.0.0.1:"+port);assert.equal(r.status,200);return r.json();});
 assert.equal(calls,1);assert.equal(serverObservation.pending.run_id,"LOOPBACK");assert.equal(serverObservation.pending.reservations[0].status,null);assert.equal(serverObservation.charged_reservations,1);
 const v=await audit(dir,out.head);assert.equal(v.pending,null);assert.equal(v.charged_reservations,1);assert.equal(v.feedback_count,1);
 const replay=await runJournaled(dir,out.head,task(),meta("NEXT"),"default",async()=>{calls++;return empty();});assert.equal(replay.actual_external_calls,0);assert.equal(calls,1);
});
test("expected head prevents stale writer, duplicate ID and rollback",async t=>{
 const {dir,head}=await fixture(t);let n=0;const tr=async()=>{n++;return empty();};
 const out=await runJournaled(dir,head,task(),meta("A"),"default",tr);
 await assert.rejects(runJournaled(dir,head,task("URL.canParse"),meta("B"),"default",tr),/expected head mismatch/);
 await assert.rejects(runJournaled(dir,out.head,task("URL.canParse"),meta("A"),"default",tr),/duplicate run ID/);
 await assert.rejects(audit(dir,head),/expected head mismatch/);assert.equal(n,1);
});
test("bad scope and multi-symbol ambiguity stop before transport",async t=>{
 const {dir,head}=await fixture(t);let n=0;const tr=async()=>{n++;return empty();};
 for(const x of [{...task(),allowed_apis:["A","B"]},{...task(),context:"business"},{...task(),doc_hint:"../../secret"},{...task(),extra:"untrusted"}])await assert.rejects(runJournaled(dir,head,x,meta("A"),"default",tr),/invalid frozen/);
 assert.equal(n,0);assert.equal((await audit(dir,head)).event_count,1);
});
test("explicit opt-in then rollback; old policy head cannot re-enable or execute",async t=>{
 const {dir,head}=await fixture(t);const x=task("AbortSignal.any","doc/api/globals.md");let n=0;const tr=async()=>{n++;throw Error("injected offline failure");};
 await assert.rejects(runJournaled(dir,head,x,meta("D"),"transfer",tr),/transfer disabled/);
 const enabled=await configure(dir,head,"TRANSFER_OPT_IN");
 const trial=await runJournaled(dir,enabled.head,x,meta("E"),"transfer",tr);assert.equal(trial.actual_external_calls,1);assert.equal(n,1);
 const a=await audit(dir,trial.head);assert.equal(a.policy,"TRANSFER_OPT_IN");assert.equal(a.charged_reservations,1);
 const off=await configure(dir,trial.head,"BASELINE_ONLY");assert.equal((await audit(dir,off.head)).policy,"BASELINE_ONLY");
 await assert.rejects(runJournaled(dir,off.head,task("fetch","doc/api/globals.md"),meta("F"),"transfer",tr),/transfer disabled/);
 await assert.rejects(configure(dir,enabled.head,"TRANSFER_OPT_IN"),/expected head mismatch/);assert.equal(n,1);
});
test("integrity mismatch stops subsequent unrelated tasks globally",async t=>{
 const {dir,head}=await fixture(t);let n=0;const out=await runJournaled(dir,head,task("URL.canParse","doc/api/url.md"),meta("BAD"),"default",async()=>{n++;return {sha:"0".repeat(40),content:"YQ=="};});
 assert.equal(out.feedback.diagnosis.code,"SOURCE_INTEGRITY_FAILURE");assert.equal((await audit(dir,out.head)).halted,true);
 await assert.rejects(runJournaled(dir,out.head,task("AbortSignal.any"),meta("OTHER"),"default",async()=>{n++;return empty();}),/critical/);assert.equal(n,1);
});
test("mutated event, symlink, missing event and unsafe permissions fail closed",async t=>{
 for(const scenario of ["mutated","symlink","missing","permissions"]){
  const {dir,head}=await fixture(t);const out=await runJournaled(dir,head,task(),meta("A"),"default",empty),path=join(dir,"00000002.json");
  if(scenario==="mutated"){const e=JSON.parse(await readFile(path));e.payload.task.id="OTHER";await writeFile(path,JSON.stringify(e));}
  if(scenario==="symlink"){const b=await readFile(path),other=join(dir,"00000099.json");await writeFile(other,b,{mode:0o600});await unlink(path);await symlink(other,path);}
  if(scenario==="missing")await unlink(path);
  if(scenario==="permissions")await chmod(path,0o644);
  let n=0;await assert.rejects(runJournaled(dir,out.head,task("fetch"),meta("B"),"default",async()=>{n++;return empty();}));assert.equal(n,0);
 }
});
test("rehashed forged finish still fails replay cross-binding (not authentication)",async t=>{
 const {dir,head}=await fixture(t);const out=await runJournaled(dir,head,task(),meta("A"),"default",empty);
 const j=await readJournal(dir),last=j.events.at(-1);last.payload.feedback.observed.id="OTHER";
 const {hash,...body}=last;last.hash=digest(body);await writeFile(join(dir,String(last.seq).padStart(8,"0")+".json"),JSON.stringify(last)+"\n");
 await assert.rejects(audit(dir),/feedback not bound/);await assert.rejects(audit(dir,out.head),/expected head mismatch/);
});
test("two processes contend, real SIGKILL leaves reservation charged; stale quarantine forbids resumption",async t=>{
 const {dir,head}=await fixture(t);
 const child=spawn(process.execPath,[fileURLToPath(new URL("./infra-worker.mjs",import.meta.url)),dir,head],{stdio:["ignore","pipe","pipe"]});
 t.after(()=>{if(child.exitCode===null&&child.signalCode===null)child.kill("SIGKILL");});
 let diagnostic="";
 child.stderr.on("data",chunk=>{diagnostic=(diagnostic+chunk).slice(-1000);});
 const exited=once(child,"exit");
 await new Promise((resolve,reject)=>{let buf="";const timer=setTimeout(()=>reject(Error("child did not reserve")),5000);child.stdout.on("data",b=>{buf+=b;if(buf.includes("RESERVED_AND_WAITING")){clearTimeout(timer);resolve();}});child.once("error",e=>{clearTimeout(timer);reject(e);});child.once("exit",()=>{clearTimeout(timer);reject(Error("child exited before reservation: "+diagnostic));});});
 const before=await audit(dir);assert.equal(before.pending.reservations.length,1);assert.equal(before.pending.reservations[0].status,null);assert.equal(before.charged_reservations,1);assert.equal(before.locked,true);
 let n=0;await assert.rejects(runJournaled(dir,before.head,task("fetch"),meta("RACE"),"default",async()=>{n++;return empty();}),/busy/);
 await assert.rejects(quarantine(dir,before.head),/alive/);
 child.kill("SIGKILL");const [code,signal]=await exited;assert.equal(signal,"SIGKILL");
 const interrupted=await audit(dir,before.head);assert.equal(interrupted.pending.reservations.length,1);assert.equal(interrupted.feedback_count,0);
 const q=await quarantine(dir,interrupted.head);assert.equal(q.uncertain_reservations,1);
 const sealed=await audit(dir,q.head);assert.equal(sealed.sealed,true);assert.equal(sealed.halted,true);assert.equal(sealed.uncertain_reservations,1);
 await assert.rejects(runJournaled(dir,q.head,task("fetch"),meta("AFTER"),"default",async()=>{n++;return empty();}),/quarantine/);assert.equal(n,0);
 console.log("SIEVE_CRASH_EVIDENCE "+JSON.stringify({signal,charged:sealed.charged_reservations,uncertain:sealed.uncertain_reservations,blocked_competitor_calls:n,sealed:sealed.sealed}));
});
test("unexpected partial journal is never ignored",async t=>{
 const {dir,head}=await fixture(t);await writeFile(join(dir,".pending-orphan"),"partial",{mode:0o600});
 let n=0;await assert.rejects(runJournaled(dir,head,task(),meta("A"),"default",async()=>{n++;return empty();}),/unexpected or interrupted/);assert.equal(n,0);
});
