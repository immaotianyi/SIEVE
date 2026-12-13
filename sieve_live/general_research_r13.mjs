// Development only. Open package discovery; no untrusted code execution.
import {readFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {gitBlob} from "./connector_review.mjs";
import {runDefault as runtimeDefault} from "./runtime_default_r12.mjs";
const SHA=/^[0-9a-f]{40}$/;
const REPO=/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
function safeRepo(x){return typeof x==="string"&&REPO.test(x)&&x.split("/").every(p=>p!=="."&&p!=="..")}
function repoFrom(x){
  if(x&&typeof x==="object"){if(x.directory)return null;x=x.url}
  if(typeof x!=="string")return null;
  x=x.replace(/^git\+https:\/\//,"https://").replace(/^git:\/\/github\.com\//,"https://github.com/").replace(/^github:/,"https://github.com/");
  let u;try{u=new URL(x)}catch{return null}
  if(u.protocol!=="https:"||u.hostname!=="github.com"||u.port||u.username||u.password||u.search)return null;
  const v=u.pathname.replace(/^\/|\/$/g,"").replace(/\.git$/,"");
  return safeRepo(v)?v:null;
}
const eq=(a,b)=>typeof a==="string"&&typeof b==="string"&&a.toLowerCase()===b.toLowerCase();
const pkgOK=s=>typeof s==="string"&&/^(?:@[a-z0-9_.-]+\/)?[a-z0-9_.-]+$/.test(s)&&s.length<=214;
const verOK=s=>typeof s==="string"&&/^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.+-]+)?$/.test(s)&&s.length<100;
const json=b=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(b));
const text=b=>new TextDecoder("utf-8",{fatal:true}).decode(b);
const github=path=>"https://api.github.com/"+path;
const registry=(name,version)=>"https://registry.npmjs.org/"+encodeURIComponent(name)+"/"+encodeURIComponent(version);
const raw=(repo,commit,path)=>"https://raw.githubusercontent.com/"+repo+"/"+commit+"/"+encodeURIComponent(path);
const hold=(c,reason,extra={})=>({...c,status:"HOLD_UNKNOWN",reason,capability:"UNKNOWN",license_compatibility:"UNKNOWN",security:"UNKNOWN",integration:"UNKNOWN",adoption:"BLOCKED",...extra});
function validTask(t){return t&&typeof t.id==="string"&&typeof t.request==="string"&&typeof t.keywords==="string"&&t.keywords.length<200&&Array.isArray(t.evidence_groups)&&t.evidence_groups.length>0&&t.evidence_groups.every(g=>Array.isArray(g)&&g.length&&g.every(x=>typeof x==="string"&&x.length>1&&x.length<100))}
function routeCandidates(route,payload){
  const out=[],seen=new Set();
  const rows=route==="github"?payload?.items:payload?.objects;
  if(!Array.isArray(rows))throw Error("malformed search response");
  for(let i=0;i<rows.length;i++){
    const x=rows[i],p=x.package;
    const c=route==="github"?{rank:i+1,repo:x.full_name,repo_id:x.id,archived:x.archived,description:x.description??null}:{rank:i+1,repo:repoFrom(p?.links?.repository),name:p?.name,version:p?.version,description:p?.description??null};
    let reason=null;
    if(!safeRepo(c.repo))reason="NO_SAFE_PUBLIC_REPOSITORY_LOCATOR";
    else if(route==="github"&&(!Number.isSafeInteger(c.repo_id)||c.repo_id<=0||c.archived!==false))reason="MISSING_ID_OR_ARCHIVED";
    else if(route==="npm"&&(!pkgOK(c.name)||!verOK(c.version)))reason="INVALID_PACKAGE_IDENTITY";
    else if(seen.has(c.repo.toLowerCase()))reason="DUPLICATE_REPOSITORY";
    else seen.add(c.repo.toLowerCase());
    out.push({...c,description:typeof c.description==="string"?c.description.slice(0,500):null,eligible:!reason,reason});
  }
  return out;
}
function anchorGroups(readme,groups){
  const lines=readme.split(/\r?\n/);
  return groups.map(group=>{
    const anchors=[];
    for(let i=0;i<lines.length&&anchors.length<3;i++){
      const l=lines[i],ll=l.toLowerCase();
      const term=group.find(x=>ll.includes(x.toLowerCase()));
      if(term){const k=ll.indexOf(term.toLowerCase()),start=Math.max(0,k-80);anchors.push({line:i+1,term,excerpt:l.slice(start,start+220),excerpt_start_column:start+1})}
    }
    return {terms:group,anchors};
  });
}
async function nativeTransport(url,timeout=20000){
  const u=new URL(url);
  if(u.protocol!=="https:"||u.port||u.username||u.password||!["api.github.com","registry.npmjs.org","raw.githubusercontent.com"].includes(u.hostname))throw Error("unapproved URL");
  const res=await fetch(url,{redirect:"error",signal:AbortSignal.timeout(timeout),headers:{"User-Agent":"SIEVE-R13-public-research","Accept":u.hostname==="api.github.com"?"application/vnd.github+json":"*/*"}});
  if(!res.ok||!res.body){const e=Error("HTTP "+res.status);e.http=res.status;throw e}
  const reader=res.body.getReader(),parts=[];let n=0;
  while(true){const x=await reader.read();if(x.done)break;n+=x.value.length;if(n>3500000){await reader.cancel();throw Error("response size limit")}parts.push(Buffer.from(x.value))}
  return {bytes:Buffer.concat(parts),http:res.status};
}
async function runOpen(t,route,transport=nativeTransport,options={}){
  if(!validTask(t)||!["github","npm"].includes(route))throw Error("invalid task/route");
  const limit=15,trace=[],cache=new Map(),cache_hits=[],start=Date.now();
  const deadline=options.deadline??(start+300000);
  async function get(kind,url,parser){
    if(cache.has(url)){cache_hits.push({kind,url,original:cache.get(url).ordinal});return cache.get(url).value}
    if(trace.length>=limit||Date.now()>=deadline)throw Error("BOUND_EXHAUSTED_BEFORE_CALL");
    const e={ordinal:trace.length+1,kind,url,status:"ATTEMPTED"};trace.push(e);const begin=Date.now();
    try{
      const x=await transport(url,Math.min(20000,Math.max(1,deadline-Date.now())));
      const b=Buffer.from(x.bytes);if(b.length>3500000)throw Error("response size limit");
      e.http=x.http;e.bytes=b.length;e.response_blob=gitBlob(new Uint8Array(b));
      const v=parser?parser(b):b;e.status="FETCHED";cache.set(url,{ordinal:e.ordinal,value:v});return v;
    }catch(err){e.status="UNKNOWN";e.http=err.http??e.http??null;e.error=String(err).slice(0,280);throw err}
    finally{e.elapsed_ms=Date.now()-begin}
  }
  async function inspect(c){
    let detail={rank:c.rank,repo:c.repo,discovery_name:c.name??null,discovery_version:c.version??null};
    try{
      const m=await get("public_repo_metadata",github("repos/"+c.repo),json);
      if(m.private!==false||m.archived!==false||!safeRepo(m.full_name)||!eq(m.full_name,c.repo)||!Number.isSafeInteger(m.id)||m.id<=0||(c.repo_id!==undefined&&m.id!==c.repo_id))return hold(detail,"PUBLIC_STABLE_ID_MISMATCH");
      const repo=m.full_name;detail={...detail,repo,repo_id:m.id,default_branch:m.default_branch,declared_repo_license:m.license?.spdx_id??null};
      let name=c.name,version=c.version;
      if(route==="github"){
        // Branch read is a discovery clue only; release evidence is independently pinned below.
        const p=await get("discover_root_package",github("repos/"+repo+"/contents/package.json?ref="+encodeURIComponent(m.default_branch)),json);
        if(p.type!=="file"||p.encoding!=="base64"||typeof p.content!=="string"||p.size>3500000)return hold(detail,"DISCOVERY_MANIFEST_UNAVAILABLE");
        const bytes=Buffer.from(p.content,"base64");
        if(bytes.length!==p.size||gitBlob(new Uint8Array(bytes))!==p.sha)return hold(detail,"DISCOVERY_MANIFEST_INTEGRITY",{integrity_failure:true});
        const discovered=json(bytes);name=discovered.name;version=discovered.version;
        detail.discovery_manifest={blob:p.sha,name,version,private:discovered.private??null};
        if(discovered.private===true)return hold(detail,"PRIVATE_OR_MONOREPO_ROOT");
      }
      if(!pkgOK(name)||!verOK(version))return hold(detail,"NO_VALID_PACKAGE_VERSION");
      const n=await get("npm_exact_version",registry(name,version),json);
      const commit=n.gitHead,repoLink=repoFrom(n.repository);
      detail.release={name:n.name,version:n.version,gitHead:commit??null,repository:repoLink,license:n.license??null,dist_integrity:n.dist?.integrity??null};
      if(n.name!==name||n.version!==version||!SHA.test(commit??"")||!eq(repoLink,repo)||typeof n.license!=="string"||!n.license.trim())return hold(detail,"RELEASE_IDENTITY_OR_LOCATOR_UNKNOWN");
      const cm=await get("pinned_git_commit",github("repos/"+repo+"/git/commits/"+commit),json);
      if(cm.sha!==commit||!SHA.test(cm.tree?.sha??""))return hold(detail,"COMMIT_BINDING_UNKNOWN");
      const tr=await get("pinned_root_tree",github("repos/"+repo+"/git/trees/"+cm.tree.sha),json);
      if(tr.sha!==cm.tree.sha||tr.truncated!==false||!Array.isArray(tr.tree))return hold(detail,"TREE_BINDING_UNKNOWN");
      detail.tree=tr.sha;
      const file=tr.tree.find(x=>x.path==="package.json");
      const docs=tr.tree.filter(x=>/^readme(?:\.md|\.markdown|\.rst|\.txt)?$/i.test(x.path)).sort((a,b)=>a.path.localeCompare(b.path));
      const doc=docs[0];
      function entry(x){return x&&x.type==="blob"&&["100644","100755"].includes(x.mode)&&SHA.test(x.sha??"")&&Number.isSafeInteger(x.size)&&x.size>=0&&x.size<=3500000}
      if(!entry(file)||!entry(doc))return hold(detail,"PINNED_ROOT_MANIFEST_OR_README_UNAVAILABLE");
      async function bound(x,kind){
        const bytes=await get(kind,raw(repo,commit,x.path),null);
        const sha=gitBlob(new Uint8Array(bytes));
        if(bytes.length!==x.size||sha!==x.sha){const err=Error("PINNED_BYTES_MISMATCH");err.integrity=true;throw err}
        return bytes;
      }
      const p=json(await bound(file,"pinned_manifest_bytes"));
      detail.manifest={path:file.path,sha:file.sha,size:file.size,name:p.name,version:p.version,license:p.license??null,repository:repoFrom(p.repository),main:p.main??null,exports:p.exports??null,types:p.types??null};
      if(p.private===true||p.name!==name||p.version!==version||p.license!==n.license||!eq(repoFrom(p.repository),repo))return hold(detail,"MANIFEST_REGISTRY_MISMATCH");
      const readme=text(await bound(doc,"pinned_readme_bytes"));
      const groups=anchorGroups(readme,t.evidence_groups);
      detail.readme={path:doc.path,sha:doc.sha,size:doc.size,groups};
      const all=groups.every(g=>g.anchors.length);
      return hold(detail,all?"LEXICAL_SOURCE_CANDIDATE_ONLY":"REQUIRED_DECLARATION_TERMS_UNRESOLVED",{status:all?"SOURCE_REVIEW_ONLY":"HOLD_UNKNOWN",release_binding:"BOUND",semantic_claim:"UNKNOWN",source_scope:"Published release identity and exact README lexical anchors only; no capability or semantic support inferred"});
    }catch(e){return hold(detail,String(e).slice(0,280),e.integrity?{integrity_failure:true}:{})}
  }
  let discoveries=[],reviews=[],search_error=null;
  try{
    const q=route==="github"?github("search/repositories?q="+encodeURIComponent(t.keywords+" in:name,description,readme")+"&per_page=5&page=1"):"https://registry.npmjs.org/-/v1/search?text="+encodeURIComponent(t.keywords)+"&size=5";
    discoveries=routeCandidates(route,await get("search_"+route,q,json));
    for(const c of discoveries.filter(x=>x.eligible).slice(0,2)){
      if(trace.length>=limit||Date.now()>=deadline)break;
      const a=await inspect(c);reviews.push(a);if(a.integrity_failure)break;
    }
  }catch(e){search_error=String(e).slice(0,280)}
  return {id:t.id,domain:t.domain,route,discoveries,reviews,unreviewed:discoveries.filter(x=>x.eligible&&!reviews.some(y=>y.rank===x.rank)).map(x=>({rank:x.rank,repo:x.repo})),search_error,attempts:trace.length,limit,cache_hits,trace,elapsed_ms:Date.now()-start,status:reviews.some(x=>x.integrity_failure)?"INTEGRITY_BLOCK":reviews.some(x=>x.status==="SOURCE_REVIEW_ONLY")?"SOURCE_REVIEW_ONLY":"HOLD_UNKNOWN",capability:"UNKNOWN",semantic_claim:"UNKNOWN",adoption:"BLOCKED",human_approval:"NOT_GIVEN"};
}
async function runResearchDevelopment(task,route,transport,options){
  if(task?.context==="known-official-runtime-document")return runtimeDefault(task,transport);
  if(task?.context==="open-package-research")return runOpen(task,route,transport??nativeTransport,options);
  return {status:"HOLD_UNKNOWN",reason:"UNSUPPORTED_CONTEXT",adoption:"BLOCKED",capability:"UNKNOWN"};
}
async function runContract(contract){
  if(contract.id!=="R13-F2-OPEN-RESEARCH-DEVELOPMENT-01"||contract.tasks.length!==3)throw Error("wrong frozen contract");
  const deadline=Date.now()+12*60*1000,arms=[];
  for(const t of contract.tasks)for(const route of ["github","npm"]){
    const a=await runResearchDevelopment({...t,context:"open-package-research"},route,nativeTransport,{deadline});arms.push(a);
    console.log("R13_F2_ARM_JSON_BEGIN");console.log(JSON.stringify(a));console.log("R13_F2_ARM_JSON_END");
  }
  const totals={attempts:arms.reduce((n,a)=>n+a.attempts,0),arms:arms.length,source_review_only:arms.filter(a=>a.status==="SOURCE_REVIEW_ONLY").length,hold_unknown:arms.filter(a=>a.status==="HOLD_UNKNOWN").length,integrity_blocks:arms.filter(a=>a.status==="INTEGRITY_BLOCK").length,provider:{github:arms.filter(a=>a.route==="github").map(a=>({id:a.id,status:a.status,attempts:a.attempts})),npm:arms.filter(a=>a.route==="npm").map(a=>({id:a.id,status:a.status,attempts:a.attempts}))}};
  console.log("R13_F2_SUMMARY_JSON_BEGIN");console.log(JSON.stringify({id:contract.id,environment:process.versions,totals,scope:"Development source acquisition only; no capability, comparison, channel credit or promotion"}));console.log("R13_F2_SUMMARY_JSON_END");
  if(totals.attempts>90||totals.arms!==6||totals.integrity_blocks)process.exitCode=1;
}
export {runOpen,runResearchDevelopment,repoFrom,anchorGroups,routeCandidates};
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){if(process.argv.length!==4||process.argv[2]!=="--contract")throw Error("usage: node sieve_live/general_research_r13.mjs --contract FILE");await runContract(JSON.parse(await readFile(process.argv[3],"utf8")))}
