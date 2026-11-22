# 02B-5 企业分析实施说明

Celery 的 `ai_analysis` 阶段从候选证据构建输入，预留并结算模拟调用，校验输出后生成评分，随后进入 `result_processing`。沿用 SearchRunner 的任务租约、心跳、取消、Outbox 和失败恢复。模型响应校验在事务外运行，写入时重新检查租约、取消状态以及加锁后的证据版本。

| 模块 | 职责 |
|---|---|
| `analysis_evidence.py` | 按组织和候选构建有许可、有效且可核对的证据集合 |
| `analysis_provider.py` | 模型协议、结构化输出校验、离线模拟与禁用的 OpenAI 请求构建 |
| `analysis_rules.py` | 多语言业务类型、产品、市场、独立采购信号判定和可复现评分 |
| `analysis_runner.py` | 有界处理、预算结算、去重、事务复验和分析版本写入 |
| `analysis_routes.py` | 读取报告和版本历史、写入人工反馈 |

迁移 `0006` 扩展 `lead_assessments` 并保留 `0005` 的记录。活动输入哈希索引对同一组织、候选和输入去重。`assessment_evidence` 复用现有复合外键。`analysis_feedback` 用组织、候选、分析版本和审核人约束追加式反馈。旧分析版本保留元数据，读取时重新计算有效输入哈希并检查全部证据关联。

| 方法 | 路径 |
|---|---|
| GET | `/api/v1/search-jobs/{job_id}/candidates/{candidate_id}/analysis` |
| POST | `/api/v1/search-jobs/{job_id}/candidates/{candidate_id}/analysis/{assessment_id}/feedback` |

候选列表的“模拟分析报告”展开后读取报告，展示分项、缺失信息、冲突和原文出处。有效报告可提交反馈。反馈独立于网站人工审核与 CRM 企业资料。
