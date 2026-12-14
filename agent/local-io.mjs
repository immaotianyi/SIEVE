// Shared POSIX file checks for the raw CLI, sessions and diagnostics.
import {constants} from 'node:fs';
import {open, lstat, realpath} from 'node:fs/promises';
import {resolve, dirname, relative, isAbsolute, basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {privateStat} from '../operational/journal.mjs';

const root = await realpath(fileURLToPath(new URL('../', import.meta.url)));
const MAX = 65536;

function parse(bytes) {
  const text = new TextDecoder('utf-8', {fatal: true}).decode(bytes);
  try { return JSON.parse(text); }
  catch { throw Error('invalid JSON input'); } // avoid echoing private fragments
}

export async function readJsonFile(path, cap = MAX, privateFile = false) {
  const before = await lstat(path);
  if (privateFile) privateStat(before, false);
  if (!before.isFile() || before.size > cap) throw Error('input type or byte cap');
  const f = await open(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
  try {
    const st = await f.stat();
    if (privateFile) privateStat(st, false);
    if (!st.isFile() || st.dev !== before.dev || st.ino !== before.ino || st.size !== before.size)
      throw Error('input identity changed');
    const bytes = Buffer.alloc(st.size + 1);
    let n = 0;
    while (n < bytes.length) {
      const {bytesRead} = await f.read(bytes, n, bytes.length - n, n);
      if (!bytesRead) break;
      n += bytesRead;
    }
    if (n !== st.size || (await f.stat()).size !== st.size) throw Error('input size changed');
    return parse(bytes.subarray(0, n));
  } finally { await f.close(); }
}

export async function readInput(path) {
  if (path !== '-') return readJsonFile(path);
  const parts = [];
  let total = 0;
  for await (const b of process.stdin) {
    total += b.length;
    if (total > MAX) throw Error('input byte cap');
    parts.push(b);
  }
  return parse(Buffer.concat(parts));
}

export async function outside(path, creating = false) {
  const absolute = resolve(path);
  if (!creating && !(await lstat(absolute)).isDirectory())
    throw Error('ledger or session must be a real directory');
  const actual = creating ? resolve(await realpath(dirname(absolute)), basename(absolute))
                          : await realpath(absolute);
  const rel = relative(root, actual);
  if (rel === '' || (!isAbsolute(rel) && rel !== '..' && !rel.startsWith('../')))
    throw Error('ledger and session must be outside repository');
  return actual;
}
