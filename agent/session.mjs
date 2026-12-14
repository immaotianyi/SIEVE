// Local convenience wrapper over the same Agent Exchange validators and expected-head checks.
// It adds no authority: it stores the caller-retained head in SESSION_DIR/session.json for you.
import {readFile,writeFile,rename,mkdir,lstat,realpath} from 'node:fs/promises';
import {resolve,dirname,basename,join,relative,isAbsolute} from 'node:path';
import {fileURLToPath} from 'node:url';
import {init,inspect,start,finish,abort,doctor} from './exchange.mjs';

const SCHEMA='SIEVE-AGENT-SESSION-1';
const repoRoot=await realpath(fileURLToPath(new URL('../',import.meta.url)));
const MAX=65536;
const need=(ok,msg)=>{if(!ok)throw Error(msg)};
const hex=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const usage='usage: node agent/session.mjs <init|start|finish|abort|status|help> ...';

function insideRepo(actual){const rel=relative(repoRoot,actual);return rel===''||(!isAbsolute(rel)&&rel!=='..'&&!rel.startsWith('../'));}
async function outside(p,creating=false){
 const absolute=resolve(p);let actual;
 try{
  if(creating)actual=resolve(await realpath(dirname(absolute)),basename(absolute));
  else actual=await realpath(absolute);
 }catch(e){throw Error('path parent or ledger is not accessible: '+absolute)}
 if(insideRepo(actual))throw Error('ledger and session must be outside repository');
 return actual;
}
async function readJson(file){
 const st=await lstat(file);
 need(st.isFile()&&st.size<=MAX,'input must be a regular JSON file of at most 65536 bytes: '+file);
 return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await readFile(file)));
}
function stateFile(dir){return join(resolve(dir),'session.json');}
async function loadState(dir){
 const f=stateFile(dir);let s;try{s=JSON.parse(await readFile(f,'utf8'));}catch(e){throw Error('cannot read session file '+f+': '+String(e.message||e));}
 need(s&&s.schema===SCHEMA,'not a '+SCHEMA+' session file: '+f);
 need(typeof s.ledger==='string'&&resolve(s.ledger)===s.ledger&&hex(s.head),'invalid session ledger/head fields: '+f);
 await outside(s.ledger);
 return s;
}
async function saveState(dir,state){
 const f=stateFile(dir),tmp=join(resolve(dir),'.session.tmp-'+process.pid+'-'+Math.random().toString(16).slice(2));
 await writeFile(tmp,JSON.stringify(state,null,2)+'\n',{mode:0o600});
 await rename(tmp,f);
}

async function cmdInit(dirArg){
 const dir=resolve(dirArg);await outside(dir,true);
 try{await mkdir(dir,{mode:0o700});}catch(e){if(e.code==='EEXIST')throw Error('session directory already exists; use a new path: '+dir);throw e;}
 const ledger=join(dir,'ledger');
 const r=await init(ledger);
 const state={schema:SCHEMA,ledger,head:r.head,pending_task_id:null,history:[]};
 await saveState(dir,state);
 console.log(JSON.stringify({schema:SCHEMA,session:dir,ledger,head:r.head,next:'node agent/session.mjs start '+dir+' TASK.json'}));
}
async function cmdStart(dirArg,taskFile){
 const dir=resolve(dirArg),state=await loadState(dir);
 const resp=await start(state.ledger,state.head,await readJson(taskFile));
 if(resp.decision==='HOLD_REVIEW_REQUIRED'){console.log(JSON.stringify(resp));return;}
 state.head=resp.head;state.pending_task_id=resp.task_id;
 state.history.push({task_id:resp.task_id,target:resp.target,advisory_codes:resp.advisories.map(a=>a.code),head_after_start:resp.head,pending:true});
 await saveState(dir,state);
 console.log(JSON.stringify(resp));
}
async function cmdFinish(dirArg,resultFile){
 const dir=resolve(dirArg),state=await loadState(dir);
 const resp=await finish(state.ledger,state.head,await readJson(resultFile));
 state.head=resp.head;state.pending_task_id=null;
 const h=state.history[state.history.length-1];if(h)Object.assign(h,{pending:false,feedback_codes:resp.feedback.codes,reported_actions:resp.feedback.reported_actions});
 await saveState(dir,state);
 console.log(JSON.stringify(resp));
}
async function cmdAbort(dirArg,reason){
 const dir=resolve(dirArg),state=await loadState(dir);
 const resp=await abort(state.ledger,state.head,reason);
 state.head=resp.head;state.pending_task_id=null;
 const h=state.history[state.history.length-1];if(h)Object.assign(h,{pending:false,feedback_codes:resp.feedback.codes});
 await saveState(dir,state);
 console.log(JSON.stringify(resp));
}
async function cmdStatus(dirArg){
 const dir=resolve(dirArg),state=await loadState(dir);
 const resp=await inspect(state.ledger,state.head);
 console.log(JSON.stringify({...resp,session:{dir,ledger:state.ledger,recorded_head:state.head,recorded_pending_task_id:state.pending_task_id,completed_logged:state.history.length}}));
}
async function cmdDoctor(dirArg){
 const dir=resolve(dirArg),state=await loadState(dir);
 console.log(JSON.stringify({...await doctor(state.ledger),session:{dir,ledger:state.ledger,recorded_head:state.head}}));
}

try{
 const a=process.argv.slice(2),[cmd,arg1,arg2]=a;
 if(cmd==='help'||cmd==='--help'||cmd==='-h'){console.log(JSON.stringify({schema:SCHEMA,usage,commands:{init:'node agent/session.mjs init SESSION_DIR',start:'node agent/session.mjs start SESSION_DIR TASK.json',finish:'node agent/session.mjs finish SESSION_DIR RESULT.json',abort:'node agent/session.mjs abort SESSION_DIR REASON',status:'node agent/session.mjs status SESSION_DIR',doctor:'node agent/session.mjs doctor SESSION_DIR'},note:'convenience only: the same validators and expected-head checks apply; the head is kept in SESSION_DIR/session.json; HOLD leaves it unchanged'}));}
 else if(cmd==='init'&&a.length===2)await cmdInit(arg1);
 else if(cmd==='start'&&a.length===3)await cmdStart(arg1,arg2);
 else if(cmd==='finish'&&a.length===3)await cmdFinish(arg1,arg2);
 else if(cmd==='abort'&&a.length===3)await cmdAbort(arg1,arg2);
 else if(cmd==='status'&&a.length===2)await cmdStatus(arg1);
 else if(cmd==='doctor'&&a.length===2)await cmdDoctor(arg1);
 else throw Error(usage);
}catch(e){console.error(JSON.stringify({error:'SESSION_STOP',message:String(e.message||e).slice(0,2000)}));process.exitCode=1;}