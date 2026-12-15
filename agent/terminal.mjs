// Interactive terminal front-end. JSON automation uses session.mjs directly.
import {randomUUID} from 'node:crypto';
import {lstat, mkdir, writeFile} from 'node:fs/promises';
import {homedir} from 'node:os';
import {join, resolve, dirname, isAbsolute} from 'node:path';
import {createInterface} from 'node:readline/promises';
import {stdin, stdout} from 'node:process';
import {outside, readJsonFile} from './local-io.mjs';
import {initialize, diagnoseSession, review, pending as currentTask, update} from './session-store.mjs';
import {privateStat} from '../operational/journal.mjs';

const [platform, parent, option] = process.argv.slice(2);
if (!['Linux', 'macOS'].includes(platform) || !isAbsolute(parent || '')) throw Error('Use the sieve launcher');
const entry = platform === 'Linux' ? './sieve' : './SIEVE.command';
const dir = join(parent, 'session');
const help = `SIEVE · ${platform} 本地工作台
  ${entry}                   首次创建私有会话，之后继续使用
  ${entry} --check           在临时目录自检，结束即清理
  ${entry} --verify-evidence  离线复核 R38、R39 与 R42 记录（需要 Python 3）
  ${entry} status            查看会话和未完成任务
  ${entry} pending           查看进行中的任务原文（私有）
  ${entry} doctor            只读检查账本、锁和会话的一致性
  ${entry} start TASK.json   冻结要求和预算
  ${entry} finish RESULT.json  记录全部结果和诊断
  ${entry} abort "原因"       保留中断记录
  ${entry} review            逐条复核最新结果，选择仅在本次显示
  ${entry} feedback-packet   生成汇总，不会发送
私有会话位于 ${dir}
start 和 finish 也接受 - 从标准输入读取 JSON。请单独保存每次返回的 head。`;

async function exists(path) {
  try { await lstat(path); return true; }
  catch (err) { if (err.code === 'ENOENT') return false; throw err; }
}

async function openSession() {
  // Check each parent before creating the next. Never reset a damaged session.
  let path = resolve(parent);
  const missing = [];
  while (!await exists(path)) {
    missing.push(path);
    if (path === dirname(path)) throw Error('state directory inaccessible');
    path = dirname(path);
  }
  await outside(path);
  for (const next of missing.reverse()) {
    await outside(next, true);
    await mkdir(next, {mode: 0o700});
  }
  privateStat(await lstat(parent), true);
  if (!await exists(dir)) {
    const initial = await initialize(dir);
    console.log('已创建私有会话。请独立保存初始 head。\n' + initial.head);
  }
}

function show(report) {
  console.log('\nSIEVE  ·  本地 Agent Exchange');
  console.log('会话目录  ' + dir);
  if (!report.ok) {
    console.error(`已停止写入。请保留原始文件和锁，运行 ${entry} doctor 核对。`);
    for (const issue of report.issues) console.error('  ' + JSON.stringify(issue));
    process.exitCode = 1;
    return;
  }
  console.log(`账本一致  ·  已结束 ${report.completed}  ·  进行中 ${report.pending_task_id ?? '无'}`);
  console.log('head  ' + report.head);
}

