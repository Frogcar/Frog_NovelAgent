# 数据库 Schema v3

## 迁移版本

| 版本 | 名称 | 内容 |
|---|---|---|
| 1 | `legacy_schema_baseline` | 接管并验证原型 Schema，建立迁移记录表 |
| 2 | `credentials_and_domain_foundation` | 系统凭据、领域基础表、约束、索引和 SQLite 配置 |
| 3 | `conversation_streaming_tasks` | 消息完成状态、消息到 Run 的追溯，以及任务到会话和来源消息的追溯 |

## v3 新增字段

- `messages.status`：`completed | failed | cancelled`，旧消息迁移后默认 `completed`。
- `messages.generationRunId`：成功 AI 消息关联实际生成 Run。
- `generation_jobs.conversationId`：任务归属会话。
- `generation_jobs.sourceMessageId`：任务关联已持久化的作者消息。

新增 `idx_generation_jobs_conversation` 和 `idx_messages_generation_run`，用于任务历史和生成来源查询。

## 保存语义

```text
保存作者消息与 queued Job（同一事务）
→ 每次尝试创建新的 generation_run
→ 流式片段只保存在进程内
→ 完整成功后保存 assistant 消息并同时完成 Run/Job
```

失败、取消或连接中断时不会把部分文本写成完整 AI 消息。旧 Job 重试会复用 Job，但创建新的 Run；启动时发现的非终态任务统一恢复为 `interrupted`。

## 兼容性

- v3 只增加可空列或带安全默认值的列，不删除旧表和旧记录。
- 迁移前继续使用 SQLite Backup API 创建 v2 一致性备份。
- 外键、WAL、`busy_timeout=5000` 和 `synchronous=NORMAL` 设置保持不变。
