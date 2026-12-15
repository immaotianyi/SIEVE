// The private session is a convenience copy of the pin. Never advance a stale
// pin from an untrusted journal. The Exchange rechecks it under the ledger lock.
import {randomUUID} from 'node:crypto';
import {open, rename, mkdir, lstat} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {hex, privateStat} from '../operational/journal.mjs';
import {outside, readJsonFile} from './local-io.mjs';
import {init, inspect, pendingTask, lastReview, start, finish, abort, doctor, feedbackPacket} from './exchange.mjs';

export const SCHEMA = 'SIEVE-AGENT-SESSION-1';
const stateFile = dir => join(dir, 'session.json');
// Up to 999 finished tasks plus one open task, each with a bounded summary.
const MAX_STATE = 2 * 1024 * 1024;

async function load(dir) {
  await outside(dir);
  privateStat(await lstat(dir), true);
  const state = await readJsonFile(stateFile(dir), MAX_STATE, true);
  if (state?.schema !== SCHEMA || !hex(state.head) || !Array.isArray(state.history))
    throw Error('invalid private session state');
  const ledger = join(dir, 'ledger');
  // Compare canonical directories so /var and /private/var agree on macOS.
  if (typeof state.ledger !== 'string' || resolve(state.ledger) !== state.ledger ||
      await outside(ledger) !== await outside(state.ledger))
    throw Error('session ledger path mismatch');
  return state;
}

async function save(dir, state) {
  const tmp = join(dir, '.session.tmp-' + randomUUID());
  try {
    const file = await open(tmp, 'wx', 0o600);
    try {
      await file.writeFile(JSON.stringify(state, null, 2) + '\n');
      await file.sync();
    } finally { await file.close(); }
    await rename(tmp, stateFile(dir));
    const directory = await open(dir, 'r');
    try { await directory.sync(); } finally { await directory.close(); }
  } catch (err) {
    throw Error('session save failed (' + err.code + '); ledger may have advanced. Preserve both files and run doctor before any retry.');
  }
}

export async function initialize(dir) {
  dir = resolve(dir);
  await outside(dir, true);
  try { await mkdir(dir, {mode: 0o700}); }
  catch (err) {
    if (err.code === 'EEXIST') throw Error('session directory already exists; inspect it before continuing');
    throw err;
  }
  privateStat(await lstat(dir), true);
  const ledger = join(dir, 'ledger');
  const {head} = await init(ledger);
  await save(dir, {schema: SCHEMA, ledger, head, pending_task_id: null, history: []});
  return {schema: SCHEMA, session: dir, ledger, head, next: 'node agent/session.mjs start ' + JSON.stringify(dir) + ' TASK.json'};
}

function progress(state) {
  const completed = state.history.filter(row => row?.pending === false).length;
  const pending = state.pending_task_id;
  const aligned = state.history.length === completed + Number(pending !== null) &&
    state.history.every((row, i) => row?.pending === false ||
      (i === completed && row?.pending === true && row.task_id === pending && row.head_after_start === state.head));
  return {completed: aligned ? completed : -1, pending_task_id: pending};
}

function metadata(dir, state, snapshot) {
  const {completed, pending_task_id: pending} = progress(state);
  const aligned = completed === snapshot.completed && pending === snapshot.pending_task_id;
  return {dir, ledger: state.ledger, recorded_head: state.head, recorded_pending_task_id: pending,
    completed_logged: completed < 0 ? null : completed, head_matches: state.head === snapshot.head, counts_and_pending_match: aligned};
}

export async function diagnoseSession(dir) {
  dir = resolve(dir);
  const state = await load(dir);
  const snapshot = await doctor(state.ledger);
  const session = metadata(dir, state, snapshot);
  if (snapshot.journal_readable) {
    if (!session.head_matches) snapshot.issues.push('expected head mismatch');
    if (!session.counts_and_pending_match) snapshot.issues.push('session history or pending task mismatch');
  }
  if (snapshot.issues.length) {
    snapshot.ok = false;
    snapshot.hint = 'preserve session and ledger for manual review; no automatic repair';
  }
  return {...snapshot, session};
}

export async function status(dir) {
  dir = resolve(dir);
  const state = await load(dir);
  const snapshot = await inspect(state.ledger, state.head);
  const session = metadata(dir, state, snapshot);
  if (!session.counts_and_pending_match) throw Error('session history or pending task mismatch; run doctor');
  return {...snapshot, session};
}

export async function pending(dir) {
  const state = await load(resolve(dir));
  return pendingTask(state.ledger, state.head, progress(state));
}

export async function review(dir, choice) {
  const state = await load(resolve(dir));
  return lastReview(state.ledger, state.head, progress(state), choice);
}

export async function packet(dir) {
  const state = await load(resolve(dir));
  return feedbackPacket(state.ledger, state.head, progress(state));
}

export async function update(dir, command, input) {
  dir = resolve(dir);
  const state = await load(dir);
  const {ledger, head} = state;
  let result;
  if (command === 'start') {
    result = await start(ledger, head, input, progress(state));
    if (result.decision === 'HOLD_REVIEW_REQUIRED') return result;
    state.pending_task_id = result.task_id;
    state.history.push({task_id: result.task_id, target: result.target,
      advisory_codes: result.advisories.map(a => a.code), head_after_start: result.head, pending: true});
  } else if (command === 'finish' || command === 'abort') {
    result = await (command === 'finish' ? finish : abort)(ledger, head, input, progress(state));
    state.pending_task_id = null;
    const row = state.history.at(-1);
    row.pending = false;
    row.feedback_codes = result.feedback.codes;
    if (command === 'finish') row.reported_actions = result.feedback.reported_actions;
  } else throw Error('unknown session update');
  state.head = result.head;
  await save(dir, state);
  return result;
}
