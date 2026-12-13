import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp,rm,writeFile,unlink,symlink,chmod,readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync,execFileSync } from "node:child_process";
import { performance } from "node:perf_hooks";
import { init,audit,runJournaled,quarantine,ENGINE } from "./guarded.mjs";
import { withLock,readJournal,append } from "./journal.mjs";
import { prepare } from "./feedback.mjs";

const task=(api="AbortSignal.any",id="T")=>({id,split:"evaluation",context:"known-official-runtime-document",doc_hint:null,allowed_apis:[api]});
const meta=id=>({run_id:id,revision:"a".repeat(40),engine:ENGINE});
const empty=async()=>({items:[],total_count:0,incomplete_results:false});
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-infra-next-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
const cliPath="operational/infra-cli.mjs",preloadPath="operational/infra-cli-fixture.mjs";
function cli(args,offline=false){
 return spawnSync(process.execPath,[...(offline?["--import","./"+preloadPath]:[]),cliPath,...args],{encoding:"utf8",timeout:12000});
}
function ok(res){assert.ifError(res.error);assert.equal(res.status,0,res.stderr);return JSON.parse(res.stdout);}
function reject(res,re){assert.ifError(res.error);assert.notEqual(res.status,0);assert.match(res.stderr,re);assert.doesNotMatch(res.stderr,/SIEVE_TEST_FETCH_INTERCEPTED/);}
test("actual CLI subprocess init, offline run, stale head, opt-in/rollback and legacy rejection",async t=>{
 const p=await temp(t),d=join(p,"ledger"),f=join(p,"task.json"),tf=join(p,"transfer.json");
 await writeFile(f,JSON.stringify(task()));await writeFile(tf,JSON.stringify({...task("AbortSignal.any"),doc_hint:"doc/api/globals.md"}));
 const genesis=ok(cli(["init",d])).head;
 assert.equal(ok(cli(["verify",d,genesis])).event_count,1);
 const run=cli(["run",d,genesis,"default",f,"CLI-A"],true),result=ok(run);
 assert.equal((run.stderr.match(/SIEVE_TEST_FETCH_INTERCEPTED/g)||[]).length,1);
 assert.equal(result.actual_external_calls,1);assert.equal(result.feedback.observed.decision,"HOLD_UNKNOWN");
 assert.equal(ok(cli(["verify",d,result.head])).charged_reservations,1);
 reject(cli(["run",d,genesis,"default",f,"CLI-B"],true),/expected head mismatch/);
 reject(cli(["run",d,result.head,"transfer",tf,"CLI-C"],true),/transfer disabled/);
 const enabled=ok(cli(["configure",d,result.head,"TRANSFER_OPT_IN"]));
 assert.equal(ok(cli(["verify",d,enabled.head])).policy,"TRANSFER_OPT_IN");
 const disabled=ok(cli(["configure",d,enabled.head,"BASELINE_ONLY"]));
 assert.equal(ok(cli(["verify",d,disabled.head])).policy,"BASELINE_ONLY");
 reject(cli(["run",d,disabled.head,"transfer",tf,"CLI-D"],true),/transfer disabled/);
 for(const script of ["operational/cli.mjs","operational/transfer.mjs","operational/locator-challenger.mjs"]){
  const x=spawnSync(process.execPath,[script],{encoding:"utf8",timeout:12000});reject(x,/retired on main/);
 }
 console.log("SIEVE_CLI_EVIDENCE "+JSON.stringify({actual_processes:true,intercepted_fetches:1,external_requests:0,ledger_feedback:1,rollback:"BASELINE_ONLY",legacy_entries_retired:3}));
});
test("actual CLI refuses symlink ledger and FIFO event without blocking",async t=>{
 const p=await temp(t),d=join(p,"ledger"),head=await init(d),alias=join(p,"alias");
 await symlink(d,alias);reject(cli(["verify",alias,head]),/real directory/);
 const f=join(d,"00000001.json");await unlink(f);
 execFileSync("mkfifo",[f]);await chmod(f,0o600);
 reject(cli(["verify",d,head]),/not a private owned regular file/);
 console.log("SIEVE_SPECIAL_FILE_EVIDENCE "+JSON.stringify({symlink_rejected:true,fifo_rejected_without_timeout:true}));
});
test("ordinary exception unlocks but leaves durable incomplete run; quarantine consumes no calls",async t=>{
 const p=await temp(t),d=join(p,"ledger"),head=await init(d),x=task(),m=meta("EXCEPTION");
 await assert.rejects(withLock(d,async dir=>{
  const j=await readJournal(dir);await append(j,"RUN_START",{task:x,meta:m,mode:"default",external_cap:3,preflight:prepare(x,[],m)});
  await append(j,"REQUEST_RESERVED",{run_id:m.run_id,ordinal:1,kind:"search_code",args:{query:'repo:nodejs/node path:doc/api "AbortSignal.any"',per_page:8}});
  await append(j,"REQUEST_RESULT",{run_id:m.run_id,ordinal:1,status:"UNKNOWN"});
  throw Error("injected exception after request result and before finish");
 }),/injected exception/);
 const before=await audit(d);assert.equal(before.locked,false);assert.equal(before.feedback_count,0);assert.equal(before.pending.run_id,m.run_id);assert.equal(before.charged_reservations,1);
 let n=0;await assert.rejects(runJournaled(d,before.head,task("fetch"),meta("B"),"default",async()=>{n++;return empty();}),/interrupted/);
 const q=await quarantine(d,before.head);assert.equal(q.sealed,true);assert.equal(q.uncertain_reservations,1);assert.equal(q.unresolved_dispatch_reservations,0);
 const after=await audit(d,q.head);assert.equal(after.sealed,true);assert.equal(after.charged_reservations,1);assert.equal(after.feedback_count,0);assert.equal(n,0);
 console.log("SIEVE_UNLOCKED_RECOVERY_EVIDENCE "+JSON.stringify({locked_before:before.locked,charged:after.charged_reservations,unfinalized:q.uncertain_reservations,unresolved_dispatch:q.unresolved_dispatch_reservations,sealed:after.sealed}));
});
test("operator task and adapter request snapshots cannot mutate the committed journal",async t=>{
 const p=await temp(t),d=join(p,"ledger"),head=await init(d),x=task();
 const promise=runJournaled(d,head,x,meta("MUTATE"),"default",async(kind,args)=>{
  assert.equal(Object.isFrozen(args),true);args.query="wrong";return empty();
 });
 x.allowed_apis[0]="fetch";x.id="DIFFERENT";
 const out=await promise;
 assert.equal(out.feedback.task.id,"T");assert.equal(out.feedback.task.allowed_apis[0],"AbortSignal.any");
 assert.equal(out.feedback.observed.trace[0].status,"UNKNOWN");
 assert.equal((await audit(d,out.head)).feedback_count,1);
 const j=await readJournal(d);assert.equal(j.events.find(e=>e.type==="REQUEST_RESERVED").payload.args.query,'repo:nodejs/node path:doc/api "AbortSignal.any"');
});
test("32 distinct offline tasks replay with exact accounting and no repeat dispatch",async t=>{
 const p=await temp(t),d=join(p,"ledger");let head=await init(d),n=0;
 const started=performance.now();
 for(let i=0;i<32;i++){
  const out=await runJournaled(d,head,task("ControlSymbol"+i),meta("L"+i),"default",async()=>{n++;return empty();});head=out.head;
  assert.equal(out.actual_external_calls,1);
 }
 const state=await audit(d,head);assert.equal(state.event_count,129);assert.equal(state.charged_reservations,32);assert.equal(state.feedback_count,32);
 const repeat=await runJournaled(d,head,task("ControlSymbol0"),meta("REPEAT"),"default",async()=>{n++;return empty();});assert.equal(repeat.actual_external_calls,0);assert.equal(n,32);
 console.log("SIEVE_HISTORY_EVIDENCE "+JSON.stringify({tasks:32,events:state.event_count,charged:state.charged_reservations,feedback:state.feedback_count,repeat_calls:0,elapsed_ms:Math.round(performance.now()-started)}));
});
