# 当前工程基线

记录日期：2026-07-13

## 产品与运行边界

- 首发平台为 Windows 10/11 x64，Electron 是唯一产品入口；`apps/web` 是桌面 Renderer 源码。
- Electron 使用随机回环端口、实例 ID 和高熵令牌启动 Python Sidecar。
- 模型统一按 OpenAI-compatible 接口接入，凭据保存在 Windows Credential Manager。
- LangGraph 只编排受控创作任务；SQLite Job/Run、ContextSnapshot 和 Skill 关联是持久化真相。

## 当前创作结构

```text
项目对话
  → 作品企划 / 故事主线 / 主要人物 / 世界观
  → 粗阶段（独立 Stage）
      → 阶段对话
      → 六类阶段背景
      → 阶段规划
      → 章节结构与正文写作
```

- 项目控制台管理四类项目内容、阶段和项目 Skill。
- 项目对话与各阶段对话在数据库和 API 中隔离。
- 阶段背景只允许世界观、规则、伏笔、人物、风格和笔记，可由 AI 提炼或作者手动维护。
- 阶段规划单独生成，读取当前阶段对话、已确认背景、授权的项目内容、项目 Skill 和作者补充。
- Skill 只绑定项目，项目对话、阶段、规划和写作自动继承。
- 写作只读取当前阶段规划及当前阶段已确认背景，不混入其他阶段或未确认内容。

## 数据库

- 当前 Schema：v10。
- v10 建立 `stages`、`project_skill_links` 及相关 `stageId` 关系。
- v9 升级 v10 前自动使用 SQLite Backup API 创建一致性备份。
- 按作者确认，升级会删除旧阶段、章节规划、草稿、正文、修订及关联任务数据；项目、作品企划、人物、世界观、项目对话、模型和全局 Skill 保留。
- 正式数据使用 WAL、外键、`busy_timeout=5000` 和版本化迁移。

## 关键 API

| 范围 | 入口 |
|---|---|
| 项目 | `/api/v1/projects` |
| 项目 Skill | `/api/v1/projects/{projectId}/skills` |
| 项目/阶段对话 | `/api/v1/projects/{projectId}/conversations`、`/api/v1/stages/{stageId}/conversations` |
| 项目/阶段提炼 | `/api/v1/projects/{projectId}/extractions`、`/api/v1/stages/{stageId}/extractions` |
| 阶段 | `/api/v1/projects/{projectId}/stages`、`/api/v1/stages/{stageId}` |
| 阶段背景 | `/api/v1/stages/{stageId}/background-items` |
| 阶段规划 | `/api/v1/stages/{stageId}/planning` |
| 章节结构与写作 | `/api/v1/projects/{projectId}/chapter-plans`、`/api/v1/projects/{projectId}/chapters` |

除 `/health` 外均校验每次启动生成的 Bearer 令牌。健康检查不返回路径、令牌或用户数据。

## 验证基线

- 后端：46 项测试通过，覆盖早期 v9 数据库缺表后的 v10 修复迁移。
- Renderer：16 个测试文件、55 项测试、TypeScript 和生产构建通过。
- 真实 Electron：4 项端到端测试通过，使用独立临时数据库。

## 框架与数据保护

- 当前固定使用 `langgraph==1.2.8`，不启用自主 Agent、工具调用、远程追踪或框架 checkpoint。
- 新增框架前需说明用途、依赖和影响并取得作者确认。
- 不通过删除数据库文件解决 Schema 变化；迁移和测试不得读取开发数据库或真实 API Key。
