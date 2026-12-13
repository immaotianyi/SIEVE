// Adapter qualification only: fixture/loopback and two frozen public connectivity probes; no business egress, package execution, or adoption.
import { randomUUID, createHash } from "node:crypto";
import { performance } from "node:perf_hooks";
import { PROBE_KEYWORD,PROBE_URLS,FAILURE_REASONS,loopbackRequest,publicProbeRequest } from "./research-transport.mjs";
import { runOpen } from "../sieve_live/general_research_r13_v2.mjs";
import { gitBlob } from "../sieve_live/connector_review.mjs";
import { createLedger,readJournal,append,withLock,staleSeal,canon,same,digest,keys,hex,MAX_SESSION_CALLS } from "./journal.mjs";

const ENGINE="r13v2:8a34853a49977e1b1e0d19fc0a229ac9736e3f67:29d85f354915fb997e3ad546f0bb68f02b459e51";
const CAP=15,MAX_BYTES=16384,MAX_FIXTURE_URLS=40;
const PROMOTION="NONE",APPROVAL="NOT_GIVEN",SCHEMA="SIEVE-RESEARCH-FIXTURE-JOURNAL-1";
const routes=["github","npm"], sha=b=>createHash("sha256").update(b).digest("hex");
const NETWORK_SCHEMA="SIEVE-RESEARCH-NETWORK-JOURNAL-1";
const loopback="LOOPBACK_ONLY",publicProbe="FIXED_PUBLIC_CONNECTIVITY_ONLY";
const probeTask=()=>({id:"OPS008-PROBE",context:"open-package-research",domain:"non-business-connectivity-probe",request:"Verify transport connectivity only; no candidate selection.",keywords:PROBE_KEYWORD,evidence_groups:[["connectivity probe"]]});
const publicTaskOK=t=>same(t,probeTask());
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
function networkReceiptOK(r){
 if(!r||typeof r!=="object"||typeof r.request_started!=="boolean")return false;
 if(r.status==="UNKNOWN"){
  return keys(r,"status,reason,http,request_started")&&FAILURE_REASONS.includes(r.reason)&&(r.http===null||Number.isInteger(r.http)&&r.http>=100&&r.http<=599)&&
   (r.request_started?r.reason!=="DEADLINE_BEFORE_DISPATCH":r.http===null&&["DEADLINE_BEFORE_DISPATCH","NETWORK_ERROR"].includes(r.reason));
 }
 const {request_started,...base}=r;
 return request_started===true&&base.status==="FETCHED"&&receiptOK(base);
}
function fromReceipt(r,network=false){
 if(!(network?networkReceiptOK(r):receiptOK(r)))throw Error("invalid replay receipt");
 if(r.status==="UNKNOWN"){const e=Error(r.reason);if(network)e.http=r.http;throw e;}
 return {http:r.http,bytes:Buffer.from(r.base64,"base64")};
}
function networkReceipt(r){
 const out=r.status==="FETCHED"?{...sourceReceipt(r.bytes),request_started:r.request_started}:r;
 if(!networkReceiptOK(out))throw Error("invalid network response");
 return out;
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
function networkGenesisOK(p){
 if(!keys(p,"schema,scope,ledger_id,engine,session_cap,transport,port,request_timeout_ms,run_timeout_ms,promotion,human_approval")||p.schema!==NETWORK_SCHEMA||p.scope!=="NETWORK_INFRA_ONLY"||typeof p.ledger_id!=="string"||!/^[a-f0-9-]{36}$/.test(p.ledger_id)||p.engine!==ENGINE||!Number.isInteger(p.session_cap)||p.session_cap<CAP||p.session_cap>MAX_SESSION_CALLS||p.promotion!==PROMOTION||p.human_approval!==APPROVAL)return false;
 if(p.transport===publicProbe)return p.port===null&&p.session_cap===30&&p.request_timeout_ms===6000&&p.run_timeout_ms===7000;
 return p.transport===loopback&&Number.isInteger(p.port)&&p.port>=1024&&p.port<=65535&&Number.isInteger(p.request_timeout_ms)&&p.request_timeout_ms>=20&&p.request_timeout_ms<=2000&&Number.isInteger(p.run_timeout_ms)&&p.run_timeout_ms>=p.request_timeout_ms&&p.run_timeout_ms<=30000;
}
async function initNetwork(path,transport,port,limit,timeout,runTimeout){
 const p={schema:NETWORK_SCHEMA,scope:"NETWORK_INFRA_ONLY",ledger_id:randomUUID(),engine:ENGINE,session_cap:limit,transport,port,request_timeout_ms:timeout,run_timeout_ms:runTimeout,promotion:PROMOTION,human_approval:APPROVAL};
 if(!networkGenesisOK(p))throw Error("invalid network infrastructure genesis");
 return createLedger(path,p);
}
const initLoopbackResearch=(path,port,limit=40,timeout=500,runTimeout=5000)=>initNetwork(path,loopback,port,limit,timeout,runTimeout);
const initPublicProbe=path=>initNetwork(path,publicProbe,null,30,6000,7000);
function allowlistOK(x){return Array.isArray(x)&&x.length>=1&&x.length<=MAX_FIXTURE_URLS&&x.every(urlOK)&&new Set(x).size===x.length;}

function startOK(s,p){
 if(!keys(p,s.network?"run_id,task,route,target,allowed_urls,cap":"run_id,task,route,target,fixture_manifest,cap")||!id(p.run_id)||s.ids.has(p.run_id)||!taskOK(p.task)||!routes.includes(p.route)||p.target!==target(p.task,p.route)||s.targets.has(p.target)||p.cap!==CAP||s.remaining<CAP)throw Error("invalid or repeated research start");
 if(s.network){
  if(!allowlistOK(p.allowed_urls)||s.genesis.transport===publicProbe&&(!publicTaskOK(p.task)||!same(p.allowed_urls,[PROBE_URLS[p.route]])))throw Error("invalid frozen egress");
 }else if(!Array.isArray(p.fixture_manifest)||p.fixture_manifest.length>MAX_FIXTURE_URLS||p.fixture_manifest.some(x=>!keys(x,"url,receipt_digest")||!urlOK(x.url)||!hex(x.receipt_digest))||new Set(p.fixture_manifest.map(x=>x.url)).size!==p.fixture_manifest.length)throw Error("invalid fixture manifest");
}
function reasonFor(q,url){
 if(!urlOK(url))return "UNAPPROVED_URL";
 if(q.network&&q.calls.some(x=>x.kind==="DENIED"||x.receipt?.status==="UNKNOWN"))return "NETWORK_STOPPED";
 if(q.network&&!q.allowed_urls.includes(url))return "OUTSIDE_FROZEN_EGRESS";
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
  return fromReceipt(row.receipt,q.network);
 },{deadline:Number.MAX_SAFE_INTEGER});
 assertReport(report,q.task,q.route);
 if(i!==q.calls.length||!same(semanticReport(report),reported))throw Error("research report differs from byte receipt replay");
 return report;
}
async function replay(events){
 if(!events.length||events[0].type!=="GENESIS")throw Error("wrong research journal genesis");
 const genesis=events[0].payload,network=networkGenesisOK(genesis);
 if(!network&&!genesisOK(genesis))throw Error("wrong research journal genesis");
 const limit=genesis.session_cap;
 const s={genesis,network,limit,remaining:limit,spent:0,request_starts:0,network_failures:0,ids:new Set(),targets:new Set(),pending:null,halted:false,sealed:false,completed:0,channels:{github:{calls:0,completed:0,unknown:0,source_only:0,critical:0},npm:{calls:0,completed:0,unknown:0,source_only:0,critical:0}},feedback:[]};
 for(const e of events.slice(1)){
  const p=e.payload,q=s.pending;
  if(s.sealed)throw Error("event after research quarantine");
  if(e.type==="RESEARCH_START"){
   if(q||s.halted)throw Error("research ledger blocked");
   startOK(s,p);s.ids.add(p.run_id);s.targets.add(p.target);s.pending={...p,calls:[],reserved:0,network:s.network};
  }else if(e.type==="RESEARCH_RESERVED"){
   if(!q||!keys(p,"run_id,ordinal,url")||p.run_id!==q.run_id||p.ordinal!==q.calls.length+1||q.calls.length>=CAP||q.calls.some(x=>x.kind==="RESERVED"&&!x.receipt)||reasonFor(q,p.url)||s.remaining<1)throw Error("invalid research reservation");
   q.calls.push({...p,kind:"RESERVED",receipt:null});q.reserved++;s.spent++;s.remaining--;s.channels[q.route].calls++;
  }else if(e.type==="RESEARCH_RESPONSE"){
   const last=q?.calls.at(-1);
   if(!last||last.kind!=="RESERVED"||last.receipt!==null||!keys(p,"run_id,ordinal,receipt")||p.run_id!==q.run_id||p.ordinal!==last.ordinal||!(s.network?networkReceiptOK(p.receipt):receiptOK(p.receipt)))throw Error("unbound research response");
   if(s.network){
    if(p.receipt.request_started)s.request_starts++;
    if(p.receipt.status==="UNKNOWN")s.network_failures++;
   }else{
    const pinned=q.fixture_manifest.find(x=>x.url===last.url);
    if(pinned?digest(p.receipt)!==pinned.receipt_digest:!same(p.receipt,{status:"UNKNOWN",reason:"FIXTURE_MISSING"}))throw Error("fixture response differs from frozen manifest");
   }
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
 return {head:j.head,events:j.events.length,locked:j.locked,scope:s.network?s.genesis.transport:"OFFLINE_FIXTURE_ONLY",request_starts:s.request_starts,network_failures:s.network_failures,spent:s.spent,remaining:s.remaining,cap:s.limit,completed:s.completed,channels:s.channels,halted:s.halted,sealed:s.sealed,pending:s.pending?{run_id:s.pending.run_id,charged:s.pending.reserved,unresolved:s.pending.calls.filter(x=>x.kind==="RESERVED"&&!x.receipt).length}:null,feedback:s.feedback,semantic_credit:"NOT_MEASURED",promotion:PROMOTION,human_approval:APPROVAL};
}
async function runResearchFixture(path,expected,t,route,runId,fixture){
 return runResearch(path,expected,t,route,runId,"OFFLINE_FIXTURE_BYTES_ONLY",freezeFixture(fixture));
}
async function runResearchLoopback(path,expected,t,route,runId,allowedUrls){
 if(!allowlistOK(allowedUrls))throw Error("invalid loopback egress");
 return runResearch(path,expected,t,route,runId,loopback,[...allowedUrls].sort());
}
async function runResearchPublicProbe(path,expected,route){
 if(!routes.includes(route))throw Error("invalid probe route");
 return runResearch(path,expected,probeTask(),route,"PROBE-"+route,publicProbe,[PROBE_URLS[route]]);
}
async function runResearch(path,expected,t,route,runId,mode,data){
 if(!taskOK(t)||!routes.includes(route)||!id(runId))throw Error("invalid frozen research task");
 t=structuredClone(t);
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(s.genesis.transport!==mode)throw Error("research transport scope mismatch");
  if(s.halted||s.pending||s.sealed)throw Error("research ledger blocked");
  if(s.ids.has(runId))throw Error("duplicate research run ID");
  const key=target(t,route);
  if(s.targets.has(key)||s.remaining<CAP)return {head:j.head,decision:s.targets.has(key)?"HOLD_REPEAT":"HOLD_SESSION_BUDGET",charged:0,promotion:PROMOTION};
  const p={run_id:runId,task:t,route,target:key,...(s.network?{allowed_urls:data}:{fixture_manifest:[...data].map(([url,r])=>({url,receipt_digest:digest(r)})).sort((a,b)=>a.url<b.url?-1:a.url>b.url?1:0)}),cap:CAP};
  startOK(s,p);await append(j,"RESEARCH_START",p);
  const q={...p,calls:[],reserved:0,network:s.network};let fatal=false;
  const deadline=s.network?performance.now()+s.genesis.run_timeout_ms:0;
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
   let receipt;
   try{
    receipt=s.network?networkReceipt(await (mode===loopback?loopbackRequest(s.genesis.port,url,deadline,s.genesis.request_timeout_ms):publicProbeRequest(route,url,deadline,s.genesis.request_timeout_ms))):(data.get(url)??{status:"UNKNOWN",reason:"FIXTURE_MISSING"});
    await append(j,"RESEARCH_RESPONSE",{run_id:runId,ordinal,receipt});
   }catch{fatal=true;throw Error("PERSISTENCE_FAILURE");}
   row.receipt=receipt;
   return fromReceipt(receipt,s.network);
  },{deadline:Number.MAX_SAFE_INTEGER});
  if(fatal)throw Error("research journal persistence failure; incomplete run retained");
  assertReport(report,t,route);
  const normalized=semanticReport(report),feedback=feedbackFor(report,q.calls.filter(x=>x.kind==="DENIED"));
  await replayRun(q,normalized);
  await append(j,"RESEARCH_FINISH",{run_id:runId,report:normalized,feedback,charged:q.reserved,denied:q.calls.length-q.reserved});
  const starts=q.calls.filter(x=>x.receipt?.request_started===true).length;
  return {head:j.head,decision:report.status,report:normalized,feedback,charged:q.reserved,denied:q.calls.length-q.reserved,external_requests:mode===publicProbe?starts:0,network_request_starts:starts,transport_scope:mode,promotion:PROMOTION,human_approval:APPROVAL};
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
export {ENGINE,CAP,taskOK,urlOK,sourceReceipt,initResearch,initLoopbackResearch,initPublicProbe,auditResearch,runResearchFixture,runResearchLoopback,runResearchPublicProbe,quarantineResearch,replay as replayResearchEvents,target as researchTarget};
