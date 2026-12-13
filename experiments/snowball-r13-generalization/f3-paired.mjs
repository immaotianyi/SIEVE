// F3 exact same input to both complete open-package source-acquisition entries.
import {readFile} from "node:fs/promises";
import {runOpen as baseline} from "../../sieve_live/general_research_r13.mjs";
import {runOpen as challenger,repoLocator,safeDirectory} from "../../sieve_live/general_research_r13_v2.mjs";
const contract=JSON.parse(await readFile(new URL("./f3-contract.json",import.meta.url),"utf8"));
if(contract.id!=="R13-F3-LOCATOR-CORRECTION-01")throw Error("wrong contract");
const positives=[
 ["owner/repo",{repo:"owner/repo",directory:""}],
 ["github:owner/repo",{repo:"owner/repo",directory:""}],
 [{type:"git",url:"git+https://github.com/owner/repo.git",directory:"packages/tool"},{repo:"owner/repo",directory:"packages/tool"}],
 ["https://github.com/owner/repo.git",{repo:"owner/repo",directory:""}]
];
const negatives=["../repo","owner/..","https://github.com/owner/../repo","https://github.com/owner/%2e%2e/repo","https://github.com/owner/repo#different","https://github.com.evil.com/owner/repo","https://user@github.com/owner/repo","https://github.com:444/owner/repo","https://github.com/owner/repo?x=1","github:owner/..",{url:"owner/repo",directory:"../pkg"},{url:"owner/repo",directory:"packages//tool"},{url:"owner/repo",directory:"packages/%2e%2e"},{url:"owner/repo",directory:"/etc"},{url:"owner/repo",directory:"packages\\tool"},{url:"owner/repo",directory:null},{type:"svn",url:"owner/repo"}];
const checks=[...positives.map(([x,y])=>({input:x,expected:y,actual:repoLocator(x)})),...negatives.map(x=>({input:x,expected:null,actual:repoLocator(x)}))].map(x=>({...x,pass:JSON.stringify(x.expected)===JSON.stringify(x.actual)}));
console.log("R13_F3_CONTROLS_BEGIN");console.log(JSON.stringify({checks,pass:checks.filter(x=>x.pass).length,total:checks.length}));console.log("R13_F3_CONTROLS_END");
if(checks.some(x=>!x.pass))throw Error("controlled locator failure; no acquisition");
const t=contract.tasks.find(x=>x.id===process.argv[2]);if(!t)throw Error("unknown frozen task");
const deadline=Date.now()+contract.limits.per_task_deadline_ms;
const arms=[];
for(const [version,fn] of (["D01","N01","N03"].includes(t.id)?[["incumbent",baseline],["challenger",challenger]]:[["challenger",challenger],["incumbent",baseline]])){
 for(const route of ["github","npm"]){
  const arm=await fn({...t,context:"open-package-research"},route,undefined,{deadline});
  arms.push({version,...arm});
  console.log("R13_F3_ARM_BEGIN");console.log(JSON.stringify({version,...arm}));console.log("R13_F3_ARM_END");
 }
}
const total=arms.reduce((s,a)=>s+a.attempts,0);
console.log("R13_F3_TASK_BEGIN");console.log(JSON.stringify({id:t.id,split:t.split,attempts:total,arms:arms.map(a=>({version:a.version,route:a.route,status:a.status,attempts:a.attempts})),scope:"diagnostic source acquisition only; no capability grade"}));console.log("R13_F3_TASK_END");
if(arms.length!==4||total>60||arms.some(a=>a.attempts>15||a.status==="INTEGRITY_BLOCK"))process.exitCode=1;
