function gitBlob(s){
 const bytes=Array.from(unescape(encodeURIComponent(s)),c=>c.charCodeAt(0)),b=Array.from("blob "+bytes.length+"\0",c=>c.charCodeAt(0)).concat(bytes),bits=b.length*8;
 b.push(128);while(b.length%64!==56)b.push(0);for(let i=7;i>=0;i--)b.push(Math.floor(bits/2**(i*8))&255);
 let H=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0];const rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let i=0;i<b.length;i+=64){const w=[];for(let j=0;j<16;j++)w[j]=((b[i+4*j]<<24)|(b[i+4*j+1]<<16)|(b[i+4*j+2]<<8)|b[i+4*j+3])>>>0;for(let j=16;j<80;j++)w[j]=rol(w[j-3]^w[j-8]^w[j-14]^w[j-16],1);let [a,c,d,e,f]=H;for(let j=0;j<80;j++){let q,k;if(j<20){q=(c&d)|(~c&e);k=0x5a827999}else if(j<40){q=c^d^e;k=0x6ed9eba1}else if(j<60){q=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc}else{q=c^d^e;k=0xca62c1d6}let v=(rol(a,5)+q+f+k+w[j])>>>0;f=e;e=d;d=rol(c,30);c=a;a=v}H=H.map((x,j)=>(x+[a,c,d,e,f][j])>>>0)}
 return{sha:H.map(x=>x.toString(16).padStart(8,"0")).join(""),size:bytes.length}
}

function repoOK(s){return typeof s==="string"&&/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(s)&&s.split("/").every(x=>x!=="."&&x!=="..")}

function numOK(n){return Number.isSafeInteger(n)&&n>0}

function shaOK(s){return typeof s==="string"&&/^[0-9a-f]{40}$/.test(s)}

