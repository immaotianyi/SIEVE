<p align="center">
  <img src="assets/sieve-logo.svg" alt="SIEVE 标识" width="120" height="120" />
</p>

<h1 align="center">SIEVE</h1>

<p align="center"><strong>Self-Improving Evidence-based Vetting Engine</strong></p>
<p align="center">筛选、求证、进化。 · Select. Verify. Evolve.</p>
<p align="center">
  <a href="../README.md">English</a> ·
  <a href="agent-integration.zh-CN.md">Agent 接入</a> ·
  <a href="architecture.md">架构</a> ·
  <a href="../LICENSE">MIT 开源协议</a>
</p>

SIEVE 面向 AI 辅助研究和技术选型，尝试让 Agent 不仅筛选外部答案，也审查自己的研究行动，并以反证与独立实验验证方法改进。它目前是实验性框架，不是成熟的自动化研究平台。

| 我想做什么 | 从这里开始 |
|---|---|
| 在 Linux 或 macOS 上启动 | [中文菜单与本地会话](../START-HERE.zh-CN.md) |
| 离线复核 22 个 Python 调用 | [原始实验](../experiments/r38-runtime-reference/README.md)、[修正对照](../experiments/r39-forwarding/README.md)、[跨模块实验](../experiments/r42-module-transfer/README.md)、[复核方法](../experiments/r43-transfer-replay/README.md) |
| 理解项目与核心飞轮 | [架构与可视化](architecture.md) |
| 给自己的 AI Agent 接入 | [中文 Agent 接入](agent-integration.zh-CN.md) |
| 复现原始离线引擎 | [DESF 快速开始](../desf-preprod/README.md) |
| 了解受限原生入口 | [运行基础设施](../operational/README.md) |
| 继续研发 | [AGENTS](../AGENTS.md)、[实时交接](../handoff.md) |
| 了解完整目标和评测门禁 | [M1–M4 目标](../experiments/goal-m1-m4-001.json)、[Snowball](../SNOWBALL.md) |

## 三层筛选

L0：外部候选。L1：研究行为、证据、成本、停止决策。L2：方法本身。Inflection 从差异出发，提出原因与候选修正，只有完整版本经过独立比较与适用授权才可以内化。未验证、失败与反证均保留。

## 当前边界

原始 Champion DESF 0.3.1-preprod 仍保留，历史原生回放与受限基础设施测试不能替代完整 M1–M4 验收。M5 NOT_GIVEN，绝对预生产 NOT_DEMONSTRATED，业务门禁 CLOSED。新增外部 Agent Exchange 是自报观察的本地接入与反馈接口，不等于自动进化已经实现。

## R43 双平台验证

[原生测试](https://github.com/immaotianyi/SIEVE/actions/runs/49429047858)在 Ubuntu 通过 169 项，在 macOS 通过 168 项。Linux 多测了一种文件写入失败的情况。运行 `./sieve --verify-evidence` 可离线核对三个实验组，详见[验证记录](../experiments/r43-transfer-replay/results.json)。

跨模块实验未通过。新规则在 `pprint` 多答对 2 项，在 `heapq` 丢失了 2 项正确判断。两种方法都答对 4/8 项，因此保留原有策略。两个平台复核了同一批 Linux 记录。

## R41 双平台验证

[双平台测试](https://github.com/immaotianyi/SIEVE/actions/runs/49427203838)在 Ubuntu 通过 155 项，在 macOS 通过 154 项。提交任务后运行 `./sieve review`，可按原顺序查看每条要求的证据、反证和未知项。[逐条复核测试](../experiments/r41-local-review/results.json)验证了本地读取和隐私边界，反馈对实际研究质量的影响仍待测量。

## 对外接入验收记录

[原生 CI](https://github.com/immaotianyi/SIEVE/actions/runs/49228229008) 在固定提交 `5a41927c8fcb3b1e4939d4ee1bbf4a243a41317e` 执行：7/7 新增接入测试、65/65 原运行基础设施测试、28/28 DESF 测试，以及原始证据重放与合成档案校验通过。此为工程控制测试，不代表外部独立 Agent 已实战、通用研究能力通过或跨用户学习已证明。

## 开源协议与品牌资产

SIEVE 原创软件及文档采用 [MIT 开源协议](../LICENSE)。第三方代码、数据、源码引用及其他外部材料仍遵循各自适用的权利与许可；MIT 不对这些材料重新授权。项目名称及标识用于识别 SIEVE，不代表背书或授予商标权。

标识：[SVG 矢量原版](assets/sieve-logo.svg) · [PNG 高清版（1024 × 1024）](assets/sieve-logo.png)。
