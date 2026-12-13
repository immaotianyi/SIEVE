function safeRefShape(x){
 const obj=v=>{if(!v||typeof v!=="object")return{type:typeof v};const z={keys:Object.keys(v).sort().slice(0,70)};
 for(const k of ["number","id","event","state","sha","merge_commit_sha","commit_id","closed_at","merged_at","created_at","merged","incomplete_results","total_count"])if(typeof v[k]==="string"&&v[k].length<=100||typeof v[k]==="number"||typeof v[k]==="boolean"||v[k]===null)z[k]=v[k];
 for(const k of ["url","html_url","repository_url"])if(typeof v[k]==="string"&&/^https:\/\/(?:api\.)?github\.com\/[A-Za-z0-9_.\/-]+$/.test(v[k])&&v[k].length<=300)z[k]=v[k];
 if(v.base?.repo?.full_name)z.base_repo=v.base.repo.full_name;return z};
 if(Array.isArray(x))return{type:"array",count:x.length,items:x.slice(0,100).map(obj)};
 const z=obj(x);if(Array.isArray(x?.items)){z.items=x.items.slice(0,20).map(obj);z.item_count=x.items.length}return z
}

function strictId(x,repo,type){
 if(!x||!Number.isSafeInteger(x.number)||x.number<=0)return null;
 const u="https://github.com/"+repo+"/"+(type==="pr"?"pull":"issues")+"/"+x.number;
 if(typeof x.html_url!=="string"||x.html_url.toLowerCase()!==u.toLowerCase())return null;
 if(type==="issue"&&x.pull_request)return null;
 return x.number
}

function closeLines(pr,repo){
 const esc=repo.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
 const re=new RegExp("^\\s*(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\\s+(?:#|"+esc+"#)([1-9]\\d*)[.!]?\\s*$","i");
 const ids=String(pr.body??"").split(/\r?\n/).map(line=>line.match(re)).filter(Boolean).map(x=>Number(x[1])).filter(Number.isSafeInteger);
 return [...new Set(ids)]
}

function finalEvent(events,issue){
 if(!Array.isArray(events)||events.length>=100)return{error:"TIMELINE_UNAVAILABLE_OR_INCOMPLETE"};
 const st=events.filter(x=>["closed","reopened"].includes(x.event)).map(x=>({kind:x.event,at:Date.parse(x.created_at),id:x.id??null,commit:x.commit_id??null,time:x.created_at}));
 if(!st.length||st.some(x=>!Number.isFinite(x.at)))return{error:"STATE_TIME_UNBOUND"};
 st.sort((a,b)=>a.at-b.at);
 for(let i=0;i<st.length;i++){if(st[i].kind!==(i%2?"reopened":"closed")||i&&st[i].at<=st[i-1].at)return{error:"STATE_ORDER_UNBOUND"}}
 const last=st.at(-1);if(last.kind!=="closed"||!Number.isFinite(Date.parse(issue.closed_at))||Math.abs(last.at-Date.parse(issue.closed_at))>2000)return{error:"FINAL_STATE_UNBOUND"};
 return{last,previous_reopen:st.length>1?st.at(-2):null,count:st.length}
}

async function acquireProject(repo,query,ordinal,transport){
 const trace=[],slots=[];
 async function read(kind,url){if(trace.length>=7)throw Error("per-project reference cap");const e={ordinal:trace.length+1,kind,url,status:"ATTEMPTED"};trace.push(e);try{const x=await transport(url);e.status="FETCHED";e.shape=safeRefShape(x);return x}catch(err){e.status="UNKNOWN";e.error=String(err).slice(0,300);return null}}
 const sensitive=x=>/\b(?:CVE[- ]?\d|vulnerabilit(?:y|ies)|security advisory|exploit|remote code execution|credential leak|password leak|token leak)\b/i.test(String(x?.title??"")+" "+String(x?.body??""));
 const searchUrl="https://api.github.com/search/issues?q="+encodeURIComponent(query)+"&sort=created&order=asc&per_page=2";
 const found=await read("pr_sampling",searchUrl),root="https://api.github.com/repos/"+repo;
 for(let j=0;j<2;j++){
  const id="Q"+String(ordinal*2+j+1).padStart(2,"0"),slot={id,repo,status:"UNKNOWN"};slots.push(slot);
  const item=Array.isArray(found?.items)?found.items[j]:null;
  const n=strictId(item,repo,"pr");slot.sample_pr=n;
  if(found?.incomplete_results!==false||!n||!item.pull_request){slot.reason="FIXED_PR_SLOT_UNBOUND";continue}
  if(sensitive(item)){slot.reason="SENSITIVE_SAMPLE_NOT_PROCESSED";continue}
  const pr=await read("pr_metadata",root+"/pulls/"+n);
  if(!pr||strictId(pr,repo,"pr")!==n||pr.base?.repo?.full_name?.toLowerCase()!==repo.toLowerCase()||pr.merged!==true||!/^[0-9a-f]{40}$/.test(pr.merge_commit_sha??"")||!Number.isFinite(Date.parse(pr.merged_at))||!String(pr.merged_at).startsWith("2024-06-")){slot.reason="PR_MERGE_UNBOUND";continue}
  if(sensitive(pr)){slot.reason="SENSITIVE_PR_NOT_PROCESSED";continue}
  const numbers=closeLines(pr,repo);slot.closing_issue_ids=numbers;slot.merge_sha=pr.merge_commit_sha;slot.merged_at=pr.merged_at;
  if(numbers.length!==1){slot.reason="NO_UNIQUE_STANDALONE_CLOSING_LINE";continue}
  const issueN=numbers[0];slot.issue=issueN;
  const issue=await read("issue_reference",root+"/issues/"+issueN);
  if(!issue||strictId(issue,repo,"issue")!==issueN||issue.state!=="closed"||!Number.isFinite(Date.parse(issue.closed_at))){slot.reason="ISSUE_REFERENCE_UNBOUND";continue}
  if(sensitive(issue)){slot.reason="SENSITIVE_ISSUE_NOT_PROCESSED";continue}
  const timeline=await read("timeline_reference",root+"/issues/"+issueN+"/timeline?per_page=100");
  const final=finalEvent(timeline,issue);if(final.error){slot.reason=final.error;continue}
  const delta=Math.abs(final.last.at-Date.parse(pr.merged_at)),matches=final.last.commit===pr.merge_commit_sha;
  slot.final_close={event_id:final.last.id,created_at:final.last.time,commit_id:final.last.commit,state_event_count:final.count,previous_reopen_at:final.previous_reopen?.time??null,issue_closed_at:issue.closed_at,merge_close_delta_ms:delta,commit_match:matches};
  if(!matches&&delta>2000||final.previous_reopen&&Date.parse(pr.merged_at)<final.previous_reopen.at){slot.reason="FINAL_CLOSURE_NOT_CORROBORATED";continue}
  slot.status="BOUND";slot.reason="EXTERNAL_MAINTAINER_RECORD_MATCH";slot.selector_task={id,kind:"issue-closure-provenance",repo,issue:issueN,budget:9};slot.evaluator_reference={pr:n,merge_sha:pr.merge_commit_sha,final_close_event_id:final.last.id,relationship:matches?"COMMIT_MATCH":"STANDALONE_KEYWORD_AND_FINAL_CLOSE_TIME"};
 }
 return{repo,query,slots,trace,attempts:trace.length}
}

module.exports={acquireProject};
