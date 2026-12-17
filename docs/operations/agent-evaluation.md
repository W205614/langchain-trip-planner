# Agent 评测

业务评测调用 Agent 的生成、改排和攻略问答入口，固定时钟、地图与检索数据，按独立预期检查行程和答案。用例存放在 `backend/evals/agent_cases_v1.json`，包括生成、改排、证据不足、路线与任务异常。CI 保存逐例结果和评分失败项。

## 断网回归

从项目根目录进入 `backend/`，沿用后端测试环境执行。

```powershell
python -m app.evals.constraint_benchmark --output ../evidence/constraints.json
python scripts/time_window_benchmark.py --output ../evidence/time-windows.json
python -m app.evals.rag_benchmark --mode offline --output ../evidence/rag-retrieval.json
python -m app.evals.agent_benchmark --output ../evidence/agent-evaluation.json
```

40 道 RAG 离线题验证召回指标和报告。攻略问答业务用例另行核对答案中的事实、引文支持和资料不足提示。Java 任务、持久化和恢复的入口由现有整栈验证覆盖。对比变更时使用相同的用例、时钟、事实快照和评分版本，保留失败结果。

## 真实模型对照

在隔离环境提供 OpenAI 项目凭据及官方 `LLM_BASE_URL`。将 `TRIP_EVAL_USAGE_LEDGER` 与 `TRIP_EVAL_RATE_CARD` 设置为本轮 SQLite 账本和正式价格快照的绝对路径。价格快照包含 `as_of` 和 `models`，每个模型的 `input`、`output`、`cached_input`、`cache_write` 均以 USD／百万 Token 计价。先核对适用服务等级和单价。用同一账本贯穿诊断、配对和真实入口验收。

```powershell
python -m app.evals.agent_benchmark --mode paired --output ../evidence/model-paired.json
```

正式对照在 12 个固定案例上比较 `gpt-6.1-sol` 与 `gpt-6.2-sol`，交替运行顺序，每个模型每例重复两次。用 `--budget-phase diagnostics --case <用例 ID>` 执行单独诊断。输出包含每个案例的操作、响应状态、判分、耗时与供应商用量。中断后用 `--resume` 继续同一个报告和账本，已发送的请求保留原额度和执行状态。配对执行只使用真实文本模型，地图和检索仍用固定数据。正式容器的真实入口另行验收。[配对结果](https://github.com/WangJinyangX/langchain-trip-planner/blob/bc0312b6eab2dbf6d60ec1ed28028f41959ea2eb/docs/evidence/agent-evaluation-v0.2.3/report.md#模型对照) · [真实容器验收](https://github.com/WangJinyangX/langchain-trip-planner/blob/bc0312b6eab2dbf6d60ec1ed28028f41959ea2eb/docs/evidence/agent-evaluation-v0.2.3/report.md#真实容器验收)

## 判定与费用

- 硬约束、同城可信 POI、改排保护和引用有据作为关键检查。景点偏好、主观行程节奏、正确降级和最终回答完成度单独报告。样本结果用于本项目的回归和换型决策。
- 账本发送前记录保守额度，供应商响应后记录实际 Token 与可获得的计费明细。请求数、Token 和估算费用分别列出。部分用量缺失时同时报告覆盖率、已知费用小计和缺失请求，单任务完整费用标为未知。推理 Token 采用供应商输出计量，缓存命中按供应商单价核算。
- 发布前结合真实配对结果与小样本上限评估质量、费用和延迟。保存机器可读报告及验收摘要。报告使用合成或公开材料，日志和证据按项目既有凭据处理约定留存。

[v0.2.3 实测与逐题用量](https://github.com/WangJinyangX/langchain-trip-planner/blob/bc0312b6eab2dbf6d60ec1ed28028f41959ea2eb/docs/evidence/agent-evaluation-v0.2.3/report.md)

[OpenAI 价格说明](https://developers.openai.com/api/docs/pricing)
