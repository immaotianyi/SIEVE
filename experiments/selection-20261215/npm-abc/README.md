# SIEVE ABC 01　复核说明

这是一轮受限的真实软件分发选型实验。优先打开同包的「SIEVE-ABC.html」查看逐题结果。实验发生于 2026-12-15。离线复算不联网、不获取第三方代码，不会在 SIEVE 仓库写入结果。需要可信的本地 SIEVE 仓库及 Python 3.14、Node 24、Git，原始环境为 macOS arm64、CPython 3.14.0、Node 24.14.0。请在可信 POSIX 文件系统解压，设置 SIEVE 仓库实际路径后运行。

```sh
python3 -B replay.py /path/to/SIEVE
```

复跑要求仓库 HEAD 为 `d61af96cf6b64fa03fc82552c5b940b1e0e2ec70` 且代码与原实验一致。本次对话已有本地源码和 Git bundle，远程分支可能不含本地交接提交。脚本先核对文件散列，用临时目录运行 31 项合成断言，再依次对 A、B、C 实际重跑，含 24 个本地私有会话、两次可达性检查及 120 组配对复算。比较除计时和私有账本外的结果。外部验收使用已记录的 120 份档案摘要。重新下载和核验上游包是另一层验证，离线重跑不包括它。

| 内容 | 文件 |
|---|---|
| 冻结的目的、名额、口径、限额、任务与先验顺序 | PLAN.md、tasks.txt、FREEZE.sha256 |
| 共有快照与抓取日志 | snap/、manifest-log.json、github.json、github-log.json、SNAP.sha256 |
| 归档验收程序、逐项结果、例外及一次重试 | oracle.py、resolve.mjs、ref/、exception.md、inspect_duplicate.py、duplicate.json |
| 初始控制失败、修正和冻结记录 | controls-initial.log、tests-initial.py、control-change.md、PROTOCOL*.sha256 |
| 实际执行的共同决策、SIEVE 适配、评分和预检顺序 | policy.py、exchange.mjs、score.py、run.py、run.log |
| 各组 72 份入围记录、选择、判定、预检与封卷 | run/A*.json、run/B*.json、run/C*.json |
| 结果、敏感性、展开表 | analyze.py、run/summary.json、run/sensitivity.json、decisions.csv、candidates.csv |

任务顺序以 tasks.txt 为准，JSON 字典按键排序。原始第一列是 npm 名，第二列仅为提名时的仓库线索，第三列为同题中的技术类别。实际仓库由发布清单的 repository 线索和 GitHub 返回值校准，见 github.json。手排顺序同时供 A 的六个优先名额和 B/C 的相关性排序使用。对照组也执行同一份清单，不引入另一份弱验收器。A 无 SIEVE 排序与会话。B、C 使用 SIEVE 的 DESF 实现和真实 Exchange，通用 npm 适配与选择逻辑外置。B、C 在动作前冻结条件、按名额读清单、完成会话并诊断。没有模拟真实人工审核、没有将验收答案反馈到策略、没有在运行中改变名单。

snap/ 只保留决策所需字段、版本、校验和、地址与仓库信息，依赖只存名字，安装脚本只存钩子名。run 中的 VERIFIED 描述的是**清单声称的字段**，不代表归档验证或通过了功能验证。security、integration 始终未知，Exchange 对声明的信任等级仍为 UNVERIFIED_AGENT_REPORT。ref/ 给出校验、字节总数、解析结果和失败原因，UNKNOWN 不算成功。归档验收没有将任何代码加载到 Node，只在临时目录创建空占位文件及受限清单。共享元数据和验收均由同一执行者编写程序，独立于策略，非第三方盲评。采集日志的毫秒为请求耗时之和，存在并行，不应当作墙钟时间。

acquire.py、oracle.py 和 inspect_duplicate.py 是保留的取证程序，会访问网络，复核无需运行。npm latest 可能变化。已冻结的版本、压缩包链接、integrity 和文件散列用于对照原始采集，GitHub 的仓库指标来自抓取时刻，默认分支提交不是 npm 制品身份。请勿在证据目录重复运行采集程序。散列用于本地一致性检查，不提供外部时间戳或第三方认证。没有随包发布任何账本、第三方实现、账户令牌或环境配置。

## 结论适用范围

没有通过换版门槛。B 只在合格送验上多一题，同时少命中两题全池最小值。C 与 B 的主结果相同，模板题出现漏选。继续沿用 DESF 0.3.1-preprod，M1–M4 状态仍为 PARTIAL，M5 为 NOT_GIVEN，业务接入关闭。接下来若另开新实验，优先比较固定六次读取下的“六份清单”和“先看四份清单，再对两份实包复核”。事先冻结新样本、总预算以及真实 API 和功能测试，单独度量复查和扩大搜索的取舍。这项建议没有计入本轮，也尚未验证。
