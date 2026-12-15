// External-agent observation intake only. No external dispatch, review authority or promotion.
import {randomUUID} from "node:crypto";
import {createLedger,readJournal,append,withLock,digest,same,hex} from "../operational/journal.mjs";
import {projectReview} from "./review.mjs";
import {readJsonFile} from "./local-io.mjs";
import {lstat,readdir} from "node:fs/promises";
import {hostname} from "node:os";
import {join} from "node:path";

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
const TASK_KEYS=["task_id","question","requirements","max_actions","review_note"];
const RESULT_KEYS=["task_id","actions","claims","stop_reason"];
const CLAIM_KEYS=["id","state","evidence","counterevidence"];
const EVIDENCE_KEYS=["locator","strength","action_index"];
const show=x=>{let s;try{s=JSON.stringify(x)}catch{};if(s===undefined)s=String(x);return s.length>140?s.slice(0,137)+"...":s};
const keyDiff=(actual,fields)=>{const missing=fields.filter(k=>!Object.hasOwn(actual,k));const extra=Object.keys(actual).filter(k=>!fields.includes(k));return [missing.length?"missing key(s): "+missing.join(", "):"",extra.length?"unexpected key(s): "+extra.join(", "):""].filter(Boolean).join("; ")};
function validateTask(t){
 need(object(t),"invalid task contract: expected a JSON object");
 const diff=keyDiff(t,TASK_KEYS);need(!diff,"invalid task contract: "+diff);
 need(id(t.task_id),"invalid task contract: task_id must match /^[A-Za-z0-9_-]{1,80}$/ (got "+show(t.task_id)+")");
 need(str(t.question,2000),"invalid task contract: question must be a non-empty string of at most 2000 chars without control characters");
 need(integer(t.max_actions,1,64),"invalid task contract: max_actions must be a safe integer in 1..64 (got "+show(t.max_actions)+")");
 need(Array.isArray(t.requirements)&&integer(t.requirements.length,1,24),"invalid task contract: requirements must be an array of 1..24 items (got "+show(t.requirements)+")");
 const ids=new Set();
 for(let i=0;i<t.requirements.length;i++){
  const r=t.requirements[i],at="requirements["+i+"]";
  need(exact(r,["id","statement"]),"invalid task contract: "+at+" must have exactly id, statement (got "+show(r)+")");
  need(id(r.id),"invalid task contract: "+at+".id must match /^[A-Za-z0-9_-]{1,80}$/ (got "+show(r.id)+")");
  need(!ids.has(r.id),"invalid task contract: duplicate requirement id "+show(r.id)+" at "+at);ids.add(r.id);
  need(str(r.statement,1000),"invalid task contract: "+at+".statement must be a non-empty string of at most 1000 chars without control characters");
 }
 need(t.review_note===null||str(t.review_note,1000),"invalid task contract: review_note must be null or a non-empty string of at most 1000 chars without control characters");
 return t;
}
function taskKey(t){
 return digest({question:t.question,requirements:[...t.requirements].sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)});
}
function validateResult(t,r){
 need(object(r),"invalid result: expected a JSON object");
 const diff=keyDiff(r,RESULT_KEYS);need(!diff,"invalid result: "+diff);
 need(r.task_id===t.task_id,"invalid result: task_id "+show(r.task_id)+" does not match frozen task_id "+show(t.task_id));
 need(STOPS.includes(r.stop_reason),"invalid result: stop_reason must be one of "+STOPS.join("|")+" (got "+show(r.stop_reason)+")");
 need(Array.isArray(r.actions)&&r.actions.length<=128,"invalid result: actions must be an array of at most 128 items (got "+show(r.actions)+")");
 for(let i=0;i<r.actions.length;i++){
  const a=r.actions[i],at="actions["+i+"]";
  need(exact(a,["kind","outcome"]),"invalid result: "+at+" must have exactly kind, outcome (got "+show(a)+")");
  need(KINDS.includes(a.kind),"invalid result: "+at+".kind must be one of "+KINDS.join("|")+" (got "+show(a.kind)+")");
  need(OUTCOMES.includes(a.outcome),"invalid result: "+at+".outcome must be one of "+OUTCOMES.join("|")+" (got "+show(a.outcome)+")");
 }
 need(Array.isArray(r.claims),"invalid result: claims must be an array");
 const expected=new Set(t.requirements.map(x=>x.id));
 need(r.claims.length===t.requirements.length,"invalid result or claim denominator: expected exactly "+t.requirements.length+" claims (got "+r.claims.length+")");
 const got=r.claims.map(c=>c?.id);
 need(unique(got),"invalid result or claim denominator: duplicate claim id(s) "+show(got));
 const missingIds=[...expected].filter(x=>!got.includes(x)),extraIds=got.filter(x=>!expected.has(x));
 need(!missingIds.length&&!extraIds.length,"invalid result or claim denominator: missing "+show(missingIds)+"; unexpected "+show(extraIds));
 for(let i=0;i<r.claims.length;i++){
  const c=r.claims[i],at="claims["+i+"]";
  need(exact(c,CLAIM_KEYS),"invalid claim or evidence binding: "+at+" must have exactly id, state, evidence, counterevidence (got "+show(c)+")");
  need(expected.has(c.id),"invalid claim or evidence binding: "+at+".id "+show(c.id)+" is not a frozen requirement id");
  need(STATES.includes(c.state),"invalid claim or evidence binding: "+at+".state must be one of "+STATES.join("|")+" (got "+show(c.state)+")");
  need(Array.isArray(c.evidence)&&c.evidence.length<=8,"invalid claim or evidence binding: "+at+".evidence must be an array of at most 8 items");
  need(Array.isArray(c.counterevidence)&&c.counterevidence.length<=8,"invalid claim or evidence binding: "+at+".counterevidence must be an array of at most 8 items");
  for(const field of ["evidence","counterevidence"])for(let j=0;j<c[field].length;j++){
   const e=c[field][j],et=at+"."+field+"["+j+"]";
   need(exact(e,EVIDENCE_KEYS),"invalid claim or evidence binding: "+et+" must have exactly locator, strength, action_index (got "+show(e)+")");
   need(str(e.locator,1500),"invalid claim or evidence binding: "+et+".locator must be a non-empty string of at most 1500 chars without control characters");
   need(strengths.includes(e.strength),"invalid claim or evidence binding: "+et+".strength "+show(e.strength)+" is not one of "+strengths.join(", "));
   need(integer(e.action_index,0,r.actions.length-1),"invalid claim or evidence binding: "+et+".action_index "+show(e.action_index)+" is outside 0.."+(r.actions.length-1));
   need(r.actions[e.action_index].outcome==="OK","invalid claim or evidence binding: "+et+".action_index "+e.action_index+" points to outcome "+r.actions[e.action_index].outcome+" (must be OK)");
  }
  need(c.state!=="SUPPORTED_REPORTED"||c.evidence.length>0,"reported support requires evidence: "+at+" (claim "+show(c.id)+")");
  need(c.state!=="CONTRADICTED_REPORTED"||c.counterevidence.length>0,"reported contradiction requires counterevidence: "+at+" (claim "+show(c.id)+")");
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
function replay(events,progress){
 const first=events[0];
 need(first?.type==="GENESIS"&&exact(first.payload,["schema","ledger_id","scope"])&&first.payload.schema===SCHEMA&&
  /^[0-9a-f-]{36}$/.test(first.payload.ledger_id)&&first.payload.scope==="EXTERNAL_AGENT_REPORTS_ONLY","not an agent exchange ledger");
 let pending=null;const used=new Set(),history=[],flaggedTargets=new Set();
 for(const e of events.slice(1)){
  const p=e.payload;
  if(e.type==="AGENT_START"){
   need(!pending&&exact(p,["task","target"])&&!used.has(p.task?.task_id),"invalid or duplicate start");
   validateTask(p.task);need(p.target===taskKey(p.task),"target mismatch");
   need(!flaggedTargets.has(p.target)||p.task.review_note!==null,"repeat without review note");
   used.add(p.task.task_id);pending=p;
  }else if(e.type==="AGENT_FINISH"||e.type==="AGENT_ABORT"){
   need(pending&&exact(p,e.type==="AGENT_FINISH"?["task_id","result","feedback"]:["task_id","reason","feedback"])&&p.task_id===pending.task.task_id,"missing or wrong pending task");
   let feedback;
   if(e.type==="AGENT_FINISH"){validateResult(pending.task,p.result);feedback=diagnose(pending.task,p.result);}
   else{need(str(p.reason,1000),"invalid abort reason");feedback=interrupted();}
   need(same(feedback,p.feedback),"feedback not derived from record");
   if(feedback.codes.length)flaggedTargets.add(pending.target);
   history.push({task_id:p.task_id,target:pending.target,feedback});pending=null;
  }else throw Error("unknown exchange event");
 }
 // Compare optional session metadata in this same replay, under the write lock
 // for changes. A matching summary can never replace the independently held pin.
 if(progress!==undefined)need(progress.completed===history.length&&progress.pending_task_id===(pending?.task.task_id??null),"session history or pending task mismatch; run doctor");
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
// Explicitly private output. Do not add task text to status, doctor or packets.
async function pendingTask(path,expected,progress){
 need(hex(expected),"external expected head required");
 const j=await readJournal(path);need(j.head===expected,"expected head mismatch");
 const s=replay(j.events,progress);
 need(!j.locked&&!j.recovery_locked,"busy ledger");
 need(s.pending,"no pending task");
 return s.pending.task;
}
// Only a verified final START/FINISH pair is eligible. Do not report an earlier
// success when a more recent task was interrupted or still needs an outcome.
async function lastReview(path,expected,progress,choice){
 need(hex(expected),"external expected head required");
 const j=await readJournal(path);need(j.head===expected,"expected head mismatch");
 const s=replay(j.events,progress);
 need(!j.locked&&!j.recovery_locked&&!s.pending,"busy or pending ledger; no local review");
 need(j.events.at(-1).type==="AGENT_FINISH","latest task has no finished result");
 const task=j.events.at(-2).payload.task,result=j.events.at(-1).payload.result;
 return {...projectReview(task,result,choice),...authority(),publication:"EXPLICIT_OPERATOR_CONSENT_REQUIRED"};
}
// Deliberately lossy public packet: fixed vocabulary and aggregate counts only.
// It does not include tasks, identifiers, locators, raw reports, or the ledger head.
async function feedbackPacket(path,expected,progress){
 need(hex(expected),"external expected head required");
 const j=await readJournal(path);need(j.head===expected,"expected head mismatch");
 const s=replay(j.events,progress);need(!j.locked&&!j.recovery_locked&&!s.pending,"busy or pending ledger; no public packet");
 need(s.history.length>0,"no completed observations");
 const counts=Object.fromEntries(Object.keys(tips).sort().map(code=>[code,0]));
 for(const h of s.history)for(const code of h.feedback.codes)counts[code]++;
 return {schema:"SIEVE-PUBLIC-FEEDBACK-SUMMARY-1",exchange_schema:SCHEMA,completed_observations:s.history.length,diagnostic_counts:counts,trust:"UNVERIFIED_AGENT_REPORT",semantic_credit:"NOT_MEASURED",promotion:"NONE",publication:"EXPLICIT_OPERATOR_CONSENT_REQUIRED"};
}
async function change(path,expected,progress,fn){
 need(hex(expected),"external expected head required");
 return withLock(path,async dir=>{const j=await readJournal(dir);need(j.head===expected,"expected head mismatch");return fn(j,replay(j.events,progress));});
}
async function start(path,expected,input,progress){
 const task=clone(validateTask(input)),target=taskKey(task);
 return change(path,expected,progress,async(j,s)=>{
  need(!s.pending,"pending task; finish or abort first");need(!s.used.has(task.task_id),"task id already used");
  const advisories=summarize(s,target);
  if(advisories.length&&task.review_note===null)return {head:j.head,decision:"HOLD_REVIEW_REQUIRED",target,advisories,...authority()};
  await append(j,"AGENT_START",{task,target});
  return {head:j.head,decision:"RECORDING_STARTED_NOT_AUTHORIZATION",target,task_id:task.task_id,advisories,...authority()};
 });
}
async function finish(path,expected,input,progress){
 return change(path,expected,progress,async(j,s)=>{
  need(s.pending,"no pending task");const result=clone(validateResult(s.pending.task,input));const feedback=diagnose(s.pending.task,result);
  await append(j,"AGENT_FINISH",{task_id:result.task_id,result,feedback});return {head:j.head,task_id:result.task_id,feedback,...authority()};
 });
}
async function abort(path,expected,reason,progress){
 need(str(reason,1000),"invalid abort reason");
 return change(path,expected,progress,async(j,s)=>{
  need(s.pending,"no pending task");const feedback=interrupted(),task_id=s.pending.task.task_id;
  await append(j,"AGENT_ABORT",{task_id,reason,feedback});return {head:j.head,task_id,feedback,...authority()};
 });
}
async function lockState(dir){
 try{
  const lock=await readJsonFile(join(dir,".lock"),4096);
  if(!lock||typeof lock!=="object"||!Number.isSafeInteger(lock.pid)||lock.pid<=0||typeof lock.host!=="string"||typeof lock.nonce!=="string")return {parse_ok:false,stale_suspected:false};
  let alive=null;
  if(lock.host===hostname()){try{process.kill(lock.pid,0);alive=true}catch(e){alive=e.code==="EPERM"?true:e.code==="ESRCH"?false:null}}
  return {parse_ok:true,pid:lock.pid,host:lock.host,host_is_current:lock.host===hostname(),alive,stale_suspected:lock.host===hostname()&&alive===false};
 }catch{return {parse_ok:false,stale_suspected:false}}
}
// Read-only diagnostic snapshot. Never deletes locks, quarantines or journal entries.
async function doctor(path){
 const out={schema:"SIEVE-AGENT-EXCHANGE-DOCTOR-1",issues:[],...authority()};
 let st;try{st=await lstat(path)}catch(e){out.issues.push("ledger path not accessible: "+String(e.message||e));out.ok=false;return out}
 out.exists=st.isDirectory();
 if(!out.exists){out.issues.push("ledger path is not a directory");out.ok=false;return out}
 let names;try{names=await readdir(path)}catch(e){out.issues.push("cannot list ledger: "+String(e.message||e));out.ok=false;return out}
 out.entries=names.length;
 out.unexpected_entries=names.filter(n=>!/^([0-9]{8}\.json|\.lock|\.seal-lock)$/.test(n));
 out.pending_files=names.filter(n=>n.startsWith(".pending-"));
 out.locked=names.includes(".lock");out.seal_locked=names.includes(".seal-lock");
 if(out.locked)out.lock=await lockState(path);
 try{
  const j=await readJournal(path),s=replay(j.events);
  out.journal_readable=true;out.head=j.head;out.completed=s.history.length;out.pending_task_id=s.pending?.task.task_id??null;
  out.feedback_codes=[...new Set(s.history.flatMap(h=>h.feedback.codes))].sort();
 }catch(e){out.journal_readable=false;out.issues.push("journal unreadable: "+String(e.message||e))}
 if(out.unexpected_entries.length)out.issues.push("unexpected ledger entries (manual review; do not delete blindly): "+out.unexpected_entries.join(", "));
 if(out.locked)out.issues.push("ledger lock present: writers refuse until reviewed (no auto-unlock)");
 if(out.seal_locked)out.issues.push("recovery quarantine .seal-lock present");
 out.ok=out.journal_readable&&!out.locked&&!out.seal_locked&&out.unexpected_entries.length===0;
 out.hint=out.ok?"journal readable; no lock observed; writability not tested":"read only; do not delete journal entries or locks without manual review";
 return out;
}
export {SCHEMA,init,inspect,pendingTask,lastReview,start,finish,abort,feedbackPacket,validateTask,validateResult,diagnose,taskKey,doctor};
