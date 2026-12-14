// JSON-only stdout; errors to stderr. No network or subprocess execution.
import {open,lstat,realpath} from "node:fs/promises";
import {constants} from "node:fs";
import {resolve,dirname,relative,isAbsolute,basename} from "node:path";
import {fileURLToPath} from "node:url";
import {init,inspect,start,finish,abort,feedbackPacket,doctor} from "./exchange.mjs";
const root=await realpath(fileURLToPath(new URL("../",import.meta.url)));
const MAX=65536;
const USAGE="usage: describe | help | init LEDGER | status LEDGER [HEAD] | doctor LEDGER | feedback-packet LEDGER HEAD | start LEDGER HEAD TASK_JSON_OR_- | finish LEDGER HEAD RESULT_JSON_OR_- | abort LEDGER HEAD REASON";
async function helpText(){
 const p=await readInput(fileURLToPath(new URL("./protocol.json",import.meta.url)));
 return {schema:p.schema,kind:"HELP",usage:USAGE,commands:p.commands,
  flow:["node agent/cli.mjs init LEDGER  -> {head}","node agent/cli.mjs start LEDGER HEAD TASK.json  -> {head, decision, advisories}","node agent/cli.mjs finish LEDGER HEAD RESULT.json  -> {head, feedback}","node agent/cli.mjs status LEDGER HEAD  -> {completed, pending_task_id, feedback}"],
  notes:["A head returned by any mutating command is the only valid expected head for the next one. HOLD_REVIEW_REQUIRED leaves the head unchanged.","exit 0 = JSON result on stdout; exit 1 = {error:\"EXCHANGE_STOP\",message} on stderr.","On failure inspect the message: it names the field, claim id, index or bound to fix.","doctor LEDGER is read-only. It never deletes a lock or journal entry.","convenience only (same validators and expected-head checks): node agent/smoke.mjs; node agent/session.mjs init SESSION_DIR"]};
}
async function readInput(path){
 let bytes;
 if(path==="-"){
  const parts=[];let total=0;
  for await(const b of process.stdin){total+=b.length;if(total>MAX)throw Error("input byte cap");parts.push(b);}
  bytes=Buffer.concat(parts);
 }else{
  const before=await lstat(path);if(!before.isFile()||before.size>MAX)throw Error("input type or byte cap");
  const f=await open(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
  try{
   const st=await f.stat();if(!st.isFile()||st.dev!==before.dev||st.ino!==before.ino||st.size!==before.size)throw Error("input identity changed");
   bytes=Buffer.alloc(st.size+1);let n=0;
   while(n<bytes.length){const x=await f.read(bytes,n,bytes.length-n,n);if(!x.bytesRead)break;n+=x.bytesRead;}
   if(n!==st.size||(await f.stat()).size!==st.size)throw Error("input size changed");
   bytes=bytes.subarray(0,n);
  }finally{await f.close();}
 }
 return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
}
async function outside(path,creating=false){
 const absolute=resolve(path);let actual;
 if(creating)actual=resolve(await realpath(dirname(absolute)),basename(absolute));
 else{if(!(await lstat(absolute)).isDirectory())throw Error("ledger must be a real directory");actual=await realpath(absolute);}
 const rel=relative(root,actual);
 if(rel===""||(!isAbsolute(rel)&&rel!==".."&&!rel.startsWith("../")))throw Error("ledger must be outside repository");
 return actual;
}
try{
 const a=process.argv.slice(2),[cmd,path,head,input]=a;let out;
 if(cmd==="describe"&&a.length===1)out=await readInput(fileURLToPath(new URL("./protocol.json",import.meta.url)));
 else if((cmd==="help"||cmd==="--help"||cmd==="-h")&&a.length===1)out=await helpText();
 else if(cmd==="init"&&a.length===2)out=await init(await outside(path,true));
 else if(cmd==="status"&&(a.length===2||a.length===3))out=await inspect(await outside(path),head);
 else if(cmd==="doctor"&&a.length===2)out=await doctor(await outside(path));
 else if(cmd==="feedback-packet"&&a.length===3)out=await feedbackPacket(await outside(path),head);
 else if(cmd==="start"&&a.length===4)out=await start(await outside(path),head,await readInput(input));
 else if(cmd==="finish"&&a.length===4)out=await finish(await outside(path),head,await readInput(input));
 else if(cmd==="abort"&&a.length===4)out=await abort(await outside(path),head,input);
 else throw Error(USAGE);
 console.log(JSON.stringify(out));
}catch(e){console.error(JSON.stringify({error:"EXCHANGE_STOP",message:String(e.message||e).slice(0,2000)}));process.exitCode=1;}
