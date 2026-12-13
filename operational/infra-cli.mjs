import { readFile, realpath, lstat, open } from "node:fs/promises";
import { constants } from "node:fs";
import { resolve, relative, isAbsolute } from "node:path";
import { execFileSync } from "node:child_process";
import { gitBlob } from "../sieve_live/connector_review.mjs";
import { init,audit,configure,policyMessage,runJournaled,quarantine,ENGINE } from "./guarded.mjs";
const git=(...a)=>execFileSync("git",a,{encoding:"utf8"}).trim();
const root=await realpath(git("rev-parse","--show-toplevel"));
if(await realpath(process.cwd())!==root)throw Error("run from repository root");
const files=["sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs","sieve_live/connector_review.mjs","operational/feedback.mjs","operational/locator-challenger.mjs","operational/transfer.mjs","operational/pilot-results.json","operational/locator-challenger-results.json","operational/journal.mjs","operational/guarded.mjs","operational/infra-cli.mjs"];
for(const p of files){const st=await lstat(p);if(!st.isFile()||gitBlob(await readFile(p))!==git("rev-parse","HEAD:"+p))throw Error("dirty or untracked runtime input "+p);}
const rev=git("rev-parse","HEAD"),engine="r12:"+files.slice(0,3).map(p=>git("rev-parse","HEAD:"+p)).join(":");
if(engine!==ENGINE)throw Error("unqualified runtime identity");
const a=process.argv.slice(2),[cmd,path,expected,mode,taskPath,runId]=a;
if(!path)throw Error("usage: init LEDGER [LIMIT] [REVIEWER_SPKI_BASE64_FILE] | verify LEDGER [HEAD] | policy-message LEDGER HEAD MODE | configure LEDGER HEAD MODE [SIGNED_JSON] | run LEDGER HEAD MODE TASK_JSON RUN_ID | quarantine LEDGER HEAD");
async function input(p,max){
 const st=await lstat(p);if(!st.isFile()||st.size>max)throw Error("input type or byte cap");
 const f=await open(p,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
 try{
  const v=await f.stat();if(!v.isFile()||v.ino!==st.ino||v.dev!==st.dev||v.size!==st.size)throw Error("input identity changed");
  const b=Buffer.alloc(st.size+1);let n=0;
  while(n<b.length){const x=await f.read(b,n,b.length-n,n);if(x.bytesRead===0)break;n+=x.bytesRead;}
  if(n!==st.size||(await f.stat()).size!==st.size)throw Error("input size changed");
  return new TextDecoder("utf-8",{fatal:true}).decode(b.subarray(0,n));
 }finally{await f.close();}
}
let actual;
try{
 const leaf=await lstat(path);if(!leaf.isDirectory())throw Error("ledger path must be a real directory, not a symlink or special file");
 actual=await realpath(path);
}catch(e){if(e.code!=="ENOENT"||cmd!=="init")throw e;actual=resolve(await realpath(resolve(path,"..")),resolve(path).split("/").pop());}
const rel=relative(root,actual);
if(rel===""||(!rel.startsWith(".."+"/")&&rel!==".."&&!isAbsolute(rel)))throw Error("ledger must be outside repository");
let result;
if(cmd==="init"&&a.length>=2&&a.length<=4){
 if(a.length>=3&&!/^[1-9][0-9]{0,2}$/.test(expected))throw Error("invalid session request limit");
 result={head:await init(actual,a.length>=3?Number(expected):undefined,a.length===4?(await input(mode,256)).trim():null)};
}
else if(cmd==="verify"&&(a.length===2||a.length===3))result=await audit(actual,expected);
else if(cmd==="policy-message"&&a.length===4)result=await policyMessage(actual,expected,mode);
else if(cmd==="configure"&&(a.length===4||a.length===5))result=await configure(actual,expected,mode,a.length===5?JSON.parse(await input(taskPath,8192)):null);
else if(cmd==="run"&&a.length===6){
 result=await runJournaled(actual,expected,JSON.parse(await input(taskPath,8192)),{run_id:runId,revision:rev,engine},mode);
}else if(cmd==="quarantine"&&a.length===3)result=await quarantine(actual,expected);
else throw Error("invalid command/arguments");
console.log(JSON.stringify(result,null,2));
