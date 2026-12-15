# 在 Linux 和 macOS 上使用 SIEVE

## 获取双平台版本

两种系统都需要 Node.js 20 或更高版本，可用 `node -v` 检查。下载[开发分支源码包](https://github.com/immaotianyi/SIEVE/archive/refs/heads/r37-cross-platform.zip)并解压到新目录，或用 Git 获取同一分支。

```sh
git clone --single-branch --branch r37-cross-platform https://github.com/immaotianyi/SIEVE.git SIEVE-local
cd SIEVE-local
```

## Linux 快速启动

在项目根目录运行 `./sieve --check` 自检，再运行 `./sieve`。有交互式终端时显示中文菜单，无终端时仅初始化或检查既有会话。后面的示例中可将 `bash ./SIEVE.command` 换为 `./sieve`。

Linux 默认会话位于 `~/.local/state/sieve/session`。如果 `XDG_STATE_HOME` 是绝对路径，就使用该目录下的 `sieve/session`。工作目录和会话目录必须分开。已有 R36 数据继续用原来的 `SIEVE.command` 访问，启动器不会搬迁或覆盖数据。

## macOS 快速启动

保留原有项目和账本。没有 Node.js 时可从 [Node.js 官网](https://nodejs.org/) 获取对应架构的安装包。日常入口无需 Python、Git、npm 安装步骤或 API 密钥。

### 第一次启动

双击 **SIEVE.command** 打开中文终端菜单。如果用终端操作，先进入解压目录，然后运行以下命令。脚本不修改系统设置。此源码包没有 Apple 签名或公证，请先核对来源和脚本内容。

```sh
bash ./SIEVE.command --check
bash ./SIEVE.command
```

第一行只在临时目录跑示例，成功会看到 `SIEVE-AGENT-EXCHANGE-SMOKE_OK`。第二行打开工作台，首次创建私有会话，以后复用。请单独保存每次显示的 `head`，它是账本最新记录的校验值。

> **源码和数据分开保存。** 默认会话在 `~/Library/Application Support/SIEVE/session`。请留在本机私有文件系统，避免将其放进 Git、网盘或共享目录。不要在 `ledger` 里添加笔记或模板，额外文件会使校验停止。备份时保留整个会话目录、文件权限和独立保存的校验值。

## 从问题到结果

1. 选 **1 新建研究任务**。输入问题，再逐行输入要核验的要求。空行结束，设定 1 至 64 次的行动预算。也可以选 **2** 导入现有任务 JSON。
2. 登记后，菜单显示结果模板的私有路径。重新打开可选 **4** 查看问题、要求和模板路径。此时可以退出，任务会保持进行中。
3. 用你已授权的工具研究。把实际行动、失败和反证填入模板。每一条要求保留对应的 ID。没有证据时保留 `UNKNOWN`。模板默认 `BLOCKED`，请依真实情况填写停止原因。证据的 `action_index` 从 0 开始，必须指向一次结果为 `OK` 的行动。详见 [完整字段和示例](agent/protocol.json)。
4. 回到菜单，选 **1 提交结果 JSON**，输入文件路径，核对后输入 `y`。如任务中断，选 **2 记录中断** 并说明原因。结束数包含中断记录，不表示核验通过数。
5. 查看本次诊断。先区分没有可复用发现、有待验证的假设和已有可公开复现步骤的候选。保留反例与限制，分享前独立脱敏并取得明确授权。SIEVE 不会自动上传。

比较多个候选时，建议每个候选和要求单独列一条。例如分别列出 A 的许可证、B 的许可证，避免一条强证据掩盖另一项缺失。该做法属于使用建议，尚无独立效果评测。

## 复核这一次研究

提交结果后会自动显示逐条复核，也可回到菜单选 **5** 或运行 `./sieve review`。这里只读最后一项正常提交的结果。上次任务中断或仍在进行时，不会拿更早的结果代替。

每一行按最初的核验要求排序，分别列示支持证据和反证的级别与数量。例如 E1 文档与 E2 源码同时出现时，两者都显示。相同要求下的多个候选无法自动拆分。为便于比较，请开始前按候选和要求分别登记。

如果有值得追踪的发现，可以选择“待验证”或“可复现待授权”获取下一步建议。选择仅在当前界面显示，不写账本、不提交 Issue，也不构成授权。

## 已经有自己的 Agent 或旧会话

从终端进入解压目录。以下命令读取默认会话，`pending` 会显示私有任务原文。将文件路径替换为自己的输入，`start` 和 `finish` 都接受文件或标准输入 `-`。命令行模式由调用方自己准备结果 JSON。

```sh
bash ./SIEVE.command status
bash ./SIEVE.command doctor
bash ./SIEVE.command start "/path/to/task.json"
bash ./SIEVE.command pending
bash ./SIEVE.command finish "/path/to/result.json"
bash ./SIEVE.command feedback-packet
```

已有 R35 会话请直接用原路径，例如 `node agent/session.mjs doctor "/path/to/SESSION_DIR"`。原始 CLI 账本请用 `node agent/cli.mjs doctor "/path/to/LEDGER"`。启动器不会搜索或迁移其他位置的旧数据。不要混用原始写入命令和会话封装写入同一个账本。已有 Git 工程的代码请在独立分支中比较，避免直接覆盖原目录。

| 遇到的情况 | 下一步 |
|---|---|
| 找不到 Node.js | 在能运行 `node -v` 的终端进入解压目录，再执行 `bash ./SIEVE.command`。 |
| `HOLD_REVIEW_REQUIRED` | 阅读既有反馈。重试需新任务 ID 和真实复核说明，原记录保持不变。 |
| `ok: false`、锁文件、写入中断、校验值不一致 | 停止写入，保留现场。运行只读 `doctor`，核对独立保存的 head、会话文件和账本。不要删锁、重设 head 或重新初始化。 |
| 仍有未完成任务 | 查看 `pending`，补齐结果或明确记录中断。退出菜单不会提交。 |

## 在本机复核实验

在根目录运行 `./sieve --verify-evidence`。需要 Python 3。命令只读，不联网、不启动研究任务、不写入会话。它校验 37 个文件，并按记录重新计算三组分数。原 8 项答对数从 5 增至 7，新增 6 项从 2 增至 5。跨模块 8 项仍为 4，新增答对 T1 和 T2，原先答对的 T7 和 T8 退为未知。输出中的 `transfer_passed: false` 表示跨模块实验失败。复核命令退出码为 0 表示档案一致。这个命令不会重新调用历史版本的 Python 接口。具体边界见 [实验复核说明](experiments/r43-transfer-replay/README.md)。

## 开发与验证

本包提供完整源文件和离线示例。Agent Exchange 负责登记、检查绑定和诊断，不代替模型检索或独立核验。全局基线仍为 DESF 0.3.1-preprod，业务门禁关闭。见 [工程交接](handoff.md) 和 [本轮测试记录](experiments/r36-macos/results.json)。

源码包可直接执行 `node --test agent/*.test.mjs`。历史核验需要 Python 3.10+。受限原生 CLI 及其全套测试还要从对应的 Git 提交运行，以便和 HEAD 对照。普通解压目录不含 Git 历史，相关校验不会自动放宽。测试只涉及本地样本、临时进程和本机回环连接。未实测的 macOS 项目包括 Finder 启动、APFS 和具体机器上的运行时兼容性。
