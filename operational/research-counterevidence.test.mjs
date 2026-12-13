import test from "node:test";
import assert from "node:assert/strict";
import {mkdtemp,rm,readFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {generateKeyPairSync,sign} from "node:crypto";
import {initResearch,runResearchFixture,auditResearch} from "./research-adapter.mjs";
import {exportCapsule} from "./evidence-capsule.mjs";
import {deriveProposal,initReview,auditReview,reviewMessage,configureReview,runReviewedFixture,deriveCounterevidence,counterevidenceMessage,configureCounterevidence,runReviewedFixtureV2} from "./research-review.mjs";
import {readJournal,append,withLock} from "./journal.mjs";
import {task,fixture,json} from "./research-fixtures.mjs";
const keypair=()=>{const k=generateKeyPairSync("ed25519");return {...k,encoded:k.publicKey.export({format:"der",type:"spki"}).toString("base64")};};
const signed=(m,k)=>({message:m.message,signature:sign(null,Buffer.from(m.signing_payload_utf8),k.privateKey).toString("base64")});
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-counter-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
function noHits(x,route="npm"){const url=Object.keys(fixture(x)).find(k=>route==="npm"?k.includes("/-/v1/search"):k.includes("/search/repositories"));return {[url]:json(route==="npm"?{objects:[]}:{items:[]})};}
async function capsule(p,label,x,route,data){
 const ledger=join(p,label),head=await initResearch(ledger,40);
 const result=await runResearchFixture(ledger,head,x,route,label,data);
 const path=join(p,label+".json"),cap=await exportCapsule(ledger,result.head,path);
 return {ref:{path,hash:cap.capsule_sha256,head:result.head,run_id:label},result};
}
async function setup(t){
 const p=await temp(t),x=task(),route="npm",empty=noHits(x),positive=fixture(x),a=await capsule(p,"SOURCE",x,route,empty),proposal=await deriveProposal(a.ref.path,a.ref.hash,a.ref.head,a.ref.run_id),k=keypair(),review=join(p,"review");
 let rh=await initReview(review,k.encoded);const auth=signed(await reviewMessage(review,rh,"ADMIT_HOLD",proposal),k);
 rh=(await configureReview(review,rh,"ADMIT_HOLD",proposal,auth,a.ref)).head;
 const target=join(p,"target"),th=await initResearch(target,40);
 return {p,x,route,empty,positive,a,proposal,k,review,rh,target,th,dest:{ledger:target,head:th,run_id:"REOPEN"}};
}
test("falsify old hold on changed search and distinguish unchanged vs changed input without dispatch",async t=>{
 const z=await setup(t),{review,rh,target,th,x,route,empty,positive,a}=z;
 const old=await runReviewedFixture(review,rh,target,th,{...x,id:"RENAMED"},route,"OLD",positive,a.ref);
 const unchanged=await runReviewedFixtureV2(review,rh,target,th,x,route,"SAME",empty,a.ref);
 const changed=await runReviewedFixtureV2(review,rh,target,th,x,route,"NEW",positive,a.ref);
 assert.equal(old.decision,"HOLD_REVIEWED_EXACT_TARGET");assert.equal(unchanged.decision,"HOLD_REVIEWED_EXACT_TARGET");
 assert.equal(changed.decision,"HOLD_COUNTEREVIDENCE_REVIEW_REQUIRED");
 assert.deepEqual([old.charged,unchanged.charged,changed.charged],[0,0,0]);
 assert.equal((await auditResearch(target,th)).events,1);
 const absent=await runReviewedFixtureV2(review,rh,target,th,x,route,"ABSENT",{},a.ref);
 assert.equal(absent.decision,"HOLD_REVIEWED_EXACT_TARGET");
 console.log("SIEVE_STALE_HOLD_COUNTEREXAMPLE "+JSON.stringify({old:old.decision,unchanged:unchanged.decision,changed:changed.decision,charges:0,target_events:1,old_did_not_distinguish_changed_input:true}));
});
test("same old evidence, wrong route, unrelated target, missing terms and critical source cannot revoke",async t=>{
 const z=await setup(t),{p,x,route,empty,positive,a,proposal}=z;
 const empty2=await capsule(p,"EMPTY2",x,route,empty);
 const wrongRoute=await capsule(p,"OTHER_ROUTE",x,"github",positive);
 const y=task("UNRELATED","unrelated fixture"),unrelated=await capsule(p,"UNRELATED",y,route,fixture(y));
 const missing=await capsule(p,"MISSING",x,route,fixture(x,"missing_terms"));
 const critical=await capsule(p,"CRITICAL",x,route,fixture(x,"tamper"));
 for(const [c,why] of [[a,/target, route or ledger mismatch/],[empty2,/insufficient/],[wrongRoute,/target, route or ledger mismatch/],[unrelated,/target, route or ledger mismatch/],[missing,/insufficient/],[critical,/noncritical/]]){
  await assert.rejects(deriveCounterevidence(proposal,a.ref,c.ref),why);
 }
 const b=await capsule(p,"FRESH",x,route,positive),c=await deriveCounterevidence(proposal,a.ref,b.ref);
 assert.equal(c.target,proposal.target);assert.notEqual(c.source_search_sha256,c.challenge_search_sha256);
 assert.equal(b.result.decision,"SOURCE_REVIEW_ONLY");assert.equal(b.result.report.adoption,"BLOCKED");
 console.log("SIEVE_COUNTEREVIDENCE_QUALIFICATION "+JSON.stringify({rejected_cases:6,source_only_counterexample:true,source_calls:a.result.charged,challenge_calls:b.result.charged,changed_search:true,adoption:b.result.report.adoption}));
});
test("signed counterevidence revokes stale hold and permits exactly one bound replay; no signature or snapshot substitution",async t=>{
 const z=await setup(t),{p,x,route,empty,positive,a,proposal,k,review,rh,target,th,dest}=z;
 const b=await capsule(p,"FRESH",x,route,positive);
 const m=await counterevidenceMessage(review,rh,proposal,a.ref,b.ref,dest);
 const wrong=keypair();
 await assert.rejects(configureCounterevidence(review,rh,proposal,a.ref,b.ref,dest,null),/signed counterevidence/);
 await assert.rejects(configureCounterevidence(review,rh,proposal,a.ref,b.ref,dest,signed(m,wrong)),/signature/);
 const other=join(p,"other"),oh=await initResearch(other,40);
 await assert.rejects(configureCounterevidence(review,rh,proposal,a.ref,b.ref,{ledger:other,head:oh,run_id:"REOPEN"},signed(m,k)),/authorization/);
 const accepted=await configureCounterevidence(review,rh,proposal,a.ref,b.ref,dest,signed(m,k));let head=accepted.head;
 let v=await auditReview(review,head);
 assert.equal(v.active.length,0);assert.equal(v.revoked.length,1);assert.equal(v.reopened.length,1);assert.equal(v.reopened[0].consumed,false);
 await assert.rejects(runReviewedFixture(review,head,target,th,x,route,"REOPEN",positive,a.ref),/requires V2/);
 await assert.rejects(runReviewedFixtureV2(review,head,target,th,x,route,"REOPEN",positive,a.ref,null),/evidence missing/);
 const mismatch=await runReviewedFixtureV2(review,head,target,th,x,route,"REOPEN",empty,a.ref,b.ref);
 assert.equal(mismatch.decision,"HOLD_REOPEN_SNAPSHOT_MISMATCH");assert.equal(mismatch.charged,0);
 const swap=await runReviewedFixtureV2(review,head,other,oh,x,route,"REOPEN",positive,a.ref,b.ref);
 assert.equal(swap.decision,"HOLD_REOPEN_DESTINATION_MISMATCH");assert.equal(swap.charged,0);
 assert.equal((await auditResearch(target,th)).events,1);
 const out=await runReviewedFixtureV2(review,head,target,th,{...x,id:"RENAMED"},route,"REOPEN",positive,a.ref,b.ref);head=out.review_head;
 assert.equal(out.reopen_consumed,true);assert.equal(out.decision,"SOURCE_REVIEW_ONLY");assert.equal(out.charged,7);
 assert.equal(out.report.capability,"UNKNOWN");assert.equal(out.report.adoption,"BLOCKED");
 v=await auditReview(review,head);assert.equal(v.reopened[0].consumed,true);assert.equal(v.revoked.length,1);
 const repeat=await runReviewedFixtureV2(review,head,other,oh,x,route,"REOPEN",positive,a.ref,b.ref);
 assert.equal(repeat.decision,"HOLD_REOPEN_ALREADY_CONSUMED");assert.equal(repeat.charged,0);
 await assert.rejects(configureReview(review,head,"ADMIT_HOLD",proposal,signed(await reviewMessage(review,head,"ADMIT_HOLD",proposal),k),a.ref),/permanently revoked/);
 assert.equal((await auditResearch(other,oh)).events,1);
 console.log("SIEVE_REOPEN_LIFECYCLE "+JSON.stringify({wrong_key_rejected:true,destination_signature_bound:true,old_entry_rejected:true,snapshot_mismatch_calls:mismatch.charged,destination_mismatch_calls:swap.charged,reopened_calls:out.charged,repeat_calls:repeat.charged,consumed:true,revoked:1,capability:out.report.capability,adoption:out.report.adoption}));
});
test("durable consume-before-dispatch checkpoint is not resumable after simulated interruption",async t=>{
 const z=await setup(t),{p,x,route,positive,a,proposal,k,review,rh,target,th,dest}=z;
 const b=await capsule(p,"FRESH",x,route,positive),m=await counterevidenceMessage(review,rh,proposal,a.ref,b.ref,dest);
 const accepted=await configureCounterevidence(review,rh,proposal,a.ref,b.ref,dest,signed(m,k));
 const v=await auditReview(review,accepted.head),permit=v.reopened[0];
 // Simulate the durable checkpoint only, not an actual process crash: target dispatch never occurs.
 await withLock(review,async dir=>{const j=await readJournal(dir);await append(j,"REOPEN_CONSUMED",{target:proposal.target,permit_digest:permit.permit_digest,destination:permit.destination});});
 const j=await readJournal(review),out=await runReviewedFixtureV2(review,j.head,target,th,x,route,"REOPEN",positive,a.ref,b.ref);
 assert.equal(out.decision,"HOLD_REOPEN_ALREADY_CONSUMED");assert.equal(out.charged,0);
 assert.equal((await auditResearch(target,th)).events,1);
 console.log("SIEVE_REOPEN_INTERRUPTION "+JSON.stringify({simulated_checkpoint:true,consumed:true,original_dispatches:0,resume_dispatches:0,target_events:1}));
});
