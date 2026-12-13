// Fixed non-business infrastructure connectivity run. No package selection or external follow-up.
import {mkdtemp} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {initPublicProbe,runResearchPublicProbe,auditResearch} from "./research-adapter.mjs";
import {readJournal} from "./journal.mjs";
import {PROBE_URLS} from "./research-transport.mjs";
const args=process.argv.slice(2);
if(args.length>1||args.length===1&&args[0]!=="--init-only")throw Error("invalid probe arguments");
const parent=await mkdtemp(join(tmpdir(),"sieve-probe-")),dir=join(parent,"ledger"),rows=[];
let head=await initPublicProbe(dir);
if(args[0]==="--init-only"){
 const a=await auditResearch(dir,head);
 if(a.scope!=="FIXED_PUBLIC_CONNECTIVITY_ONLY"||a.events!==1||a.spent!==0||a.request_starts!==0||a.completed!==0)throw Error("probe initialization invariant");
 console.log("SIEVE_PROBE_INIT_ONLY "+JSON.stringify({events:a.events,charged:a.spent,request_starts:a.request_starts,scope:a.scope}));
 process.exit(0);
}
for(const route of ["github","npm"]){
 const out=await runResearchPublicProbe(dir,head,route);head=out.head;
 const j=await readJournal(dir),start=j.events.find(e=>e.type==="RESEARCH_START"&&e.payload.route===route);
 const events=j.events.filter(e=>e.payload.run_id===start.payload.run_id);
 const reserves=events.filter(e=>e.type==="RESEARCH_RESERVED");
 const r=events.find(e=>e.type==="RESEARCH_RESPONSE")?.payload.receipt;
 if(reserves.length!==1||reserves[0].payload.url!==PROBE_URLS[route]||!r||out.charged!==1||out.network_request_starts>1||out.report.adoption!=="BLOCKED")throw Error("public probe accounting or egress mismatch");
 const {base64,...metadata}=r;
 // Preserve raw bytes only if the small response consists entirely of the expected empty public search envelope.
 let empty=null;
 if(base64){try{const b=JSON.parse(Buffer.from(base64,"base64").toString("utf8"));
  const ok=route==="github"?Object.keys(b).every(k=>["total_count","incomplete_results","items"].includes(k))&&b.total_count===0&&b.items?.length===0&&typeof b.incomplete_results==="boolean":Object.keys(b).every(k=>["objects","total","time","timestamp"].includes(k))&&b.total===0&&b.objects?.length===0&&Object.values(b).every(v=>typeof v==="number"||typeof v==="string"&&/^[0-9T:.Z+-]+$/.test(v)||Array.isArray(v)&&v.length===0);
  if(ok&&Buffer.from(base64,"base64").length<=1024)empty=base64;
 }catch{}}
 rows.push({route,url:PROBE_URLS[route],receipt:metadata,empty_response_base64:empty,raw_response_retention:empty!==null?"EMPTY_ENVELOPE_ARCHIVED":r.status==="FETCHED"?"LOCAL_LEDGER_ONLY":"REJECTED_BODY_NOT_RETAINED",discovery_count:out.report.discoveries.length,search_parsed:out.report.search_error===null,decision:out.decision,charged:out.charged,request_starts:out.network_request_starts,denied:out.denied,adoption:"BLOCKED",semantic_claim:"UNKNOWN"});
}
const audit=await auditResearch(dir,head);
if(audit.spent!==2||audit.completed!==2||audit.request_starts!==rows.reduce((a,b)=>a+b.request_starts,0))throw Error("probe audit mismatch");
console.log("SIEVE_PUBLIC_CONNECTIVITY "+JSON.stringify({rows,head:audit.head,events:audit.events,charged:audit.spent,request_starts:audit.request_starts,completed:audit.completed,semantic_credit:audit.semantic_credit,replay:true,verdict:rows.every(x=>x.receipt.status==="FETCHED"&&x.search_parsed)?"TWO_FIXED_PUBLIC_SEARCH_ENDPOINTS_RESPONDED":"PARTIAL_OR_UNKNOWN_CONNECTIVITY",business_gate:"CLOSED"}));
