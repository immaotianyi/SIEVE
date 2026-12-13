// Explicit opt-in proposal trial; not an active registry update or release.
import {runTask} from "../sieve_live/runtime_research_r12.mjs";
import {OFFICIAL,CREDIT} from "../sieve_live/runtime_default_r12.mjs";
import {gitBlob} from "../sieve_live/connector_review.mjs";
import {target,queue} from "./feedback.mjs";
import {readFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
function makeProposal(record,official=OFFICIAL){
 const f=record?.output?.feedback,l=record?.locator_check;
 if(record?.schema!=="SIEVE-OPS-PILOT-RESULT-1"||record.promotion!=="NONE"||record.human_approval!=="NOT_GIVEN"||!f||f.diagnosis?.code!=="UNRECOGNIZED_LOCATOR"||f.task?.context!=="known-official-runtime-document"||f.task?.split!=="evaluation")throw Error("no eligible unresolved feedback");
 queue([f]);
 if(l?.status!=="PINNED_DECLARATION_LOCATED"||l.repo!==official.repo||l.commit!==official.commit||l.path!==f.task.doc_hint||!/^[a-z0-9_-]+\.md$/.test(l.path?.split("/").pop()??"")||!/^doc\/api\/[a-z0-9_-]+\.md$/.test(l.path??"")||Object.hasOwn(official.docs,l.path)||! /^[0-9a-f]{40}$/.test(l.computed_blob??"")||l.connector_blob!==l.computed_blob||!Number.isInteger(l.size)||l.size<=0||l.size>400000||!f.task.allowed_apis.includes(l.anchor?.symbol)||!Number.isInteger(l.anchor?.line)||l.anchor.line<1)throw Error("locator evidence not eligible");
 return {schema:"SIEVE-LOCATOR-PROPOSAL-1",id:"LOCATOR-"+l.computed_blob.slice(0,12),target:f.target,feedback_run:f.run_id,feedback_revision:f.revision,repo:official.repo,repo_id:official.repo_id,commit:official.commit,path:l.path,blob:l.computed_blob,size:l.size,anchor:l.anchor,status:"CHALLENGER_ONLY",promotion:"NONE",human_approval:"NOT_GIVEN"};
}

async function runLocatorChallenge(record,t,transport=nativePinnedLocatorTransport){
 const proposal=makeProposal(record);
 if(target(t)!==proposal.target||t.split!=="evaluation")throw Error("outside exact feedback target");
 const overlay={...OFFICIAL,docs:{...OFFICIAL.docs,[proposal.path]:{sha:proposal.blob,size:proposal.size}}};
 let calls=0,denied=0;
 const bounded=async(kind,args)=>{
  if(kind!=="pinned_doc"||args.repo!==proposal.repo||args.commit!==proposal.commit||args.path!==proposal.path||calls>=1){denied++;throw Error("challenger denied out-of-contract acquisition")}
  calls++;return transport(kind,args);
 };
 const result=await runTask(t,overlay,bounded,{policy:"candidate",ledger:CREDIT});
 return {proposal,result,actual_external_calls:calls,denied_attempts:denied,default_modified:false,promotion:"NONE",human_approval:"NOT_GIVEN"};
}

async function nativePinnedLocatorTransport(kind,args){
 if(kind!=="pinned_doc"||args.repo!==OFFICIAL.repo||args.commit!==OFFICIAL.commit||!/^doc\/api\/[a-z0-9_-]+\.md$/.test(args.path))throw Error("unapproved locator");
 const response=await fetch("https://raw.githubusercontent.com/"+args.repo+"/"+args.commit+"/"+args.path,{redirect:"error",signal:AbortSignal.timeout(20000),headers:{"User-Agent":"SIEVE-operator-locator-challenger"}});
 if(!response.ok||!response.body)throw Error("HTTP "+response.status);
 const reader=response.body.getReader(),parts=[];let size=0;
 while(true){const x=await reader.read();if(x.done)break;size+=x.value.length;if(size>400000){await reader.cancel();throw Error("response size limit")}parts.push(Buffer.from(x.value))}
 const bytes=Buffer.concat(parts);return {sha:gitBlob(new Uint8Array(bytes)),content:bytes.toString("base64")};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){if(process.argv.length!==6||process.argv[2]!=="--record"||process.argv[4]!=="--task")throw Error("usage: node operational/locator-challenger.mjs --record result.json --task task.json");const r=JSON.parse(await readFile(process.argv[3],"utf8")),t=JSON.parse(await readFile(process.argv[5],"utf8"));console.log(JSON.stringify(await runLocatorChallenge(r,t),null,2));}
export {makeProposal,runLocatorChallenge};