function pathOK(s){return typeof s==="string"&&s.length<=512&&s.split("/").every(x=>x&&x!=="."&&x!=="..")&&!/[\x00-\x1f\\?#%]/.test(s)}

function locator(x,repo,kind){
 if(!x||typeof x!=="object")return null;
 const path=kind==="issue"?"issues":"pull";
 const allowed=[x.html_url,x.display_url,x.url].filter(v=>typeof v==="string");
 const nums=[];
 for(const u of allowed){
  let m=u.match(/^https:\/\/github\.com\/([^/]+\/[^/]+)\/(issues|pull)\/([1-9]\d*)\/?$/i);
  if(!m)m=u.match(/^https:\/\/api\.github\.com\/repos\/([^/]+\/[^/]+)\/(issues|pulls)\/([1-9]\d*)$/i);
  if(!m||m[1].toLowerCase()!==repo.toLowerCase())continue;
  if(kind==="issue"&&m[2]!=="issues")continue;
  if(kind==="pr"&&m[2]!=="pull"&&m[2]!=="pulls"&&!(m[2]==="issues"&&x.pull_request))continue;
  const n=Number(m[3]);if(numOK(n))nums.push(n);
 }
 if(!nums.length||new Set(nums).size!==1)return null;
 const n=nums[0];if(x.number!==undefined&&x.number!==n)return null;
 if(kind==="issue"&&x.pull_request)return null;
 return n;
}

function sensitive(x){return /\b(?:CVE[- ]?\d|vulnerabilit(?:y|ies)|security advisory|exploit|remote code execution|credential leak|password leak|token leak)\b/i.test(String(x?.title??"")+" "+String(x?.body??""))}

function safeShape(x){
 function object(v){
  if(!v||typeof v!=="object")return{type:v===null?"null":typeof v};
  const z={type:Array.isArray(v)?"array":"object",keys:Object.keys(v).slice(0,60).sort()};
  for(const k of ["number","id","state","event","sha","commit_id","merge_commit_sha","merged","closed_at","merged_at","created_at","status","truncated"]){const a=v[k];if(typeof a==="number"||typeof a==="boolean"||a===null||typeof a==="string"&&a.length<=100)z[k]=a}
  for(const k of ["html_url","url","display_url","repository_url"]){const a=v[k];if(typeof a==="string"&&/^https:\/\/(?:api\.)?github\.com\/[A-Za-z0-9_.\/-]+$/.test(a)&&a.length<=300)z[k]=a}
  if(v.source?.issue)z.source_issue=objectShallow(v.source.issue);
  if(v.closer)z.closer=objectShallow(v.closer);
  if(v.base?.repo)z.base_repo={full_name:repoOK(v.base.repo.full_name)?v.base.repo.full_name:null};
  return z
 }
 function objectShallow(v){return{keys:Object.keys(v).sort().slice(0,40),number:numOK(v.number)?v.number:null,html_url:typeof v.html_url==="string"&&/^https:\/\/github\.com\/[A-Za-z0-9_.\/-]+$/.test(v.html_url)?v.html_url:null,has_pull_request:!!v.pull_request}}
 if(Array.isArray(x))return{type:"array",count:x.length,items:x.slice(0,100).map(object)};
 const out=object(x);if(Array.isArray(x?.items)){out.item_count=x.items.length;out.items=x.items.slice(0,20).map(object)}if(Array.isArray(x?.files))out.file_count=x.files.length;return out;
}

function validTask(t){return t&&typeof t==="object"&&Object.keys(t).sort().join(",")==="budget,id,issue,kind,repo"&&typeof t.id==="string"&&/^[A-Za-z0-9_-]{1,80}$/.test(t.id)&&t.kind==="issue-closure-provenance"&&repoOK(t.repo)&&numOK(t.issue)&&numOK(t.budget)&&t.budget<=9}

function chooseFile(files){return files.filter(x=>x&&x.status!=="removed"&&shaOK(x.sha)&&pathOK(x.filename)&&!/\.(?:png|jpe?g|gif|webp|ico|pdf|zip|gz|whl|woff2?|ttf|so|dll|exe|bin|pkl|pyc|mp[34]|sqlite|db|npy|npz)$/i.test(x.filename)&&!/(?:^|\/)(?:\.env(?:\.|$)|secrets?(?:\/|\.|$)|credentials?(?:\/|\.|$)|id_rsa(?:\.|$))/i.test(x.filename)).sort((a,b)=>a.filename<b.filename?-1:a.filename>b.filename?1:0)[0]??null}

function closingKeyword(pr,repo,n){const q=repo.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");return new RegExp("\\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\\s*:?\\s*(?:https://github\\.com/"+q+"/issues/|"+q+"#|#)"+n+"(?!\\d)","i").test(String(pr.title??"")+" "+String(pr.body??""))}

function lifecycle(events,issue){
 if(!Array.isArray(events))return{error:"TIMELINE_UNAVAILABLE"};
 if(events.length>=100)return{error:"TIMELINE_PAGINATION_UNRESOLVED"};
 const changes=events.filter(x=>x?.event==="closed"||x?.event==="reopened").map(x=>({event:x,t:Date.parse(x.created_at)}));
 if(!changes.length||changes.some(x=>!Number.isFinite(x.t)))return{error:"STATE_TIMESTAMPS_UNBOUND"};
 changes.sort((a,b)=>a.t-b.t);
 let open=true,lastReopen=null,lastClose=null,closeCount=0,reopenCount=0,prev=-Infinity;
 for(const x of changes){
  if(x.t<=prev)return{error:"STATE_ORDER_AMBIGUOUS"};
  prev=x.t;
  if(x.event.event==="closed"){if(!open)return{error:"STATE_TRANSITION_INVALID"};open=false;lastClose=x;closeCount++}
  else{if(open)return{error:"STATE_TRANSITION_INVALID"};open=true;lastReopen=x;reopenCount++}
 }
 if(open||!lastClose)return{error:"FINAL_CLOSURE_UNBOUND"};
 const issueTime=Date.parse(issue.closed_at);
 if(!Number.isFinite(issueTime)||Math.abs(lastClose.t-issueTime)>2000)return{error:"FINAL_CLOSE_TIME_MISMATCH"};
 const crossEvents=events.filter(x=>x?.event==="cross-referenced");
 if(lastReopen&&crossEvents.some(x=>!Number.isFinite(Date.parse(x.created_at))))return{error:"CROSS_REFERENCE_TIME_UNBOUND"};
 const cross=crossEvents.filter(x=>{const t=Date.parse(x.created_at);return Number.isFinite(t)&&t<=lastClose.t&&(!lastReopen||t>=lastReopen.t)});
 const info={close_count:closeCount,reopen_count:reopenCount,last_reopen_at:lastReopen?.event.created_at??null,final_close_at:lastClose.event.created_at,final_close_event_id:lastClose.event.id??null,issue_closed_at:issue.closed_at,delta_ms:Math.abs(lastClose.t-issueTime),eligible_cross_reference_count:cross.length};
 return{info,final:lastClose.event,cross,lastReopen:lastReopen?.t??null,issueTime};
}

async function runTask(t,transport){
 const keys=["issue_identity","documented_closure_relationship","merged_change","pinned_changed_file","capability","licence","security","integration"];
 const claims=Object.fromEntries(keys.map(k=>[k,{status:"UNKNOWN",reason:"NOT_ESTABLISHED"}])),trace=[],seen=new Set(),findings=[];
 function finish(reason){
  const complete=keys.slice(0,4).every(k=>claims[k].status==="VERIFIED");
  return{schema:"R31-U1",task:validTask(t)?t:null,decision:complete?"REVIEW_SOURCE_ONLY":"HOLD_UNKNOWN",reason,claims,adoption:"BLOCKED",human_approval:"NOT_GIVEN",cost:{logical_calls:trace.length,budget:validTask(t)?t.budget:0},trace,review:{scope:"Documented maintainer action and pinned changed-file identity only; no claim of runtime behavior, correctness, safety, licence compatibility, or integration.",findings},audit:{status:complete?"NARROW_SOURCE_BOUND":"UNRESOLVED",stop:reason,failed_calls:trace.filter(x=>x.status!=="FETCHED").length,inflection:complete?null:{observed:reason,next:"Inspect retained response shape and evidence; do not treat UNKNOWN as verified."}}}
 }
 function verify(k,evidence){claims[k]={status:"VERIFIED",evidence}}
 if(!validTask(t))return finish("INVALID_OR_UNSUPPORTED_TASK");
 const r=t.repo,n=t.issue,root="https://api.github.com/repos/"+r;
 async function call(kind,location,args){
  const key=JSON.stringify([kind,location,args??null]);if(trace.length>=t.budget||seen.has(key))return{blocked:true};seen.add(key);
  const ev={ordinal:trace.length+1,kind,location,status:"ATTEMPTED"};trace.push(ev);
  try{const x=await transport(kind,location,args);ev.status="FETCHED";ev.shape=safeShape(x);return{x}}catch(e){ev.status="UNKNOWN";ev.error=String(e).slice(0,300);return{x:null}}
 }
 let q=await call("issue",root+"/issues/"+n);
 if(q.blocked)return finish("BUDGET_EXHAUSTED");
 let issue=q.x;if(!issue||locator(issue,r,"issue")!==n||issue.state!=="closed"||!issue.closed_at||!Number.isFinite(Date.parse(issue.closed_at)))return finish("ISSUE_IDENTITY_OR_STATE_UNBOUND");
 if(sensitive(issue))return finish("SENSITIVE_RECORD_NOT_PROCESSED");
 verify("issue_identity",{url:"https://github.com/"+r+"/issues/"+n,number:n,closed_at:issue.closed_at});
 q=await call("timeline",root+"/issues/"+n+"/timeline?per_page=100");
 if(q.blocked)return finish("BUDGET_EXHAUSTED");
 const state=lifecycle(q.x,issue);
 if(state.error)return finish(state.error);
 const closed=[state.final];
 findings.push({type:"LIFECYCLE",...state.info});
 const explicit=[...new Set(closed.flatMap(x=>[locator(x.closer,r,"pr"),locator(x.source?.issue,r,"pr"),locator(x.source?.pull_request,r,"pr")]).filter(x=>x!==null))];
 const cross=[...new Set(state.cross.map(x=>locator(x.source?.issue,r,"pr")).filter(x=>x!==null))];
 let prn=null,route=null;
 if(explicit.length>1)return finish("AMBIGUOUS_EXPLICIT_CLOSERS");
 if(explicit.length===1){prn=explicit[0];route="timeline_explicit"}
 else if(cross.length===1){prn=cross[0];route="timeline_cross_reference"}
 else if(cross.length>1)return finish("AMBIGUOUS_CROSS_REFERENCES");
 else{
  q=await call("pr_search","https://api.github.com/search/issues?q="+encodeURIComponent("repo:"+r+" is:pr is:merged \""+"#"+n+"\"")+"&per_page=10");
  if(q.blocked)return finish("BUDGET_EXHAUSTED");
  const candidates=Array.isArray(q.x?.items)?q.x.items.filter(x=>locator(x,r,"pr")!==null&&!sensitive(x)&&closingKeyword(x,r,n)):[];
  const ids=[...new Set(candidates.map(x=>locator(x,r,"pr")))];
  if(q.x?.incomplete_results===true||Number(q.x?.total_count)>10)return finish("SEARCH_INCOMPLETE");
  if(ids.length!==1)return finish(ids.length?"AMBIGUOUS_SEARCH_RESULTS":"NO_UNIQUE_CLOSING_PR");
  prn=ids[0];route="search_explicit_keyword";
 }
 q=await call("pr",root+"/pulls/"+prn);if(q.blocked)return finish("BUDGET_EXHAUSTED");
 const pr=q.x;if(!pr||locator(pr,r,"pr")!==prn||pr.base?.repo?.full_name?.toLowerCase()!==r.toLowerCase()||pr.merged!==true||!shaOK(pr.merge_commit_sha)||!Number.isFinite(Date.parse(pr.merged_at)))return finish("PR_IDENTITY_OR_MERGE_UNBOUND");
 if(sensitive(pr))return finish("SENSITIVE_RECORD_NOT_PROCESSED");
 const mergeTime=Date.parse(pr.merged_at);
 if(state.lastReopen!==null&&(mergeTime<state.lastReopen||mergeTime>state.issueTime+2000))return finish("PR_OUTSIDE_FINAL_LIFECYCLE");
 const commitMatch=state.final.commit_id===pr.merge_commit_sha;
 const delta=Math.abs(Date.parse(issue.closed_at)-Date.parse(pr.merged_at))/1000;
 const keyword=closingKeyword(pr,r,n);
 if(!(route==="timeline_explicit"||commitMatch||keyword&&delta<=300))return finish("CLOSURE_RELATIONSHIP_UNBOUND");
 verify("documented_closure_relationship",{route,pr:prn,explicit_closer:route==="timeline_explicit",closed_commit_matches_merge:commitMatch,closing_keyword:keyword,merge_close_delta_seconds:delta,lifecycle:state.info,qualification:"Documented relationship/corroboration, not runtime causal proof"});
 verify("merged_change",{url:"https://github.com/"+r+"/pull/"+prn,commit:pr.merge_commit_sha,merged_at:pr.merged_at});
 q=await call("commit",root+"/commits/"+pr.merge_commit_sha);if(q.blocked)return finish("BUDGET_EXHAUSTED");
 const cm=q.x;if(!cm||cm.sha!==pr.merge_commit_sha||!Array.isArray(cm.files)||!cm.files.length)return finish("MERGE_COMMIT_OR_FILES_UNBOUND");
 const file=chooseFile(cm.files);if(!file)return finish("NO_ELIGIBLE_CHANGED_TEXT_FILE");
 q=await call("pinned_file","https://raw.githubusercontent.com/"+r+"/"+cm.sha+"/"+file.filename.split("/").map(encodeURIComponent).join("/"),{repo:r,ref:cm.sha,path:file.filename});if(q.blocked)return finish("BUDGET_EXHAUSTED");
 if(typeof q.x?.content!=="string")return finish("PINNED_FILE_UNAVAILABLE");
 let hash;try{hash=gitBlob(q.x.content)}catch{return finish("PINNED_FILE_ENCODING_INVALID")}
 if(hash.size>2000000||hash.sha!==file.sha||q.x.sha!==undefined&&q.x.sha!==file.sha){trace[trace.length-1].binding={expected_blob:file.sha,recomputed_blob:hash.sha,size:hash.size};return finish("PINNED_FILE_HASH_MISMATCH")}
 trace[trace.length-1].binding={expected_blob:file.sha,recomputed_blob:hash.sha,size:hash.size};
 verify("pinned_changed_file",{url:"https://github.com/"+r+"/blob/"+cm.sha+"/"+file.filename,commit:cm.sha,path:file.filename,blob:hash.sha,size:hash.size,limitation:"One changed file, not proof that this file fixes the issue"});
 findings.push({type:"SOURCE_REVIEW",issue:n,pr:prn,route,merge_commit:cm.sha,file:file.filename});
 return finish("COMPLETE_NARROW_DOSSIER");
}

async function selftest(){
 const r="example/project",n=42,sha="a".repeat(40),contents="verified text\n",blob=gitBlob(contents).sha,time="2024-06-01T00:00:00Z";
 const t={id:"T",kind:"issue-closure-provenance",repo:r,issue:n,budget:9};
 const issue={number:n,html_url:"https://github.com/"+r+"/issues/"+n,state:"closed",closed_at:time,title:"example"};
 const pr={number:43,html_url:"https://github.com/"+r+"/pull/43",base:{repo:{full_name:r}},merged:true,merge_commit_sha:sha,merged_at:time,body:"Fixes #42"};
 const cross={event:"cross-referenced",created_at:"2024-05-31T00:00:00Z",source:{issue:{number:43,html_url:pr.html_url,pull_request:{}}}};
 const close={event:"closed",id:100,created_at:time,closer:{number:43,html_url:pr.html_url}};
 const cm={sha,files:[{filename:"src/a.txt",status:"modified",sha:blob}]};
 const normal={issue,timeline:[close],pr,commit:cm,pinned_file:{content:contents,sha:blob}};
 const oldClose={event:"closed",id:50,created_at:"2024-01-01T00:00:00Z",closer:{number:40,html_url:"https://github.com/"+r+"/pull/40"},commit_id:"b".repeat(40)};
 const reopened={event:"reopened",id:60,created_at:"2024-02-01T00:00:00Z"};
 const oldCross={...cross,created_at:"2023-12-01T00:00:00Z",source:{issue:{number:40,html_url:"https://github.com/"+r+"/pull/40",pull_request:{}}}};
 const finalCommit={event:"closed",id:100,created_at:time,commit_id:sha};
 const noCloser={event:"closed",id:100,created_at:time};
 const search={items:[{...pr,pull_request:{}}],total_count:1,incomplete_results:false};
 const results=[];
 async function test(id,patch,task,expect,check){let calls=0;const data={...normal,...patch};const out=await runTask(task,async k=>{calls++;if(data[k] instanceof Error)throw data[k];return data[k]});results.push({id,pass:out.reason===expect&&out.cost.logical_calls===calls&&calls<=((task?.budget&&task.budget<=9)?task.budget:9)&&out.adoption==="BLOCKED"&&out.human_approval==="NOT_GIVEN"&&Object.keys(out.claims).length===8&&["capability","licence","security","integration"].every(k=>out.claims[k].status==="UNKNOWN")&&(!check||check(out,calls)),actual:out.reason,calls,decision:out.decision})}
 const ok=o=>o.decision==="REVIEW_SOURCE_ONLY";
 const hold=o=>o.decision==="HOLD_UNKNOWN"&&o.claims.documented_closure_relationship.status==="UNKNOWN";
 await test("explicit_closer",{},t,"COMPLETE_NARROW_DOSSIER",ok);
 await test("commit_match",{timeline:[finalCommit,cross],pr:{...pr,body:""}},t,"COMPLETE_NARROW_DOSSIER",ok);
 await test("issue_identity",{issue:{...issue,number:44}},t,"ISSUE_IDENTITY_OR_STATE_UNBOUND",hold);
 await test("wrong_repo",{pr:{...pr,base:{repo:{full_name:"other/project"}}}},t,"PR_IDENTITY_OR_MERGE_UNBOUND",hold);
 await test("ambiguous",{timeline:[noCloser,cross,{...cross,source:{issue:{number:45,html_url:"https://github.com/"+r+"/pull/45",pull_request:{}}}}]},t,"AMBIGUOUS_CROSS_REFERENCES",hold);
 await test("file_unavailable",{pinned_file:null},t,"PINNED_FILE_UNAVAILABLE",o=>o.decision==="HOLD_UNKNOWN"&&o.claims.pinned_changed_file.status==="UNKNOWN");
 await test("transport_failure",{issue:new Error("transport blocked")},t,"ISSUE_IDENTITY_OR_STATE_UNBOUND",o=>o.trace[0].status==="UNKNOWN");
 await test("unsupported",{}, {...t,kind:"other"},"INVALID_OR_UNSUPPORTED_TASK",(o,c)=>c===0);
 await test("malformed",{}, {...t,issue:0},"INVALID_OR_UNSUPPORTED_TASK",(o,c)=>c===0);
 await test("budget",{}, {...t,budget:1},"BUDGET_EXHAUSTED",(o,c)=>c===1);
 await test("hash_mismatch",{pinned_file:{content:"modified",sha:blob}},t,"PINNED_FILE_HASH_MISMATCH",o=>o.claims.pinned_changed_file.status==="UNKNOWN");
 await test("search_recovery",{timeline:[noCloser],pr_search:search},t,"COMPLETE_NARROW_DOSSIER",o=>o.claims.documented_closure_relationship.evidence.route==="search_explicit_keyword");
 await test("sensitive",{issue:{...issue,title:"security advisory"}},t,"SENSITIVE_RECORD_NOT_PROCESSED",hold);
 results.push({id:"known_empty_git_blob",pass:gitBlob("").sha==="e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"});
 await test("multiple_lifecycle_final_explicit",{timeline:[oldClose,reopened,close]},t,"COMPLETE_NARROW_DOSSIER",o=>ok(o)&&o.claims.documented_closure_relationship.evidence.lifecycle.final_close_event_id===100&&o.claims.documented_closure_relationship.evidence.lifecycle.reopen_count===1);
 await test("old_cross_excluded",{timeline:[oldClose,oldCross,reopened,noCloser],pr_search:{items:[],total_count:0}},t,"NO_UNIQUE_CLOSING_PR",hold);
 await test("pre_reopen_merge_refused",{timeline:[oldClose,reopened,close],pr:{...pr,merged_at:"2024-01-01T00:00:00Z"}},t,"PR_OUTSIDE_FINAL_LIFECYCLE",hold);
 await test("sorted_lifecycle",{timeline:[close,oldClose,reopened]},t,"COMPLETE_NARROW_DOSSIER",ok);
 await test("same_time_ambiguous",{timeline:[oldClose,{...reopened,created_at:oldClose.created_at},close]},t,"STATE_ORDER_AMBIGUOUS",hold);
 await test("close_time_mismatch",{issue:{...issue,closed_at:"2024-06-01T00:00:03Z"}},t,"FINAL_CLOSE_TIME_MISMATCH",hold);
 await test("pagination_boundary",{timeline:[close,...Array(99).fill({event:"commented"})]},t,"TIMELINE_PAGINATION_UNRESOLVED",hold);
 await test("reopened_no_final",{timeline:[oldClose,reopened]},t,"FINAL_CLOSURE_UNBOUND",hold);
 await test("missing_state_timestamp",{timeline:[oldClose,reopened,{event:"closed"}]},t,"STATE_TIMESTAMPS_UNBOUND",hold);
 await test("old_explicit_final_commit_distinct",{timeline:[oldClose,oldCross,reopened,finalCommit,cross],pr:{...pr,body:""}},t,"COMPLETE_NARROW_DOSSIER",o=>ok(o)&&o.claims.documented_closure_relationship.evidence.closed_commit_matches_merge&&o.claims.documented_closure_relationship.evidence.pr===43);
 await test("no_closing_ref",{timeline:[noCloser],pr_search:{items:[],total_count:0}},t,"NO_UNIQUE_CLOSING_PR",hold);
 await test("one_second_timestamp_offset",{timeline:[{...close,created_at:"2024-06-01T00:00:01Z"}]},t,"COMPLETE_NARROW_DOSSIER",o=>o.claims.documented_closure_relationship.evidence.lifecycle.delta_ms===1000);
 await test("missing_cross_time_after_reopen",{timeline:[oldClose,reopened,noCloser,{...cross,created_at:null}]},t,"CROSS_REFERENCE_TIME_UNBOUND",hold);
 await test("no_timeline_state",{timeline:[]},t,"STATE_TIMESTAMPS_UNBOUND",hold);
 return results
}

async function nativeTransport(kind,url,args){
 if(!/^https:\/\/(?:api\.github\.com|raw\.githubusercontent\.com)\//.test(url))throw Error("unsupported source");
 const res=await fetch(url,{redirect:"error",signal:AbortSignal.timeout(20000),headers:{"User-Agent":"SIEVE-R31-readonly","Accept":kind==="pinned_file"?"text/plain":"application/vnd.github+json"}});
 if(!res.ok||!res.body)throw Error("HTTP "+res.status);
 let n=0,parts=[];const reader=res.body.getReader();
 while(true){const x=await reader.read();if(x.done)break;n+=x.value.length;if(n>2000000){await reader.cancel();throw Error("response size cap")}parts.push(Buffer.from(x.value))}
 const s=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(Buffer.concat(parts));
 return kind==="pinned_file"?{content:s}:JSON.parse(s)
}
module.exports={runTask,selftest,gitBlob,locator,safeShape};
if(require.main===module){
 (async()=>{if(process.argv[2]==="--selftest"){const t=await selftest();console.log(JSON.stringify(t,null,2));process.exitCode=t.every(x=>x.pass)?0:1;return}
 if(process.argv[2]!=="--task"||!process.argv[3])throw Error("usage: node run.cjs --selftest | --task task.json");
 const t=JSON.parse(require("node:fs").readFileSync(process.argv[3],"utf8"));
 console.log(JSON.stringify(await runTask(t,nativeTransport),null,2));
 })().catch(e=>{console.error(String(e));process.exitCode=1})
}
