// Native POSIX fault-test child. No real network or production inputs.
import {execFileSync} from "node:child_process";
import {runJournaled,ENGINE} from "./guarded.mjs";
const [dir,head,phase,method]=process.argv.slice(2);
const task={id:"FAULT",split:"evaluation",context:"known-official-runtime-document",doc_hint:null,allowed_apis:["AbortSignal.any"]};
let calls=0,signals=0;
process.on("SIGXFSZ",()=>{signals++;});
function limit(n){
 if(method==="inherited")return; // Child already bounded by the test parent at exec.
 execFileSync("prlimit",["--pid",String(process.pid),"--fsize="+n+":"+n]);
}
try{
 if(phase==="before")limit(256);
 await runJournaled(dir,head,task,{run_id:"FAULT-"+phase,revision:"a".repeat(40),engine:ENGINE},"default",async()=>{
  calls++;
  if(phase==="after")limit(512);
  return {items:[],total_count:0,incomplete_results:false};
 });
 console.log("SIEVE_RLIMIT "+JSON.stringify({phase,calls,unexpected_success:true,signals}));process.exitCode=43;
}catch(e){
 console.log("SIEVE_RLIMIT "+JSON.stringify({phase,calls,code:e.code??null,error:String(e),signals}));
 process.exitCode=e.code==="EFBIG"?42:44;
}
