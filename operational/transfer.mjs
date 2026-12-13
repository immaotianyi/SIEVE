// Explicit real-use locator reuse, separate from the active registry and release gates.
import { readFile, readdir, mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";
import { gitBlob } from "../sieve_live/connector_review.mjs";
import { OFFICIAL, CREDIT } from "../sieve_live/runtime_default_r12.mjs";
import { runTask } from "../sieve_live/runtime_research_r12.mjs";
import { makeProposal } from "./locator-challenger.mjs";
import { capture, prepare } from "./feedback.mjs";

const PINS=Object.freeze({feedback:"211a7c50d71a72091487bc5ea1191f31ec8886b9",recovery:"06798ea4c1a095380c3c5fa88a470bfae31cc83a"});
const ENGINE="r12:eb9dfb7e6e2eb85fbcab544a2cd1ed1d2562d88c:0634a1e675b9d0d176965d2279744f4e3b185be5:29d85f354915fb997e3ad546f0bb68f02b459e51";
const unknown=()=>({source_binding:"UNKNOWN",declared_interface:"UNKNOWN",capability:"UNKNOWN",licence:"UNKNOWN",security:"UNKNOWN",integration:"UNKNOWN"});
function readPinned(bytes,expected){
 if(!(bytes instanceof Uint8Array)||bytes.length>500000||gitBlob(bytes)!==expected)throw Error("archived record integrity mismatch");
 return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
}
function loadExperience(feedbackBytes,recoveryBytes){
 const f=readPinned(feedbackBytes,PINS.feedback),r=readPinned(recoveryBytes,PINS.recovery),p=makeProposal(f),o=r.output,s=o?.result?.selected?.source;
 if(r.schema!=="SIEVE-OPS-LOCATOR-CHALLENGE-RESULT-1"||r.baseline_blob!==PINS.feedback||r.verdict!=="SCOPED_ORIGINAL_CASE_RECOVERED_NOT_ADMITTED"||r.promotion!=="NONE"||r.human_approval!=="NOT_GIVEN"||JSON.stringify(o?.proposal)!==JSON.stringify(p)||o.actual_external_calls!==1||o.denied_attempts!==0||o.default_modified!==false||o.result?.integrity_failure!==false||o.result?.adoption!=="BLOCKED"||o.result?.human_approval!=="NOT_GIVEN"||o.result?.claims?.source_binding!=="VERIFIED"||o.result?.claims?.declared_interface!=="VERIFIED"||o.result?.selected?.api!==p.anchor.symbol||s?.repo!==p.repo||s?.repo_id!==p.repo_id||s?.commit!==p.commit||s?.path!==p.path||s?.blob_sha!==p.blob||s?.line!==p.anchor.line)throw Error("recovery not bound to archived feedback");
 return p;
}
function newTask(t,p){
 return !!t&&Object.keys(t).sort().join(",")==="allowed_apis,context,doc_hint,id,split"&&typeof t.id==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(t.id)&&t.split==="evaluation"&&t.context==="known-official-runtime-document"&&t.doc_hint===p.path&&Array.isArray(t.allowed_apis)&&t.allowed_apis.length===1&&typeof t.allowed_apis[0]==="string"&&/^[A-Za-z][A-Za-z0-9_.]{0,63}$/.test(t.allowed_apis[0])&&t.allowed_apis[0]!==p.anchor.symbol;
}
function declaration(heading,symbol){
 if(typeof heading!=="string")return false;
 const m=/^#{2,6} (?:Static method: |Method: )?`([A-Za-z][A-Za-z0-9_.]*)(?:\([^\n`]*\))?`$/.exec(heading);
 return !!m&&m[1]===symbol;
}
async function nativeSource(kind,a){
 if(kind!=="pinned_doc"||a.repo!==OFFICIAL.repo||a.commit!==OFFICIAL.commit||!/^doc\/api\/[a-z0-9_-]+\.md$/.test(a.path))throw Error("unapproved source");
 const r=await fetch("https://raw.githubusercontent.com/"+a.repo+"/"+a.commit+"/"+a.path,{redirect:"error",signal:AbortSignal.timeout(20000),headers:{"User-Agent":"SIEVE-operator-transfer"}});
 if(!r.ok||!r.body)throw Error("HTTP "+r.status);
 const reader=r.body.getReader(),parts=[];let n=0;
 while(true){const b=await reader.read();if(b.done)break;n+=b.value.length;if(n>400000){await reader.cancel();throw Error("response cap");}parts.push(Buffer.from(b.value));}
 const raw=Buffer.concat(parts);return {sha:gitBlob(new Uint8Array(raw)),content:raw.toString("base64")};
}
function prepareTransfer(t,history,meta){
 const p=prepare(t,history,meta);
 return {...p,external_calls_allowed:p.decision==="RUN_BOUNDED"?1:0};
}
async function runTransfer(feedbackBytes,recoveryBytes,t,history,meta,transport=nativeSource){
 const p=loadExperience(feedbackBytes,recoveryBytes);
 if(!newTask(t,p))throw Error("outside transfer scope or repeated original symbol");
 if(meta.engine!==ENGINE)throw Error("wrong runtime identity");
 const preflight=prepareTransfer(t,history,meta);
 if(preflight.decision!=="RUN_BOUNDED")return {preflight,feedback:null,actual_external_calls:0,budget:{external_call_cap:0,logical_attempt_cap:0,actual_external_calls:0,denied_before_transport:0},promotion:"NONE",human_approval:"NOT_GIVEN"};
 const overlay={...OFFICIAL,docs:{...OFFICIAL.docs,[p.path]:{sha:p.blob,size:p.size}}};
 let calls=0,denied=0;
 const bound=async(kind,args)=>{
  if(kind!=="pinned_doc"||args.repo!==p.repo||args.commit!==p.commit||args.path!==p.path||calls!==0){denied++;throw Error("transfer denied acquisition outside one pinned read");}
  calls++;return transport(kind,args);
 };
 const raw=await runTask(t,overlay,bound,{policy:"candidate",ledger:CREDIT}),s=raw.selected?.source;
 const pass=calls===1&&denied===0&&raw.integrity_failure===false&&raw.adoption==="BLOCKED"&&raw.human_approval==="NOT_GIVEN"&&raw.claims?.source_binding==="VERIFIED"&&raw.claims?.declared_interface==="VERIFIED"&&raw.selected?.api===t.allowed_apis[0]&&s?.repo===p.repo&&s?.repo_id===p.repo_id&&s?.commit===p.commit&&s?.path===p.path&&s?.blob_sha===p.blob&&Number.isInteger(s?.line)&&s.line>0&&declaration(s?.heading,t.allowed_apis[0])&&["capability","licence","security","integration"].every(k=>raw.claims[k]==="UNKNOWN");
 const effective=pass?raw:{...raw,selected:null,claims:unknown(),decision:"HOLD_UNKNOWN",reason:"TRANSFER_NOT_VERIFIED"};
 const feedback=capture(t,effective,meta);
 return {preflight,experience:{id:p.id,prior_feedback:PINS.feedback,prior_recovery:PINS.recovery,path:p.path,commit:p.commit,blob:p.blob,old_symbol:p.anchor.symbol,status:"OPT_IN_ACQUISITION_HINT_ONLY"},raw,effective,feedback,actual_external_calls:calls,denied_attempts:denied,budget:{external_call_cap:1,logical_attempt_cap:raw.limit,actual_external_calls:calls,denied_before_transport:denied},verdict:pass?"NEW_DECLARATION_BOUND_NOT_ADMITTED":"HOLD_UNKNOWN",default_modified:false,promotion:"NONE",human_approval:"NOT_GIVEN"};
}
async function cli(){
 const a=process.argv.slice(2);
 if(a.length!==6||a[0]!=="--task"||a[2]!=="--ledger"||a[4]!=="--run-id")throw Error("usage: node operational/transfer.mjs --task task.json --ledger LOCAL_DIR --run-id UNIQUE_ID");
 const git=(...v)=>execFileSync("git",v,{encoding:"utf8"}).trim(),files=["sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs","sieve_live/connector_review.mjs","operational/feedback.mjs","operational/locator-challenger.mjs","operational/transfer.mjs","operational/pilot-results.json","operational/locator-challenger-results.json"];
 execFileSync("git",["diff","--quiet","HEAD","--",...files]);
 const meta={run_id:a[5],revision:git("rev-parse","HEAD"),engine:"r12:"+files.slice(0,3).map(p=>git("rev-parse","HEAD:"+p)).join(":")};
 if(meta.engine!==ENGINE||!/^[A-Za-z0-9_-]{1,80}$/.test(meta.run_id))throw Error("wrong runtime or run ID");
 const f=await readFile(new URL("./pilot-results.json",import.meta.url)),r=await readFile(new URL("./locator-challenger-results.json",import.meta.url)),t=JSON.parse(await readFile(a[1],"utf8"));
 const p=loadExperience(f,r);
 if(!newTask(t,p))throw Error("outside transfer scope");
 const dir=a[3];await mkdir(dir,{recursive:true,mode:0o700});
 const names=await readdir(dir);
 if(names.length>2000)throw Error("ledger cap");
 const history=[];
 for(const n of names.filter(n=>n.endsWith(".feedback.json")).sort())history.push(JSON.parse(await readFile(join(dir,n),"utf8")));
 for(const n of names.filter(n=>n.endsWith(".intent.json")))if(!names.includes(n.replace(/\.intent\.json$/,".feedback.json"))||!names.includes(n.replace(/\.intent\.json$/,".trial.json")))throw Error("incomplete previous attempt; review manually");
 if(names.some(n=>n.startsWith(meta.run_id+".")))throw Error("run already attempted");
 const preflight=prepareTransfer(t,history,meta);
 if(preflight.decision!=="RUN_BOUNDED"){console.log("SIEVE_TRANSFER_RESULT "+JSON.stringify({preflight,feedback:null,actual_external_calls:0,budget:{external_call_cap:0,logical_attempt_cap:0,actual_external_calls:0,denied_before_transport:0},promotion:"NONE"}));return;}
 const write=(suffix,obj)=>writeFile(join(dir,meta.run_id+suffix),JSON.stringify(obj,null,2)+"\n",{flag:"wx",mode:0o600});
 await write(".intent.json",{task:t,meta,preflight,policy_blob:git("rev-parse","HEAD:operational/transfer.mjs"),experience:PINS});
 const out=await runTransfer(f,r,t,history,meta);
 await write(".feedback.json",out.feedback);
 await write(".trial.json",out);
 console.log("SIEVE_TRANSFER_RESULT "+JSON.stringify(out));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)throw Error("Legacy direct CLI retired on main. Use operational/infra-cli.mjs with an initialized guarded ledger.");
export {loadExperience,newTask,declaration,prepareTransfer,runTransfer,ENGINE};
