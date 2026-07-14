# 阶段与章节规划 API（Schema v10）

所有接口使用桌面进程启动时生成的 Bearer 令牌。旧的项目级 `stage-plans` API 已删除；阶段身份由独立 `Stage` 承载，阶段规划是阶段工作区中的从属对象。

## 阶段

- `GET/POST /api/v1/projects/{projectId}/stages`：读取或创建项目阶段。
- `GET/PATCH/DELETE /api/v1/stages/{stageId}`：读取、编辑或归档一个阶段。

## 阶段规划

- `GET /api/v1/stages/{stageId}/planning`：读取当前阶段的规划。
- `PUT /api/v1/stages/{stageId}/planning`：保存作者编辑的阶段规划。
- `POST /api/v1/stages/{stageId}/planning/generate`：根据当前阶段对话、已确认阶段背景、项目内容、项目 Skill 和作者补充生成规划草稿。

阶段规划包含阶段目标、起止状态、核心冲突、故事与人物推进、关键事件、世界观推进、伏笔、节奏情绪、风格、结尾钩子、预计章节数和补充笔记。生成结果保存 `generationRunId` 与 `contextSnapshotId`。

## 章节规划

- `GET/POST /api/v1/projects/{projectId}/chapter-plans`：读取或手动创建章节规划，可用 `stagePlanId` 过滤。
- `PUT /api/v1/projects/chapter-plans/{chapterId}`：编辑章节规划或批准状态。
- `POST /api/v1/projects/{projectId}/chapter-plans/generate`：从一个已确认的阶段规划拆分指定数量的章节。
- `POST /api/v1/projects/{projectId}/chapter-plans/reorder`：事务性重排章节编号。

生成接口必须返回恰好请求的 `chapterCount` 条结果，否则返回 422 且不写入任何章节规划。章节编号冲突返回 409。章节结构确认后，才会进入当前阶段的正文写作台。
