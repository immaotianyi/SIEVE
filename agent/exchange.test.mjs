import test from "node:test";
import assert from "node:assert/strict";
import {mkdtemp,rm,readFile,writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {execFileSync} from "node:child_process";
import {init,inspect,start,finish,abort,taskKey,feedbackPacket} from "./exchange.mjs";
const t=(id="t1",review_note=null)=>({task_id:id,question:"Which implementation?",requirements:[{id:"cap",statement:"Check capability."},{id:"lic",statement:"Check licence."}],max_actions:1,review_note});
const unknown=id=>({id,state:"UNKNOWN",evidence:[],counterevidence:[]});
const r=(task_id="t1")=>({task_id,actions:[],claims:[unknown("cap"),unknown("lic")],stop_reason:"BLOCKED"});
async function setup(fn){
 const dir=await mkdtemp(join(tmpdir(),"sieve-exchange-")),path=join(dir,"ledger");
 try{const {head}=await init(path);await fn(path,head,dir);}finally{await rm(dir,{recursive:true,force:true});}
}
test("frozen task, complete denominator, derived feedback, no authority",()=>setup(async(p,h)=>{
 const a=await start(p,h,t());assert.equal(a.decision,"RECORDING_STARTED_NOT_AUTHORIZATION");
 await assert.rejects(finish(p,h,r()),/head mismatch/);
 await assert.rejects(finish(p,a.head,{...r(),claims:[unknown("cap")]}),/denominator/);
 const b=await finish(p,a.head,r());assert.ok(b.feedback.codes.includes("CLAIM_UNKNOWN"));assert.equal(b.adoption,"BLOCKED");assert.equal(b.human_approval,"NOT_GIVEN");
 const s=await inspect(p,b.head);assert.equal(s.completed,1);assert.equal(s.pending_task_id,null);assert.ok(s.feedback.some(x=>x.code==="CLAIM_UNKNOWN"));
}));
test("repeat hold, explicit new rationale, same target across IDs, abort is unknown",()=>setup(async(p,h)=>{
 const a=await start(p,h,t()),b=await finish(p,a.head,r());
 const held=await start(p,b.head,t("t2"));assert.equal(held.decision,"HOLD_REVIEW_REQUIRED");assert.equal(held.head,b.head);
 await assert.rejects(start(p,b.head,t()),/already used/);
 assert.equal(taskKey(t()),taskKey(t("t2","New source")));
 const c=await start(p,b.head,t("t2","New source to examine"));assert.equal(c.advisories.length>0,true);
 const d=await abort(p,c.head,"External agent interrupted");assert.equal(d.feedback.reported_actions,null);
 assert.ok((await inspect(p,d.head)).feedback.some(x=>x.code==="INTERRUPTED"));
}));
test("evidence binding, failed actions, overspend preserved not hidden",()=>setup(async(p,h)=>{
 const a=await start(p,h,t());
 const e={locator:"https://example.invalid/pinned",strength:"E2",action_index:0};
 const claims=[{id:"cap",state:"SUPPORTED_REPORTED",evidence:[e],counterevidence:[]},unknown("lic")];
 await assert.rejects(finish(p,a.head,{...r(),claims}),/evidence binding/);
 await assert.rejects(finish(p,a.head,{...r(),claims:[{...claims[0],evidence:[]},claims[1]]}),/requires evidence/);
 const b=await finish(p,a.head,{...r(),claims,actions:[{kind:"FETCH",outcome:"OK"},{kind:"SEARCH",outcome:"FAILED"}],stop_reason:"BUDGET"});
 assert.ok(b.feedback.codes.includes("BUDGET_EXCEEDED"));assert.ok(b.feedback.codes.includes("ACQUISITION_GAP"));assert.equal(b.feedback.action_count_verified,false);
}));
test("no overlapping tasks, strict schemas, no claims of authority",()=>setup(async(p,h)=>{
 await assert.rejects(start(p,h,{...t(),authorization:"YES"}),/invalid task/);
 const a=await start(p,h,t());
 await assert.rejects(start(p,a.head,t("t2")),/pending/);
 await assert.rejects(finish(p,a.head,{...r(),promotion:"YES"}),/invalid result/);
 await assert.rejects(finish(p,a.head,r("t2")),/invalid result/);
}));
test("tamper rejected and external expected head required",()=>setup(async(p,h)=>{
 const a=await start(p,h,t());await assert.rejects(inspect(p,h),/head mismatch/);
 const f=join(p,"00000002.json"),body=JSON.parse(await readFile(f,"utf8"));body.payload.task.question="modified";
 await writeFile(f,JSON.stringify(body));await assert.rejects(inspect(p,a.head),/chain mismatch/);
}));
test("actual CLI JSON/stdin lifecycle; repo-local ledger rejected",async()=>{
 const dir=await mkdtemp(join(tmpdir(),"sieve-cli-")),p=join(dir,"ledger");
 const cli=(args,input)=>JSON.parse(execFileSync(process.execPath,["agent/cli.mjs",...args],{encoding:"utf8",input,stdio:["pipe","pipe","pipe"]}));
 try{
  assert.equal(cli(["describe"]).schema,"SIEVE-AGENT-EXCHANGE-1");
  assert.throws(()=>cli(["init","agent/forbidden-ledger"]));
  const a=cli(["init",p]),b=cli(["start",p,a.head,"-"],JSON.stringify(t()));
  const c=cli(["finish",p,b.head,"-"],JSON.stringify(r()));assert.equal(cli(["status",p,c.head]).completed,1);
 }finally{await rm(dir,{recursive:true,force:true});}
});

test("public feedback packet omits all private values, requires exact head and finished task",()=>setup(async(p,h)=>{
 const privateTask={...t("PRIVATE_ID"),question:"PRIVATE_QUESTION",review_note:"PRIVATE_REVIEW"};
 const a=await start(p,h,privateTask);
 await assert.rejects(feedbackPacket(p,a.head),/pending/);
 const evidence={locator:"https://example.invalid/PRIVATE_LOCATOR",strength:"E2",action_index:0};
 const b=await finish(p,a.head,{task_id:"PRIVATE_ID",actions:[{kind:"FETCH",outcome:"OK"}],claims:[{id:"cap",state:"SUPPORTED_REPORTED",evidence:[evidence],counterevidence:[]},unknown("lic")],stop_reason:"COMPLETED"});
 await assert.rejects(feedbackPacket(p,a.head),/head mismatch/);
 await assert.rejects(feedbackPacket(p),/expected head/);
 const packet=await feedbackPacket(p,b.head),serialized=JSON.stringify(packet);
 for(const secret of ["PRIVATE_ID","PRIVATE_QUESTION","PRIVATE_REVIEW","PRIVATE_LOCATOR",b.head,a.target])assert.equal(serialized.includes(secret),false);
 assert.equal(packet.completed_observations,1);assert.equal(packet.diagnostic_counts.CLAIM_UNKNOWN,1);
 assert.equal(packet.publication,"EXPLICIT_OPERATOR_CONSENT_REQUIRED");assert.equal(packet.promotion,"NONE");
 const cli=JSON.parse(execFileSync(process.execPath,["agent/cli.mjs","feedback-packet",p,b.head],{encoding:"utf8"}));
 assert.deepEqual(cli,packet);
}));