function inputPath(text) {
  let name = text.trim();
  if (!name) throw Error('文件路径为空');
  // Accept common Finder drag-and-drop paths. Never evaluate shell input.
  if (/^(['"]).*\1$/.test(name)) name = name.slice(1, -1);
  else name = name.replace(/\\([ #()'"&])/g, '$1');
  return name.startsWith('~/') ? join(homedir(), name.slice(2)) : resolve(name);
}

async function newTask(ask) {
  const question = (await ask('研究问题  ')).trim();
  const requirements = [];
  console.log('每行输入一条核验要求，空行结束。最多 24 条。');
  for (let n = 1; n <= 24; n++) {
    const statement = (await ask('  ' + n + '. ')).trim();
    if (!statement) break;
    requirements.push({id: 'r' + n, statement});
  }
  const max_actions = Number(await ask('行动预算（1–64）  '));
  const review_note = (await ask('重复任务的复核说明（首次可留空）  ')).trim() || null;
  return {task_id: 'task-' + randomUUID(), question, requirements, max_actions, review_note};
}

async function begin(task) {
  const result = await update(dir, 'start', task);
  if (result.decision === 'HOLD_REVIEW_REQUIRED') {
    console.log('同一目标有待复核的反馈，本次未写入。请核对以下问题，使用新任务 ID 并说明复核理由。');
    for (const item of result.advisories) console.log(item.code + ' · ' + item.next_check);
    return;
  }
  console.log('任务已登记。请独立保存 head，并只使用已获授权的研究工具。\n' + result.head);
  const path = join(dir, 'result-' + task.task_id + '.json');
  const template = {task_id: task.task_id, actions: [],
    claims: task.requirements.map(({id}) => ({id, state: 'UNKNOWN', evidence: [], counterevidence: []})),
    stop_reason: 'BLOCKED'};
  try {
    await writeFile(path, JSON.stringify(template, null, 2) + '\n', {flag: 'wx', mode: 0o600});
    console.log('结果模板  ' + path);
    console.log('请按实际行动和证据填写。未核实的要求保留 UNKNOWN，模板不会自动提交。');
  } catch (err) {
    console.error('任务已登记，结果模板未创建（' + err.code + '）。请勿重复登记。可按 agent/protocol.json 自行填写结果。');
  }
}

async function showReview(ask) {
  const report = await review(dir);
  const format = levels => Object.entries(levels).map(([k,n]) => k + '×' + n).join('、') || '无';
  console.log(`本次自报行动 ${report.reported_actions}/${report.max_actions} · ${report.stop_reason}`);
  for (const r of report.requirements) {
    console.log(`第 ${r.position} 条 · ${r.state} · 证据 ${format(r.evidence)} · 反证 ${format(r.counterevidence)}`);
  }
  console.log('按原始要求的顺序列示。合并的要求不能区分多个候选，请分项核对。');
  console.log('本次有可复用的 SIEVE 改进线索吗？只显示建议，不保存选择或发送内容。');
  const selected = (await ask('1 无实质发现    2 待验证    3 可复现待授权    回车跳过  ')).trim();
  const advice = {
    '1': '无需提交反馈。',
    '2': '先在本机记录可能原因、竞争解释和反例，确定如何复现。',
    '3': '用脱敏样例记录版本、步骤、预期、实际结果和局限。公开前需要明确授权。'
  };
  if (Object.hasOwn(advice, selected)) console.log(advice[selected]);
}

async function main() {
  if (option === '--help') { console.log(help); return; }
  await openSession();
  console.log('离线运行。记录由调用者自报，SIEVE 不会代为检索、上传或批准采用。');
  const rl = stdin.isTTY && stdout.isTTY ? createInterface({input: stdin, output: stdout}) : null;
  const ask = prompt => rl.question(prompt);
  try {
    for (;;) {
      const report = await diagnoseSession(dir);
      show(report);
      if (!rl || !report.ok) return;
      const pending = report.pending_task_id;
      console.log(pending ? '\n1  提交结果 JSON    2  记录中断    3  用法    4  查看任务与模板路径    0  退出'
                          : '\n1  新建研究任务    2  导入任务 JSON    3  用法    5  复核最新结果    0  退出');
      const choice = (await ask('选择  ')).trim();
      if (choice === '0' || choice === '') return;
      try {
        if (!pending && choice === '5') { await showReview(ask); continue; }
        if (pending && choice === '4') {
          const task = await currentTask(dir);
          console.log(JSON.stringify(task, null, 2));
          const template = join(dir, 'result-' + task.task_id + '.json');
          if (await exists(template)) console.log('结果模板  ' + template);
          continue;
        }
        if (choice === '3') { console.log(help); continue; }
        if (choice !== '1' && choice !== '2') { console.log('请输入菜单编号。'); continue; }
        if (!pending) {
          const task = choice === '1' ? await newTask(ask) : await readJsonFile(inputPath(await ask('任务文件路径  ')));
          await begin(task);
        } else if (choice === '1') {
          const data = await readJsonFile(inputPath(await ask('已填好的结果文件路径  ')));
          if ((await ask('确认已按实际情况填写全部行动和证据？输入 y 提交  ')).trim().toLowerCase() !== 'y') continue;
          const end = await update(dir, 'finish', data);
          console.log('已记录。请独立保存 head。\n' + end.head);
          console.log('诊断  ' + (end.feedback.codes.join(' · ') || '无诊断码'));
          try { await showReview(ask); }
          catch { console.error('结果已保存，复核未完成。请勿重复提交。'); }
        } else {
          const reason = (await ask('中断原因（留空取消）  ')).trim();
          if (!reason) continue;
          const end = await update(dir, 'abort', reason);
          console.log('已保留中断记录。请独立保存 head。\n' + end.head);
        }
      } catch (err) {
        console.error('操作未完成  ' + JSON.stringify(err.message));
      }
    }
  } finally { rl?.close(); }
}

try { await main(); }
catch (err) {
  console.error('SIEVE 已停止。请检查目录权限，并保留现有会话和锁。\n' + JSON.stringify(err.message));
  process.exitCode = 1;
}
