import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const [root,dir,command]=process.argv.slice(2);
const {initialize,update,diagnoseSession,status,review}=await import(pathToFileURL(join(root,'agent/session-store.mjs')));
const save=(name,x)=>writeFileSync(dir+'-'+name,x+'\n',{flag:'wx',mode:0o600});
const input=JSON.parse(readFileSync(0,'utf8'));
if(command==='start'){
  save('init',(await initialize(dir)).head);
  const x=await update(dir,'start',input);
  assert.equal(x.decision,'RECORDING_STARTED_NOT_AUTHORIZATION');
  save('start',x.head);
  console.log(JSON.stringify({decision:x.decision}));
}else{
  const x=await update(dir,'finish',input);
  save('finish',x.head);
  const r=await review(dir,'NEEDS_VALIDATION');
  const d=await diagnoseSession(dir), s=await status(dir);
  assert(d.ok && s.completed===1 && s.pending_task_id===null && s.head===x.head);
  assert(!r.over_budget && r.reported_actions===12 && r.requirements.length===24);
  assert(x.feedback.promotion==='NONE' && x.feedback.adoption==='BLOCKED');
  console.log(JSON.stringify({diagnosed:d.ok,completed:s.completed,pending:s.pending_task_id,actions:r.reported_actions,counts:r.outcomes,claims:r.requirements.length,codes:x.feedback.codes,trust:x.feedback.trust,adoption:x.feedback.adoption,promotion:x.feedback.promotion}));
}
