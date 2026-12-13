// Signed, restrictive trial advice only. Never asserts semantic acceptance or adoption.
import {verify as verifySignature,randomUUID} from "node:crypto";
import {createLedger,readJournal,append,withLock,canon,same,digest,hex,keys,reviewerKey} from "./journal.mjs";
import {loadCapsule,codeManifest} from "./evidence-capsule.mjs";
import {taskOK,urlOK,sourceReceipt,researchTarget,runResearchFixture,auditResearch} from "./research-adapter.mjs";
const SCHEMA="SIEVE-REVIEWED-HOLD-1",ACTION="REQUIRE_NEW_EVIDENCE_FOR_EXACT_TARGET_ROUTE";
const validId=x=>typeof x==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(x);
const routes=["github","npm"];
const REOPEN="REVOKE_ON_COUNTEREVIDENCE",POLICY="SIEVE-COUNTEREVIDENCE-REOPEN-1";
const sourceOK=s=>keys(s,"path,hash,head,run_id")&&typeof s.path==="string"&&hex(s.hash)&&hex(s.head)&&validId(s.run_id);
function fixtureManifest(f){
 if(!f||typeof f!=="object"||Array.isArray(f)||Object.keys(f).length>40)throw Error("invalid fixture snapshot");
 return Object.entries(f).map(([url,r])=>{
  if(!urlOK(url)||!r||typeof r!=="object")throw Error("invalid fixture snapshot");
  if(r.status==="FETCHED"){
   if(typeof r.base64!=="string"||r.base64.length>21848||!same(r,sourceReceipt(Buffer.from(r.base64,"base64"))))throw Error("invalid fixture receipt");
  }else if(!keys(r,"status,reason")||r.status!=="UNKNOWN"||!["FIXTURE_MISSING","FIXTURE_TRANSPORT_FAILURE"].includes(r.reason))throw Error("invalid fixture receipt");
  return {url,receipt_digest:digest(r)};
 }).sort((a,b)=>a.url<b.url?-1:a.url>b.url?1:0);
}
async function sourceRun(source){
 if(!sourceOK(source))throw Error("invalid evidence reference");
 const {info,obj}=await loadCapsule(source.path,source.hash,source.head);
 if(info.scope!=="SYNTHETIC_FIXTURE_ONLY"||info.halted)throw Error("counterevidence requires noncritical synthetic fixture scope");
 const starts=obj.events.filter(e=>e.type==="RESEARCH_START"&&e.payload.run_id===source.run_id);
 const ends=obj.events.filter(e=>e.type==="RESEARCH_FINISH"&&e.payload.run_id===source.run_id);
 const reqs=obj.events.filter(e=>e.type==="RESEARCH_RESERVED"&&e.payload.run_id===source.run_id);
 const responses=obj.events.filter(e=>e.type==="RESEARCH_RESPONSE"&&e.payload.run_id===source.run_id);
 if(starts.length!==1||ends.length!==1||!reqs.length||!responses.length||reqs[0].payload.ordinal!==1||responses[0].payload.ordinal!==1)throw Error("incomplete evidence run");
 const start=starts[0],end=ends[0],receipt=responses[0].payload.receipt,url=reqs[0].payload.url;
 if(receipt.status!=="FETCHED"||end.payload.denied!==0||!hex(receipt.sha256))throw Error("search receipt not eligible");
 let body;try{body=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(Buffer.from(receipt.base64,"base64")));}catch{throw Error("search receipt not parseable");}
 const rows=start.payload.route==="github"?body?.items:body?.objects;
 if(!Array.isArray(rows))throw Error("search response has no result array");
 return {info,obj,start,end,receipt,url,rows,ledger_id:obj.events[0].payload.ledger_id};
}
function counterOK(c){
 return keys(c,"schema,policy,target,route,source_search_sha256,challenge_search_sha256,search_url,challenge_capsule_sha256,challenge_head,challenge_finish_hash,challenge_ledger_id,manifest_digest,runtime_digest")&&c.schema==="SIEVE-COUNTEREVIDENCE-1"&&c.policy===POLICY&&routes.includes(c.route)&&urlOK(c.search_url)&&typeof c.challenge_ledger_id==="string"&&/^[a-f0-9-]{36}$/.test(c.challenge_ledger_id)&&["target","source_search_sha256","challenge_search_sha256","challenge_capsule_sha256","challenge_head","challenge_finish_hash","manifest_digest","runtime_digest"].every(k=>hex(c[k]))&&c.source_search_sha256!==c.challenge_search_sha256;
}
async function deriveCounterevidence(proposal,source,challenge){
 if(!proposalOK(proposal)||!sourceOK(source)||!sourceOK(challenge)||!same(await deriveProposal(source.path,source.hash,source.head,source.run_id),proposal))throw Error("original hold evidence mismatch");
 const a=await sourceRun(source),b=await sourceRun(challenge);
 if(a.rows.length!==0||a.end.payload.report.status!=="HOLD_UNKNOWN")throw Error("source is not a successful no-hit search");
 const q=b.end.payload.report;
 if(a.ledger_id===b.ledger_id||a.url!==b.url||b.start.payload.target!==proposal.target||b.start.payload.route!==proposal.route)throw Error("counterevidence target, route or ledger mismatch");
 if(b.rows.length===0||q.status!=="SOURCE_REVIEW_ONLY"||q.capability!=="UNKNOWN"||q.adoption!=="BLOCKED"||q.human_approval!=="NOT_GIVEN"||!q.reviews.some(v=>v.status==="SOURCE_REVIEW_ONLY"&&v.release_binding==="BOUND"&&v.semantic_claim==="UNKNOWN"))throw Error("counterevidence insufficient for reopening");
 const c={schema:"SIEVE-COUNTEREVIDENCE-1",policy:POLICY,target:proposal.target,route:proposal.route,source_search_sha256:a.receipt.sha256,challenge_search_sha256:b.receipt.sha256,search_url:b.url,challenge_capsule_sha256:challenge.hash,challenge_head:challenge.head,challenge_finish_hash:b.end.hash,challenge_ledger_id:b.ledger_id,manifest_digest:digest(b.start.payload.fixture_manifest),runtime_digest:digest(b.obj.runtime)};
 if(!counterOK(c)||c.runtime_digest!==proposal.runtime_digest)throw Error("counterevidence identity mismatch");
 return c;
}
function destinationOK(d){return keys(d,"ledger_id,expected_head,run_id")&&typeof d.ledger_id==="string"&&/^[a-f0-9-]{36}$/.test(d.ledger_id)&&hex(d.expected_head)&&validId(d.run_id);}
async function destinationIdentity(d,target){
 if(!keys(d,"ledger,head,run_id")||typeof d.ledger!=="string"||!hex(d.head)||!validId(d.run_id))throw Error("invalid reopening destination");
 const audit=await auditResearch(d.ledger,d.head),j=await readJournal(d.ledger);
 if(j.head!==d.head||audit.scope!=="OFFLINE_FIXTURE_ONLY"||audit.pending||audit.halted||audit.sealed||audit.locked||audit.remaining<15||j.events.some(e=>e.type==="RESEARCH_START"&&(e.payload.target===target||e.payload.run_id===d.run_id)))throw Error("reopening destination unavailable");
 const out={ledger_id:j.events[0].payload.ledger_id,expected_head:d.head,run_id:d.run_id};
 if(!destinationOK(out))throw Error("invalid reopening destination identity");
 return out;
}
function reopenMessage(g,head,p,c,d){
 if(!hex(head)||!proposalOK(p)||!counterOK(c)||!destinationOK(d)||c.target!==p.target||c.route!==p.route||c.runtime_digest!==p.runtime_digest||c.challenge_capsule_sha256===p.capsule_sha256)throw Error("invalid counterevidence message");
 return {schema:"SIEVE-HOLD-COUNTEREVIDENCE-MESSAGE-1",ledger_id:g.ledger_id,expected_head:head,action:REOPEN,proposal:p,counterevidence:c,destination:d,authority:"RESTRICTIVE_FIXTURE_TRIAL_ONLY"};
}
function verifyReopen(g,head,p,c,d,auth){
 if(!keys(auth,"message,signature")||!same(auth.message,reopenMessage(g,head,p,c,d))||typeof auth.signature!=="string"||!/^[A-Za-z0-9+/]{86}==$/.test(auth.signature))throw Error("invalid signed counterevidence authorization");
 const b=Buffer.from(auth.signature,"base64");
 if(b.length!==64||b.toString("base64")!==auth.signature||!verifySignature(null,Buffer.from(canon(auth.message)),reviewerKey(g.reviewer),b))throw Error("invalid counterevidence signature");
}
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
 const active=new Map(),revoked=new Set(),reopened=new Map();
 for(const e of events.slice(1)){
  const p=e.payload;
  if(e.type===REOPEN){
   if(!keys(p,"proposal,counterevidence,destination,authorization")||!proposalOK(p.proposal)||!counterOK(p.counterevidence)||!destinationOK(p.destination))throw Error("invalid counterevidence event");
   const k=p.proposal.target;
   if(!active.has(k)||!same(active.get(k),p.proposal)||revoked.has(k)||reopened.has(k))throw Error("counterevidence requires active exact hold");
   verifyReopen(g,e.prev,p.proposal,p.counterevidence,p.destination,p.authorization);
   active.delete(k);revoked.add(k);reopened.set(k,{proposal:p.proposal,counterevidence:p.counterevidence,destination:p.destination,permit_digest:digest(p),consumed:false});continue;
  }
  if(e.type==="REOPEN_CONSUMED"){
   const v=reopened.get(p.target);
   if(!keys(p,"target,permit_digest,destination")||!v||v.consumed||p.permit_digest!==v.permit_digest||!same(p.destination,v.destination))throw Error("invalid reopening consumption");
   v.consumed=true;continue;
  }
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
 return {g,active,revoked,reopened};
}
async function checked(path,expected){
 if(!hex(expected))throw Error("external review head required");
 const j=await readJournal(path);if(j.head!==expected)throw Error("review expected head mismatch");
 return {j,s:await replayReview(j.events)};
}
async function auditReview(path,expected){
 const {j,s}=await checked(path,expected);
 return {head:j.head,active:[...s.active.values()],revoked:[...s.revoked],reopened:[...s.reopened.values()],authority:"PINNED_KEY_RESTRICTIVE_FIXTURE_TRIAL",semantic_credit:"NOT_MEASURED",promotion:"NONE",human_approval:"NOT_GIVEN"};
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
async function counterevidenceMessage(path,expected,proposal,source,challenge,destination){
 const {j,s}=await checked(path,expected);
 if(!proposalOK(proposal)||!s.active.has(proposal.target)||!same(s.active.get(proposal.target),proposal))throw Error("counterevidence requires active exact hold");
 const c=await deriveCounterevidence(proposal,source,challenge),d=await destinationIdentity(destination,proposal.target);
 if(d.ledger_id===c.challenge_ledger_id)throw Error("destination must not be challenge ledger");
 const m=reopenMessage(s.g,j.head,proposal,c,d);
 return {message:m,signing_payload_utf8:canon(m)};
}
async function configureCounterevidence(path,expected,proposal,source,challenge,destination,authorization){
 proposal=structuredClone(proposal);source=structuredClone(source);challenge=structuredClone(challenge);destination=structuredClone(destination);authorization=structuredClone(authorization);
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(!proposalOK(proposal)||!s.active.has(proposal.target)||!same(s.active.get(proposal.target),proposal))throw Error("counterevidence requires active exact hold");
  const c=await deriveCounterevidence(proposal,source,challenge),d=await destinationIdentity(destination,proposal.target);
  if(d.ledger_id===c.challenge_ledger_id)throw Error("destination must not be challenge ledger");
  verifyReopen(s.g,j.head,proposal,c,d,authorization);
  const p={proposal,counterevidence:c,destination:d,authorization};
  await replayReview([...j.events,{type:REOPEN,prev:j.head,payload:p}]);
  await append(j,REOPEN,p);
  return {head:j.head,action:REOPEN,counterevidence:c,destination:d,promotion:"NONE",human_approval:"NOT_GIVEN"};
 });
}
async function runReviewedFixture(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source=null){
 return runReviewed(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source,null,false);
}
async function runReviewedFixtureV2(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source=null,challenge=null){
 return runReviewed(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source,challenge,true);
}
async function runReviewed(reviewPath,reviewHead,ledger,ledgerHead,t,route,runId,fixture,source,challenge,v2){
 if(!taskOK(t)||!routes.includes(route)||!validId(runId))throw Error("invalid reviewed task");
 t=structuredClone(t);fixture=structuredClone(fixture);source=structuredClone(source);challenge=structuredClone(challenge);
 return withLock(reviewPath,async dir=>{
  const {j,s}=await checked(dir,reviewHead),key=researchTarget(t,route),p=s.active.get(key),permit=s.reopened.get(key);
  const hold=(decision,extra={})=>({head:ledgerHead,decision,charged:0,review_head:j.head,external_requests:0,promotion:"NONE",human_approval:"NOT_GIVEN",...extra});
  if(permit){
   if(!v2)throw Error("counterevidence permit requires V2 entrypoint");
   if(permit.consumed)return hold("HOLD_REOPEN_ALREADY_CONSUMED");
   if(!sourceOK(source)||!sourceOK(challenge)||!same(await deriveCounterevidence(permit.proposal,source,challenge),permit.counterevidence))throw Error("reopening evidence missing or changed; stop");
   const d=await destinationIdentity({ledger,head:ledgerHead,run_id:runId},key);
   if(!same(d,permit.destination))return hold("HOLD_REOPEN_DESTINATION_MISMATCH");
   if(digest(fixtureManifest(fixture))!==permit.counterevidence.manifest_digest)return hold("HOLD_REOPEN_SNAPSHOT_MISMATCH");
   // Consume before target dispatch. A crash or failure after consumption cannot retry this permit.
   const event={target:key,permit_digest:permit.permit_digest,destination:d};
   await replayReview([...j.events,{type:"REOPEN_CONSUMED",prev:j.head,payload:event}]);
   await append(j,"REOPEN_CONSUMED",event);
   const out=await runResearchFixture(ledger,ledgerHead,t,route,runId,fixture);
   return {...out,review_head:j.head,reopen_consumed:true};
  }
  if(p){
   if(!sourceOK(source)||!same(await deriveProposal(source.path,source.hash,source.head,source.run_id),p))throw Error("active hold evidence missing or changed; stop");
   if(p.runtime_digest!==digest(await codeManifest()))throw Error("active hold runtime mismatch; stop");
   const audit=await auditResearch(ledger,ledgerHead);
   if(audit.scope!=="OFFLINE_FIXTURE_ONLY"||audit.pending||audit.halted||audit.sealed)throw Error("reviewed target ledger unavailable");
   if(v2&&p.scope==="SYNTHETIC_FIXTURE_ONLY"){
    // An input change is not acceptance. It only creates a review-required state.
    let a=null;try{a=await sourceRun(source);}catch{}
    if(a&&a.rows.length===0){
     const manifest=fixtureManifest(fixture),row=manifest.find(x=>x.url===a.url);
     if(row&&row.receipt_digest!==digest(a.receipt))return hold("HOLD_COUNTEREVIDENCE_REVIEW_REQUIRED",{proposal:p,changed_search_url:a.url});
    }
   }
   return hold("HOLD_REVIEWED_EXACT_TARGET",{proposal:p});
  }
  return runResearchFixture(ledger,ledgerHead,t,route,runId,fixture);
 });
}
export {deriveProposal,initReview,auditReview,reviewMessage,configureReview,runReviewedFixture,deriveCounterevidence,counterevidenceMessage,configureCounterevidence,runReviewedFixtureV2};
