# Projects API（Schema v10）

项目接口使用 `/api/v1/projects`。除 `/health` 外，本地 API 需要 Electron 每次启动生成的 Bearer 令牌。

## 项目列表

`GET /api/v1/projects`

查询参数：

- `query`：按标题、类型和简介模糊搜索。
- `status`：`active | archived | all`。
- `sortBy`：`updatedAt | createdAt | title`。
- `sortOrder`：`asc | desc`。

项目响应包含项目级内容统计、`stageCount` 和派生进度：模型、项目对话、作品企划、阶段建立、阶段规划、章节结构、草稿和确认正文。阶段背景不计入项目级背景统计。

## 项目级 Skill

- `GET /api/v1/projects/{projectId}/skills`：读取项目已选择的 Skill。
- `PUT /api/v1/projects/{projectId}/skills`：替换项目 Skill 选择。

Skill 只在项目级选择。项目对话、所有阶段、规划和写作任务自动继承，不提供阶段或章节级覆盖。

## 归档与恢复

- `DELETE /api/v1/projects/{projectId}`：软归档项目。
- `POST /api/v1/projects/{projectId}/restore`：恢复已归档项目。

## 默认模型

创建或更新项目时可传 `defaultModelConfigId`。模型最近一次连接测试成功时项目才显示“模型已就绪”；配置被归档后保留项目引用并提示重新选择。
