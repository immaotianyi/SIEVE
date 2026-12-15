# AI Agent 接入 SIEVE

[返回主页](../README.md) · [英文调用指南](../agent/README.md) · [机器可读协议](../agent/protocol.json)

Mac 用户可从 [本地工作台](../START-HERE.zh-CN.md) 开始。私有命令 `node agent/session.mjs pending SESSION_DIR` 可取回正在进行的任务。诊断只读，请检查 JSON 中的 `ok`。如发现 head、结束数量或待处理任务不一致，停止写入并保留现场。

已完成任务可用 `./sieve review` 逐条查看支持、反证和自报行动开销。复核提示只在本机显示，不会对外发送。

## 这是什么

Agent Exchange 是实验性的本地 JSON 调用入口。其他 AI Agent 不需要掌握 SIEVE 历史实验，也不需要更换自己的模型或搜索工具；只要能够执行 shell 命令，就能冻结任务、记录研究结果、自动生成待验证反馈。它不会联网、自动上传、自动执行第三方代码，也不会把 Agent 自报的结果变成已验证知识。

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as 外部 AI Agent
    participant S as SIEVE Exchange
    participant L as 私有账本
    U->>A: 研究问题
    A->>S: describe / init
    A->>S: start 冻结要求与预算
    S->>L: 写入任务意图
    S-->>A: head + 历史反馈 / HOLD
    A->>A: 使用自身已授权工具研究
    A->>S: finish 完整声明和实际行动
    S->>L: 写入记录并自动诊断
    S-->>A: 新 head + 结构化反馈
    A-->>U: 结论 + 未知 + 反证
```

## 最短接入路径

将下面这段话交给自己的 Agent：

> 阅读 agent/protocol.json 与 agent/README.md，使用 SIEVE Agent Exchange。先冻结问题、逐条要求和有限行动预算，再使用你已有且获授权的检索工具。每次操作保留实际结果（包括失败），所有声明标记为自报支持、自报反证或 UNKNOWN。结束时调用 finish，自动接收反馈；遇到 HOLD 不要盲目重试。把账本保存在仓库外的私有目录，独立保留 head。不要把自报结果当成独立验证，不要上传隐私、自动修改默认策略或解除业务门禁。

命令：`node agent/cli.mjs describe`。其余命令和可复制的零外部调用示例见 [快速开始](../agent/README.md#60-second-raw-cli-dry-run-no-research-calls)。支持 JSON 文件与 stdin（`-`），标准输出 JSON，错误写入 stderr 并返回非零退出码。

### 更快路径（同一套校验）

```sh
node agent/smoke.mjs         # 零外部调用：临时账本 + 示例任务，约 1 秒
node agent/cli.mjs help      # JSON 用法摘要（--help / -h 也可以）
node agent/cli.mjs doctor LEDGER   # 只读：账本链、head、pending、锁、异常文件
```

可选便捷封装：把外部保留的 head 存在 `SESSION_DIR/session.json`。

```sh
node agent/session.mjs init SESSION_DIR
node agent/session.mjs start SESSION_DIR task.json
node agent/session.mjs status SESSION_DIR
node agent/session.mjs finish SESSION_DIR result.json
node agent/session.mjs abort SESSION_DIR "原因"
```

它只是包装：同样的校验器、同样的 expected-head 检查、同样的 authority。被改过或过期的 session.json 会被 `expected head mismatch` 拒绝；`HOLD_REVIEW_REQUIRED` 不改变 head。原始 CLI 仍是规范接口。

### 常见报错怎么读

- `expected head mismatch`：用上一条成功写响应返回的 head；`status LEDGER`（不带 head）可看当前 head。
- `HOLD_REVIEW_REQUIRED`（这是正常 JSON 响应，不是错误）：同目标已有诊断且 review_note 为空；读 advisories，若继续要用新 task_id + 非空 review_note（不代表授权）。
- `ledger busy or interrupted; no acquisition`：存在 `.lock`；运行 `node agent/cli.mjs doctor LEDGER` 看 pid/host/alive/stale_suspected。不要盲删锁，没有自动解锁。
- `journal unreadable: ... unexpected ledger entries`：有 `.pending-*` 等残留；保留为取证材料，doctor 会点名。
- `invalid task contract: ...` / `invalid claim or evidence binding: ...`：消息点名字段/claim/index/边界；改输入，不降约束。

## 数据与反馈

| 阶段 | 输入 | 输出 |
|---|---|---|
| start | 问题、原子要求、预算、任务 ID | 账本 head、同一目标的历史诊断 |
| finish | 每次行动、每条声明、证据与反证、停止原因 | 自动派生的反馈与新 head |
| status | 账本路径、可选的独立 head | 完整性检查、待处理任务与诊断队列 |
| abort | 已开始的任务、原因 | 中断记录，行动数 UNKNOWN |

状态包括 SUPPORTED_REPORTED、CONTRADICTED_REPORTED、UNKNOWN；每条证据引用关联一次自报成功的行动。E0–E6 是调用者自报等级，不是 SIEVE 实际验证。缺失证据、失败行动、超预算、反证、低证据等级和未报告反证会生成类型化诊断。同一精确目标有既往诊断时，下一次 start 返回 HOLD_REVIEW_REQUIRED；只有新任务 ID 和明确复核理由才可记录新任务，这不代表授权或已验证经验。

## 双模式边界

- 外部 Agent 接入：适合通过现有研究工具采集观察，账本与自动诊断均本地运行。不能证明调用者真实执行了工具或遵守预算。
- SIEVE 原生受限运行：使用 [operational/infra-cli.mjs](../operational/README.md)，独立账本，R12 已知官方运行时文档范围，须明确授权；不能扩展到任意实时研究。
- 贡献反馈：人工脱敏审阅后提交公开的可复现问题；维护者复验、冻结候选与独立评测，只有通过门禁才能改变策略。没有自动上传。

当前 Champion、M1–M4、M5 和业务门禁均不因此改变。

## 跨用户反馈：自动生成，授权后汇总

每次 finish 自动把诊断写入本地账本。完成任务后可调用：

```sh
node agent/cli.mjs feedback-packet "$LEDGER" "$HEAD"
```

该接口输出固定诊断代码与计数，不输出问题原文、任务 ID、来源链接、私有哈希或账本 head。摘要仍可能包含敏感的使用统计，因此只有获得操作者明确授权，才可由外部 Agent 使用自身 GitHub 工具将审核后的摘要、公开版本和可复现说明提交至 SIEVE Issues。默认不联网、不上传、不自动重复提交。详见 [公开反馈交接](../agent/README.md#optional-automated-public-feedback-handoff)。

维护者收到反馈后应复现观察、提出可证伪假设、冻结候选与独立评价；通过完整版本门禁才允许内化。跨用户摘要本身无法证明结论正确或飞轮已经提升能力。
