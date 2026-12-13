function gitBlob(s){
 const bytes=Array.from(unescape(encodeURIComponent(s)),c=>c.charCodeAt(0));
 const pre=Array.from("blob "+bytes.length+"\0",c=>c.charCodeAt(0));
 const b=pre.concat(bytes),bits=b.length*8;
 b.push(128);while(b.length%64!==56)b.push(0);
 for(let i=7;i>=0;i--)b.push(Math.floor(bits/2**(i*8))&255);
 let H=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0];const rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let i=0;i<b.length;i+=64){const w=[];for(let j=0;j<16;j++)w[j]=((b[i+4*j]<<24)|(b[i+4*j+1]<<16)|(b[i+4*j+2]<<8)|b[i+4*j+3])>>>0;for(let j=16;j<80;j++)w[j]=rol(w[j-3]^w[j-8]^w[j-14]^w[j-16],1);let [a,c,d,e,f]=H;for(let j=0;j<80;j++){let q,k;if(j<20){q=(c&d)|(~c&e);k=0x5a827999}else if(j<40){q=c^d^e;k=0x6ed9eba1}else if(j<60){q=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc}else{q=c^d^e;k=0xca62c1d6}let v=(rol(a,5)+q+f+k+w[j])>>>0;f=e;e=d;d=rol(c,30);c=a;a=v}H=H.map((x,j)=>(x+[a,c,d,e,f][j])>>>0)}
 return {sha:H.map(x=>x.toString(16).padStart(8,"0")).join(""),size:bytes.length}
}

function lines(s){return s.replace(/\r?\n$/,"").split(/\r?\n/)}

function contextIds(input){const marker="$context$ = ";const at=input.indexOf(marker);if(at<0)throw Error("missing context");const ctx=input.slice(at+marker.length);const ids=Array.from(ctx.matchAll(/(?:^|\s)(sent[1-9]\d*):\s/g),x=>x[1]);if(!ids.length||new Set(ids).size!==ids.length)throw Error("bad context ids");return ids}

function parseProof(s){
 if(typeof s!=="string"||!/^\s*\$proof\$\s*=\s*/.test(s))return null;
 let text=s.replace(/^\s*\$proof\$\s*=\s*/,"").trim();
 if(!text)return null;
 const segments=text.split(";").map(x=>x.trim());if(segments[segments.length-1]==="")segments.pop();
 if(!segments.length||segments.length>100)return null;
 const steps=[];
 for(const segment of segments){
  const m=segment.match(/^((?:sent|int)[1-9]\d*(?:\s*&\s*(?:sent|int)[1-9]\d*)*)\s*->\s*(hypothesis|int[1-9]\d*(?=\s*:))(?:\s*:\s*(.+))?$/);
  if(!m||m[2]!=="hypothesis"&&!m[3])return null;
  steps.push({premises:m[1].split(/\s*&\s*/),target:m[2]})
 }
 return steps
}

function audit(input){
 const graph=parseProof(input.proof);
 if(!graph)return {B0:"UNKNOWN",B1:"UNKNOWN",reason:"PARSE",leaves:null,rootLeaves:null,graph:null};
 const leaves=[...new Set(graph.flatMap(x=>x.premises.filter(y=>y.startsWith("sent"))))].sort();
 const allowed=new Set(input.context_ids),targets=new Set(graph.map(x=>x.target));
 let reason=null;
 if(graph.filter(x=>x.target==="hypothesis").length!==1)reason="ROOT_COUNT";
 else if(targets.size!==graph.length)reason="DUPLICATE_TARGET";
 else if(leaves.some(x=>!allowed.has(x)))reason="SOURCE_ID_MISSING";
 else if(graph.some(x=>x.premises.some(y=>y.startsWith("int")&&!targets.has(y))))reason="INTERMEDIATE_MISSING";
 if(reason)return {B0:"HOLD",B1:"HOLD",reason,leaves,rootLeaves:null,graph};
 const map=new Map(graph.map(x=>[x.target,x.premises])),vis=new Set(),active=new Set(),rootLeaves=new Set();let cycle=false;
 function visit(x){if(x.startsWith("sent")){rootLeaves.add(x);return}if(active.has(x)){cycle=true;return}if(vis.has(x))return;active.add(x);for(const y of map.get(x))visit(y);active.delete(x);vis.add(x)}
 visit("hypothesis");
 const bad=cycle?"CYCLE":vis.size!==graph.length?"DISCONNECTED":!rootLeaves.size?"NO_ROOT_LEAF":null;
 return {B0:"PASS_STRUCTURE",B1:bad?"HOLD":"PASS_STRUCTURE",reason:bad||"PASS",leaves,rootLeaves:[...rootLeaves].sort(),graph}
}

