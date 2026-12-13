import test from "node:test";
import assert from "node:assert/strict";
import {mkdtemp,rm,readFile,writeFile,symlink,chmod,copyFile,mkdir} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createHash,generateKeyPairSync,sign} from "node:crypto";
import {spawnSync} from "node:child_process";
import {createServer} from "node:http";
import {once} from "node:events";
import {initResearch,initLoopbackResearch,initPublicProbe,runResearchFixture,runResearchLoopback,auditResearch} from "./research-adapter.mjs";
import {exportCapsule,verifyCapsule,loadCapsule} from "./evidence-capsule.mjs";
import {deriveProposal,initReview,auditReview,reviewMessage,configureReview,runReviewedFixture} from "./research-review.mjs";
import {canon,digest,readJournal} from "./journal.mjs";
import {task,fixture,json} from "./research-fixtures.mjs";

const sha=b=>createHash("sha256").update(b).digest("hex");
const search=(x,route)=>Object.keys(fixture(x)).find(k=>route==="npm"?k.includes("/-/v1/search"):k.includes("/search/repositories"));
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-capsule-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
async function noHit(p,x=task(),route="npm"){
 const ledger=join(p,"source"),head=await initResearch(ledger,40),url=search(x,route);
 const out=await runResearchFixture(ledger,head,x,route,"SOURCE",{[url]:json(route==="npm"?{objects:[]}:{items:[]})});
 const path=join(p,"source.json"),pack=await exportCapsule(ledger,out.head,path);
 return {path,hash:pack.capsule_sha256,head:out.head,run_id:"SOURCE"};
}
const keypair=()=>{const k=generateKeyPairSync("ed25519");return {...k,encoded:k.publicKey.export({format:"der",type:"spki"}).toString("base64")};};
async function auth(path,head,action,p,k){const m=await reviewMessage(path,head,action,p);return {message:m.message,signature:sign(null,Buffer.from(m.signing_payload_utf8),k.privateKey).toString("base64")};}
test("native loopback bytes exported, copied to new directory, original deleted and verified by separate CLI process",async t=>{
 const p=await temp(t),ledger=join(p,"ledger"),x=task(),f=fixture(x);let requests=0;
 const server=createServer((req,res)=>{requests++;const url=Buffer.from(req.url.slice("/receipt/".length),"base64url").toString();res.end(Buffer.from(f[url].base64,"base64"));});
 server.listen(0,"127.0.0.1");await once(server,"listening");
 t.after(()=>{server.closeAllConnections();server.close();});
 const head=await initLoopbackResearch(ledger,server.address().port,40,1000,10000);
 const out=await runResearchLoopback(ledger,head,x,"npm","RUN",Object.keys(f));
 assert.equal(out.decision,"SOURCE_REVIEW_ONLY");assert.equal(requests,7);
 const destination=join(p,"pack.json"),exported=spawnSync(process.execPath,["operational/evidence-cli.mjs","export",ledger,out.head,destination],{encoding:"utf8",timeout:10000});
 assert.ifError(exported.error);assert.equal(exported.status,0,exported.stderr);const cap=JSON.parse(exported.stdout);
 const p2=join(p,"new");await mkdir(p2,{mode:0o700});const copy=join(p2,"copy.json");await copyFile(destination,copy);await chmod(copy,0o600);
 await rm(ledger,{recursive:true});await rm(destination);await new Promise(resolve=>server.close(resolve));
 const verified=spawnSync(process.execPath,["operational/evidence-cli.mjs","verify",copy,cap.capsule_sha256,out.head],{encoding:"utf8",timeout:10000});
 assert.ifError(verified.error);assert.equal(verified.status,0,verified.stderr);assert.deepEqual(JSON.parse(verified.stdout),cap);
 const body=await readFile(copy);assert.equal(sha(body),cap.capsule_sha256);assert.equal(cap.request_starts,7);assert.equal(cap.resumable,false);
 assert.equal(requests,7);assert.equal(cap.adoption,"BLOCKED");
 console.log("SIEVE_CAPSULE_PORTABILITY "+JSON.stringify({original_deleted:true,separate_process:true,requests,retained_responses:7,additional_requests:0,bytes:body.length,sha256:cap.capsule_sha256,scope:cap.scope,resumable:cap.resumable}));
});
test("private exclusive publication, wrong hash/head, symlink, loose permissions and scope rejected",async t=>{
 const p=await temp(t),s=await noHit(p),ledger=join(p,"source"),pub=join(p,"public"),ph=await initPublicProbe(pub);
 await assert.rejects(exportCapsule(ledger,s.head,s.path),/EEXIST/);
 await assert.rejects(verifyCapsule(s.path,"0".repeat(64),s.head),/digest mismatch/);
 await assert.rejects(verifyCapsule(s.path,s.hash,"0".repeat(64)),/header mismatch/);
 const link=join(p,"alias");await symlink(s.path,link);await assert.rejects(verifyCapsule(link,s.hash,s.head),/private owned regular file/);
 await chmod(s.path,0o644);await assert.rejects(verifyCapsule(s.path,s.hash,s.head),/private owned regular file/);await chmod(s.path,0o600);
 await assert.rejects(exportCapsule(pub,ph,join(p,"public.json")),/not authorized/);
 await assert.rejects(verifyCapsule(s.path,null,s.head),/external capsule digest/);
});
test("runtime drift, forged response chain and report substitution rejected after outer rehash",async t=>{
 const p=await temp(t),s=await noHit(p),original=JSON.parse(await readFile(s.path,"utf8"));
 for(const mode of ["runtime","receipt","report"]){
  const o=structuredClone(original);
  if(mode==="runtime")o.runtime.files[0].sha256="0".repeat(64);
  else{
   const i=o.events.findIndex(e=>e.type===(mode==="receipt"?"RESEARCH_RESPONSE":"RESEARCH_FINISH"));
   if(mode==="receipt")o.events[i].payload.receipt=json({objects:[{package:{name:"bogus",version:"1.0.0"}}]});
   else o.events[i].payload.report.status="SOURCE_REVIEW_ONLY";
   for(let k=i;k<o.events.length;k++){const e=o.events[k];e.prev=o.events[k-1].hash;const {hash,...rest}=e;e.hash=digest(rest);}
   o.head=o.events.at(-1).hash;
  }
  const b=Buffer.from(canon(o)+"\n"),path=join(p,mode);await writeFile(path,b,{mode:0o600});
  await assert.rejects(verifyCapsule(path,sha(b),o.head),mode==="runtime"?/runtime identity mismatch/:mode==="receipt"?/frozen manifest/:/differs from byte receipt replay/);
 }
});
test("actual signed restrictive hold applied in next fixture ledger, wrong key/scope/replay rejected, revoke terminal",async t=>{
 const p=await temp(t),x=task(),s=await noHit(p,x),proposal=await deriveProposal(s.path,s.hash,s.head,s.run_id),k=keypair(),wrong=keypair();
 const review=join(p,"review"),other=join(p,"other-review"),target=join(p,"target");let rh=await initReview(review,k.encoded),oh=await initReview(other,k.encoded),th=await initResearch(target,40);
 const signature=await auth(review,rh,"ADMIT_HOLD",proposal,k);
 await assert.rejects(configureReview(review,rh,"ADMIT_HOLD",proposal,null,s),/signed review/);
 await assert.rejects(configureReview(review,rh,"ADMIT_HOLD",proposal,await auth(review,rh,"ADMIT_HOLD",proposal,wrong),s),/signature/);
 await assert.rejects(configureReview(other,oh,"ADMIT_HOLD",proposal,signature,s),/authorization/);
 const modified={...proposal,target:"0".repeat(64)};
 await assert.rejects(configureReview(review,rh,"ADMIT_HOLD",modified,await auth(review,rh,"ADMIT_HOLD",modified,k),s),/does not match/);
 const old=rh;rh=(await configureReview(review,rh,"ADMIT_HOLD",proposal,signature,s)).head;
 await assert.rejects(configureReview(review,rh,"ADMIT_HOLD",proposal,signature,s),/authorization/);
 await assert.rejects(auditReview(review,old),/expected head/);
 await assert.rejects(runReviewedFixture(review,rh,target,th,x,"npm","NO_SOURCE",fixture(x)),/active hold evidence/);
 const held=await runReviewedFixture(review,rh,target,th,{...x,id:"RENAMED"},"npm","HELD",fixture(x),s);
 assert.equal(held.decision,"HOLD_REVIEWED_EXACT_TARGET");assert.equal(held.charged,0);assert.equal(held.head,th);assert.equal((await auditResearch(target,th)).events,1);
 const different=task("DIFFERENT","different fixture");
 const out=await runReviewedFixture(review,rh,target,th,different,"github","OTHER",fixture(different));
 assert.equal(out.decision,"SOURCE_REVIEW_ONLY");th=out.head;
 const revoke=await auth(review,rh,"REVOKE_HOLD",proposal,k);
 rh=(await configureReview(review,rh,"REVOKE_HOLD",proposal,revoke,null)).head;
 const state=await auditReview(review,rh);assert.equal(state.active.length,0);assert.equal(state.revoked.length,1);
 await assert.rejects(configureReview(review,rh,"ADMIT_HOLD",proposal,await auth(review,rh,"ADMIT_HOLD",proposal,k),s),/permanently revoked/);
 console.log("SIEVE_REVIEW_HOLD "+JSON.stringify({wrong_key_rejected:true,forged_proposal_rejected:true,cross_ledger_rejected:true,replay_rejected:true,renamed_target_calls:held.charged,other_task_calls:out.charged,revoked:state.revoked.length,active_after_revoke:state.active.length,semantic_credit:state.semantic_credit}));
});
test("lexical source success or critical result cannot be admitted as experience; missing reviewer blocked",async t=>{
 const p=await temp(t),x=task();
 await assert.rejects(initReview(join(p,"unsigned"),null),/reviewer key required/);
 for(const [variant,reason] of [["normal","not eligible"],["tamper","unqualified source"]]){
  const ledger=join(p,variant),head=await initResearch(ledger,40),out=await runResearchFixture(ledger,head,x,"npm","A",fixture(x,variant));
  const path=join(p,variant+".json"),cap=await exportCapsule(ledger,out.head,path);
  await assert.rejects(deriveProposal(path,cap.capsule_sha256,out.head,"A"),new RegExp(reason));
 }
});
