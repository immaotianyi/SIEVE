// JSON-only CLI over the same validators, private pin and expected-head checks.
import {readInput} from './local-io.mjs';
import {SCHEMA, initialize, status, pending, diagnoseSession, review, packet, update} from './session-store.mjs';

const commands = {
  init: 'node agent/session.mjs init SESSION_DIR',
  start: 'node agent/session.mjs start SESSION_DIR TASK_JSON_OR_-',
  finish: 'node agent/session.mjs finish SESSION_DIR RESULT_JSON_OR_-',
  abort: 'node agent/session.mjs abort SESSION_DIR REASON',
  pending: 'node agent/session.mjs pending SESSION_DIR (private)',
  status: 'node agent/session.mjs status SESSION_DIR',
  doctor: 'node agent/session.mjs doctor SESSION_DIR',
  review: 'node agent/session.mjs review SESSION_DIR [CHOICE] (private, read only)',
  feedback_packet: 'node agent/session.mjs feedback-packet SESSION_DIR'
};
const usage = 'usage: node agent/session.mjs <init|start|finish|abort|status|pending|doctor|review|feedback-packet|help> ...';

async function main(args) {
  const [cmd, dir, input] = args;
  if (args.length === 1 && ['help','--help','-h'].includes(cmd))
    return {schema: SCHEMA, usage, commands, note: 'Private pin in SESSION_DIR/session.json. HOLD does not change it. Keep an independent copy.'};
  if (cmd === 'review' && [2,3].includes(args.length)) return review(dir, input);
  if (args.length === 2) {
    if (cmd === 'init') return initialize(dir);
    if (cmd === 'status') return status(dir);
    if (cmd === 'pending') return pending(dir);
    if (cmd === 'doctor') return diagnoseSession(dir);
    if (cmd === 'feedback-packet') return packet(dir);
  }
  if (args.length === 3) {
    if (cmd === 'start' || cmd === 'finish') return update(dir, cmd, await readInput(input));
    if (cmd === 'abort') return update(dir, cmd, input);
  }
  throw Error(usage);
}

try { console.log(JSON.stringify(await main(process.argv.slice(2)))); }
catch (e) {
  console.error(JSON.stringify({error: 'SESSION_STOP', message: String(e.message || e).slice(0, 2000)}));
  process.exitCode = 1;
}
