// External-agent observation intake only. No external dispatch, review authority or promotion.
import {randomUUID} from "node:crypto";
import {createLedger,readJournal,append,withLock,digest,same,hex} from "../operational/journal.mjs";

const SCHEMA="SIEVE-AGENT-EXCHANGE-1";
const authority=()=>({trust:"UNVERIFIED_AGENT_REPORT",external_calls_by_sieve:0,semantic_credit:"NOT_MEASURED",adoption:"BLOCKED",promotion:"NONE",human_approval:"NOT_GIVEN"});
const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const exact=(x,fields)=>object(x)&&Object.keys(x).length===fields.length&&fields.every(k=>Object.hasOwn(x,k));
const id=x=>typeof x==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(x);
const str=(x,n)=>typeof x==="string"&&x.trim().length>0&&x.length<=n&&!/[\u0000-\u001f\u007f]/.test(x);
const integer=(x,min,max)=>Number.isSafeInteger(x)&&x>=min&&x<=max;
const unique=a=>new Set(a).size===a.length;
const clone=x=>JSON.parse(JSON.stringify(x));
const need=(ok,msg)=>{if(!ok)throw Error(msg)};
const STATES=["SUPPORTED_REPORTED","CONTRADICTED_REPORTED","UNKNOWN"];
const STOPS=["COMPLETED","BUDGET","BLOCKED","FAILED"];
const KINDS=["SEARCH","FETCH","TEST","OTHER"];
const OUTCOMES=["OK","FAILED","UNKNOWN"];
const strengths=["E0","E1","E2","E3","E4","E5","E6"];
const tips={
 CLAIM_UNKNOWN:"Identify the missing claim; obtain independently reviewable evidence or keep UNKNOWN.",
 COUNTEREVIDENCE:"Compare conflicting evidence and source applicability; do not resolve by popularity.",
 ACQUISITION_GAP:"Distinguish unavailable source, tool failure and inadequate query; test alternatives within a new budget.",
 BUDGET_EXCEEDED:"Reconcile the reported action count with the frozen budget; retain the failed run.",
 BUDGET_STOP:"Review cost allocation before a new bounded run; do not reset the existing budget.",
 INCOMPLETE:"Reconcile incomplete work; do not infer success.",
 LOW_STRENGTH:"Separate claims and documents from source, executed behavior and paired validation.",
 NO_COUNTEREVIDENCE_REPORTED:"Check for negative evidence; an empty counterevidence list is not proof of absence.",
 INTERRUPTED:"Inspect actual external actions before any new attempt; count and outcome are unknown."
};
function validateTask(t){
 need(exact(t,["task_id","question","requirements","max_actions","review_note"])&&id(t.task_id)&&str(t.question,2000)&&integer(t.max_actions,1,64)&&
  Array.isArray(t.requirements)&&integer(t.requirements.length,1,24)&&t.requirements.every(r=>exact(r,["id","statement"])&&id(r.id)&&str(r.statement,1000))&&
  unique(t.requirements.map(r=>r.id))&&(t.review_note===null||str(t.review_note,1000)),"invalid task contract");
 return t;
}
function taskKey(t){
 return digest({question:t.question,requirements:[...t.requirements].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)});
}
function evidenceOK(e,actions){
 return exact(e,["locator","strength","action_index"])&&str(e.locator,1500)&&strengths.includes(e.strength)&&
  integer(e.action_index,0,actions.length-1)&&actions[e.action_index].outcome==="OK";
}
function validateResult(t,r){
 need(exact(r,["task_id","actions","claims","stop_reason"])&&r.task_id===t.task_id&&STOPS.includes(r.stop_reason)&&
  Array.isArray(r.actions)&&r.actions.length<=128&&r.actions.every(a=>exact(a,["kind","outcome"])&&KINDS.includes(a.kind)&&OUTCOMES.includes(a.outcome))&&
  Array.isArray(r.claims)&&r.claims.length===t.requirements.length&&unique(r.claims.map(c=>c?.id)),"invalid result or claim denominator");
 const expected=new Set(t.requirements.map(x=>x.id));
 for(const c of r.claims){
  need(exact(c,["id","state","evidence","counterevidence"])&&expected.has(c.id)&&STATES.includes(c.state)&&Array.isArray(c.evidence)&&Array.isArray(c.counterevidence)&&
   c.evidence.length<=8&&c.counterevidence.length<=8&&[...c.evidence,...c.counterevidence].every(e=>evidenceOK(e,r.actions)),"invalid claim or evidence binding");
  need(c.state!=="SUPPORTED_REPORTED"||c.evidence.length>0,"reported support requires evidence");
  need(c.state!=="CONTRADICTED_REPORTED"||c.counterevidence.length>0,"reported contradiction requires counterevidence");
 }
 return r;
}
function diagnose(t,r){
 const codes=[];
 if(r.claims.some(c=>c.state==="UNKNOWN"))codes.push("CLAIM_UNKNOWN");
 if(r.claims.some(c=>c.state==="CONTRADICTED_REPORTED"||c.counterevidence.length>0))codes.push("COUNTEREVIDENCE");
 if(r.actions.some(a=>a.outcome!=="OK"))codes.push("ACQUISITION_GAP");
 if(r.actions.length>t.max_actions)codes.push("BUDGET_EXCEEDED");
 if(r.stop_reason==="BUDGET")codes.push("BUDGET_STOP");
 if(r.stop_reason!=="COMPLETED")codes.push("INCOMPLETE");
 if(r.claims.some(c=>c.state==="SUPPORTED_REPORTED"&&c.evidence.every(e=>["E0","E1"].includes(e.strength))))codes.push("LOW_STRENGTH");
 if(r.claims.every(c=>c.counterevidence.length===0))codes.push("NO_COUNTEREVIDENCE_REPORTED");
 return {codes,reported_actions:r.actions.length,reported_claims:r.claims.length,action_count_verified:false,...authority()};
}
const interrupted=()=>({codes:["INTERRUPTED"],reported_actions:null,reported_claims:null,action_count_verified:false,...authority()});
function replay(events){
 const first=events[0];
 need(first?.type==="GENESIS"&&exact(first.payload,["schema","ledger_id","scope"])&&first.payload.schema===SCHEMA&&
  /^[0-9a-f-]{36}$/.test(first.payload.ledger_id)&&first.payload.scope==="EXTERNAL_AGENT_REPORTS_ONLY","not an agent exchange ledger");
 let pending=null;const used=new Set(),history=[];
 for(const e of events.slice(1)){
  const p=e.payload;
  if(e.type==="AGENT_START"){
   need(!pending&&exact(p,["task","target"])&&!used.has(p.task?.task_id),"invalid or duplicate start");
   validateTask(p.task);need(p.target===taskKey(p.task),"target mismatch");
   need(!history.some(h=>h.target===p.target&&h.feedback.codes.length)||p.task.review_note!==null,"repeat without review note");
   used.add(p.task.task_id);pending=p;
  }else if(e.type==="AGENT_FINISH"||e.type==="AGENT_ABORT"){
   need(pending&&exact(p,e.type==="AGENT_FINISH"?["task_id","result","feedback"]:["task_id","reason","feedback"])&&p.task_id===pending.task.task_id,"missing or wrong pending task");
   let feedback;
   if(e.type==="AGENT_FINISH"){validateResult(pending.task,p.result);feedback=diagnose(pending.task,p.result);}
   else{need(str(p.reason,1000),"invalid abort reason");feedback=interrupted();}
   need(same(feedback,p.feedback),"feedback not derived from record");
   history.push({task_id:p.task_id,target:pending.target,feedback});pending=null;
  }else throw Error("unknown exchange event");
 }
 return {pending,used,history};
}
function summarize(s,target=null){
 const map=new Map();
 for(const h of s.history)if(target===null||h.target===target)for(const code of h.feedback.codes){
  const key=h.target+":"+code;const g=map.get(key)||{target:h.target,code,count:0,task_ids:[],next_check:tips[code],status:"OPEN_UNVERIFIED_HYPOTHESIS"};
  g.count++;g.task_ids.push(h.task_id);map.set(key,g);
 }
 return [...map.values()].sort((a,b)=>b.count-a.count||a.code.localeCompare(b.code)||a.target.localeCompare(b.target));
}
async function init(path){
 const head=await createLedger(path,{schema:SCHEMA,ledger_id:randomUUID(),scope:"EXTERNAL_AGENT_REPORTS_ONLY"});
 return {head,schema:SCHEMA,...authority()};
}
async function inspect(path,expected){
 const j=await readJournal(path);if(expected!==undefined)need(hex(expected)&&j.head===expected,"expected head mismatch");
 const s=replay(j.events);
 return {head:j.head,pinned_head_checked:expected!==undefined,locked:j.locked||j.recovery_locked,pending_task_id:s.pending?.task.task_id??null,completed:s.history.length,feedback:summarize(s),...authority()};
}
// Deliberately lossy public packet: fixed vocabulary and aggregate counts only.
// It does not include tasks, identifiers, locators, raw reports, or the ledger head.
async function feedbackPacket(path,expected){
 need(hex(expected),"external expected head required");
 const j=await readJournal(path);need(j.head===expected,"expected head mismatch");
 const s=replay(j.events);need(!j.locked&&!j.recovery_locked&&!s.pending,"busy or pending ledger; no public packet");
 need(s.history.length>0,"no completed observations");
 const counts=Object.fromEntries(Object.keys(tips).sort().map(code=>[code,0]));
 for(const h of s.history)for(const code of h.feedback.codes)counts[code]++;
 return {schema:"SIEVE-PUBLIC-FEEDBACK-SUMMARY-1",exchange_schema:SCHEMA,completed_observations:s.history.length,diagnostic_counts:counts,trust:"UNVERIFIED_AGENT_REPORT",semantic_credit:"NOT_MEASURED",promotion:"NONE",publication:"EXPLICIT_OPERATOR_CONSENT_REQUIRED"};
}
async function change(path,expected,fn){
 need(hex(expected),"external expected head required");
 return withLock(path,async dir=>{const j=await readJournal(dir);need(j.head===expected,"expected head mismatch");return fn(j,replay(j.events));});
}
async function start(path,expected,input){
 const task=clone(validateTask(input)),target=taskKey(task);
 return change(path,expected,async(j,s)=>{
  need(!s.pending,"pending task; finish or abort first");need(!s.used.has(task.task_id),"task id already used");
  const advisories=summarize(s,target);
  if(advisories.length&&task.review_note===null)return {head:j.head,decision:"HOLD_REVIEW_REQUIRED",target,advisories,...authority()};
  await append(j,"AGENT_START",{task,target});
  return {head:j.head,decision:"RECORDING_STARTED_NOT_AUTHORIZATION",target,task_id:task.task_id,advisories,...authority()};
 });
}
async function finish(path,expected,input){
 return change(path,expected,async(j,s)=>{
  need(s.pending,"no pending task");const result=clone(validateResult(s.pending.task,input));const feedback=diagnose(s.pending.task,result);
  await append(j,"AGENT_FINISH",{task_id:result.task_id,result,feedback});return {head:j.head,task_id:result.task_id,feedback,...authority()};
 });
}
async function abort(path,expected,reason){
 need(str(reason,1000),"invalid abort reason");
 return change(path,expected,async(j,s)=>{
  need(s.pending,"no pending task");const feedback=interrupted(),task_id=s.pending.task.task_id;
  await append(j,"AGENT_ABORT",{task_id,reason,feedback});return {head:j.head,task_id,feedback,...authority()};
 });
}
export {SCHEMA,init,inspect,start,finish,abort,feedbackPacket,validateTask,validateResult,diagnose,taskKey};
