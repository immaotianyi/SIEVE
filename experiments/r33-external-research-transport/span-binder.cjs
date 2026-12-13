function validPath(s){return typeof s==="string"&&s.length>0&&s.length<=512&&s.split("/").every(x=>x&&x!=="."&&x!=="..")&&!/[\x00-\x1f\\?#%]/.test(s)}

function hex(s){return typeof s==="string"&&/^[a-f0-9]{40}$/.test(s)}

function bindFile(spec,path,text,providerBlob,hash){
 if(!spec.paths.includes(path)||!validPath(path)||!hex(spec.commit))throw Error("UNAUTHORIZED_SOURCE");
 if(typeof text!=="string"||!hex(providerBlob))throw Error("SOURCE_BYTES_UNAVAILABLE");
 const h=hash(text);if(h.sha!==providerBlob||h.size>2000000)throw Error("SOURCE_BLOB_UNBOUND");
 const lines=text.split("\n");if(lines.at(-1)==="")lines.pop();
 // Fixed identifier-based retrieval; never read benchmark answer/checklist to choose spans.
 const anchor=/\b(?:[A-Za-z]*NameBuilder|nameBuilder|queryOptions|infiniteQueryOptions|mutationOptions|queryKey|infiniteQueryKey|NameBuilder|nameBuilderFactory)\b/;
 const option=/\b(?:name|case|default|operation|operationId)\s*[:?(=]/;
 const indexes=[];
 for(let i=0;i<lines.length;i++)if(anchor.test(lines[i]))indexes.push(i);
 const windows=[];for(const i of indexes){const a=Math.max(0,i-5),b=Math.min(lines.length-1,i+7);const prev=windows.at(-1);if(prev&&a<=prev[1]+1&&Math.max(prev[1],b)-prev[0]+1<=30)prev[1]=Math.max(prev[1],b);else windows.push([a,b]);}
 const seen=new Set(),spans=[],preview=[];for(const [a,b] of windows){const key=(a+1)+":"+(b+1);if(seen.has(key))continue;seen.add(key);const fragment=lines.slice(a,b+1).join("\n");
  const span={id:path+"#L"+(a+1)+"-L"+(b+1),path,start:a+1,end:b+1,blob:h.sha,span_blob:hash(fragment).sha,line_count:b-a+1,anchor_count:lines.slice(a,b+1).filter(x=>anchor.test(x)).length,option_count:lines.slice(a,b+1).filter(x=>option.test(x)).length};
  spans.push(span);preview.push({id:span.id,span_blob:span.span_blob,lines:lines.slice(a,b+1).map((line,j)=>[a+j+1,line])});
 }
 return{record:{path,repo:spec.repo,commit:spec.commit,blob:h.sha,byte_size:h.size,line_count:lines.length,spans,coverage:"Identifier matches with fixed context windows; not exhaustive semantic analysis."},preview}
}

function validatePacket(packet,inventory){
 const errors=[];const claims=packet?.claims;
 if(!Array.isArray(claims)||claims.length===0||claims.length>12)return{valid:false,errors:["INVALID_CLAIM_COUNT"]};
 const ids=new Set();
 for(const c of claims){
  if(!c||typeof c.id!=="string"||!c.id||ids.has(c.id)||typeof c.statement!=="string"||!c.statement.trim()){errors.push("INVALID_OR_DUPLICATE_CLAIM");continue}ids.add(c.id);
  if(c.status==="UNKNOWN"){if(!Array.isArray(c.spans)||c.spans.length!==0)errors.push(c.id+":UNKNOWN_MUST_NOT_ASSERT_EVIDENCE");continue}
  if(c.status!=="SOURCE_BOUND_STATIC"||!Array.isArray(c.spans)||!c.spans.length||c.spans.length>3){errors.push(c.id+":INVALID_EVIDENCE_CLAIM");continue}
  for(const ref of c.spans){
   const f=inventory.find(x=>x.path===ref.path&&x.repo===ref.repo&&x.commit===ref.commit&&x.blob===ref.blob);
   const s=f?.spans.find(x=>x.start===ref.start&&x.end===ref.end&&x.span_blob===ref.span_blob&&x.id===ref.id);
   if(!s||!Number.isInteger(ref.start)||!Number.isInteger(ref.end)||ref.start<1||ref.end<ref.start||ref.end>f.line_count||ref.end-ref.start+1>30)errors.push(c.id+":SPAN_UNBOUND");
  }
 }
 if(packet.adoption!=="BLOCKED"||packet.human_approval!=="NOT_GIVEN"||!["licence","security","integration","runtime_behavior"].every(k=>packet[k]==="UNKNOWN"))errors.push("ADOPTION_OR_UNKNOWN_GATE");
 return{valid:errors.length===0,errors,claims:claims.length,source_bound:claims.filter(c=>c.status==="SOURCE_BOUND_STATIC").length,unknown:claims.filter(c=>c.status==="UNKNOWN").length,limitation:"Mechanical identity/range checks only; not semantic entailment."}
}

function selftest(hash){
 const spec={repo:"example/repo",commit:"a".repeat(40),paths:["x.ts"]},text="const x = queryOptions;\nconst y = 2;\n";
 const b=bindFile(spec,"x.ts",text,hash(text).sha,hash).record;const s={...b.spans[0],repo:spec.repo,commit:spec.commit};
 const packet={claims:[{id:"C1",statement:"Example static claim",status:"SOURCE_BOUND_STATIC",spans:[s]}],adoption:"BLOCKED",human_approval:"NOT_GIVEN",licence:"UNKNOWN",security:"UNKNOWN",integration:"UNKNOWN",runtime_behavior:"UNKNOWN"};
 const cases=[];function check(name,x,want){const a=validatePacket(x,[b]);cases.push({id:name,pass:a.valid===want,actual:a.valid,errors:a.errors})}
 check("exact_range",packet,true);
 for(const [id,patch] of [["wrong_commit",{commit:"b".repeat(40)}],["wrong_repo",{repo:"other/repo"}],["wrong_blob",{blob:"b".repeat(40)}],["wrong_span_digest",{span_blob:"b".repeat(40)}],["invented_line",{start:999}],["traversal_path",{path:"../x.ts"}],["wrong_end",{end:31}]]){
  check(id,{...packet,claims:[{...packet.claims[0],spans:[{...s,...patch}]}]},false)
 }
 check("empty_claim_evidence",{...packet,claims:[{...packet.claims[0],spans:[]}]},false);
 check("unknown_without_span",{...packet,claims:[{id:"C1",statement:"Unknown",status:"UNKNOWN",spans:[]}]},true);
 check("unknown_with_span",{...packet,claims:[{...packet.claims[0],status:"UNKNOWN"}]},false);
 check("duplicate_claim",{...packet,claims:[packet.claims[0],packet.claims[0]]},false);
 check("adoption_block",{...packet,adoption:"APPROVED"},false);
 check("runtime_unproven",{...packet,runtime_behavior:"VERIFIED"},false);
 for(const [id,path,blob] of [["unapproved_path","y.ts",hash(text).sha],["unbound_file","x.ts","f".repeat(40)]]){
  let rejected=false;try{bindFile(spec,path,text,blob,hash)}catch{rejected=true}cases.push({id,pass:rejected})
 }
 return cases
}

module.exports={bindFile,validatePacket,selftest};
