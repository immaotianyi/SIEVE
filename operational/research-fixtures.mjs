// Synthetic own-code source bytes, not real package names or benchmark labels.
import { sourceReceipt } from "./research-adapter.mjs";
import { gitBlob } from "../sieve_live/connector_review.mjs";
const repo="sieve-fixture/alpha",name="sieve-fixture-alpha",version="1.2.3",commit="1".repeat(40),tree="2".repeat(40);
const api="https://api.github.com/",npm="https://registry.npmjs.org/",raw="https://raw.githubusercontent.com/"+repo+"/"+commit+"/";
const json=x=>sourceReceipt(Buffer.from(JSON.stringify(x)));
const bytes=x=>sourceReceipt(Buffer.from(x));
const task=(id="FIXTURE",keyword="fixture alpha")=>({id,context:"open-package-research",domain:"synthetic-fixture",request:"Locate version-bound package declaration evidence (fixture only).",keywords:keyword,evidence_groups:[["cancel signal"],["timeout limit"]]});
function fixture(t,variant="normal"){
 const manifest=JSON.stringify({name,version,license:"MIT",repository:{type:"git",url:"https://github.com/"+repo},main:"index.js"});
 const doc=variant==="missing_terms"?"# Fixture\nNo required terms.\n":"# Fixture\nThis fixture declares cancel signal.\nThis fixture declares timeout limit.\n";
 const entry=(path,body)=>({path,type:"blob",mode:"100644",sha:gitBlob(Buffer.from(body)),size:Buffer.byteLength(body)});
 const rows=[entry("package.json",manifest),entry("README.md",doc)];
 const searchRepo=api+"search/repositories?q="+encodeURIComponent(t.keywords+" in:name,description,readme")+"&per_page=5&page=1";
 const searchNpm=npm+"-/v1/search?text="+encodeURIComponent(t.keywords)+"&size=5";
 const meta={id:12345,full_name:repo,private:false,archived:false,default_branch:"main",license:{spdx_id:"MIT"}};
 const release={name,version,gitHead:commit,repository:{type:"git",url:"https://github.com/"+repo},license:variant==="release_conflict"?"Apache-2.0":"MIT"};
 return {
  [searchRepo]:json({items:[{id:meta.id,full_name:repo,archived:false,description:"synthetic fixture"}]}),
  [searchNpm]:json({objects:[{package:{name,version,description:"synthetic fixture",links:{repository:"https://github.com/"+repo}}}]}),
  [api+"repos/"+repo]:json(meta),
  [api+"repos/"+repo+"/contents/package.json?ref=main"]:json({type:"file",encoding:"base64",content:Buffer.from(manifest).toString("base64"),size:Buffer.byteLength(manifest),sha:gitBlob(Buffer.from(manifest))}),
  [npm+name+"/"+version]:json(release),
  [api+"repos/"+repo+"/git/commits/"+commit]:json({sha:commit,tree:{sha:tree}}),
  [api+"repos/"+repo+"/git/trees/"+tree]:json({sha:tree,truncated:false,tree:rows}),
  [raw+"package.json"]:bytes(manifest),
  [raw+"README.md"]:bytes(variant==="tamper"?doc+"altered\n":doc)
 };
}
export {task,fixture,json,repo,name,commit,raw};
