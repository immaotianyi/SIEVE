import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,rm,readFile,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const repo=fileURLToPath(new URL('../',import.meta.url));
const session=(args)=>spawnSync(process.execPath,['agent/session.mjs',...args],{cwd:repo,encoding:'utf8'});
const cli=(args)=>spawnSync(process.execPath,['agent/cli.mjs',...args],{cwd:repo,encoding:'utf8'});
async function withDir(fn){const d=await mkdtemp(join(tmpdir(),'sieve-session-test-'));try{return await fn(d,join(d,'sess'));}finally{await rm(d,{recursive:true,force:true});}}
const readState=async dir=>JSON.parse(await readFile(join(dir,'session.json'),'utf8'));

test('session init creates a private ledger plus session.json and refuses reuse',()=>withDir(async(d,sess)=>{
 const res=session(['init',sess]);assert.equal(res.status,0,res.stderr);const out=JSON.parse(res.stdout);
 assert.equal(out.schema,'SIEVE-AGENT-SESSION-1');assert.equal(out.head.length,64);
 const st=await readState(sess);assert.equal(st.head,out.head);assert.equal(st.ledger,join(sess,'ledger'));assert.equal(st.pending_task_id,null);assert.deepEqual(st.history,[]);
 const again=session(['init',sess]);assert.equal(again.status,1);assert.match(again.stderr,/already exists/);
 const health=JSON.parse(cli(['doctor',st.ledger]).stdout);assert.equal(health.ok,true);assert.equal(health.head,st.head);
}));

test('session lifecycle auto-tracks head; HOLD leaves state unchanged; review_note admits the retry; abort is INTERRUPTED',()=>withDir(async(d,sess)=>{
 const initRes=session(['init',sess]);assert.equal(initRes.status,0,initRes.stderr);
 const task1=join(repo,'agent/examples/task.json'),result1=join(repo,'agent/examples/result.json');
 let res=session(['start',sess,task1]);assert.equal(res.status,0,res.stderr);let out=JSON.parse(res.stdout);assert.equal(out.decision,'RECORDING_STARTED_NOT_AUTHORIZATION');
 let st=await readState(sess);assert.equal(st.head,out.head);assert.equal(st.pending_task_id,'demo-001');
 res=session(['status',sess]);assert.equal(res.status,0,res.stderr);out=JSON.parse(res.stdout);assert.equal(out.pinned_head_checked,true);assert.equal(out.pending_task_id,'demo-001');assert.equal(out.completed,0);
 res=session(['finish',sess,result1]);assert.equal(res.status,0,res.stderr);out=JSON.parse(res.stdout);assert.ok(out.feedback.codes.includes('CLAIM_UNKNOWN'));
 st=await readState(sess);assert.equal(st.head,out.head);assert.equal(st.pending_task_id,null);assert.equal(st.history[0].task_id,'demo-001');assert.ok(st.history[0].feedback_codes.includes('CLAIM_UNKNOWN'));
 const base=JSON.parse(await readFile(task1,'utf8'));
 const tHold=join(d,'t-hold.json');await writeFile(tHold,JSON.stringify({...base,task_id:'demo-002'}));
 const before=await readFile(join(sess,'session.json'),'utf8');
 res=session(['start',sess,tHold]);assert.equal(res.status,0,res.stderr);out=JSON.parse(res.stdout);assert.equal(out.decision,'HOLD_REVIEW_REQUIRED');
 assert.equal(await readFile(join(sess,'session.json'),'utf8'),before);
 const tReview=join(d,'t-review.json');await writeFile(tReview,JSON.stringify({...base,task_id:'demo-002',review_note:'reviewed prior diagnostic; same target recheck'}));
 res=session(['start',sess,tReview]);assert.equal(res.status,0,res.stderr);out=JSON.parse(res.stdout);assert.equal(out.decision,'RECORDING_STARTED_NOT_AUTHORIZATION');assert.ok(out.advisories.length>0);
 st=await readState(sess);assert.equal(st.head,out.head);assert.equal(st.pending_task_id,'demo-002');
 res=session(['abort',sess,'test abort']);assert.equal(res.status,0,res.stderr);out=JSON.parse(res.stdout);assert.deepEqual(out.feedback.codes,['INTERRUPTED']);
 st=await readState(sess);assert.equal(st.pending_task_id,null);assert.equal(st.head,out.head);
}));

test('a tampered session head is rejected as expected-head mismatch and does not move the ledger',()=>withDir(async(d,sess)=>{
 let res=session(['init',sess]);assert.equal(res.status,0,res.stderr);
 const st=await readState(sess);const ledgerHead=st.head;st.head='0'.repeat(64);await writeFile(join(sess,'session.json'),JSON.stringify(st));
 res=session(['start',sess,join(repo,'agent/examples/task.json')]);assert.equal(res.status,1);assert.match(res.stderr,/expected head mismatch/);
 const after=await readState(sess);assert.equal(after.head,'0'.repeat(64));
 const stat=JSON.parse(cli(['status',st.ledger]).stdout);assert.equal(stat.head,ledgerHead);
}));

test('session rejects a session directory inside the repository',()=>{
 const inside=join(repo,'agent','.forbidden-session');
 const res=session(['init',inside]);assert.equal(res.status,1);assert.match(res.stderr,/outside repository/);
});