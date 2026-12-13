// Bounded native network transport. No general public egress or credentials.
import http from "node:http";
import https from "node:https";
import {performance} from "node:perf_hooks";
const MAX_BYTES=16384;
const PROBE_KEYWORD="sieve-infra-transport-probe-ops008-frozen-7f31d9c4";
const PROBE_URLS=Object.freeze({
 github:"https://api.github.com/search/repositories?q="+encodeURIComponent(PROBE_KEYWORD+" in:name,description,readme")+"&per_page=5&page=1",
 npm:"https://registry.npmjs.org/-/v1/search?text="+encodeURIComponent(PROBE_KEYWORD)+"&size=5"
});
const FAILURE_REASONS=Object.freeze(["DEADLINE_BEFORE_DISPATCH","TIMEOUT","NETWORK_ERROR","REDIRECT_BLOCKED","HTTP_STATUS","BODY_LIMIT","CONTENT_ENCODING","INVALID_LENGTH","INCOMPLETE_RESPONSE"]);
const fail=(reason,http=null,request_started=true)=>({status:"UNKNOWN",reason,http,request_started});
function boundedRequest(protocol,options,deadline,timeout){
 const wait=Math.min(timeout,Math.floor(deadline-performance.now()));
 if(!Number.isFinite(wait)||wait<=0)return Promise.resolve(fail("DEADLINE_BEFORE_DISPATCH",null,false));
 return new Promise(resolve=>{
  let req,res,timer,done=false,started=false,status=null,n=0;
  const chunks=[];
  const finish=(out,destroy=false)=>{
   if(done)return;done=true;clearTimeout(timer);
   if(destroy){res?.destroy();req?.destroy();}
   resolve(out);
  };
  const reject=(reason)=>finish(fail(reason,status,started),true);
  timer=setTimeout(()=>reject("TIMEOUT"),wait);
  try{
   const send=protocol==="https"?https.request:http.request;
   req=send({...options,method:"GET",agent:false,headers:{"User-Agent":"SIEVE-OPS-INFRA-008","Accept":"application/json, text/plain;q=0.9, */*;q=0.1","Accept-Encoding":"identity","Connection":"close"},maxHeaderSize:16384},r=>{
    res=r;status=r.statusCode??null;
    r.on("error",()=>reject("INCOMPLETE_RESPONSE"));
    r.on("aborted",()=>reject("INCOMPLETE_RESPONSE"));
    if(status>=300&&status<400)return reject("REDIRECT_BLOCKED");
    if(status!==200)return reject("HTTP_STATUS");
    const enc=r.headers["content-encoding"];
    if(enc!==undefined&&enc.toLowerCase()!=="identity")return reject("CONTENT_ENCODING");
    const len=r.headers["content-length"];
    if(len!==undefined&&(!/^\d+$/.test(len)||!Number.isSafeInteger(Number(len))))return reject("INVALID_LENGTH");
    if(len!==undefined&&Number(len)>MAX_BYTES)return reject("BODY_LIMIT");
    r.on("data",b=>{
     if(done)return;
     n+=b.length;
     if(n>MAX_BYTES)return reject("BODY_LIMIT");
     chunks.push(b);
    });
    r.on("end",()=>{
     if(!r.complete||len!==undefined&&n!==Number(len))return reject("INCOMPLETE_RESPONSE");
     if(performance.now()>deadline)return reject("TIMEOUT");
     finish({status:"FETCHED",http:200,bytes:Buffer.concat(chunks,n),request_started:started});
    });
   });
   req.on("error",()=>reject("NETWORK_ERROR"));
   started=true;req.end();
  }catch{reject("NETWORK_ERROR");}
 });
}
function loopbackRequest(port,logicalUrl,deadline,timeout){
 if(!Number.isInteger(port)||port<1024||port>65535||typeof logicalUrl!=="string"||logicalUrl.length>1024)throw Error("invalid loopback endpoint");
 return boundedRequest("http",{hostname:"127.0.0.1",port,path:"/receipt/"+Buffer.from(logicalUrl).toString("base64url")},deadline,timeout);
}
function publicProbeRequest(route,url,deadline,timeout){
 if(!Object.hasOwn(PROBE_URLS,route)||url!==PROBE_URLS[route])throw Error("public egress not in frozen probe allowlist");
 const u=new URL(url);
 return boundedRequest("https",{hostname:u.hostname,port:443,path:u.pathname+u.search,servername:u.hostname,rejectUnauthorized:true},deadline,timeout);
}
export {MAX_BYTES,PROBE_KEYWORD,PROBE_URLS,FAILURE_REASONS,loopbackRequest,publicProbeRequest};
