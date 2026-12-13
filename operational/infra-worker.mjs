// Test-only child process: hold lock after durable request reservation, never call network.
import { runJournaled,ENGINE } from "./guarded.mjs";
const [path,head]=process.argv.slice(2);
const task={id:"CRASH",split:"evaluation",context:"known-official-runtime-document",doc_hint:null,allowed_apis:["AbortSignal.any"]};
await runJournaled(path,head,task,{run_id:"CRASH-1",revision:"a".repeat(40),engine:ENGINE},"default",async()=>{
 console.log("RESERVED_AND_WAITING");
 await new Promise(()=>setInterval(()=>{},1000));
});
