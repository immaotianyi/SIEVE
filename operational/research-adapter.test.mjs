import test from "node:test";
import assert from "node:assert/strict";
import {mkdtemp,rm,readFile,writeFile,readdir} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {performance} from "node:perf_hooks";
import {initResearch,auditResearch,runResearchFixture,quarantineResearch,urlOK,sourceReceipt} from "./research-adapter.mjs";
import {readJournal,append,withLock,digest} from "./journal.mjs";
import {audit as auditR12,runJournaled,ENGINE as R12_ENGINE} from "./guarded.mjs";
import {task,fixture,json,raw} from "./research-fixtures.mjs";
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-research-adapter-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
test("existing R13 workflow runs both offline discovery routes under one budget and exact byte replay",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task();let head=await initResearch(d,40);
 const a=await runResearchFixture(d,head,x,"github","G",fixture(x));head=a.head;
 const b=await runResearchFixture(d,head,x,"npm","N",fixture(x));head=b.head;
 for(const out of [a,b]){assert.equal(out.decision,"SOURCE_REVIEW_ONLY");assert.equal(out.report.adoption,"BLOCKED");assert.equal(out.report.capability,"UNKNOWN");assert.equal(out.feedback.code,"LEXICAL_EVIDENCE_ONLY");assert.equal(out.external_requests,0);}
 assert.equal(a.charged,8);assert.equal(b.charged,7);
 const v=await auditResearch(d,head);assert.equal(v.spent,15);assert.equal(v.completed,2);assert.equal(v.channels.github.source_only,1);assert.equal(v.channels.npm.source_only,1);assert.equal(v.semantic_credit,"NOT_MEASURED");
 const repeat=await runResearchFixture(d,head,{...x,id:"RENAMED"},"npm","REPEAT",fixture(x));assert.equal(repeat.decision,"HOLD_REPEAT");assert.equal(repeat.charged,0);assert.equal(repeat.head,head);
 await assert.rejects(auditR12(d,head),/invalid genesis/);
 console.log("SIEVE_RESEARCH_ROUTES "+JSON.stringify({github:a.charged,npm:b.charged,total:v.spent,completed:v.completed,replay:true,semantic_credit:v.semantic_credit,adoption:"BLOCKED",external_requests:0}));
});
test("missing terms and release conflict remain explicit UNKNOWN, not accepted experience",async t=>{
 const p=await temp(t),d=join(p,"ledger");let head=await initResearch(d,40);
 const a=task("A","fixture missing"),b=task("B","fixture conflict");
 const x=await runResearchFixture(d,head,a,"npm","A",fixture(a,"missing_terms"));head=x.head;
 const y=await runResearchFixture(d,head,b,"github","B",fixture(b,"release_conflict"));head=y.head;
 assert.equal(x.decision,"HOLD_UNKNOWN");assert.equal(y.decision,"HOLD_UNKNOWN");
 assert.equal(x.report.reviews[0].reason,"REQUIRED_DECLARATION_TERMS_UNRESOLVED");assert.equal(y.report.reviews[0].reason,"MANIFEST_REGISTRY_MISMATCH");
 assert.equal((await auditResearch(d,head)).feedback.length,2);
 console.log("SIEVE_RESEARCH_COUNTEREVIDENCE "+JSON.stringify({missing:x.report.reviews[0].reason,conflict:y.report.reviews[0].reason,both_unknown:true,promotion:"NONE"}));
});
test("wrong source bytes halt subsequent unrelated fixture tasks",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task();let head=await initResearch(d,40);
 const out=await runResearchFixture(d,head,x,"npm","BAD",fixture(x,"tamper"));
 assert.equal(out.decision,"INTEGRITY_BLOCK");assert.equal(out.feedback.severity,"CRITICAL");assert.equal((await auditResearch(d,out.head)).halted,true);
 await assert.rejects(runResearchFixture(d,out.head,task("B","new fixture"),"github","B",{}),/blocked/);
});
test("transport receipt and report mutation fail exact replay even after rehash",async t=>{
 const p=await temp(t);
 for(const variant of ["receipt","report"]){
  const d=join(p,variant),x=task(),head=await initResearch(d,40),out=await runResearchFixture(d,head,x,"npm","A",fixture(x));
  const j=await readJournal(d);let at;
  if(variant==="receipt"){at=j.events.findIndex(e=>e.type==="RESEARCH_RESPONSE");j.events[at].payload.receipt=sourceReceipt(Buffer.from("{}"));}
  else{at=j.events.length-1;j.events[at].payload.report.reviews[0].readme.groups[0].anchors[0].excerpt="invented evidence";}
  for(let i=at;i<j.events.length;i++){
   const e=j.events[i];e.prev=j.events[i-1].hash;const {hash,...body}=e;e.hash=digest(body);
   await writeFile(join(d,String(e.seq).padStart(8,"0")+".json"),JSON.stringify(e)+"\n");
  }
  await assert.rejects(auditResearch(d,out.head),/expected head mismatch/);
  await assert.rejects(auditResearch(d,j.events.at(-1).hash),variant==="receipt"?/frozen manifest/:/differs from byte receipt replay/);
 }
});
test("unapproved URL fixture, malformed receipt, unsafe repo and scope cannot trigger arbitrary fetch",async t=>{
 const p=await temp(t),d=join(p,"ledger"),head=await initResearch(d,20),x=task();
 for(const url of ["http://api.github.com/repos/a/b","https://api.github.com.evil.test/repos/a/b","https://api.github.com@evil.test/repos/a/b","https://raw.githubusercontent.com/a/b/"+("1".repeat(40))+"/%2e%2e/README.md","https://api.github.com/repos/a/b?token=x","https://raw.githubusercontent.com/a/b/main/README.md"])assert.equal(urlOK(url),false,url);
 await assert.rejects(runResearchFixture(d,head,x,"npm","BAD",{"https://evil.test/":json({})}),/fixture URL/);
 const f=fixture(x);f[raw+"README.md"].sha256="0".repeat(64);
 await assert.rejects(runResearchFixture(d,head,x,"npm","BAD",f),/receipt invalid/);
 await assert.rejects(runResearchFixture(d,head,{...x,context:"business"},"npm","BAD",{}),/invalid frozen/);
 assert.equal((await auditResearch(d,head)).events,1);
 const malformed=fixture(x),search=Object.keys(malformed).find(k=>k.includes("/-/v1/search"));
 malformed[search]=json({objects:[{package:{name:"bad-package",version:"1.0.0",links:{repository:"https://github.com/a/../b"}}}]});
 const result=await runResearchFixture(d,head,x,"npm","INVALID_REPO",malformed);
 assert.equal(result.charged,1);assert.equal(result.decision,"HOLD_UNKNOWN");assert.equal(result.report.discoveries[0].eligible,false);
});
test("unfinished research reservation is charged and cannot be resumed; explicit quarantine",async t=>{
 const p=await temp(t),d=join(p,"ledger"),head=await initResearch(d,20),x=task(),route="npm",f=fixture(x);
 const url=Object.keys(f).find(k=>k.includes("/-/v1/search"));
 const {id,...rest}=x;
 await withLock(d,async dir=>{const j=await readJournal(dir);
  await append(j,"RESEARCH_START",{run_id:"INTERRUPT",task:x,route,target:digest({task:rest,route}),fixture_manifest:[{url,receipt_digest:digest(f[url])}],cap:15});
  await append(j,"RESEARCH_RESERVED",{run_id:"INTERRUPT",ordinal:1,url});
 });
 const j=await readJournal(d),a=await auditResearch(d,j.head);
 assert.equal(a.spent,1);assert.equal(a.completed,0);assert.equal(a.pending.unresolved,1);
 await assert.rejects(runResearchFixture(d,j.head,x,"npm","NEXT",f),/blocked/);
 const q=await quarantineResearch(d,j.head);assert.equal(q.charged,1);
 const after=await auditResearch(d,q.head);assert.equal(after.sealed,true);assert.equal(after.completed,0);assert.equal(after.spent,1);
});
test("64 distinct no-hit tasks and mixed routes replay with cumulative budget; no reset by rename",async t=>{
 const p=await temp(t),d=join(p,"ledger");let head=await initResearch(d,78);
 const started=performance.now();
 for(let i=0;i<64;i++){
  const x=task("F"+i,"fixture empty "+i),route=i%2?"npm":"github",all=fixture(x);
  const url=Object.keys(all).find(k=>route==="npm"?k.includes("/-/v1/search"):k.includes("/search/repositories"));
  const out=await runResearchFixture(d,head,x,route,"L"+i,{[url]:json(route==="npm"?{objects:[]}:{items:[]})});
  assert.equal(out.charged,1);assert.equal(out.decision,"HOLD_UNKNOWN");head=out.head;
 }
 const v=await auditResearch(d,head);assert.equal(v.events,257);assert.equal(v.completed,64);assert.equal(v.spent,64);assert.equal(v.remaining,14);assert.equal(v.channels.github.calls,32);assert.equal(v.channels.npm.calls,32);
 const out=await runResearchFixture(d,head,task("AFTER","unseen fixture"),"npm","AFTER",{});
 assert.equal(out.decision,"HOLD_SESSION_BUDGET");assert.equal(out.charged,0);assert.equal(out.head,head);
 console.log("SIEVE_RESEARCH_HISTORY "+JSON.stringify({tasks:v.completed,events:v.events,charged:v.spent,remaining:v.remaining,github:v.channels.github.calls,npm:v.channels.npm.calls,after_budget_calls:0,elapsed_ms:Math.round(performance.now()-started)}));
});
