import { readFile, realpath, lstat } from "node:fs/promises";
import { resolve, relative, isAbsolute } from "node:path";
import { execFileSync } from "node:child_process";
import { gitBlob } from "../sieve_live/connector_review.mjs";
import { init,audit,configure,runJournaled,quarantine,ENGINE } from "./guarded.mjs";
const git=(...a)=>execFileSync("git",a,{encoding:"utf8"}).trim();
const root=await realpath(git("rev-parse","--show-toplevel"));
if(await realpath(process.cwd())!==root)throw Error("run from repository root");
const files=["sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs","sieve_live/connector_review.mjs","operational/feedback.mjs","operational/locator-challenger.mjs","operational/transfer.mjs","operational/pilot-results.json","operational/locator-challenger-results.json","operational/journal.mjs","operational/guarded.mjs","operational/infra-cli.mjs"];
for(const p of files){const st=await lstat(p);if(!st.isFile()||gitBlob(await readFile(p))!==git("rev-parse","HEAD:"+p))throw Error("dirty or untracked runtime input "+p);}
const rev=git("rev-parse","HEAD"),engine="r12:"+files.slice(0,3).map(p=>git("rev-parse","HEAD:"+p)).join(":");
if(engine!==ENGINE)throw Error("unqualified runtime identity");
const a=process.argv.slice(2),[cmd,path,expected,mode,taskPath,runId]=a;
if(!path)throw Error("usage: infra-cli.mjs init|verify|configure|run|quarantine LEDGER [EXPECTED_HEAD] [MODE] [TASK_JSON] [RUN_ID]");
let actual;
try{
 const leaf=await lstat(path);if(!leaf.isDirectory())throw Error("ledger path must be a real directory, not a symlink or special file");
 actual=await realpath(path);
}catch(e){if(e.code!=="ENOENT"||cmd!=="init")throw e;actual=resolve(await realpath(resolve(path,"..")),resolve(path).split("/").pop());}
const rel=relative(root,actual);
if(rel===""||(!rel.startsWith(".."+"/")&&rel!==".."&&!isAbsolute(rel)))throw Error("ledger must be outside repository");
let result;
if(cmd==="init"&&a.length===2)result={head:await init(actual)};
else if(cmd==="verify"&&(a.length===2||a.length===3))result=await audit(actual,expected);
else if(cmd==="configure"&&a.length===4)result=await configure(actual,expected,mode);
else if(cmd==="run"&&a.length===6){
 const b=await readFile(taskPath);if(b.length>8192)throw Error("task byte cap");
 result=await runJournaled(actual,expected,JSON.parse(b.toString("utf8")),{run_id:runId,revision:rev,engine},mode);
}else if(cmd==="quarantine"&&a.length===3)result=await quarantine(actual,expected);
else throw Error("invalid command/arguments");
console.log(JSON.stringify(result,null,2));
