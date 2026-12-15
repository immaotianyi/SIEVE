# Flash F02 · 复核包

打开 comparison.md 查看结果。运行以下离线审计只需 Python 标准库，不会调用模型或读取任何 DSH 授权信息。

```sh
python3 -B replay_flash.py
```

- protocol.md 和 LOCK.sha256 记录实验方案及首轮输入。三组分别先冻结预算外处理结果、写入缺失向量和原生预检，再进入下一组。A 的第一轮因超额触发原始断言。bound.py 记录超额终止并隔离剩余组，不重新提交已发送的请求。
- run/A、run/B、run/C 各自包含请求、实际发送的格式、服务端用量、脱敏会话指纹、原始输出、拒收标记和封卷散列。没有助理内部推理文本、访问凭据和私有账本。final-usage.json 是结束时独立回读的会话汇总。消息、活动、消耗账目在 DSH 内部交叉核对，并非外部账单审计。
- history 只保留 F02 比较需要的历史摘录和相关封卷文件。完整历史使用原 SIEVE-F02-replay.zip。FILES.sha256 用于本地一致性检查，不是外部签名。
- 唯一可选的功能复跑命令是 `SIEVE_ROOT=/path/to/SIEVE python3 -B check_old_options.py`。需要与 environment.json 所述的原机工具、依赖和相同 SIEVE 代码。它只执行 320 个静态候选配置的运行测试，不会把测试结果归给 Flash。没有采样后的最终选择可供复跑。
- desktop.py、send.py、collect.py、follow.py、bound.py 为 DSH 取证程序，可能产生外部模型费用。复核不应运行这些文件。未打包工作区私有参数或桥接状态。跨系统的历史控制与本轮独立会话存在预设及推理强度差异。
