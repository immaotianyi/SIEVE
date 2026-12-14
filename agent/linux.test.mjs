import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, readFile, rm, lstat, writeFile} from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
async function sandbox(t) {
  const home = await mkdtemp(join(tmpdir(), 'SIEVE Linux 测试 '));
  t.after(() => rm(home, {recursive:true, force:true}));
  const xdg = join(home,'another state');
  const launch = (args=[], input='', code=0, state=xdg, mac=false) => {
    const exe = join(root, mac ? 'SIEVE.command' : 'sieve');
    const prefix = mac || process.platform==='linux' ? [] : ['--linux'];
    const x = spawnSync(exe, [...prefix,...args], {cwd:home, encoding:'utf8',timeout:10000,input,
      env:{...process.env,PATH:dirname(process.execPath)+':'+process.env.PATH,HOME:home,TMPDIR:home,XDG_STATE_HOME:state}});
    assert.ifError(x.error);
    assert.equal(x.status,code,x.stderr+x.stdout);
    return code ? x.stderr : x.stdout;
  };
  return {home,xdg,launch};
}

test('Linux XDG handles spaces, reopens unfinished work and isolates the original Mac session', async t => {
  const {home,xdg,launch}=await sandbox(t);
  assert.match(launch(['--help']),/Linux/);
  assert.match(launch(['--check']),/SMOKE_OK/);
  await assert.rejects(lstat(xdg),{code:'ENOENT'});
  launch();
  const task=await readFile(join(root,'agent/examples/task.json'),'utf8');
  const first=JSON.parse(launch(['start','-'],task));
  launch();
  assert.equal(JSON.parse(launch(['pending'])).task_id,first.task_id);
  const status=JSON.parse(launch(['status']));
  assert.equal(status.head,first.head);
  assert.equal(status.session.dir,join(xdg,'sieve','session'));
  launch([], '',0,xdg,true);
  const mac=JSON.parse(launch(['status'],'',0,xdg,true));
  assert.equal(mac.session.dir,join(home,'Library','Application Support','SIEVE','session'));
  assert.notEqual(mac.head,status.head);
  assert.equal(mac.pending_task_id,null);
  assert.deepEqual(JSON.parse(launch(['abort','interrupted'])).feedback.codes,['INTERRUPTED']);
  assert.equal(JSON.parse(launch(['doctor'])).completed,1);
});

test('empty or relative XDG uses private home state, doctor refuses pin drift without repair', async t => {
  const {home,launch}=await sandbox(t);
  launch([], '',0,'relative');
  const expected=join(home,'.local','state','sieve','session');
  const status=JSON.parse(launch(['status'],'',0,''));
  assert.equal(status.session.dir,expected);
  const file=join(expected,'session.json');
  const s=JSON.parse(await readFile(file));
  s.head='0'.repeat(64);
  await writeFile(file,JSON.stringify(s));
  const report=JSON.parse(launch(['doctor'],'',0,''));
  assert.equal(report.ok,false);
  assert.equal(report.session.head_matches,false);
  assert.match(launch([], '',1,''), /doctor/);
  assert.equal(await readFile(file,'utf8'),JSON.stringify(s));
});

test('Linux refuses a state location inside the checkout before creating files', async t => {
  const {launch}=await sandbox(t);
  const inside=join(root,'agent','forbidden-xdg-'+process.pid);
  assert.match(launch([], '',1,inside),/outside repository/);
  await assert.rejects(lstat(inside),{code:'ENOENT'});
});
