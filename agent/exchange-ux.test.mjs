import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm,writeFile,readdir,readFile} from 'node:fs/promises';
import {tmpdir,hostname} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {init,start,inspect,validateTask,validateResult} from './exchange.mjs';

const repo=fileURLToPath(new URL('../',import.meta.url));
const t=(id='t1')=>({task_id:id,question:'q',requirements:[{id:'cap',statement:'Capability.'},{id:'lic',statement:'Licence.'}],max_actions:1,review_note:null});
const unknown=id=>({id,state:'UNKNOWN',evidence:[],counterevidence:[]});
const r=(id='t1')=>({task_id:id,actions:[],claims:[unknown('cap'),unknown('lic')],stop_reason:'BLOCKED'});
const err=fn=>{let e;try{fn()}catch(x){e=x}assert.ok(e,'expected rejection');return String(e.message)};
const cli=(args)=>{const res=spawnSync(process.execPath,['agent/cli.mjs',...args],{cwd:repo,encoding:'utf8'});return res};
async function withLedger(fn){const dir=await mkdtemp(join(tmpdir(),'sieve-ux-'));try{return await fn(join(dir,'ledger'));}finally{await rm(dir,{recursive:true,force:true});}}

test('validation errors name the offending field, claim id, index or bound',()=>{
 let m=err(()=>validateTask({...t(),authorization:'YES'}));assert.match(m,/invalid task/);assert.match(m,/authorization/);
 m=err(()=>{const x={...t()};delete x.review_note;validateTask(x)});assert.match(m,/review_note/);
 m=err(()=>validateTask({...t(),max_actions:0}));assert.match(m,/max_actions/);assert.match(m,/1\.\.64/);
 m=err(()=>validateTask({...t(),requirements:[{id:'cap',statement:'x'},{id:'cap',statement:'y'}]}));assert.match(m,/duplicate requirement id/);assert.match(m,/cap/);
 m=err(()=>validateResult(t(),{...r(),claims:[unknown('cap')]}));assert.match(m,/claim denominator/);assert.match(m,/expected exactly 2 claims/);
 m=err(()=>validateResult(t(),{...r(),claims:[unknown('cap'),unknown('other')]}));assert.match(m,/other/);
 m=err(()=>validateResult(t(),{...r(),actions:[{kind:'FETCH',outcome:'DONE'}]}));assert.match(m,/actions\[0\]\.outcome/);
 const ev={locator:'x',strength:'E2',action_index:0};
 m=err(()=>validateResult(t(),{...r(),actions:[{kind:'FETCH',outcome:'FAILED'}],claims:[{id:'cap',state:'SUPPORTED_REPORTED',evidence:[ev],counterevidence:[]},unknown('lic')]}));assert.match(m,/claims\[0\]\.evidence\[0\]\.action_index/);assert.match(m,/FAILED/);
 m=err(()=>validateResult(t(),{...r(),actions:[{kind:'FETCH',outcome:'OK'}],claims:[{id:'cap',state:'SUPPORTED_REPORTED',evidence:[{...ev,strength:'E9'}],counterevidence:[]},unknown('lic')]}));assert.match(m,/strength/);assert.match(m,/E9/);
 m=err(()=>validateResult(t(),{...r(),claims:[{id:'cap',state:'SUPPORTED_REPORTED',evidence:[],counterevidence:[]},unknown('lic')]}));assert.match(m,/requires evidence/);assert.match(m,/cap/);
 m=err(()=>validateResult(t(),r('other')));assert.match(m,/task_id/);assert.match(m,/other/);
 // exactly the same rejection semantics as before, just more specific text
 assert.deepEqual(validateTask(t()),t());validateResult(t(),r());
});

test('help and --help exit 0 with usage and the complete command list (baseline exited 1)',()=>{
 for(const arg of ['help','--help','-h']){
  const res=cli([arg]);assert.equal(res.status,0,res.stderr);const h=JSON.parse(res.stdout);
  assert.equal(h.kind,'HELP');assert.equal(h.schema,'SIEVE-AGENT-EXCHANGE-1');assert.ok(h.flow.length>=4);
  for(const c of ['describe','help','init','status','doctor','start','finish','abort','feedback_packet'])assert.ok(h.commands[c],c);
 }
});

test('doctor reports a healthy ledger without changing it, and sees a pending task',()=>withLedger(async p=>{
 const h=await init(p);const before=await readdir(p);const raw=await readFile(join(p,'00000001.json'),'utf8');
 const res=cli(['doctor',p]);assert.equal(res.status,0,res.stderr);const d=JSON.parse(res.stdout);
 assert.equal(d.ok,true);assert.equal(d.journal_readable,true);assert.equal(d.locked,false);assert.equal(d.head,h.head);assert.equal(d.completed,0);assert.equal(d.pending_task_id,null);
 assert.deepEqual(await readdir(p),before);assert.equal(await readFile(join(p,'00000001.json'),'utf8'),raw);
 const s=await start(p,h.head,t());const d2=JSON.parse(cli(['doctor',p]).stdout);
 assert.equal(d2.pending_task_id,'t1');assert.equal(d2.completed,0);assert.equal(d2.ok,true);assert.equal(d2.head,s.head);
}));

test('doctor reads a simulated dead lock: reports stale but never deletes or unlocks',()=>withLedger(async p=>{
 const h=await init(p);const lock=JSON.stringify({pid:2147483646,host:hostname(),nonce:'dead-test'})+'\n';
 await writeFile(join(p,'.lock'),lock);
 const res=cli(['doctor',p]);assert.equal(res.status,0,res.stderr);const d=JSON.parse(res.stdout);
 assert.equal(d.locked,true);assert.equal(d.lock.stale_suspected,true);assert.equal(d.lock.alive,false);assert.equal(d.lock.pid,2147483646);assert.equal(d.ok,false);
 assert.ok(d.issues.some(x=>x.includes('lock')));assert.equal(await readFile(join(p,'.lock'),'utf8'),lock);
 await assert.rejects(()=>start(p,h.head,t()),/ledger busy or interrupted/);
}));

test('doctor survives a leftover .pending-* entry and names it without mutating the ledger',()=>withLedger(async p=>{
 const h=await init(p);await writeFile(join(p,'.pending-test'),'partial');const before=await readdir(p);
 const res=cli(['doctor',p]);assert.equal(res.status,0,res.stderr);const d=JSON.parse(res.stdout);
 assert.equal(d.ok,false);assert.equal(d.journal_readable,false);assert.deepEqual(d.pending_files,['.pending-test']);assert.ok(d.unexpected_entries.includes('.pending-test'));
 assert.deepEqual(await readdir(p),before);
 await assert.rejects(()=>inspect(p,h.head),/unexpected or interrupted journal entry/);
}));

test('old valid payloads still validate and old invalid ones still reject after the message change',()=>{
 assert.doesNotThrow(()=>validateResult(t(),r()));
 assert.doesNotThrow(()=>validateTask(t()));
 assert.throws(()=>validateResult(t(),{...r(),promotion:'YES'}),/invalid result/);
 assert.throws(()=>validateTask({...t(),authorization:'YES'}),/invalid task/);
});