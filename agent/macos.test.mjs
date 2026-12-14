// Exercise the actual launch script with no user's home directory or research calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, readFile, writeFile, lstat, rm, symlink, rename, chmod, readdir} from 'node:fs/promises';
import {execFileSync, spawnSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const script = fileURLToPath(new URL('../SIEVE.command', import.meta.url));
const sample = name => readFile(new URL('./examples/' + name + '.json', import.meta.url), 'utf8');
async function fixture(t, initialize = true) {
  const home = await mkdtemp(join(tmpdir(), 'SIEVE 测试 #'));
  t.after(() => rm(home, {recursive: true, force: true}));
  const dir = join(home, 'Library', 'Application Support', 'SIEVE', 'session');
  const file = join(dir, 'session.json');
  const ledger = join(dir, 'ledger');
  const run = (args = [], input = '', expected = 0) => {
    const result = spawnSync(script, args, {cwd: home, encoding: 'utf8', timeout: 8000, input,
      env: {...process.env, HOME: home, TMPDIR: home, PATH: dirname(process.execPath) + ':' + process.env.PATH}});
    assert.ifError(result.error);
    assert.equal(result.status, expected, result.stderr + result.stdout);
    return expected ? result.stderr : result.stdout;
  };
  if (initialize) run();
  return {home, dir, file, ledger, run, state: async () => JSON.parse(await readFile(file, 'utf8'))};
}

test('check and help are isolated; first launch is private; reopening preserves state', async t => {
  const {home, dir, file, ledger, run} = await fixture(t, false);
  assert.match(run(['--help']), /Node|SIEVE/);
  assert.equal(JSON.parse(run(['--check'])).result, 'SIEVE-AGENT-EXCHANGE-SMOKE_OK');
  await assert.rejects(lstat(dir), {code: 'ENOENT'});
  run();
  for (const path of [dirname(dir), dir, file, ledger]) assert.equal((await lstat(path)).mode & 0o077, 0);
  const before = await readFile(file);
  run();
  assert.equal(JSON.parse(run(['doctor'])).ok, true);
  assert.deepEqual(await readFile(file), before);
  assert.deepEqual(await readdir(ledger), ['00000001.json']);
  assert.ok(home.includes(' '));
});

test('paths and stdin, correct pending count, explicit private view, fixed public packet and HOLD', async t => {
  const {home, file, run, state} = await fixture(t);
  const task = JSON.parse(await sample('task'));
  const path = join(home, '导入 #1.json');
  await writeFile(path, JSON.stringify(task));
  const started = JSON.parse(run(['start', '导入 #1.json']));
  const view = JSON.parse(run(['status']));
  assert.equal(view.completed, 0);
  assert.equal(view.session.completed_logged, 0);
  assert.equal(view.head, started.head);
  assert.equal(view.pending_task_id, task.task_id);
  assert.deepEqual(JSON.parse(run(['pending'])), task);
  assert.ok(!JSON.stringify(view).includes(task.question));
  assert.match(run(['feedback-packet'], '', 1), /pending/);
  const end = JSON.parse(run(['finish', '-'], await sample('result')));
  assert.equal(end.trust, 'UNVERIFIED_AGENT_REPORT');
  assert.equal(end.promotion, 'NONE');
  assert.equal(JSON.parse(run(['status'])).session.completed_logged, 1);
  const packet = JSON.parse(run(['feedback-packet']));
  assert.equal(packet.completed_observations, 1);
  assert.equal(packet.diagnostic_counts.CLAIM_UNKNOWN, 1);
  for (const x of [task.task_id, started.target, end.head, task.question, home])
    assert.ok(!JSON.stringify(packet).includes(x));
  const pin = await readFile(file);
  const again = {...task, task_id: 'new-id'};
  assert.equal(JSON.parse(run(['start', '-'], JSON.stringify(again))).decision, 'HOLD_REVIEW_REQUIRED');
  assert.deepEqual(await readFile(file), pin);
  run(['start', '-'], JSON.stringify({...again, review_note: 'recheck the missing evidence'}));
  assert.deepEqual(JSON.parse(run(['abort', 'stopped'])).feedback.codes, ['INTERRUPTED']);
  assert.equal((await state()).pending_task_id, null);
  assert.match(run(['pending'], '', 1), /no pending task/);
});

test('doctor marks stale pins and mismatched pending metadata unhealthy without repair', async t => {
  const {file, ledger, run, state} = await fixture(t);
  const old = await state();
  run(['start', '-'], await sample('task'));
  const current = await state();
  const files = await readdir(ledger);
  for (const broken of [old, {...current, pending_task_id: null}]) {
    await writeFile(file, JSON.stringify(broken));
    const report = JSON.parse(run(['doctor']));
    assert.equal(report.ok, false);
    assert.equal(report.journal_readable, true);
    assert.equal(report.session.head_matches, broken.head === current.head);
    assert.match(run(['abort', 'no'], '', 1), /mismatch/);
    run([], '', 1);
    assert.deepEqual(await state(), broken);
    assert.deepEqual(await readdir(ledger), files);
  }
});

test('no state redirection to another valid session or symlinked session file', async t => {
  const a = await fixture(t), b = await fixture(t);
  await writeFile(a.file, await readFile(b.file));
  assert.match(a.run(['start', '-'], await sample('task'), 1), /ledger path mismatch/);
  assert.deepEqual(await readdir(b.ledger), ['00000001.json']);
  await rename(a.file, a.file + '.saved');
  await symlink(b.file, a.file);
  assert.match(a.run(['status'], '', 1), /private owned/);
  await chmod(b.file, 0o644);
  assert.match(b.run(['status'], '', 1), /private owned/);
});

test('insecure directory and symlinked ledger stop before any mutation', async t => {
  const {dir, ledger, run} = await fixture(t);
  await chmod(dir, 0o755);
  assert.match(run(['start', '-'], await sample('task'), 1), /private owned/);
  await chmod(dir, 0o700);
  await rename(ledger, ledger + '.saved');
  await symlink(ledger + '.saved', ledger);
  assert.match(run(['start', '-'], await sample('task'), 1), /real directory/);
  assert.deepEqual(await readdir(ledger + '.saved'), ['00000001.json']);
});

test('doctor never follows a lock symlink or blocks reading a FIFO', async t => {
  const {ledger, file, run} = await fixture(t);
  const lock = join(ledger, '.lock');
  execFileSync('mkfifo', [lock]);
  for (const kind of ['fifo', 'symlink']) {
    if (kind === 'symlink') { await rm(lock); await symlink(file, lock); }
    const d = JSON.parse(run(['doctor']));
    assert.equal(d.ok, false);
    assert.equal(d.locked, true);
    assert.equal(d.lock.parse_ok, false);
    assert.equal(d.lock.stale_suspected, false);
    assert.equal((await lstat(lock)).isFIFO(), kind === 'fifo');
  }
});

test('invalid, oversized, symlink and FIFO inputs do not change the pin', async t => {
  const {file, home, run} = await fixture(t);
  const pin = await readFile(file);
  const path = join(home, 'task');
  await symlink(file, path);
  assert.match(run(['start', path], '', 1), /input type/);
  await rm(path);
  execFileSync('mkfifo', [path]);
  assert.match(run(['start', path], '', 1), /input type/);
  assert.match(run(['start', '-'], 'x'.repeat(65537), 1), /byte cap/);
  assert.match(run(['start', '-'], Buffer.from([255]), 1), /utf-8/i);
  const err = run(['start', '-'], 'PRIVATE_INVALID', 1);
  assert.match(err, /invalid JSON/);
  assert.doesNotMatch(err, /PRIVATE_INVALID/);
  assert.deepEqual(await readFile(file), pin);
});

test('an absent session file is never reconstructed from the current ledger', async t => {
  const {file, run, ledger} = await fixture(t);
  await rename(file, file + '.saved');
  run([], '', 1);
  await assert.rejects(lstat(file), {code: 'ENOENT'});
  assert.deepEqual(await readdir(ledger), ['00000001.json']);
});
