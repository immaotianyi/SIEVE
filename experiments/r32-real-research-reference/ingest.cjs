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
 const all=rows.slice(1),idCounts={};
 for(const row of all){if(row.length===required.length){const id=row[1];idCounts[id]=(idCounts[id]||0)+1}}
 const sensitive=/\b(?:CVE[- ]?\d|vulnerabilit(?:y|ies)|security advisory|exploit|remote code execution|credential leak|password leak|token leak|private key)\b/i;
 for(let i=0;i<2;i++){
  const row=all[i],o={record:i+1,status:"UNKNOWN"};base.slots.push(o);
  if(!row||row.length!==8){o.reason="MISSING_OR_INVALID_FIXED_ROW";continue}
  const z=Object.fromEntries(required.map((k,j)=>[k,row[j]]));
  const exact=z.repo_name===selection.repo||z.repo_name===selection.repo.split("/")[1];
  const discussionNumber=/^[1-9]\d*$/.test(z.discussion_id)?Number(z.discussion_id):null;
  if(!exact||!/^[A-Za-z0-9_.:-]{1,160}$/.test(z.question_id)||idCounts[z.question_id]!==1||!Number.isSafeInteger(discussionNumber)||discussionNumber<=0||![z.question,z.answer,z.checklist].every(v=>v.trim().length>0)){o.reason="ROW_IDENTITY_OR_REQUIRED_FIELDS_UNBOUND";o.repo_name_matches=exact;o.question_id_valid=/^[A-Za-z0-9_.:-]{1,160}$/.test(z.question_id);o.discussion_id_numeric=discussionNumber!==null;o.required_fields_nonempty=[z.question,z.answer,z.checklist].every(v=>v.trim().length>0);continue}
  o.question_id=z.question_id;o.discussion_id=discussionNumber;o.discussion_url="https://github.com/"+selection.repo+"/discussions/"+discussionNumber;
  o.row_blob=hash(JSON.stringify(row)).sha;o.question_blob=hash(z.question).sha;o.answer_blob=hash(z.answer).sha;o.checklist_blob=hash(z.checklist).sha;
  o.lengths={question:z.question.length,answer:z.answer.length,checklist:z.checklist.length};o.taxonomy_length=z.taxonomy.length;o.difficulty_length=z.difficulty.length;
  if(sensitive.test(z.question+" "+z.answer+" "+z.checklist)){o.reason="SENSITIVE_ITEM_NOT_PROCESSED";continue}
  o.checklist_shape=checkShape(z.checklist);
  o.status="BOUND_STRUCTURE_ONLY";o.reason="EXTERNAL_ROW_IDENTITY_AND_BYTES_BOUND";
 }
 return{...base,status:base.slots.every(x=>x.status==="BOUND_STRUCTURE_ONLY")?"BOUND_STRUCTURE_ONLY":"PARTIAL",row_count:all.length,header:required,invalid_row_count:all.filter(x=>x.length!==8).length}
}

module.exports={parseCsv,checkShape,ingest};
