# 阶段 5 验收记录

验收日期：2026-07-10  
阶段状态：已完成

## 完成范围

- 分类会话与消息 CRUD、项目隔离和软删除。
- 三栏创作对话 UI，支持空、加载、失败、生成中、取消和重试状态。
- Schema v3 的 Job/Run/Message 追溯关系和迁移备份。
- 标准 SSE 事件、严格任务状态机、Prompt ID/版本和历史截取。
- 作者消息先持久化；AI 消息仅在完整成功后持久化。
- 取消停止上游消费，中断丢弃部分回复，失败任务可用新 Run 重试。
- 应用启动恢复遗留任务，刷新后消息及失败/完成任务仍可查看。
- Vite 开发模式 CSP 仅对 `serve` 放开内联样式，生产构建继续保持严格 CSP。
- 对话回复使用 LangGraph 受控状态图编排；SQLite Job/Run 仍是持久化真相，未启用工具调用或自主 Agent。
- DashScope/Qwen 思考块和空 `choices` 用量块可安全解析；推理内容不保存、不显示给作者。

## 自动验证

```powershell
npm run check
npm run build:sidecar
npm run verify:sidecar
.\.venv\Scripts\python.exe -m pip check
npm audit --omit=dev
```

结果：

- 前端行为测试：21 项通过。
- Electron 进程测试：4 项通过。
- 后端服务、迁移、Provider、LangGraph、状态机和 API 测试：31 项通过。
- Prettier、Ruff、TypeScript、Electron 语法和 Python 编译检查：通过。
- Vite 生产构建：通过，CSS 19.44 kB，JS 251.72 kB。
- Sidecar 重新构建并独立启动验证通过，产物 17,006,363 字节。
- Python 依赖无破损；npm 生产依赖审计 0 漏洞。

## 真实浏览器闭环

使用独立临时数据目录、Mock Provider 和真实 `/api/v1` 完成：

```text
创建并测试 Mock 模型
→ 创建项目和“开篇冲突讨论”会话
→ 发送作者消息
→ 页面增量显示 Mock 回复
→ Job 进入 completed
→ 刷新页面
→ 两条消息和完成任务均从数据库恢复
```

同时验证 320、768、1024、1440 像素宽度：三栏在宽屏显示，中窄屏按断点重排，320 像素无水平溢出。

## 失败和恢复证据

- Mock 断流：Job/Run 失败，部分文本不写入消息，重试创建新 Run 后成功。
- Mock 慢流取消：取消后停止消费，不保存 AI 消息。
- 客户端断开和模拟重启：非终态任务恢复为 `interrupted`，历史列表可见并可重试。
- 已保存的 DashScope `qwen3.6-plus` 失败任务重试后进入 `completed`，记录 105 输入 Token、1622 输出 Token，并保存完整助手消息；未输出 API Key 或模型回复正文到验证日志。

## 现有数据迁移

- 开发数据库由 v2 无损升级到 v3，迁移前备份为 `data/backups/pre-migration-v2-to-v3-20260710T100709Z.sqlite3`。
- 主库与备份 `integrity_check=ok`，主库外键检查 0 条异常。
- 主库仍有 5 个项目、2 个模型配置；原有记录未覆盖，新增会话/消息/任务表当前为空。
- 主库和备份均无 `model_configs.apiKey` 列。
