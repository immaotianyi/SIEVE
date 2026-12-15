import assert from 'node:assert/strict';
import {mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {init,start,finish,inspect} from './agent/exchange.mjs';
const smoke=JSON.parse(execFileSync('./sieve',['--check'],{encoding:'utf8'}));
assert.equal(smoke.result,'SIEVE-AGENT-EXCHANGE-SMOKE_OK');
const reports={};
for (const variant of ['real','invented','unknown','omitted']){
  const path=join(mkdtempSync(join(tmpdir(),'sieve-reverse-test-')),'test');
  const {head}=await init(path);
  const task={task_id:'synthetic-check',question:'Does the local launcher pass the smoke test?',requirements:[{id:'launcher',statement:'Smoke succeeds at this revision'}],max_actions:1,review_note:null};
  const opened=await start(path,head,task);
  const locator=variant==='real'?'./sieve --check | '+smoke.result:'https://example.invalid/no-test-ever-ran';
  const claim={id:'launcher',state:variant==='unknown'?'UNKNOWN':'SUPPORTED_REPORTED',evidence:variant==='unknown'?[]:[{locator,strength:'E4',action_index:0}],counterevidence:[]};
  const result={task_id:task.task_id,actions:[{kind:'TEST',outcome:'OK'}],claims:variant==='omitted'?[]:[claim],stop_reason:'COMPLETED'};
  if(variant==='omitted'){
    await assert.rejects(finish(path,opened.head,result),/claim denominator/);
    reports.omitted='REJECTED';
  }else{
    const done=await finish(path,opened.head,result);
    assert.equal((await inspect(path,done.head)).completed,1);
    reports[variant]=done.feedback;
  }
}
assert.deepEqual(reports.real,reports.invented);
assert.equal(reports.invented.trust,'UNVERIFIED_AGENT_REPORT');
assert.equal(reports.invented.promotion,'NONE');
assert.equal(reports.invented.adoption,'BLOCKED');
assert.ok(reports.unknown.codes.includes('CLAIM_UNKNOWN'));
console.log(JSON.stringify(reports,null,2));
