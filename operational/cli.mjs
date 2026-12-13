import {mkdir,readdir,readFile,writeFile} from "node:fs/promises";
import {join} from "node:path";
import {execFileSync} from "node:child_process";
import {use,prepare} from "./feedback.mjs";
import {runDefault} from "../sieve_live/runtime_default_r12.mjs";
const args=process.argv.slice(2);
if(args.length!==6||args[0]!=="--task"||args[2]!=="--ledger"||args[4]!=="--run-id")throw Error("usage: node operational/cli.mjs --task task.json --ledger LOCAL_DIR --run-id UNIQUE_ID");
const git=(...a)=>execFileSync("git",a,{encoding:"utf8"}).trim();
const files=["sieve_live/runtime_default_r12.mjs","sieve_live/runtime_research_r12.mjs","sieve_live/connector_review.mjs","operational/feedback.mjs","operational/cli.mjs"];
execFileSync("git",["diff","--quiet","HEAD","--",...files]);
const meta={run_id:args[5],revision:git("rev-parse","HEAD"),engine:"r12:"+files.slice(0,3).map(p=>git("rev-parse","HEAD:"+p)).join(":")};
if(!/^[A-Za-z0-9_-]{1,80}$/.test(meta.run_id))throw Error("invalid run id");
const task=JSON.parse(await readFile(args[1],"utf8")),dir=args[3];
await mkdir(dir,{recursive:true,mode:0o700});
const names=await readdir(dir);
if(names.length>2000)throw Error("pilot ledger cap; review/archive locally");
const history=[];
for(const name of names.filter(n=>n.endsWith(".feedback.json")).sort())history.push(JSON.parse(await readFile(join(dir,name),"utf8")));
if(names.includes(meta.run_id+".intent.json"))throw Error("run already attempted; inspect intent and feedback");
const preflight=prepare(task,history,meta);
if(preflight.decision!=="RUN_BOUNDED"){console.log(JSON.stringify({preflight,feedback:null},null,2));process.exitCode=2;}else{
 await writeFile(join(dir,meta.run_id+".intent.json"),JSON.stringify({task,meta,preflight},null,2)+"\n",{flag:"wx",mode:0o600});
 const output=await use(task,history,meta,runDefault);
 await writeFile(join(dir,meta.run_id+".feedback.json"),JSON.stringify(output.feedback,null,2)+"\n",{flag:"wx",mode:0o600});
 console.log(JSON.stringify(output,null,2));
}
