// Zero-external-call smoke: temp ledger, the example task/result, then assert and clean up.
import assert from 'node:assert/strict';
import {mkdtemp,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {init,start,finish,inspect} from './exchange.mjs';
const dir=await mkdtemp(join(tmpdir(),'sieve-exchange-smoke-'));
const ledger=join(dir,'ledger');
try{
 const task=JSON.parse(await readFile(fileURLToPath(new URL('./examples/task.json',import.meta.url)),'utf8'));
 const result=JSON.parse(await readFile(fileURLToPath(new URL('./examples/result.json',import.meta.url)),'utf8'));
 const i=await init(ledger);
 assert.equal(i.schema,'SIEVE-AGENT-EXCHANGE-1');
 const s=await start(ledger,i.head,task);
 assert.equal(s.decision,'RECORDING_STARTED_NOT_AUTHORIZATION');
 const f=await finish(ledger,s.head,result);
 assert.ok(f.feedback.codes.includes('CLAIM_UNKNOWN'));
 assert.equal(f.feedback.action_count_verified,false);
 const st=await inspect(ledger,f.head);
 assert.equal(st.completed,1);assert.equal(st.pending_task_id,null);assert.equal(st.pinned_head_checked,true);
 console.log(JSON.stringify({smoke:'SIEVE-AGENT-EXCHANGE-SMOKE-1',steps:['init','start','finish','status'],feedback_codes:f.feedback.codes,result:'SIEVE-AGENT-EXCHANGE-SMOKE_OK'}));
}catch(e){console.error(JSON.stringify({error:'SMOKE_FAILED',message:String(e.message||e)}));process.exitCode=1;}
finally{await rm(dir,{recursive:true,force:true});}