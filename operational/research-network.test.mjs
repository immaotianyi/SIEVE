import test from "node:test";
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {once} from "node:events";
import {mkdtemp,rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {performance} from "node:perf_hooks";
import {initLoopbackResearch,initResearch,auditResearch,runResearchLoopback,runResearchFixture,runResearchPublicProbe} from "./research-adapter.mjs";
import {loopbackRequest,publicProbeRequest,PROBE_URLS,MAX_BYTES} from "./research-transport.mjs";
import {task,fixture,json,repo} from "./research-fixtures.mjs";
import {readJournal} from "./journal.mjs";
const urlFrom=req=>Buffer.from(req.url.slice("/receipt/".length),"base64url").toString();
async function temp(t){const p=await mkdtemp(join(tmpdir(),"sieve-network-"));t.after(()=>rm(p,{recursive:true,force:true}));return p;}
async function serve(t,handler){
 const server=createServer(handler);server.listen(0,"127.0.0.1");await once(server,"listening");
 t.after(()=>{server.closeAllConnections();return new Promise(resolve=>server.close(resolve));});
 return server.address().port;
}
const write=(res,receipt)=>{res.statusCode=200;res.end(Buffer.from(receipt.base64,"base64"));};
test("actual socket R13 both routes, reservations visible at server, bytes retained and replay makes no sockets",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task(),f=fixture(x);
 let calls=0,seen=[],failed=null;
 const port=await serve(t,async(req,res)=>{
  try{calls++;const url=urlFrom(req),j=await readJournal(d),last=j.events.at(-1);
   assert.equal(last.type,"RESEARCH_RESERVED");assert.equal(last.payload.url,url);seen.push(url);write(res,f[url]);
  }catch(e){failed=e;res.statusCode=500;res.end();}
 });
 let head=await initLoopbackResearch(d,port,40,1000,10000);
 const a=await runResearchLoopback(d,head,x,"github","G",Object.keys(f));head=a.head;
 const b=await runResearchLoopback(d,head,x,"npm","N",Object.keys(f));head=b.head;
 assert.ifError(failed);assert.equal(a.decision,"SOURCE_REVIEW_ONLY");assert.equal(b.decision,"SOURCE_REVIEW_ONLY");
 assert.equal(a.network_request_starts,8);assert.equal(b.network_request_starts,7);assert.equal(calls,15);
 const state=await auditResearch(d,head);assert.equal(state.request_starts,15);assert.equal(state.spent,15);assert.equal(state.completed,2);assert.equal(calls,15);
 const j=await readJournal(d);for(const e of j.events.filter(e=>e.type==="RESEARCH_RESPONSE"))assert.equal(e.payload.receipt.request_started,true);
 assert.equal(a.external_requests+b.external_requests,0);
 console.log("SIEVE_NETWORK_LOOPBACK "+JSON.stringify({server_requests:calls,github:a.charged,npm:b.charged,reservations_before_server:seen.length,raw_receipts:j.events.filter(e=>e.type==="RESEARCH_RESPONSE").length,replay_additional_requests:0,scope:state.scope}));
});
test("redirect not followed, subsequent candidate stopped, no secret response body retained",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task(),f=fixture(x),search=Object.keys(f).find(k=>k.includes("/search/repositories"));
 const second="sieve-fixture/beta",meta="https://api.github.com/repos/"+repo,secondMeta="https://api.github.com/repos/"+second;
 let calls=[];
 const port=await serve(t,(req,res)=>{const url=urlFrom(req);calls.push(url);
  if(url===search)return write(res,json({items:[{id:1,full_name:repo,archived:false},{id:2,full_name:second,archived:false}]}));
  res.writeHead(302,{Location:"http://127.0.0.1:"+port+"/unexpected"});res.end("DO_NOT_RETAIN");
 });
 const head=await initLoopbackResearch(d,port,20,1000,5000),out=await runResearchLoopback(d,head,x,"github","REDIRECT",[search,meta,secondMeta]);
 assert.deepEqual(calls,[search,meta]);assert.equal(out.charged,2);assert.equal(out.denied,1);assert.equal(out.decision,"HOLD_UNKNOWN");
 const j=await readJournal(d),err=j.events.filter(e=>e.type==="RESEARCH_RESPONSE").at(-1).payload.receipt;
 assert.deepEqual(err,{status:"UNKNOWN",reason:"REDIRECT_BLOCKED",http:302,request_started:true});
 assert.equal(j.events.find(e=>e.type==="RESEARCH_DENIED").payload.reason,"NETWORK_STOPPED");
 assert.equal(JSON.stringify(j.events).includes("DO_NOT_RETAIN"),false);
 assert.equal((await auditResearch(d,out.head)).request_starts,2);
 console.log("SIEVE_NETWORK_REDIRECT "+JSON.stringify({server_requests:calls.length,redirect_followed:false,subsequent_denied:out.denied,error_body_retained:false}));
});
test("real chunked oversize, declared oversize, compressed response and HTTP failure are bounded",async t=>{
 const p=await temp(t),x=task(),f=fixture(x),url=Object.keys(f).find(k=>k.includes("/-/v1/search")),results=[];
 for(const [variant,reason] of [["chunked","BODY_LIMIT"],["declared","BODY_LIMIT"],["compressed","CONTENT_ENCODING"],["rate","HTTP_STATUS"]]){
  const d=join(p,variant);let requests=0;
  const port=await serve(t,(req,res)=>{requests++;
   if(variant==="declared"){res.writeHead(200,{"Content-Length":MAX_BYTES+1});res.end("x");}
   else if(variant==="chunked"){res.writeHead(200,{"Transfer-Encoding":"chunked"});res.write(Buffer.alloc(MAX_BYTES,65));res.end("X");}
   else if(variant==="compressed"){res.writeHead(200,{"Content-Encoding":"gzip"});res.end("not decoded");}
   else{res.writeHead(429);res.end("REJECTED_BODY");}
  });
  const head=await initLoopbackResearch(d,port,20,1000,5000),out=await runResearchLoopback(d,head,x,"npm","F",[url]);
  const j=await readJournal(d),r=j.events.find(e=>e.type==="RESEARCH_RESPONSE").payload.receipt;
  assert.equal(r.reason,reason);assert.equal(r.request_started,true);assert.equal("base64" in r,false);
  assert.equal(out.charged,1);assert.equal(out.decision,"HOLD_UNKNOWN");assert.equal(requests,1);
  assert.equal((await auditResearch(d,out.head)).network_failures,1);
  results.push({variant,reason:r.reason,requests,body_retained:false});
 }
 console.log("SIEVE_NETWORK_BODY_FAULTS "+JSON.stringify(results));
});
test("absolute timeout despite trickling bytes; expired deadline never starts request; no external fallback",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task(),url=Object.keys(fixture(x)).find(k=>k.includes("/-/v1/search"));let calls=0;
 const port=await serve(t,(req,res)=>{calls++;res.writeHead(200);res.write("{");const timer=setInterval(()=>res.write(" "),15);res.on("close",()=>clearInterval(timer));});
 const expired=await loopbackRequest(port,url,performance.now()-1,100);
 assert.equal(expired.reason,"DEADLINE_BEFORE_DISPATCH");assert.equal(expired.request_started,false);assert.equal(calls,0);
 const head=await initLoopbackResearch(d,port,20,100,3000),begin=performance.now(),out=await runResearchLoopback(d,head,x,"npm","T",[url]),elapsed=performance.now()-begin;
 const j=await readJournal(d),r=j.events.find(e=>e.type==="RESEARCH_RESPONSE").payload.receipt;
 assert.equal(r.reason,"TIMEOUT");assert.equal(out.charged,1);assert.equal(calls,1);assert.ok(elapsed<2500);
 assert.equal((await auditResearch(d,out.head)).request_starts,1);
 console.log("SIEVE_NETWORK_TIMEOUT "+JSON.stringify({reason:r.reason,server_requests:calls,expired_request_started:false,elapsed_ms:Math.round(elapsed)}));
});
test("malformed JSON body retained, missing allowlist stops before reservation, cross-scope calls rejected",async t=>{
 const p=await temp(t),d=join(p,"ledger"),fdir=join(p,"fixture"),x=task(),f=fixture(x),url=Object.keys(f).find(k=>k.includes("/-/v1/search"));
 let calls=0;const port=await serve(t,(req,res)=>{calls++;res.end("not valid JSON");});
 let head=await initLoopbackResearch(d,port,40,1000,5000);
 const out=await runResearchLoopback(d,head,x,"npm","BAD",[url]);head=out.head;
 assert.equal(out.decision,"HOLD_UNKNOWN");assert.equal(out.charged,1);assert.equal(calls,1);
 const j=await readJournal(d),r=j.events.find(e=>e.type==="RESEARCH_RESPONSE").payload.receipt;
 assert.equal(Buffer.from(r.base64,"base64").toString(),"not valid JSON");
 assert.equal((await auditResearch(d,head)).completed,1);
 const next=await runResearchLoopback(d,head,task("B","unapproved fixture"),"npm","B",[url]);
 assert.equal(next.charged,0);assert.equal(next.denied,1);assert.equal(calls,1);
 await assert.rejects(runResearchFixture(d,next.head,x,"github","C",f),/transport scope mismatch/);
 const fh=await initResearch(fdir,20);
 await assert.rejects(runResearchLoopback(fdir,fh,x,"npm","D",[url]),/transport scope mismatch/);
 await assert.rejects(runResearchPublicProbe(d,next.head,"npm"),/transport scope mismatch/);
 assert.throws(()=>publicProbeRequest("github",url,performance.now()+100,100),/allowlist/);
});
test("loopback connection refusal recorded once as unknown and replay stays offline",async t=>{
 const p=await temp(t),d=join(p,"ledger"),x=task(),url=Object.keys(fixture(x)).find(k=>k.includes("/-/v1/search"));
 const server=createServer();server.listen(0,"127.0.0.1");await once(server,"listening");const port=server.address().port;await new Promise(r=>server.close(r));
 const head=await initLoopbackResearch(d,port,20,500,3000),out=await runResearchLoopback(d,head,x,"npm","REFUSED",[url]);
 const j=await readJournal(d),r=j.events.find(e=>e.type==="RESEARCH_RESPONSE").payload.receipt;
 assert.equal(r.reason,"NETWORK_ERROR");assert.equal(out.charged,1);assert.equal(out.decision,"HOLD_UNKNOWN");
 const v=await auditResearch(d,out.head);assert.equal(v.request_starts,1);assert.equal(v.network_failures,1);
});
