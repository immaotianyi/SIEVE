// Adapter qualification only: no live network, no package execution, no adoption.
import { randomUUID, createHash } from "node:crypto";
import { runOpen } from "../sieve_live/general_research_r13_v2.mjs";
import { gitBlob } from "../sieve_live/connector_review.mjs";
import { createLedger,readJournal,append,withLock,staleSeal,canon,same,digest,keys,hex,MAX_SESSION_CALLS } from "./journal.mjs";

const ENGINE="r13v2:8a34853a49977e1b1e0d19fc0a229ac9736e3f67:29d85f354915fb997e3ad546f0bb68f02b459e51";
const CAP=15,MAX_BYTES=16384,MAX_FIXTURE_URLS=40;
const PROMOTION="NONE",APPROVAL="NOT_GIVEN",SCHEMA="SIEVE-RESEARCH-FIXTURE-JOURNAL-1";
const routes=["github","npm"], sha=b=>createHash("sha256").update(b).digest("hex");
const id=x=>typeof x==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(x);
const str=(s,n)=>typeof s==="string"&&s.length>0&&s.length<=n&&!/[\x00-\x1f\x7f]/.test(s);
const safeSegment=s=>/^[A-Za-z0-9_.-]+$/.test(s)&&s!=="."&&s!=="..";
const pkg=s=>/^(?:@[a-z0-9_.-]+\/)?[a-z0-9_.-]+$/.test(s)&&s.length<=214;
const commit=s=>/^[0-9a-f]{40}$/.test(s);
function taskOK(t){
 return keys(t,"id,context,domain,request,keywords,evidence_groups")&&id(t.id)&&t.context==="open-package-research"&&str(t.domain,80)&&str(t.request,240)&&str(t.keywords,160)&&Array.isArray(t.evidence_groups)&&t.evidence_groups.length>=1&&t.evidence_groups.length<=8&&t.evidence_groups.every(g=>Array.isArray(g)&&g.length>=1&&g.length<=4&&g.every(x=>str(x,80)&&x.length>=2));
}
function urlOK(value){
 if(!str(value,1024)||/[\\#\x00-\x20]/.test(value)||/%(?:00|0a|0d|5c)/i.test(value))return false;
 let u;try{u=new URL(value);}catch{return false;}
 if(u.protocol!=="https:"||u.username||u.password||u.port||u.hash||u.href!==value)return false;
 const p=u.pathname.split("/").slice(1);
 if(u.hostname==="api.github.com"){
  if(u.pathname==="/search/repositories")return [...u.searchParams.keys()].join(",")==="q,per_page,page"&&str(u.searchParams.get("q"),240)&&u.searchParams.get("per_page")==="5"&&u.searchParams.get("page")==="1";
  if(p[0]!=="repos"||!safeSegment(p[1]??"")||!safeSegment(p[2]??""))return false;
  if(p.length===3)return !u.search;
  if(p.length===5&&p[3]==="contents"&&p[4]==="package.json")return [...u.searchParams.keys()].join(",")==="ref"&&str(u.searchParams.get("ref"),160);
  return !u.search&&p.length===6&&p[3]==="git"&&["commits","trees"].includes(p[4])&&commit(p[5]);
 }
 if(u.hostname==="registry.npmjs.org"){
  if(u.pathname==="/-/v1/search")return [...u.searchParams.keys()].join(",")==="text,size"&&str(u.searchParams.get("text"),160)&&u.searchParams.get("size")==="5";
  try{return !u.search&&p.length===2&&pkg(decodeURIComponent(p[0]))&&/^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.+-]+)?$/.test(decodeURIComponent(p[1]));}catch{return false;}
 }
 if(u.hostname==="raw.githubusercontent.com"){
  if(u.search||p.length<4||!safeSegment(p[0])||!safeSegment(p[1])||!commit(p[2]))return false;
  return p.slice(3).every(s=>{try{return safeSegment(decodeURIComponent(s));}catch{return false;}})&&/^(?:package\.json|readme(?:\.md|\.markdown|\.rst|\.txt)?)$/i.test(p.at(-1));
 }
 return false;
}
function receiptOK(r){
 if(!r||typeof r!=="object")return false;
 if(r.status==="UNKNOWN")return keys(r,"status,reason")&&["FIXTURE_MISSING","FIXTURE_TRANSPORT_FAILURE"].includes(r.reason);
 if(!keys(r,"status,http,bytes,sha256,blob,base64")||r.status!=="FETCHED"||r.http!==200||!Number.isInteger(r.bytes)||r.bytes<0||r.bytes>MAX_BYTES||typeof r.base64!=="string"||r.base64.length>Math.ceil(MAX_BYTES/3)*4)return false;
 const b=Buffer.from(r.base64,"base64");
 return b.toString("base64")===r.base64&&b.length===r.bytes&&sha(b)===r.sha256&&gitBlob(b)===r.blob;
}
function freezeFixture(input){
 if(!input||typeof input!=="object"||Array.isArray(input)||Object.keys(input).length>MAX_FIXTURE_URLS)throw Error("invalid fixture map");
 const out=new Map();
 for(const [url,x] of Object.entries(input)){
  if(!urlOK(url)||!receiptOK(x))throw Error("fixture URL or receipt invalid");
  out.set(url,structuredClone(x));
 }
 return out;
}
function sourceReceipt(bytes){
 const b=Buffer.from(bytes);
 if(b.length>MAX_BYTES)throw Error("fixture byte cap");
 return {status:"FETCHED",http:200,bytes:b.length,sha256:sha(b),blob:gitBlob(b),base64:b.toString("base64")};
}
function fromReceipt(r){
 if(!receiptOK(r))throw Error("invalid replay receipt");
 if(r.status==="UNKNOWN")throw Error(r.reason);
 return {http:r.http,bytes:Buffer.from(r.base64,"base64")};
}
function target(t,route){const {id:_,...rest}=t;return digest({task:rest,route});}
function semanticReport(report){
 const x=structuredClone(report);
 delete x.elapsed_ms;for(const e of x.trace)delete e.elapsed_ms;
 return x;
}
function assertReport(report,t,route){
 if(report.id!==t.id||report.domain!==t.domain||report.route!==route||report.limit!==CAP||report.attempts!==report.trace.length||report.attempts>CAP||report.adoption!=="BLOCKED"||report.human_approval!==APPROVAL||report.capability!=="UNKNOWN"||report.semantic_claim!=="UNKNOWN"||!["SOURCE_REVIEW_ONLY","HOLD_UNKNOWN","INTEGRITY_BLOCK"].includes(report.status)||!Array.isArray(report.reviews)||report.reviews.some(r=>r.adoption!=="BLOCKED"||r.capability!=="UNKNOWN"||r.license_compatibility!=="UNKNOWN"||r.security!=="UNKNOWN"||r.integration!=="UNKNOWN"||r.semantic_claim!==undefined&&r.semantic_claim!=="UNKNOWN"))throw Error("unexpected semantic or adoption assertion");
}
function feedbackFor(report,denials){
 const critical=report.status==="INTEGRITY_BLOCK"||report.reviews.some(x=>x.integrity_failure===true)||denials.some(x=>x.reason==="UNAPPROVED_URL");
 const reason=critical?"CRITICAL_INTEGRITY_OR_URL":denials.length?"BROKER_DENIED":report.status==="SOURCE_REVIEW_ONLY"?"LEXICAL_EVIDENCE_ONLY":report.reviews.length?"SOURCE_OR_RELEASE_GAP":"DISCOVERY_OR_ACQUISITION_GAP";
 return {code:reason,severity:critical?"CRITICAL":reason==="LEXICAL_EVIDENCE_ONLY"?"OBSERVATION":"GAP",observed:report.reviews.map(r=>({repo:r.repo??null,status:r.status,reason:r.reason})),alternatives:critical?["fixture/source identity mismatch","adapter locator or parsing defect"]:reason==="LEXICAL_EVIDENCE_ONLY"?["lexical anchors may not imply actual behavior"]:["required evidence missing","transport or discovery coverage gap","candidate release mismatch"],candidate:"Review exact receipts, preserve UNKNOWN, qualify changes separately.",policy_change:"NONE",promotion:PROMOTION,human_approval:APPROVAL};
}
function genesisOK(p){
 return keys(p,"schema,scope,ledger_id,engine,session_cap,transport,promotion,human_approval")&&p.schema===SCHEMA&&p.scope==="OPEN_PACKAGE_FIXTURE_ONLY"&&typeof p.ledger_id==="string"&&/^[a-f0-9-]{36}$/.test(p.ledger_id)&&p.engine===ENGINE&&Number.isInteger(p.session_cap)&&p.session_cap>=CAP&&p.session_cap<=MAX_SESSION_CALLS&&p.transport==="OFFLINE_FIXTURE_BYTES_ONLY"&&p.promotion===PROMOTION&&p.human_approval===APPROVAL;
}
async function initResearch(path,limit=MAX_SESSION_CALLS){
 if(!Number.isInteger(limit)||limit<CAP||limit>MAX_SESSION_CALLS)throw Error("invalid fixture session cap");
 return createLedger(path,{schema:SCHEMA,scope:"OPEN_PACKAGE_FIXTURE_ONLY",ledger_id:randomUUID(),engine:ENGINE,session_cap:limit,transport:"OFFLINE_FIXTURE_BYTES_ONLY",promotion:PROMOTION,human_approval:APPROVAL});
}
function startOK(s,p){
 if(!keys(p,"run_id,task,route,target,fixture_manifest,cap")||!id(p.run_id)||s.ids.has(p.run_id)||!taskOK(p.task)||!routes.includes(p.route)||p.target!==target(p.task,p.route)||s.targets.has(p.target)||p.cap!==CAP||s.remaining<CAP||!Array.isArray(p.fixture_manifest)||p.fixture_manifest.length>MAX_FIXTURE_URLS||p.fixture_manifest.some(x=>!keys(x,"url,receipt_digest")||!urlOK(x.url)||!hex(x.receipt_digest))||new Set(p.fixture_manifest.map(x=>x.url)).size!==p.fixture_manifest.length)throw Error("invalid or repeated research start");
}
function reasonFor(q,url){
 if(!urlOK(url))return "UNAPPROVED_URL";
 if(q.calls.some(x=>x.url===url&&x.kind==="RESERVED"))return "DUPLICATE_URL";
 if(q.reserved>=CAP)return "TASK_CAP";
 return null;
}
async function replayRun(q,reported){
 let i=0;
 const report=await runOpen(q.task,q.route,async url=>{
  const row=q.calls[i++];
  if(!row||row.url!==url)throw Error("REPLAY_SEQUENCE_MISMATCH");
  if(row.kind==="DENIED")throw Error(row.reason);
  return fromReceipt(row.receipt);
 },{deadline:Number.MAX_SAFE_INTEGER});
 assertReport(report,q.task,q.route);
 if(i!==q.calls.length||!same(semanticReport(report),reported))throw Error("research report differs from byte receipt replay");
 return report;
}
async function replay(events){
 if(!events.length||events[0].type!=="GENESIS"||!genesisOK(events[0].payload))throw Error("wrong research journal genesis");
 const limit=events[0].payload.session_cap;
 const s={limit,remaining:limit,spent:0,ids:new Set(),targets:new Set(),pending:null,halted:false,sealed:false,completed:0,channels:{github:{calls:0,completed:0,unknown:0,source_only:0,critical:0},npm:{calls:0,completed:0,unknown:0,source_only:0,critical:0}},feedback:[]};
 for(const e of events.slice(1)){
  const p=e.payload,q=s.pending;
  if(s.sealed)throw Error("event after research quarantine");
  if(e.type==="RESEARCH_START"){
   if(q||s.halted)throw Error("research ledger blocked");
   startOK(s,p);s.ids.add(p.run_id);s.targets.add(p.target);s.pending={...p,calls:[],reserved:0};
  }else if(e.type==="RESEARCH_RESERVED"){
   if(!q||!keys(p,"run_id,ordinal,url")||p.run_id!==q.run_id||p.ordinal!==q.calls.length+1||q.calls.length>=CAP||q.calls.some(x=>x.kind==="RESERVED"&&!x.receipt)||reasonFor(q,p.url)||s.remaining<1)throw Error("invalid research reservation");
   q.calls.push({...p,kind:"RESERVED",receipt:null});q.reserved++;s.spent++;s.remaining--;s.channels[q.route].calls++;
  }else if(e.type==="RESEARCH_RESPONSE"){
   const last=q?.calls.at(-1);
   if(!last||last.kind!=="RESERVED"||last.receipt!==null||!keys(p,"run_id,ordinal,receipt")||p.run_id!==q.run_id||p.ordinal!==last.ordinal||!receiptOK(p.receipt))throw Error("unbound research response");
   const pinned=q.fixture_manifest.find(x=>x.url===last.url);
   if(pinned?digest(p.receipt)!==pinned.receipt_digest:!same(p.receipt,{status:"UNKNOWN",reason:"FIXTURE_MISSING"}))throw Error("fixture response differs from frozen manifest");
   last.receipt=p.receipt;
  }else if(e.type==="RESEARCH_DENIED"){
   if(!q||!keys(p,"run_id,ordinal,url,reason")||p.run_id!==q.run_id||p.ordinal!==q.calls.length+1||q.calls.length>=CAP||q.calls.some(x=>x.kind==="RESERVED"&&!x.receipt)||reasonFor(q,p.url)!==p.reason||p.reason===null)throw Error("invalid research denial");
   q.calls.push({...p,kind:"DENIED"});
  }else if(e.type==="RESEARCH_FINISH"){
   if(!q||!keys(p,"run_id,report,feedback,charged,denied")||p.run_id!==q.run_id||q.calls.some(x=>x.kind==="RESERVED"&&!x.receipt)||p.charged!==q.reserved||p.denied!==q.calls.length-q.reserved)throw Error("invalid research finish");
   const report=await replayRun(q,p.report),f=feedbackFor(report,q.calls.filter(x=>x.kind==="DENIED"));
   if(!same(f,p.feedback))throw Error("research feedback mismatch");
   s.feedback.push(f);s.completed++;s.channels[q.route].completed++;
   if(f.severity==="CRITICAL"){s.halted=true;s.channels[q.route].critical++;}
   else if(report.status==="SOURCE_REVIEW_ONLY")s.channels[q.route].source_only++;
   else s.channels[q.route].unknown++;
   s.pending=null;
  }else if(e.type==="RESEARCH_SEALED"){
   if(!q||!keys(p,"expected_head,charged,unresolved")||p.expected_head!==e.prev||p.charged!==q.reserved||p.unresolved!==q.calls.filter(x=>x.kind==="RESERVED"&&!x.receipt).length)throw Error("invalid research quarantine");
   s.sealed=true;s.halted=true;
  }else throw Error("unexpected research event");
 }
 return s;
}
async function checked(path,head){
 if(!hex(head))throw Error("external expected head required");
 const j=await readJournal(path);if(j.head!==head)throw Error("expected head mismatch");
 return {j,s:await replay(j.events)};
}
async function auditResearch(path,head){
 const {j,s}=await checked(path,head);
 return {head:j.head,events:j.events.length,locked:j.locked,scope:"OFFLINE_FIXTURE_ONLY",spent:s.spent,remaining:s.remaining,cap:s.limit,completed:s.completed,channels:s.channels,halted:s.halted,sealed:s.sealed,pending:s.pending?{run_id:s.pending.run_id,charged:s.pending.reserved,unresolved:s.pending.calls.filter(x=>x.kind==="RESERVED"&&!x.receipt).length}:null,feedback:s.feedback,semantic_credit:"NOT_MEASURED",promotion:PROMOTION,human_approval:APPROVAL};
}
async function runResearchFixture(path,expected,t,route,runId,fixture){
 if(!taskOK(t)||!routes.includes(route)||!id(runId))throw Error("invalid frozen research task");
 t=structuredClone(t);const data=freezeFixture(fixture);
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(s.halted||s.pending||s.sealed)throw Error("research ledger blocked");
  if(s.ids.has(runId))throw Error("duplicate research run ID");
  const key=target(t,route);
  if(s.targets.has(key)||s.remaining<CAP)return {head:j.head,decision:s.targets.has(key)?"HOLD_REPEAT":"HOLD_SESSION_BUDGET",charged:0,promotion:PROMOTION};
  const p={run_id:runId,task:t,route,target:key,fixture_manifest:[...data].map(([url,r])=>({url,receipt_digest:digest(r)})).sort((a,b)=>a.url<b.url?-1:a.url>b.url?1:0),cap:CAP};
  startOK(s,p);await append(j,"RESEARCH_START",p);
  const q={...p,calls:[],reserved:0};let fatal=false;
  const report=await runOpen(t,route,async url=>{
   if(fatal)throw Error("PERSISTENCE_FAILURE");
   const ordinal=q.calls.length+1,reason=reasonFor(q,url);
   if(reason){
    const x={run_id:runId,ordinal,url,reason};
    try{await append(j,"RESEARCH_DENIED",x);}catch{fatal=true;throw Error("PERSISTENCE_FAILURE");}
    q.calls.push({...x,kind:"DENIED"});throw Error(reason);
   }
   const reserve={run_id:runId,ordinal,url};
   try{await append(j,"RESEARCH_RESERVED",reserve);}catch{fatal=true;throw Error("PERSISTENCE_FAILURE");}
   const row={...reserve,kind:"RESERVED",receipt:null};q.calls.push(row);q.reserved++;
   const receipt=data.get(url)??{status:"UNKNOWN",reason:"FIXTURE_MISSING"};
   try{await append(j,"RESEARCH_RESPONSE",{run_id:runId,ordinal,receipt});}catch{fatal=true;throw Error("PERSISTENCE_FAILURE");}
   row.receipt=receipt;
   return fromReceipt(receipt);
  },{deadline:Number.MAX_SAFE_INTEGER});
  if(fatal)throw Error("research journal persistence failure; incomplete run retained");
  assertReport(report,t,route);
  const normalized=semanticReport(report),feedback=feedbackFor(report,q.calls.filter(x=>x.kind==="DENIED"));
  await replayRun(q,normalized);
  await append(j,"RESEARCH_FINISH",{run_id:runId,report:normalized,feedback,charged:q.reserved,denied:q.calls.length-q.reserved});
  return {head:j.head,decision:report.status,report:normalized,feedback,charged:q.reserved,denied:q.calls.length-q.reserved,external_requests:0,promotion:PROMOTION,human_approval:APPROVAL};
 });
}
async function quarantineResearch(path,expected){
 const seal=async j=>{
  if(!hex(expected)||j.head!==expected)throw Error("expected head mismatch");
  const s=await replay(j.events),q=s.pending;if(!q||s.sealed)throw Error("no incomplete research run");
  await append(j,"RESEARCH_SEALED",{expected_head:j.head,charged:q.reserved,unresolved:q.calls.filter(x=>x.kind==="RESERVED"&&!x.receipt).length});
  return {head:j.head,sealed:true,charged:q.reserved};
 };
 const peek=await readJournal(path);
 if(peek.locked)return staleSeal(path,expected,seal);
 return withLock(path,async dir=>seal(await readJournal(dir)));
}
export {ENGINE,CAP,taskOK,urlOK,sourceReceipt,initResearch,auditResearch,runResearchFixture,quarantineResearch};
