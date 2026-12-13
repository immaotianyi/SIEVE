// Self-authored reference judge. Third-party files are inert data only.
import {readFile} from "node:fs/promises";
import {createHash,createDecipheriv} from "node:crypto";
const input=JSON.parse(await readFile(new URL("./f1-native-input.json",import.meta.url),"utf8"));
const trace=[];
const reject=(m)=>{throw Error(m)};
function check(x,m){if(!x)reject(m)}
function gitBlob(b){return createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")}
async function acquire(s){
  const e={id:s.id,url:"https://raw.githubusercontent.com/"+s.repo+"/"+s.commit+"/"+s.path,status:"ATTEMPTED"};trace.push(e);
  try{
    const r=await fetch(e.url,{redirect:"error",signal:AbortSignal.timeout(25000)});
    e.http=r.status;check(r.ok&&r.body,"HTTP "+r.status);
    const reader=r.body.getReader(),parts=[];let n=0;
    while(true){const x=await reader.read();if(x.done)break;n+=x.value.length;if(n>3500000){await reader.cancel();reject("oversize")}parts.push(Buffer.from(x.value))}
    const bytes=Buffer.concat(parts);e.bytes=n;e.blob=gitBlob(bytes);
    check(n===s.bytes&&e.blob===s.sha,"integrity mismatch");e.status="BOUND";
    return new TextDecoder("utf-8",{fatal:true}).decode(bytes);
  }catch(err){e.status="UNKNOWN";e.error=String(err);throw err}
}
function outcome(count,expected,fail,unknown){return count===expected&&!fail&&!unknown?"PASS":fail?"FAIL":"UNKNOWN"}
function unicode(s,text){
  const header=text.split(/\r?\n/)[0];check(header.includes("NormalizationTest-16.0.0"),"wrong fixture version");
  const rows=text.split(/\r?\n/).map(x=>x.split("#")[0].trim()).filter(x=>x&&!x.startsWith("@"));
  check(rows.length===s.count,"row count mismatch");let fail=0,unknown=0,assertions=0;const examples=[];
  for(let i=0;i<rows.length;i++){
    const v=rows[i].split(";").slice(0,5).map(x=>x.trim());
    if(v.length!==5||v.some(x=>!/^([0-9A-F]{4,6})( [0-9A-F]{4,6})*$/.test(x))){unknown++;continue}
    if(process.versions.unicode!==s.unicode){unknown++;continue}
    try{
      const c=v.map(x=>String.fromCodePoint(...x.split(" ").map(y=>parseInt(y,16))));
      let bad=false;
      for(let k=0;k<5;k++)for(const [form,expected] of [["NFC",k<3?1:3],["NFD",k<3?2:4],["NFKC",3],["NFKD",4]]){
        assertions++;if(c[k].normalize(form)!==c[expected])bad=true;
      }
      if(bad){fail++;if(examples.length<10)examples.push({row:i+1,reason:"relation mismatch"})}
    }catch(e){unknown++;if(examples.length<10)examples.push({row:i+1,error:String(e)})}
  }
  return {id:s.id,status:outcome(rows.length,s.count,fail,unknown),records:rows.length,pass:rows.length-fail-unknown,fail,unknown,assertions,header,examples,scope:"Listed five-column equivalence relations only; not excluded/unlisted code point checks."}
}
function required(schema,value){
  if(value===null||typeof value!=="object"||Array.isArray(value))return true;
  return (schema.required??[]).every(k=>Object.hasOwn(value,k));
}
function schema(s,text){
  const groups=JSON.parse(text);check(Array.isArray(groups)&&groups.length===s.groups,"group count");
  let n=0,fail=0,unknown=0,positive=0,negative=0;const examples=[];
  for(const g of groups){
    check(Array.isArray(g.tests)&&g.schema?.$schema===s.draft,"schema version");
    const sc=g.schema;
    check(Object.keys(sc).every(k=>["$schema","properties","required"].includes(k)),"unsupported schema keyword");
    if(sc.properties)check(Object.values(sc.properties).every(v=>v&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===0),"nonempty property schema");
    if(sc.required!==undefined)check(Array.isArray(sc.required)&&sc.required.every(k=>typeof k==="string")&&new Set(sc.required).size===sc.required.length,"required shape");
    for(const t of g.tests){
      n++;if(typeof t.valid!=="boolean"){unknown++;continue}
      t.valid?positive++:negative++;
      if(required(sc,t.data)!==t.valid){fail++;examples.push({group:g.description,test:t.description})}
    }
  }
  const controls=[{data:{x:null},expected:true},{data:{x:false},expected:true},{data:{x:0},expected:true},{data:{},expected:false}].map(x=>({expected:x.expected,actual:required({required:["x"]},x.data)}));
  const control_pass=controls.filter(x=>x.actual===x.expected).length;
  return {id:s.id,status:control_pass===4?outcome(n,s.count,fail,unknown):"FAIL",records:n,pass:n-fail-unknown,fail,unknown,positive,negative,groups:groups.length,controls,control_pass,examples,scope:"Only required keyword with unconstrained properties; not full JSON Schema."}
}
function hex(x){check(typeof x==="string"&&/^(?:[0-9a-fA-F]{2})*$/.test(x),"malformed hex");return Buffer.from(x,"hex")}
function decrypt(g,v){
  let stage="decode";try{
    const key=hex(v.key),iv=hex(v.iv),aad=hex(v.aad),ct=hex(v.ct),tag=hex(v.tag);
    if(key.length*8!==g.keySize||iv.length*8!==g.ivSize||tag.length*8!==g.tagSize)return {stage:"fixture_shape",released:false};
    if(iv.length===0)return {stage:"empty_iv_rejected",released:false};
    stage="initialize";const d=createDecipheriv("aes-"+g.keySize+"-gcm",key,iv,{authTagLength:g.tagSize/8});
    stage="aad_tag";d.setAAD(aad);d.setAuthTag(tag);
    stage="update";const partial=d.update(ct);
    stage="authenticate";const tail=d.final();
    stage="released";return {stage,released:true,plaintext:Buffer.concat([partial,tail])};
  }catch(e){return {stage,released:false,error:String(e)}}
}
function gcm(s,text){
  const j=JSON.parse(text);check(j.algorithm==="AES-GCM"&&j.numberOfTests===s.count&&j.testGroups.length===s.groups,"fixture shape");
  let n=0,pass=0,fail=0,unknown=0,valid=0,invalid=0;const ids=new Set(),groups=[],examples=[];
  for(const g of j.testGroups){
    const out={keySize:g.keySize,ivSize:g.ivSize,tagSize:g.tagSize,records:g.tests.length,pass:0,fail:0,unknown:0,stages:{},valid:0,invalid:0};
    for(const v of g.tests){
      n++;check(Number.isInteger(v.tcId)&&!ids.has(v.tcId),"duplicate tcId");ids.add(v.tcId);
      const a=decrypt(g,v);out.stages[a.stage]=(out.stages[a.stage]||0)+1;
      let status="UNKNOWN";
      if(v.result==="valid"){
        valid++;out.valid++;if(a.released){try{status=a.plaintext.equals(hex(v.msg))?"PASS":"FAIL"}catch{status="UNKNOWN"}}
        else if(a.stage==="authenticate"||a.stage==="empty_iv_rejected")status="FAIL";
      }else if(v.result==="invalid"){
        invalid++;out.invalid++;if(a.released)status="FAIL";else if(a.stage==="authenticate"||a.stage==="empty_iv_rejected")status="PASS";
      }
      out[status.toLowerCase()]++;
      if(status==="PASS")pass++;else if(status==="FAIL")fail++;else unknown++;
      if(status!=="PASS"&&examples.length<20)examples.push({tcId:v.tcId,result:v.result,stage:a.stage,status,error:a.error});
    }
    groups.push(out);
  }
  check(n===s.count&&valid===s.valid&&invalid===s.invalid,"fixture label denominator");
  return {id:s.id,status:outcome(n,s.count,fail,unknown),records:n,pass,fail,unknown,valid,invalid,groups,examples,scope:"Runtime decryption plus explicit empty-IV input gate; plaintext returned only after final(); no origin, key provenance or implementation adoption claim."}
}
const rows=[];for(const s of input.sources){try{const text=await acquire(s);rows.push(s.id==="F01"?unicode(s,text):s.id==="F02"?schema(s,text):gcm(s,text));}catch(e){rows.push({id:s.id,status:"UNKNOWN",records:s.count,pass:0,fail:0,unknown:s.count,error:String(e)})}}
const report={id:input.id,environment:process.versions,trace,attempts:trace.length,rows,decision:rows.every(x=>x.status==="PASS")?"SCOPED_REFERENCE_APPLICABILITY_PASS":"PARTIAL_OR_BLOCKED",scope:"F1 development judge only, not blind research, comparison or promotion"};
console.log("R13_F1_NATIVE_JSON_BEGIN");console.log(JSON.stringify(report));console.log("R13_F1_NATIVE_JSON_END");
if(report.decision!=="SCOPED_REFERENCE_APPLICABILITY_PASS")process.exitCode=1;