function execute(data){
 const gold=lines(data.gold).map(JSON.parse),large=lines(data.large),big=lines(data["11B"]),meta=lines(data.alignment);
 if([gold,large,big,meta].some(x=>x.length!==187))throw Error("unexpected population "+JSON.stringify([gold.length,large.length,big.length,meta.length]));
 if(new Set(gold.map(x=>x.id)).size!==187||gold.some((x,i)=>x.id!==meta[i].split("\t")[0]))throw Error("alignment failure");
 const inputs=[],labels=[],rows=[],controls=[];
 for(let i=2;i<187;i++){
  const ids=contextIds(gold[i].input),g=parseProof(gold[i].output);if(!g)throw Error("gold parse failure row "+(i+1));
  const gl=[...new Set(g.flatMap(x=>x.premises.filter(y=>y.startsWith("sent"))))].sort();if(!gl.length)throw Error("gold no leaves row "+(i+1));
  const cid="Q"+String(i-1).padStart(3,"0");
  for(const [model,proof] of [["large",large[i]],["11B",big[i]],["gold",gold[i].output]]){
    inputs.push({case_id:cid,model,context_ids:ids,proof});labels.push({case_id:cid,model,external_id:gold[i].id,gold_leaves:gl});
  }
 }
 // Freeze all arm outputs in memory before joining gold leaf annotations.
 const armOutputs=inputs.map(x=>({case_id:x.case_id,model:x.model,...audit(x)}));
 for(let i=0;i<armOutputs.length;i++){
  const a=armOutputs[i],l=labels[i];
  const covered=a.leaves===null?null:l.gold_leaves.every(x=>a.leaves.includes(x));
  const rootCovered=a.rootLeaves===null?null:l.gold_leaves.every(x=>a.rootLeaves.includes(x));
  const row={case_id:a.case_id,external_id:l.external_id,model:a.model,context_ids:inputs[i].context_ids,gold_leaves:l.gold_leaves,graph:a.graph,leaves:a.leaves,root_leaves:a.rootLeaves,reference:covered===null?"UNKNOWN":covered?"ANNOTATED_SET_COVERED":"MISSING_ANNOTATED_PREMISE",root_covered:rootCovered,B0:a.B0,B1:a.B1,reason:a.reason};
  (a.model==="gold"?controls:rows).push(row)
 }
 function aggregate(rs){
  const known=rs.filter(x=>x.reference!=="UNKNOWN");
  const n={n:rs.length,covered:known.filter(x=>x.reference==="ANNOTATED_SET_COVERED").length,missing:known.filter(x=>x.reference==="MISSING_ANNOTATED_PREMISE").length,reference_unknown:rs.length-known.length,root_covered:rs.filter(x=>x.root_covered===true).length,root_unknown:rs.filter(x=>x.root_covered===null).length};
  for(const arm of ["B0","B1"]){n[arm]={pass:rs.filter(x=>x[arm]==="PASS_STRUCTURE").length,hold:rs.filter(x=>x[arm]==="HOLD").length,unknown:rs.filter(x=>x[arm]==="UNKNOWN").length,false_pass:known.filter(x=>x.reference==="MISSING_ANNOTATED_PREMISE"&&x[arm]==="PASS_STRUCTURE").length,false_hold:known.filter(x=>x.reference==="ANNOTATED_SET_COVERED"&&x[arm]==="HOLD").length,correct:known.filter(x=>x.reference==="ANNOTATED_SET_COVERED"?x[arm]==="PASS_STRUCTURE":x[arm]==="HOLD").length}}
  const good=(x,arm)=>x.reference==="UNKNOWN"?false:x.reference==="ANNOTATED_SET_COVERED"?x[arm]==="PASS_STRUCTURE":x[arm]==="HOLD";
  n.wins=rs.filter(x=>good(x,"B1")&&!good(x,"B0")).length;n.losses=rs.filter(x=>good(x,"B0")&&!good(x,"B1")).length;n.ties=rs.length-n.wins-n.losses;
  return n
 }
 const total=aggregate(rows),byModel=Object.fromEntries(["large","11B"].map(m=>[m,aggregate(rows.filter(x=>x.model===m))])),goldControls=aggregate(controls);
 const changed=rows.filter(x=>x.B0!==x.B1).map(x=>({case_id:x.case_id,external_id:x.external_id,model:x.model,reference:x.reference,B0:x.B0,B1:x.B1,reason:x.reason}));
 const unique=(rs)=>new Set(rs.map(x=>x.case_id)).size;
 const clusters={claims:unique(rows),missing_annotated_premise_at_least_one_model:unique(rows.filter(x=>x.reference==="MISSING_ANNOTATED_PREMISE")),false_pass_B0:unique(rows.filter(x=>x.reference==="MISSING_ANNOTATED_PREMISE"&&x.B0==="PASS_STRUCTURE")),false_pass_B1:unique(rows.filter(x=>x.reference==="MISSING_ANNOTATED_PREMISE"&&x.B1==="PASS_STRUCTURE")),changed:unique(rows.filter(x=>x.B0!==x.B1))};
 const qualifies=total.B1.correct-total.B0.correct>=5&&total.losses===0&&total.B1.false_hold<=total.B0.false_hold&&goldControls.B0.pass===185&&goldControls.B1.pass===185&&total.n===370;
 return {total,byModel,goldControls,changed,clusters,qualifies,rows,controls}
}

module.exports={gitBlob,lines,contextIds,parseProof,audit,execute};
if(require.main===module){const fs=require('node:fs');const path=require('node:path');const dir=process.argv[2];const c=require('./contract.json');const data={};for(const f of c.reference.files){const s=fs.readFileSync(path.join(dir,f.role+'.txt'),'utf8');const h=gitBlob(s);if(h.sha!==f.sha||h.size!==f.size)throw Error('source mismatch '+f.role);data[f.role]=s;} console.log(JSON.stringify(execute(data),null,2));}
