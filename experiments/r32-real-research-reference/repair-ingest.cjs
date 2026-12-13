function parseCsv(s){
 if(typeof s!=="string")throw Error("CSV_NOT_TEXT");
 const rows=[];let row=[],field="",state="start";
 const fieldEnd=()=>{row.push(field);field="";state="start"};
 const rowEnd=()=>{fieldEnd();rows.push(row);row=[]};
 for(let i=0;i<s.length;i++){
  const x=s[i];
  if(state==="quoted"){
   if(x==='"'){if(s[i+1]==='"'){field+='"';i++}else state="after"}
   else field+=x;
   continue
  }
  if(x===","){fieldEnd();continue}
  if(x==="\r"||x==="\n"){if(x==="\r"&&s[i+1]==="\n")i++;rowEnd();continue}
  if(state==="after")throw Error("CSV_CHAR_AFTER_QUOTE");
  if(x==='"'){if(state!=="start")throw Error("CSV_QUOTE_IN_UNQUOTED_FIELD");state="quoted";continue}
  field+=x;state="plain";
 }
 if(state==="quoted")throw Error("CSV_UNCLOSED_QUOTE");
 if(row.length||field.length||state==="after"||state==="plain")rowEnd();
 if(rows.length&&rows[0].length)rows[0][0]=rows[0][0].replace(/^\uFEFF/,"");
 return rows
}

function checkShape(s){
 try{const x=JSON.parse(s);if(Array.isArray(x))return{format:"JSON_ARRAY",length:x.length,item_types:[...new Set(x.map(v=>v===null?"null":Array.isArray(v)?"array":typeof v))],keys:[...new Set(x.flatMap(v=>v&&typeof v==="object"&&!Array.isArray(v)?Object.keys(v):[]))].sort()};
 if(x&&typeof x==="object")return{format:"JSON_OBJECT",keys:Object.keys(x).sort()};
 return{format:"JSON_SCALAR",type:typeof x}}
 catch{return{format:"TEXT",nonempty:!!s.trim()}}
}

function ingest(selection,sourceText,reportedBlob,hash){
 const bytes=hash(sourceText),digest={expected_blob:selection.blob,expected_size:selection.size,provider_blob:reportedBlob,recomputed_blob:bytes.sha,recomputed_size:bytes.size};
 const base={repo:selection.repo,commit:selection.commit,dataset:selection.dataset,digest,slots:[]};
 const emptySlots=reason=>[{record:1,status:"UNKNOWN",reason},{record:2,status:"UNKNOWN",reason}];
 if(reportedBlob!==selection.blob||bytes.sha!==selection.blob||bytes.size!==selection.size)return{...base,status:"UNKNOWN",reason:"DATASET_BLOB_UNBOUND",slots:emptySlots("DATASET_BLOB_UNBOUND")};
 let rows;try{rows=parseCsv(sourceText)}catch(e){return{...base,status:"UNKNOWN",reason:String(e),slots:emptySlots("CSV_PARSE_FAILED")}}
 const required=["repo_name","question_id","discussion_id","taxonomy","difficulty","question","answer","checklist"];
 if(!rows.length||rows[0].join(",")!==required.join(","))return{...base,status:"UNKNOWN",reason:"HEADER_MISMATCH",slots:emptySlots("HEADER_MISMATCH")};
 const all=rows.slice(1),idCounts=Object.create(null);
 const fixedDiscussionIds=all.slice(0,2).map(v=>v?.[2]??null);
 for(const row of all){if(row.length===required.length){const id=row[1];idCounts[id]=(idCounts[id]||0)+1}}
 const sensitive=/\b(?:CVE[- ]?\d|vulnerabilit(?:y|ies)|security advisory|exploit|remote code execution|credential leak|password leak|token leak|private key)\b/i;
 for(let i=0;i<2;i++){
  const row=all[i],o={record:i+1,status:"UNKNOWN"};base.slots.push(o);
  if(!row||row.length!==8){o.reason="MISSING_OR_INVALID_FIXED_ROW";continue}
  const z=Object.fromEntries(required.map((k,j)=>[k,row[j]]));
  const exact=z.repo_name===selection.repo||z.repo_name===selection.repo.split("/")[1];
  const di=discussionIdentity(z.discussion_id);
  o.row_blob=hash(JSON.stringify(row)).sha;o.question_blob=hash(z.question).sha;o.answer_blob=hash(z.answer).sha;o.checklist_blob=hash(z.checklist).sha;
  o.discussion_field={blob:hash(z.discussion_id).sha,length:z.discussion_id.length,syntax:di?.kind??"UNSUPPORTED"};
  if(!exact||!/^[A-Za-z0-9_.:-]{1,160}$/.test(z.question_id)||idCounts[z.question_id]!==1||!di||fixedDiscussionIds.filter(v=>v===z.discussion_id).length!==1||![z.question,z.answer,z.checklist].every(v=>v.trim().length>0)){o.reason="ROW_IDENTITY_OR_REQUIRED_FIELDS_UNBOUND";o.repo_name_matches=exact;o.question_id_valid=/^[A-Za-z0-9_.:-]{1,160}$/.test(z.question_id);o.discussion_id_valid=!!di;o.discussion_unique_in_fixed_rows=fixedDiscussionIds.filter(v=>v===z.discussion_id).length===1;o.required_fields_nonempty=[z.question,z.answer,z.checklist].every(v=>v.trim().length>0);continue}
  o.question_id=z.question_id;o.discussion_id=di.id;o.discussion_kind=di.kind;o.original_discussion_resolution=di.resolution;
  if(di.kind==="NUMERIC_DISCUSSION_ID")o.discussion_locator="https://github.com/"+selection.repo+"/discussions/"+di.id;
  o.lengths={question:z.question.length,answer:z.answer.length,checklist:z.checklist.length};o.taxonomy_length=z.taxonomy.length;o.difficulty_length=z.difficulty.length;
  if(sensitive.test(z.question+" "+z.answer+" "+z.checklist)){o.reason="SENSITIVE_ITEM_NOT_PROCESSED";continue}
  o.checklist_shape=checkShape(z.checklist);
  o.status="BOUND_STRUCTURE_ONLY";o.reason="EXTERNAL_ROW_IDENTITY_AND_BYTES_BOUND";
 }
 return{...base,status:base.slots.every(x=>x.status==="BOUND_STRUCTURE_ONLY")?"BOUND_STRUCTURE_ONLY":"PARTIAL",row_count:all.length,header:required,invalid_row_count:all.filter(x=>x.length!==8).length}
}

