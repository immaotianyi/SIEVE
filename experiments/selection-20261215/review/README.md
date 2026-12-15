# SIEVE 反向审查复核包

本包用于复核 2026-12-15 的一次有预算审查。所有命题状态均为外部审查者自报，未产生许可、采纳或版本提升。第三方文件只保存版本、链接与摘要，没有在本机执行。私有会话目录和账本未打包。

## 复跑

在未修改的 SIEVE 本地提交 `d61af96cf6b64fa03fc82552c5b940b1e0e2ec70` 根目录，用 Python 3、Git 和 Node.js 20+ 执行下列命令。复核包在仓库外解压。将命令中的路径换为实际解压位置。

```sh
python3 -B /path/to/SIEVE-review/replay.py
```

执行不联网。脚本使用临时副本，按保存的元数据重算正式队列和事后诊断，复核真实与虚构材料两种自报，验证本地归档和 R12 账目。脚本只在内存里修改已核对版本的本项目函数，不会写入 SIEVE 源码或正式账本。它不重跑联网采集、上游项目、独立裁判、R46 实验或文献实验。完整历史可从同一工作区先前交付的 SIEVE.bundle 取得。这里的实验是单一候选池上的诊断。

## 核对材料

- contract.json 保留研究问题、判定标准、分母与预算。actions.json 使用从 0 开始的索引。一次有多个检索词的网页批次按检索词计，耗时为批次耗时，不能相加估算总耗时。首批解析失败的耗时未知。
- findings.json 根据命题 ID 列出状态及证据坐标。summary.json 和 review.json 提供诊断。未包含会话位置、凭据、私有账本或原始日志。
- pool.json 是人工冻结的分类和相关性。metadata.json 是 GitHub 读取快照，selection.json 保留所有项目的中间结果和六个名额。bound.json 中 VERIFIED 仅限指定代码行的局部事实。
- sensitivity.json 是名额与输入扰动诊断。diagnostic-plan.json 是发现漏选后、写比较脚本前固定的补充检查。diagnostic.json 列出每个探索对象对名单的影响。默认种子为额外展示，不重复计入 12 种选择。
- paired.mjs 只用合成任务和试验账本。虚构链接仅用于负对照，无网络访问。exchange-controls.json 是这项测试的输出。gates.json 和 R12.json 是原始归档重算。
- SHA256SUMS 供解压后核对文件一致性。可在解压目录运行 `shasum -a 256 -c SHA256SUMS`。哈希不提供独立签名。
