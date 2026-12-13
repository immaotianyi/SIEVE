// Governed opt-in operator path only. Historical library calls are not a security sandbox.
import { readFile } from "node:fs/promises";
import { OFFICIAL, runDefault, nativeTransport } from "../sieve_live/runtime_default_r12.mjs";
import { ENGINE, loadExperience, newTask, declaration, runTransfer } from "./transfer.mjs";
import { capture, prepare } from "./feedback.mjs";
import { init, readJournal, append, withLock, staleSeal, same, digest, hex, keys } from "./journal.mjs";
import { gitBlob } from "../sieve_live/connector_review.mjs";

const EVIDENCE=Object.freeze({feedback:"211a7c50d71a72091487bc5ea1191f31ec8886b9",recovery:"06798ea4c1a095380c3c5fa88a470bfae31cc83a",repo:"nodejs/node",commit:"4e0f2773ff9465148a654dd0a2c1668104c20fec",path:"doc/api/globals.md",blob:"65cdfa78fb49c43c65e315d5b6996ed0c9b0a4ad"});
const GENESIS={schema:"SIEVE-OPS-JOURNAL-1",scope:"R12_INFRA_PILOT",policy:"BASELINE_ONLY",promotion:"NONE",human_approval:"NOT_GIVEN"};
const cap=mode=>mode==="transfer"?1:3;
const idOK=x=>typeof x==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(x);
function taskOK(t){
 return keys(t,"id,split,context,doc_hint,allowed_apis")&&idOK(t.id)&&t.split==="evaluation"&&t.context==="known-official-runtime-document"&&(t.doc_hint===null||typeof t.doc_hint==="string"&&/^doc\/api\/[a-z0-9_-]+\.md$/.test(t.doc_hint))&&Array.isArray(t.allowed_apis)&&t.allowed_apis.length===1&&typeof t.allowed_apis[0]==="string"&&/^[A-Za-z][A-Za-z0-9_.]{0,63}$/.test(t.allowed_apis[0]);
}
function metaOK(m){return keys(m,"run_id,revision,engine")&&idOK(m.run_id)&&typeof m.revision==="string"&&/^[a-f0-9]{40}$/.test(m.revision)&&m.engine===ENGINE;}
function requestOK(t,mode,kind,a){
 if(kind==="pinned_doc")return keys(a,"repo,commit,path")&&a.repo===OFFICIAL.repo&&a.commit===OFFICIAL.commit&&(mode==="transfer"?a.path===EVIDENCE.path:Object.hasOwn(OFFICIAL.docs,a.path));
 return mode==="default"&&kind==="search_code"&&keys(a,"query,per_page")&&a.per_page===8&&a.query==="repo:"+OFFICIAL.repo+" path:doc/api "+'"'+t.allowed_apis[0]+'"';
}
function preflight(s,t,m,mode){
 if(!taskOK(t)||!metaOK(m)||!["default","transfer"].includes(mode))throw Error("invalid frozen task/engine/mode");
 if(s.sealed||s.pending||s.halted)throw Error("ledger sealed, interrupted or critical; acquisition blocked");
 if(s.ids.has(m.run_id))throw Error("duplicate run ID");
 if(mode==="transfer"&&(!s.enabled||t.doc_hint!==EVIDENCE.path||t.allowed_apis[0]==="AbortSignal.timeout"))throw Error("transfer disabled or outside scope");
 const p=prepare(t,s.history,m);
 if(p.decision!=="RUN_BOUNDED")return {...p,external_calls_allowed:0};
 return {...p,external_calls_allowed:cap(mode)};
}
const unknown=()=>({source_binding:"UNKNOWN",declared_interface:"UNKNOWN",capability:"UNKNOWN",licence:"UNKNOWN",security:"UNKNOWN",integration:"UNKNOWN"});
function effectiveReport(raw,t,mode,requests){
 if(!raw||raw.id!==t.id||raw.split!==t.split||raw.context!==t.context||raw.human_approval!=="NOT_GIVEN"||raw.adoption!=="BLOCKED"||typeof raw.integrity_failure!=="boolean"||!Array.isArray(raw.trace)||raw.attempts!==raw.trace.length||raw.trace.length>3||raw.trace.length<requests.length)throw Error("malformed or unauthorized engine result");
 if(!raw.claims||!["capability","licence","security","integration"].every(k=>raw.claims[k]==="UNKNOWN"))throw Error("unexpected semantic claim");
 for(let i=0;i<requests.length;i++){
  const q=requests[i],x=raw.trace[i];if(!x||x.ordinal!==i+1||x.kind!==q.kind||!same(x.args,q.args)||x.status!==q.status)throw Error("engine trace not bound to reserved acquisition");
 }
 const denied=raw.trace.slice(requests.length);
 if(denied.length&&!(mode==="transfer"&&requests.length===1&&denied.length===1&&denied[0].ordinal===2&&denied[0].kind==="search_code"&&denied[0].status==="UNKNOWN"))throw Error("unaccounted logical attempt");
 const s=raw.selected?.source;
 if(!raw.selected){
  if(raw.decision!=="HOLD_UNKNOWN"||raw.claims.source_binding!=="UNKNOWN"||raw.claims.declared_interface!=="UNKNOWN")throw Error("unbound result asserted truth");
  return raw;
 }
 if(raw.integrity_failure||raw.decision!=="PENDING_INDEPENDENT_BEHAVIOR"||raw.claims.source_binding!=="VERIFIED"||raw.claims.declared_interface!=="VERIFIED")throw Error("selected source has inconsistent gates");
 const pin=mode==="transfer"?{sha:EVIDENCE.blob,size:28370}:OFFICIAL.docs[s?.path];
 const proof=raw.trace.find(x=>x.kind==="pinned_doc"&&x.status==="FETCHED"&&x.args.path===s?.path)?.proof;
 const exact=raw.selected.api===t.allowed_apis[0]&&s?.repo===OFFICIAL.repo&&s?.repo_id===OFFICIAL.repo_id&&s?.commit===OFFICIAL.commit&&!!pin&&s?.blob_sha===pin.sha&&proof?.blob_sha===pin.sha&&proof?.size===pin.size&&proof.anchors?.some(a=>a.symbol===raw.selected.api&&a.line===s.line&&a.heading===s.heading)&&declaration(s.heading,raw.selected.api);
 return exact?raw:{...raw,selected:null,claims:unknown(),decision:"HOLD_UNKNOWN",reason:"STRICT_DECLARATION_OR_BINDING_NOT_VERIFIED"};
}
function replay(events){
 const s={enabled:false,sealed:false,halted:false,pending:null,history:[],ids:new Set(),spent:0,uncertain:0};
 if(!events.length||events[0].type!=="GENESIS"||!same(events[0].payload,GENESIS))throw Error("invalid genesis");
 for(const e of events.slice(1)){
  const p=e.payload;
  if(s.sealed)throw Error("event after quarantine");
  if(e.type==="POLICY"){
   if(s.pending||!keys(p,"mode,evidence,expected_head,promotion,human_approval")||p.expected_head!==e.prev||p.promotion!=="NONE"||p.human_approval!=="NOT_GIVEN"||!["BASELINE_ONLY","TRANSFER_OPT_IN"].includes(p.mode))throw Error("invalid policy event");
   if(p.mode==="TRANSFER_OPT_IN"){if(s.halted||s.enabled||!same(p.evidence,EVIDENCE))throw Error("unqualified or duplicate enable");s.enabled=true;}
   else{if(!s.enabled||p.evidence!==null)throw Error("invalid disable");s.enabled=false;}
  }else if(e.type==="RUN_START"){
   if(!keys(p,"task,meta,mode,external_cap,preflight")||p.external_cap!==cap(p.mode))throw Error("invalid start");
   const q=preflight(s,p.task,p.meta,p.mode);
   if(q.decision!=="RUN_BOUNDED"||!same(p.preflight,q))throw Error("start not authorized by replay");
   s.ids.add(p.meta.run_id);s.pending={...p,requests:[]};
  }else if(e.type==="REQUEST_RESERVED"){
   const q=s.pending;
   if(!q||!keys(p,"run_id,ordinal,kind,args")||p.run_id!==q.meta.run_id||p.ordinal!==q.requests.length+1||p.ordinal>q.external_cap||q.requests.some(x=>x.status===null||x.kind===p.kind&&same(x.args,p.args))||!requestOK(q.task,q.mode,p.kind,p.args))throw Error("invalid or duplicate reservation");
   q.requests.push({...p,status:null});s.spent++;
  }else if(e.type==="REQUEST_RESULT"){
   const q=s.pending,last=q?.requests.at(-1);
   if(!last||!keys(p,"run_id,ordinal,status")||p.run_id!==q.meta.run_id||p.ordinal!==last.ordinal||last.status!==null||!["FETCHED","UNKNOWN"].includes(p.status))throw Error("unbound request result");
   last.status=p.status;
  }else if(e.type==="RUN_FINISH"){
   const q=s.pending;
   if(!q||q.requests.some(x=>x.status===null)||!keys(p,"run_id,raw,feedback,actual_external_calls,denied_before_transport")||p.run_id!==q.meta.run_id||p.actual_external_calls!==q.requests.length||p.denied_before_transport!==p.raw.trace.length-q.requests.length)throw Error("invalid finish accounting");
   const effective=effectiveReport(p.raw,q.task,q.mode,q.requests);
   const f=capture(q.task,effective,q.meta);
   if(!same(f,p.feedback))throw Error("feedback not bound to task, report and engine");
   s.history.push(f);
   if(f.diagnosis.severity==="CRITICAL")s.halted=true;
   s.pending=null;
  }else if(e.type==="SEALED"){
   if(!keys(p,"expected_head,reason,uncertain_reservations")||p.expected_head!==e.prev||p.reason!=="INTERRUPTED_NO_RESUME"||p.uncertain_reservations!==(s.pending?.requests.length??0))throw Error("invalid seal");
   s.uncertain=p.uncertain_reservations;s.sealed=true;s.halted=true;
  }else throw Error("unknown journal event");
 }
 return s;
}
async function audit(path,expected){
 const j=await readJournal(path);if(expected!==undefined&&(!hex(expected)||j.head!==expected))throw Error("expected head mismatch");
 const s=replay(j.events);
 return {head:j.head,event_count:j.events.length,locked:j.locked,recovery_locked:j.recovery_locked,policy:s.enabled?"TRANSFER_OPT_IN":"BASELINE_ONLY",sealed:s.sealed,halted:s.halted,pending:s.pending?{run_id:s.pending.meta.run_id,reservations:s.pending.requests}:null,charged_reservations:s.spent,uncertain_reservations:s.uncertain,unresolved_dispatch_reservations:s.pending?.requests.filter(x=>x.status===null).length??0,feedback_count:s.history.length,promotion:"NONE",human_approval:"NOT_GIVEN"};
}
async function checked(path,expected){
 if(!hex(expected))throw Error("external expected head required");
 const j=await readJournal(path);if(j.head!==expected)throw Error("expected head mismatch");
 return {j,s:replay(j.events)};
}
async function push(j,type,payload){
 // Validate next state before publication; no silently discarded malformed event.
 const frozen=structuredClone(payload);
 replay([...j.events,{type,payload:frozen,prev:j.head}]);
 await append(j,type,frozen);
}
async function experience(){
 const f=await readFile(new URL("./pilot-results.json",import.meta.url)),r=await readFile(new URL("./locator-challenger-results.json",import.meta.url));
 const p=loadExperience(f,r);
 if(p.repo!==EVIDENCE.repo||p.commit!==EVIDENCE.commit||p.path!==EVIDENCE.path||p.blob!==EVIDENCE.blob)throw Error("unexpected experience");
 return {f,r,p};
}
async function configure(path,expected,mode){
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(s.sealed||s.pending)throw Error("cannot configure interrupted or sealed ledger");
  if(mode==="TRANSFER_OPT_IN")await experience();
  await push(j,"POLICY",{mode,evidence:mode==="TRANSFER_OPT_IN"?EVIDENCE:null,expected_head:j.head,promotion:"NONE",human_approval:"NOT_GIVEN"});
  return {head:j.head,policy:mode,promotion:"NONE",human_approval:"NOT_GIVEN"};
 });
}
async function nativeTransfer(kind,a){
 if(kind!=="pinned_doc"||!requestOK({},"transfer",kind,a))throw Error("unapproved transfer source");
 const r=await fetch("https://raw.githubusercontent.com/"+a.repo+"/"+a.commit+"/"+a.path,{redirect:"error",signal:AbortSignal.timeout(20000),headers:{"User-Agent":"SIEVE-guarded-pilot"}});
 if(!r.ok||!r.body)throw Error("transport failed");
 const reader=r.body.getReader(),parts=[];let n=0;
 while(true){const b=await reader.read();if(b.done)break;n+=b.value.length;if(n>400000){await reader.cancel();throw Error("response cap");}parts.push(Buffer.from(b.value));}
 const raw=Buffer.concat(parts);return {sha:gitBlob(new Uint8Array(raw)),content:raw.toString("base64")};
}
async function runJournaled(path,expected,t,m,mode,transport){
 if(!taskOK(t)||!metaOK(m))throw Error("invalid frozen task/engine");
 t=structuredClone(t);Object.freeze(t.allowed_apis);Object.freeze(t);m=Object.freeze(structuredClone(m));
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected),p=preflight(s,t,m,mode);
  if(p.decision!=="RUN_BOUNDED")return {head:j.head,preflight:p,feedback:null,actual_external_calls:0,promotion:"NONE"};
  const ex=mode==="transfer"?await experience():null;
  if(ex&&!newTask(t,ex.p))throw Error("outside experience scope");
  await push(j,"RUN_START",{task:t,meta:m,mode,external_cap:cap(mode),preflight:p});
  const requests=[];let fatal=false;
  const live=transport??(mode==="transfer"?nativeTransfer:nativeTransport);
  const bound=async(kind,args)=>{
   if(fatal||requests.length>=cap(mode)||requests.some(q=>q.status===null||q.kind===kind&&same(q.args,args))||!requestOK(t,mode,kind,args)){fatal=true;throw Error("reservation denied");}
   const frozenArgs=Object.freeze(structuredClone(args));
   const q={run_id:m.run_id,ordinal:requests.length+1,kind,args:frozenArgs,status:null};
   try{await push(j,"REQUEST_RESERVED",{run_id:q.run_id,ordinal:q.ordinal,kind,args:frozenArgs});}catch(e){fatal=true;throw Error("reservation persistence failed");}
   requests.push(q);
   let value,error;
   try{value=await live(kind,frozenArgs);q.status="FETCHED";}catch(e){error=true;q.status="UNKNOWN";}
   try{await push(j,"REQUEST_RESULT",{run_id:q.run_id,ordinal:q.ordinal,status:q.status});}catch(e){fatal=true;throw Error("result persistence failed");}
   if(error)throw Error("TRANSPORT_UNKNOWN");
   return value;
  };
  const out=mode==="transfer"?await runTransfer(ex.f,ex.r,t,s.history,m,bound):await runDefault(t,bound);
  if(fatal)throw Error("reservation gate fault; incomplete run retained");
  const raw=mode==="transfer"?out.raw:out;
  const f=capture(t,effectiveReport(raw,t,mode,requests),m);
  await push(j,"RUN_FINISH",{run_id:m.run_id,raw,feedback:f,actual_external_calls:requests.length,denied_before_transport:raw.trace.length-requests.length});
  return {head:j.head,preflight:p,feedback:f,actual_external_calls:requests.length,promotion:"NONE",human_approval:"NOT_GIVEN"};
 });
}
async function quarantine(path,expected){
 const seal=async j=>{
  const s=replay(j.events);
  await push(j,"SEALED",{expected_head:j.head,reason:"INTERRUPTED_NO_RESUME",uncertain_reservations:s.pending?.requests.length??0});
  return {head:j.head,sealed:true,uncertain_reservations:s.pending?.requests.length??0,unresolved_dispatch_reservations:s.pending?.requests.filter(x=>x.status===null).length??0};
 };
 const peek=await readJournal(path);
 if(peek.locked)return staleSeal(path,expected,seal);
 // An ordinary exception releases the writer lock but leaves a pending run.
 // Reacquire exclusively and verify the exact head; never resume or refund it.
 return withLock(path,async dir=>{
  const {j,s}=await checked(dir,expected);
  if(!s.pending||s.sealed)throw Error("no unsealed interrupted run");
  return seal(j);
 });
}
export {init,audit,configure,runJournaled,quarantine,taskOK,replay,effectiveReport,ENGINE};
