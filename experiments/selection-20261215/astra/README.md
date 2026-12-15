# F02 / 三个独立 Agent 的功能选型实验
打开 SIEVE-F02.html 查看实验、计量、每题技术路线和验收数据。decisions.csv 包含 24 个选择和 Agent 提交的简短依据，summary.json 是配对统计。

## 离线复核
在可信的 POSIX 目录解压。数据一致性审计仅用 Python 标准库。后两项可选，功能复跑要求 environment.json 中的本机运行时、已安装库和命令行程序，建议复用原实验环境。第三项还要求已检出的指定版本 SIEVE 和 Node 24。以下命令不会调用模型、联网抓取或安装依赖。

```sh
python3 -B verify.py
python3 -B verify.py --functional
python3 -B verify_sieve.py /path/to/SIEVE
```

第二条实际执行固定适配器，包括临时 Git、SQLite 及文件样本。第三条运行本地版本 d61af96cf6b64fa03fc82552c5b940b1e0e2ec70 的 DESF、Agent Exchange 和预检，复核九个请求、十六份 SIEVE 名单和会话诊断。输出可能随平台版本变化。复核不会重采样模型，已记录的答复作为输入。原始会话私有账本未附带，复核期间临时重新生成。不要在原始证据目录重新启动 broker.py、harness.py、metrics.py 或 client.py。它们保留用于审阅实际采集逻辑，模型与网络访问有成本。

## 证据索引
- plan.md、prep.md、LOCK.sha256 记录可用预算、技术预案、冻结的文件和已知限制。catalog.txt 为 64 条 API 路线。metrics.json 只供排序，来自同轮读取 GitHub 元数据，未查询到的项目不补造。环境实测版本见 environment.json。smoke-initial.txt 和 smoke-final.txt 保留首次临时路径错误及修复后的结果。
- run 下的 A、B、C 分目录保留独立线程标识的 SHA-256、各轮请求、服务端计量、Agent 结构化答复和本地试跑结果。每个 answer 文件的 usage.last 为单轮，usage.total 为截至此轮的总计。识别 token 限额请使用 totalTokens，不重复相加缓存和推理。reasoning 条目仅为事件类型，无内部推理文本。会话回执为本地记录，没有第三方签名。
- queue 为实际名单，probe1 和 probe2 为两次公开试跑，decision 为 Agent 输出的最终决定，scores 是实际单独重跑选中路线的结果，gate 为原生可达性预检。seal 与 grade-seal 记录决策和评分两个阶段的摘要。run/reference.json 记录 320 次全候选运行结果。每道题参与决策的仅有该组主动选择的公开探针。适配器以真实的 API 结果接受测试，未作生产安全、性能、授权判断。
- initial 目录保留 F01 的首次空格格式异常、原始方案和前一次编排器。旧锁文件中不变的代码与数据存于上层。复跑验证器第一次误把 Perl JSON 对象键顺序差异当作失败，原始结果和验证器也在该目录。正式评分从一开始就按无序对象处理，未更改。路径信息已脱敏。
- 验收用例由实验方事先编写。独立 Agent 无内置工具权限，使用共同受控的试跑接口选择测试、观察结果和提交选择。每道任务的具体业务适配器已写好，Agent 执行的是技术选型。三个 Agent 内的八个决定共享各自的上下文，样本量有限。首次中止、无关布尔校准与正式用量分开，主控会话消耗不在范围内。后续多 Agent 对照优先检查 DSH 的独立对话与逐会话 token 计量，本次不额外重采样。
- 结果为现行版本保留，M1 至 M4 仍为 PARTIAL，M5 NOT_GIVEN，业务关闭。没有合并、推送或修改 SIEVE 代码。未来实验可优先测试完整候选池、没有合格路线的需求、多个硬约束冲突、实测延迟与内存上限。不能拿这批已揭示答案的试题调参后再充当新证据。
