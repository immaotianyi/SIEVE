// Signed, restrictive trial advice only. Never asserts semantic acceptance or adoption.
import {verify as verifySignature,randomUUID} from "node:crypto";
import {createLedger,readJournal,append,withLock,canon,same,digest,hex,keys,reviewerKey} from "./journal.mjs";
import {loadCapsule,codeManifest} from "./evidence-capsule.mjs";
import {taskOK,researchTarget,runResearchFixture,auditResearch} from "./research-adapter.mjs";
const SCHEMA="SIEVE-REVIEWED-HOLD-1",ACTION="REQUIRE_NEW_EVIDENCE_FOR_EXACT_TARGET_ROUTE";
const validId=x=>typeof x==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(x);
const routes=["github","npm"];
function proposalOK(p){
 return keys(p,"schema,action,target,route,capsule_sha256,source_head,finish_hash,feedback_digest,runtime_digest,scope")&&p.schema==="SIEVE-HOLD-PROPOSAL-1"&&p.action===ACTION&&routes.includes(p.route)&&["SYNTHETIC_FIXTURE_ONLY","PRIVATE_LOOPBACK_ONLY"].includes(p.scope)&&["target","capsule_sha256","source_head","finish_hash","feedback_digest","runtime_digest"].every(k=>hex(p[k]));
}
async function deriveProposal(capsulePath,capsuleHash,sourceHead,runId){
 if(!validId(runId))throw Error("invalid source run ID");
 const {info,obj}=await loadCapsule(capsulePath,capsuleHash,sourceHead);
 const starts=obj.events.filter(e=>e.type==="RESEARCH_START"&&e.payload.run_id===runId);
 const ends=obj.events.filter(e=>e.type==="RESEARCH_FINISH"&&e.payload.run_id===runId);
 if(starts.length!==1||ends.length!==1||info.halted)throw Error("unqualified source run");
 const start=starts[0],end=ends[0],r=end.payload.report,f=end.payload.feedback;
 // Only no-discovery/transport-gap failures, not alleged capability or lexical success.
 if(r.status!=="HOLD_UNKNOWN"||f.severity!=="GAP"||f.code!=="DISCOVERY_OR_ACQUISITION_GAP"||r.discoveries.length!==0||r.reviews.length!==0)throw Error("feedback not eligible for restrictive trial hold");
 const p={schema:"SIEVE-HOLD-PROPOSAL-1",action:ACTION,target:researchTarget(start.payload.task,start.payload.route),route:start.payload.route,capsule_sha256:capsuleHash,source_head:sourceHead,finish_hash:end.hash,feedback_digest:digest(f),runtime_digest:digest(obj.runtime),scope:info.scope};
 if(!proposalOK(p))throw Error("proposal schema");
 return p;
}
async function initReview(path,reviewer){
 if(reviewer===null||reviewer===undefined)throw Error("reviewer key required");
 reviewerKey(reviewer);
 return createLedger(path,{schema:SCHEMA,ledger_id:randomUUID(),reviewer,scope:"RESTRICTIVE_FIXTURE_TRIAL_ONLY",promotion:"NONE",human_approval:"NOT_GIVEN"});
}
function message(g,head,action,p){
 if(!hex(head)||!["ADMIT_HOLD","REVOKE_HOLD"].includes(action)||!proposalOK(p))throw Error("invalid review message");
 return {schema:"SIEVE-HOLD-REVIEW-MESSAGE-1",ledger_id:g.ledger_id,expected_head:head,action,proposal:p,authority:"RESTRICTIVE_FIXTURE_TRIAL_ONLY"};
}
function authOK(g,head,action,p,auth){
 if(!keys(auth,"message,signature")||!same(auth.message,message(g,head,action,p))||typeof auth.signature!=="string"||!/^[A-Za-z0-9+/]{86}==$/.test(auth.signature))throw Error("invalid signed review authorization");
 const b=Buffer.from(auth.signature,"base64");
 if(b.length!==64||b.toString("base64")!==auth.signature||!verifySignature(null,Buffer.from(canon(auth.message)),reviewerKey(g.reviewer),b))throw Error("invalid review signature");
}
async function replayReview(events){
 const g=events[0]?.payload;
 if(events[0]?.type!=="GENESIS"||!keys(g,"schema,ledger_id,reviewer,scope,promotion,human_approval")||g.schema!==SCHEMA||typeof g.ledger_id!=="string"||!/^[a-f0-9-]{36}$/.test(g.ledger_id)||g.reviewer===null||g.scope!=="RESTRICTIVE_FIXTURE_TRIAL_ONLY"||g.promotion!=="NONE"||g.human_approval!=="NOT_GIVEN")throw Error("invalid review genesis");
 reviewerKey(g.reviewer);
 const active=new Map(),revoked=new Set();
 for(const e of events.slice(1)){
  const p=e.payload;
  if(!["ADMIT_HOLD","REVOKE_HOLD"].includes(e.type)||!keys(p,"proposal,authorization")||!proposalOK(p.proposal))throw Error("invalid review event");
  const v=p.proposal,k=v.target;
  authOK(g,e.prev,e.type,v,p.authorization);
  if(e.type==="ADMIT_HOLD"){
   if(active.has(k)||revoked.has(k))throw Error("duplicate or permanently revoked hold");
   active.set(k,v);
  }else{
   if(!active.has(k)||!same(active.get(k),v))throw Error("revocation must bind active exact proposal");
   active.delete(k);revoked.add(k);
  }
 }
 return {g,active,revoked};
}
async function checked(path,expected){
 if(!hex(expected))throw Error("external review head required");
 const j=await readJournal(path);if(j.head!==expected)throw Error("review expected head mismatch");
 return {j,s:await replayReview(j.events)};
}
async function auditReview(path,expected){
 const {j,s}=await checked(path,expected);
 return {head:j.head,active:[...s.active.values()],revoked:[...s.revoked],authority:"PINNED_KEY_RESTRICTIVE_FIXTURE_TRIAL",semantic_credit:"NOT_MEASURED",promotion:"NONE",human_approval:"NOT_GIVEN"};
}
async function reviewMessage(path,expected,action,proposal){
 const {j,s}=await checked(path,expected),m=message(s.g,j.head,action,proposal);
 return {message:m,signing_payload_utf8:canon(m)};
}
async function configureReview(path,expected,action,proposal,authorization,source){
 proposal=structuredClone(proposal);authorization=structuredClone(authorization);source=structuredClone(source);
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(!proposalOK(proposal))throw Error("proposal schema");
  authOK(s.g,j.head,action,proposal,authorization);
  if(action==="ADMIT_HOLD"){
   if(!keys(source,"path,hash,head,run_id")||!same(await deriveProposal(source.path,source.hash,source.head,source.run_id),proposal))throw Error("proposal does not match replayed source evidence");
   if(proposal.runtime_digest!==digest(await codeManifest()))throw Error("proposal runtime mismatch");
  }else if(action!=="REVOKE_HOLD"||source!==null)throw Error("invalid review action");
  const p={proposal,authorization};
  await replayReview([...j.events,{type:action,prev:j.head,payload:p}]);
  await append(j,action,p);
  return {head:j.head,action,promotion:"NONE",human_approval:"NOT_GIVEN"};
 });
}
async function runReviewedFixture(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source=null){
 if(!taskOK(t)||!routes.includes(route)||!validId(runId))throw Error("invalid reviewed task");
 t=structuredClone(t);fixture=structuredClone(fixture);source=structuredClone(source);
 // Hold review lock for the entire governed fixture dispatch; no authority to use real network.
 return withLock(reviewPath,async dir=>{
  const {s}=await checked(dir,reviewHead),key=researchTarget(t,route),p=s.active.get(key);
  if(p){
   if(!keys(source,"path,hash,head,run_id")||!same(await deriveProposal(source.path,source.hash,source.head,source.run_id),p))throw Error("active hold evidence missing or changed; stop");
   if(p.runtime_digest!==digest(await codeManifest()))throw Error("active hold runtime mismatch; stop");
   const audit=await auditResearch(ledger,ledgerHead);
   if(audit.scope!=="OFFLINE_FIXTURE_ONLY"||audit.pending||audit.halted||audit.sealed)throw Error("reviewed target ledger unavailable");
   return {head:ledgerHead,decision:"HOLD_REVIEWED_EXACT_TARGET",charged:0,review_head:reviewHead,proposal:p,external_requests:0,promotion:"NONE",human_approval:"NOT_GIVEN"};
  }
  return runResearchFixture(ledger,ledgerHead,t,route,runId,fixture);
 });
}
export {deriveProposal,initReview,auditReview,reviewMessage,configureReview,runReviewedFixture};
