import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdir, mkdtemp, readFile, readdir, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import {initialize, update, review, packet, status} from './session-store.mjs';

const repo = fileURLToPath(new URL('../', import.meta.url));
const original = {
  task_id:'public-fixture',question:'Compare example A and example B',
  requirements:[{id:'comparison',statement:'Check both example candidates'}],
  max_actions:2,review_note:null
};
const report = {
  task_id: original.task_id,
  actions:[{kind:'FETCH',outcome:'OK'},{kind:'FETCH',outcome:'OK'}],
  claims:[{id:'comparison',state:'SUPPORTED_REPORTED',evidence:[
    {locator:'https://example.invalid/a',strength:'E2',action_index:0},
    {locator:'https://example.invalid/b',strength:'E1',action_index:1}
  ],counterevidence:[]}],stop_reason:'COMPLETED'
};

async function setup(t, finished=true) {
  const home=await mkdtemp(join(tmpdir(),'SIEVE review '));
  t.after(()=>rm(home,{force:true,recursive:true}));
  const base=join(home,'state','sieve');
  await mkdir(base,{mode:0o700,recursive:true});
  const dir=join(base,'session');
  await initialize(dir);
  if(finished) {
    await update(dir,'start',original);
    const f=await update(dir,'finish',report);
    assert.deepEqual(f.feedback.codes,['NO_COUNTEREVIDENCE_REPORTED']);
  }
  return {dir,home};
}

async function bytes(dir) {
  const files=['session.json',...(await readdir(join(dir,'ledger'))).sort().map(n=>'ledger/'+n)];
  return Promise.all(files.map(async name=>[name,await readFile(join(dir,name),'utf8')]));
}

test('issue 4: mixed strengths are visible locally, with untouched low-strength semantics', async t=>{
  const {dir}=await setup(t);
  const before=await bytes(dir), aggregate=await packet(dir);
  const view=await review(dir);
  assert.equal(aggregate.diagnostic_counts.LOW_STRENGTH,0);
  assert.equal(view.choice,null);
  assert.deepEqual(view.requirements,[{position:1,state:'SUPPORTED_REPORTED',
    evidence:{E2:1,E1:1},counterevidence:{},mixed_strength:true}]);
  assert.equal(view.reported_actions,2);
  assert.deepEqual(await bytes(dir),before);
  assert.equal(JSON.stringify(await packet(dir)),JSON.stringify(aggregate));
});

test('frozen position order, counterevidence, UNKNOWN, overspend and failed attempts survive',async t=>{
  const {dir}=await setup(t,false);
  const requirements=[{id:'unseen',statement:'Check the unobserved option'}, ...original.requirements];
  await update(dir,'start',{...original,max_actions:1,requirements});
  const negative=report.claims[0].evidence[1];
  const claims=[{...report.claims[0],counterevidence:[negative]},
    {id:'unseen',state:'UNKNOWN',evidence:[],counterevidence:[]}];
  const actions=[...report.actions,{kind:'TEST',outcome:'FAILED'},{kind:'SEARCH',outcome:'UNKNOWN'}];
  await update(dir,'finish',{...report,claims,actions,stop_reason:'BUDGET'});
  const out=await review(dir);
  assert.equal(out.requirements[0].state,'UNKNOWN');
  assert.deepEqual(out.requirements[1].counterevidence,{E1:1});
  assert.equal(out.stop_reason,'BUDGET');
  assert.equal(out.over_budget,true);
  assert.deepEqual(out.outcomes,{OK:2,FAILED:1,UNKNOWN:1});
});

test('review choices are advisory only and omit private fields on the actual launcher', async t=>{
  const {dir,home}=await setup(t);
  const before=await bytes(dir), pin=(await status(dir)).head;
  for(const choice of ['NO_FINDING','NEEDS_VALIDATION','REPRODUCIBLE_AWAITING_CONSENT']){
    const p=spawnSync(join(repo,'sieve'),['--linux','review',choice],
      {cwd:home,env:{...process.env,HOME:home,XDG_STATE_HOME:join(home,'state')},encoding:'utf8',timeout:8000});
    assert.equal(p.status,0,p.stderr);
    const result=JSON.parse(p.stdout);
    for(const fragment of [home,pin,original.question,original.task_id,'example.invalid','comparison','Check both'])
      assert.equal(p.stdout.includes(fragment),false);
    assert.equal(result.choice,choice);
    assert.equal(result.choice_saved,false);
    assert.equal(result.human_approval,'NOT_GIVEN');
    assert.equal(result.promotion,'NONE');
    assert.equal(result.external_calls_by_sieve,0);
    assert.equal(result.publication,'EXPLICIT_OPERATOR_CONSENT_REQUIRED');
  }
  await assert.rejects(review(dir,'__proto__'),/invalid review/);
  await assert.rejects(review(dir,'APPROVED'),/invalid review/);
  assert.deepEqual(await bytes(dir),before);
});

test('latest task only: no fallback over empty, pending or interrupted work',async t=>{
  const {dir}=await setup(t,false);
  await assert.rejects(review(dir),/no finished result/);
  await update(dir,'start',original);
  await update(dir,'finish',report);
  await update(dir,'start',{...original,task_id:'second',question:'Different question'});
  await assert.rejects(review(dir),/pending/);
  await update(dir,'abort','stop');
  await assert.rejects(review(dir),/no finished result/);
});

test('busy or stale sessions cannot expose a review',async t=>{
  const {dir}=await setup(t);
  const lock=join(dir,'ledger','.lock');
  await writeFile(lock,'blocked',{mode:0o600});
  await assert.rejects(review(dir),/busy/);
  assert.equal(await readFile(lock,'utf8'),'blocked');
  await rm(lock);
  const path=join(dir,'session.json');
  const state=JSON.parse(await readFile(path));
  await writeFile(path,JSON.stringify({...state,head:'0'.repeat(64)}));
  await assert.rejects(review(dir),/head mismatch/);
});
