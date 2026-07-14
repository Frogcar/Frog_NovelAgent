# Conversations API（阶段 5）

所有接口位于 `/api/v1`，并使用桌面进程启动时生成的 Bearer 令牌。

## 会话和消息

- `GET/POST /projects/{projectId}/conversations`：列出或创建项目内会话。
- `GET/PATCH/DELETE /conversations/{conversationId}`：读取、编辑或软删除会话。
- `GET /conversations/{conversationId}/messages?limit=200&before=...`：按时间读取消息。
- `PATCH/DELETE /conversations/{conversationId}/messages/{messageId}`：编辑或软删除单条消息。

分类为 `brainstorm | character | worldbuilding | plot | general`。服务层从会话记录取得 `projectId`，不会接受客户端传入的项目归属，因此不同项目的消息不能串用。

## 创建流式回复

`POST /conversations/{conversationId}/reply`

请求体：

```json
{ "content": "主角为什么必须进入旧邮局？" }
```

接口先在同一事务保存作者消息和 `queued` Job，再返回 `text/event-stream`。每个 `data` 都是统一事件对象：

```json
{
  "eventId": "uuid",
  "jobId": "uuid",
  "type": "generation.delta",
  "timestamp": "ISO-8601",
  "sequence": 3,
  "payload": { "text": "增量文本" }
}
```

事件类型包括：

- `job.created`、`job.status_changed`
- `generation.delta`、`generation.usage`
- `heartbeat`
- `job.completed`、`job.failed`、`job.cancelled`

任务状态按 `queued → preparing_context → requesting_model → streaming → validating → saving → completed` 推进，也可进入 `failed | cancelled | interrupted`。

## 取消、重试和恢复

- `POST /generation-jobs/{jobId}/cancel`：记录取消请求；工作流停止继续读取 Provider，并丢弃未完成文本。
- `POST /generation-jobs/{jobId}/retry`：仅允许失败、取消或中断任务重试；新建 Run，不重复保存作者消息。
- `GET /generation-jobs/{jobId}`：读取单个任务。
- `GET /conversations/{conversationId}/generation-jobs`：读取会话任务历史。

客户端断开时运行中的 Job 标为 `interrupted`。应用启动时也会把遗留非终态 Job 恢复为 `interrupted`，让用户可见并可重试。
