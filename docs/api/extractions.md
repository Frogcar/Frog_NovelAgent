# 对话提炼 API（Schema v10）

所有接口位于 `/api/v1`，并使用桌面进程启动时生成的 Bearer 令牌。项目对话和阶段对话的候选、来源及写入目标完全隔离。

## 项目内容提炼

- `POST /projects/{projectId}/extractions`：从项目对话提炼作品企划、故事主线、主要人物、世界观和粗阶段。
- `GET /projects/{projectId}/extracted-items?status=pending`：读取项目候选。
- `POST /projects/{projectId}/extracted-items/accept`：接受项目候选并写入正式对象。

正式目标包括 `project_plans`、`story_threads`、`characters`、项目级 `background_items` 和独立 `stages`。

## 阶段背景提炼

- `POST /stages/{stageId}/extractions`：只从当前阶段对话提炼背景。
- `GET /stages/{stageId}/extracted-items?status=pending`：读取当前阶段候选。
- `POST /stages/{stageId}/extracted-items/accept`：写入当前阶段背景。

阶段背景只允许 `worldview`、`rule`、`foreshadowing`、`character`、`style`、`note` 六类。阶段对话不生成规划。

## 候选审阅

- `PATCH /extracted-items/{itemId}`：编辑待确认候选。
- `POST /extracted-items/{itemId}/reject`：丢弃待确认候选。

接受操作在单个 SQLite 写事务内完成。重复接受返回同一正式对象；每个候选通过来源关系回溯到原始对话和消息。
