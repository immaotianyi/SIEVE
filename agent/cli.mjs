// JSON-only stdout; errors to stderr. No network or subprocess execution.
import {readInput,outside} from "./local-io.mjs";
import {fileURLToPath} from "node:url";
import {init,inspect,start,finish,abort,feedbackPacket,doctor} from "./exchange.mjs";
const USAGE="usage: describe | help | init LEDGER | status LEDGER [HEAD] | doctor LEDGER | feedback-packet LEDGER HEAD | start LEDGER HEAD TASK_JSON_OR_- | finish LEDGER HEAD RESULT_JSON_OR_- | abort LEDGER HEAD REASON";
async function helpText(){
 const p=await readInput(fileURLToPath(new URL("./protocol.json",import.meta.url)));
 return {schema:p.schema,kind:"HELP",usage:USAGE,commands:p.commands,
  flow:["node agent/cli.mjs init LEDGER  -> {head}","node agent/cli.mjs start LEDGER HEAD TASK.json  -> {head, decision, advisories}","node agent/cli.mjs finish LEDGER HEAD RESULT.json  -> {head, feedback}","node agent/cli.mjs status LEDGER HEAD  -> {completed, pending_task_id, feedback}"],
  notes:["A head returned by any mutating command is the only valid expected head for the next one. HOLD_REVIEW_REQUIRED leaves the head unchanged.","exit 0 = JSON result on stdout; exit 1 = {error:\"EXCHANGE_STOP\",message} on stderr.","On failure inspect the message: it names the field, claim id, index or bound to fix.","doctor LEDGER is read-only. It never deletes a lock or journal entry.","convenience only (same validators and expected-head checks): node agent/smoke.mjs; node agent/session.mjs init SESSION_DIR"]};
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