function discussionIdentity(s){
 if(typeof s!=="string")return null;
 if(/^D_[A-Za-z0-9_-]{8,120}$/.test(s))return{kind:"GRAPHQL_OPAQUE_NODE_ID",id:s,resolution:"UNKNOWN"};
 if(/^[1-9]\d*$/.test(s)&&Number.isSafeInteger(Number(s)))return{kind:"NUMERIC_DISCUSSION_ID",id:s,resolution:"UNKNOWN"};
 return null
}

function validRepo(s){return typeof s==="string"&&/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(s)&&s.split("/").every(x=>x!=="."&&x!=="..")}

function redirectTarget(x,sha){
 if(!x||x.message!=="Moved Permanently"||typeof x.url!=="string"||!/^[0-9a-f]{40}$/.test(sha))return null;
 let m=x.url.match(/^https:\/\/api\.github\.com\/repositories\/([1-9]\d*)\/git\/commits\/([0-9a-f]{40})$/);
 if(m){const n=Number(m[1]);return Number.isSafeInteger(n)&&m[2]===sha?{kind:"stable_repo_id",id:n,url:x.url}:null}
 m=x.url.match(/^https:\/\/api\.github\.com\/repos\/([A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+)\/git\/commits\/([0-9a-f]{40})$/);
 return m&&validRepo(m[1])&&m[2]===sha?{kind:"canonical_name",name:m[1],url:x.url}:null
}

function canonicalMetadata(x,target){
 if(!x||!target||typeof x!=="object")return null;
 const id=typeof x.id==="string"&&/^[1-9]\d*$/.test(x.id)?Number(x.id):x.id;
 const name=x.repository_full_name??x.full_name;
 if(!Number.isSafeInteger(id)||id<=0||!validRepo(name)||x.visibility!=="public"||x.private===true||x.full_name&&x.repository_full_name&&x.full_name.toLowerCase()!==x.repository_full_name.toLowerCase())return null;
 if(target.kind==="stable_repo_id"&&id!==target.id||target.kind==="canonical_name"&&name.toLowerCase()!==target.name.toLowerCase())return null;
 return{id,name,visibility:"public"}
}

function commitBinding(x,sha){
 return x&&x.sha===sha&&/^[0-9a-f]{40}$/.test(x.tree?.sha??"")?{status:"BOUND_COMMIT",commit:x.sha,tree:x.tree.sha}:null
}

function safeMeta(x){
 if(!x||typeof x!=="object")return{type:typeof x};
 const z={keys:Object.keys(x).sort().slice(0,80)};
 for(const k of ["message","sha","id","repository_full_name","full_name","visibility","private"]){
 const v=x[k];if(typeof v==="string"&&v.length<=160||typeof v==="number"||typeof v==="boolean")z[k]=v}
 if(typeof x.url==="string"&&/^https:\/\/api\.github\.com\/[A-Za-z0-9_.\/-]+$/.test(x.url)&&x.url.length<=300)z.url=x.url;
 else if(x.url!==undefined)z.url_status="UNSAFE_OR_UNSUPPORTED";
 if(typeof x.tree?.sha==="string"&&/^[0-9a-f]{40}$/.test(x.tree.sha))z.tree=x.tree.sha;
 return z
}


function controls(hash){
 const sha="a".repeat(40),repo="example/project",header="repo_name,question_id,discussion_id,taxonomy,difficulty,question,answer,checklist\n";
 const tests=[],test=(id,ok)=>tests.push({id,pass:!!ok});
 test("numeric",discussionIdentity("123")?.kind==="NUMERIC_DISCUSSION_ID");
 test("opaque",discussionIdentity("D_kwDOL5OWW84AgKpY")?.id==="D_kwDOL5OWW84AgKpY");
 for(const [id,s] of [["blank",""],["whitespace"," D_kwDOL5OWW84AgKpY"],["url","https://github.com/a/b/discussions/1"],["oversized_numeric","99999999999999999999"],["wrong_prefix","PR_kwDOL5OWW84AgKpY"],["zero","0"],["dot","D_kwDOL5OWW84.AgKpY"]])test("reject_"+id,discussionIdentity(s)===null);
 const target=(url)=>redirectTarget({message:"Moved Permanently",url},sha);
 const n="https://api.github.com/repositories/123/git/commits/"+sha, v="https://api.github.com/repos/example/project/git/commits/"+sha;
 test("numeric_redirect",target(n)?.id===123);test("named_redirect",target(v)?.name===repo);
 for(const [id,s] of [["wrong_host",n.replace("api.github.com","evil.invalid")],["wrong_sha",n.replace(sha,"b".repeat(40))],["unsafe_id",n.replace("/123/","/99999999999999999/")],["query",n+"?x=1"],["fragment",n+"#x"],["userinfo",n.replace("https://","https://user@")],["traversal",v.replace("example/project","example/..")]])test("redirect_reject_"+id,target(s)===null);
 test("canonical_identity",canonicalMetadata({id:"123",repository_full_name:repo,visibility:"public"},target(n))?.id===123);
 test("reject_mismatched_id",canonicalMetadata({id:124,repository_full_name:repo,visibility:"public"},target(n))===null);
 test("reject_private",canonicalMetadata({id:123,repository_full_name:repo,visibility:"private"},target(n))===null);
 test("reject_mismatched_name",canonicalMetadata({id:123,repository_full_name:"other/project",visibility:"public"},target(v))===null);
 test("commit_bound",commitBinding({sha,tree:{sha:"c".repeat(40)}},sha)?.status==="BOUND_COMMIT");
 test("commit_mismatch",commitBinding({sha:"b".repeat(40),tree:{sha:"c".repeat(40)}},sha)===null);
 function fixture(id1,id2,q2="q2"){
  const text=header+"project,q1,"+id1+",x,y,Question,Answer,Checklist\nproject,"+q2+","+id2+",x,y,\"Question, yes\",Answer,Checklist\n";
  const h=hash(text);return ingest({repo,commit:sha,blob:h.sha,size:h.size,dataset:"fixture.csv"},text,h.sha,hash)
 }
 let a=fixture("D_kwDOL5OWW84AgKpY","123");test("two_formats",a.status==="BOUND_STRUCTURE_ONLY"&&a.slots[0].original_discussion_resolution==="UNKNOWN"&&!Object.hasOwn(a.slots[0],"discussion_locator")&&a.slots[1].discussion_locator.endsWith("/123"));
 a=fixture("D_kwDOL5OWW84AgKpY","D_kwDOL5OWW84AgKpY");test("duplicate_discussion",a.slots.every(v=>v.status==="UNKNOWN"));
 a=fixture("D_kwDOL5OWW84AgKpY","123","q1");test("duplicate_question",a.slots.every(v=>v.status==="UNKNOWN"));
 a=fixture("D_kwDOL5OWW84AgKpY","malformed");test("invalid_id_diagnostics",a.slots[1].status==="UNKNOWN"&&typeof a.slots[1].row_blob==="string"&&a.slots[1].discussion_field.syntax==="UNSUPPORTED");
 return tests
}

module.exports={parseCsv,checkShape,ingest,discussionIdentity,redirectTarget,canonicalMetadata,commitBinding,safeMeta,controls};
