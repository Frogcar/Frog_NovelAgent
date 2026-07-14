# AI 小说创作 Agent

面向中文小说作者的本地优先桌面创作工作台。当前技术栈为 Electron、React、TypeScript、FastAPI 和 SQLite；产品与架构基线以 [DEVELOPMENT_BRIEF.md](DEVELOPMENT_BRIEF.md) 为准。

## 当前阶段

- 首发平台：Windows 10/11 x64。
- 阶段 0：工程基线与开发门禁已完成。
- 阶段 1：桌面进程与本地后端安全基线已完成。
- 阶段 2：数据迁移、系统凭据和领域模型基础已完成。
- 阶段 3：项目管理与控制台已完成。
- 阶段 4：Provider 抽象与模型连接测试已完成。
- 阶段 5：创作对话与流式任务已完成。
- 阶段 6：对话提炼与确认写入已完成。
- 阶段 7：作品企划与长期记忆已完成。
- 阶段 8：阶段和章节规划已完成。
- 阶段 9：单章生成、编辑与修订已完成。
- 阶段 10：Windows 桌面核心闭环端到端验收已完成。
- 阶段 11：安全 Skill 与连续多章增强已完成。
- 阶段 12：备份、导出和 Windows 发布打包已完成。
- 阶段 13：发布硬化与封闭测试进行中，隐私说明和脱敏诊断包已完成。
- 阶段 14：项目/阶段工作区重构已完成。
- 当前批次：真实作者使用反馈与发布硬化。

当前开发以 Windows Electron 桌面端为唯一产品入口；`apps/web` 是 Electron Renderer 的界面源码，暂不进行独立网页发布与网页专属适配。

## 开发环境

- Windows 10/11 x64。
- Node.js 22 LTS 与 npm 10 或更高版本。
- Python 3.11–3.13，仅开发环境需要；Windows 发布产物已携带独立 Sidecar。

首次安装：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm ci
```

不要删除或重建 `data/noval_agent.sqlite3`。开发数据库可能包含已有项目和模型配置，结构变化必须通过迁移完成。

## 启动

同时启动 FastAPI、Vite 和 Electron：

```powershell
npm run dev
```

也可以分别启动：

```powershell
npm run dev:backend
npm run dev:web
npm run dev:desktop
```

Electron 会为每次启动生成随机回环端口、实例 ID 和高熵令牌。单独运行 `dev:backend` 时使用固定开发令牌，仅供本机 Vite 调试；不要把本地 API 暴露到局域网或公网。

## 检查和测试

运行全部非付费门禁：

```powershell
npm run check
```

运行包含真实 Electron 窗口的发布门禁：

```powershell
npm run test:e2e:desktop
npm run check:release
```

Electron E2E 使用 Playwright 启动真实桌面进程，并为用户目录、数据库和日志创建独立临时目录；完成后关闭测试 Sidecar 并删除临时数据，不读取开发数据库。

`check:release` 依次执行：

- Prettier 与 Ruff 格式检查。
- Web TypeScript、Electron 语法和 Python 静态检查。
- 前端行为测试和后端服务/数据库测试。
- Electron 窗口、preload/IPC 和桌面文件导出的端到端测试。
- Web 生产构建。

单独运行：

```powershell
npm run format
npm run lint
npm run test
npm run build
```

固定测试小说的核心闭环验收：

```powershell
.\scripts\verify-core-flow.ps1
```

## 构建与产物

```powershell
npm run build
```

该命令只构建 Electron Renderer，产物位于 `apps/web/dist/`。构建完整 Windows x64 安装包：

```powershell
npm run build:windows
npm run verify:windows-package
```

正式安装包位于 `release/NovelAgent-Setup-0.1.0-x64.exe`。验证脚本会静默安装到临时目录，在运行时 `PATH` 不含 Python/Node 的环境中启动应用，核验旧数据库升级和覆盖安装保留数据，完成后删除临时数据。

Sidecar 技术验证：

```powershell
npm run build:sidecar
npm run verify:sidecar
```

验证脚本会在临时清空 `PATH` 的环境中启动单文件 Sidecar，检查实例身份、API 认证和优雅关闭。产物位于 `apps/desktop/build/sidecar/`，该目录不进入版本控制。

正式安装后的用户数据默认位于 `%APPDATA%\NovelAgent\data`，日志位于 `%APPDATA%\NovelAgent\logs`。应用内“备份与导出”可以导出单章/全书 Markdown、创建完整备份和恢复备份；模型凭据保存在 Windows Credential Manager，不进入 Markdown 或备份包。

“隐私与诊断”页面会明确显示各类模型操作的数据发送范围，并可导出 `.noveldiagnostic` 脱敏诊断包。诊断包只包含运行环境、数据库完整性、数量统计和日志级别摘要，不包含项目标题、正文、对话、Prompt、Skill 内容、原始日志、凭据、令牌或本机绝对路径。

## 目录

```text
apps/desktop/        Electron 主进程
apps/web/            React Renderer
backend/app/         FastAPI、服务和 SQLite 访问
backend/tests/       后端测试
data/                本地开发数据，不纳入版本控制
docs/adr/            架构决策记录
docs/api/            API 说明
docs/architecture/   当前架构和数据现状
docs/testing/        阶段验收证据
```

## 数据与安全

- 正式项目数据默认保存在本机。
- 前端不得直接访问 SQLite 或模型供应商。
- API Key 保存在 Windows Credential Manager；SQLite 只保存 `secretRef`，前端响应只显示脱敏值。
- 数据库迁移前使用 SQLite Backup API 创建一致性备份；迁移成功后备份中的旧明文 Key 会被清空并 `VACUUM`。
- 不要在日志、截图、问题描述或测试夹具中复制真实 API Key。
- 已使用 LangGraph 编排受控的创作任务；后续若评估新增框架能明显降低复杂度，必须先向用户说明用途、依赖和影响并取得确认。

当前 API、数据库表和已知风险见 [当前工程基线](docs/architecture/current-baseline.md)。
