# 阶段 1 验收记录

验收日期：2026-07-10  
阶段状态：已完成

## 完成内容

- 拆分 `BackendProcessManager`。
- 随机回环端口、256 位启动令牌、实例 ID 和 API `v1`。
- 业务 API 与内部关闭接口认证。
- preload 最小运行接口。
- 开发/生产数据和日志路径分离。
- 受认证优雅关闭、异常退出通知和 Renderer 重启提示。
- Electron sandbox、CSP、导航/新窗口限制和生产 DevTools 限制。
- Electron 43.1.0，完整 npm 审计为 0。
- PyInstaller Windows 单文件 Sidecar 技术验证。

## 自动验证

```powershell
npm run check
npm run build:sidecar
npm run verify:sidecar
```

结果：

- 前端测试：10 项通过。
- Electron 测试：4 项通过。
- 后端测试：8 项通过。
- TypeScript、Electron 语法、Ruff 和 Python 编译：通过。
- Vite 生产构建：通过。
- npm 生产与完整依赖审计：0 个漏洞。

## 关键安全证据

- 无令牌和错误令牌请求 `/api/v1/projects`：401。
- 正确启动令牌请求：200。
- 健康检查不包含数据目录、令牌或用户数据。
- 假服务名或错误实例 ID 无法通过 Electron 健康校验。
- 进程管理集成测试实际终止 Sidecar，收到非预期退出事件；恢复后端口身份和令牌均更换。
- 单实例锁防止第二个 Electron 窗口误连现有 Sidecar。

## Sidecar 技术验证

- 产物：`apps/desktop/build/sidecar/novel-agent-backend.exe`。
- 大小：16,362,768 字节。
- 临时 `PATH` 只保留 Windows System32，Sidecar 仍可启动。
- 随机端口和实例身份校验：通过。
- 无令牌拒绝、带令牌读取空库、受认证优雅关闭：通过。

## 桌面验证

- Electron 43 实际窗口成功启动并显示为“AI 小说创作 Agent”。
- 当前机器的 Windows.Graphics.Capture 返回“不支持此接口”，因此未进行截图驱动交互。
- 异常恢复 UI 通过键盘行为测试验证，主进程到退出事件通过进程集成测试验证。

## 数据兼容

阶段 1 没有修改数据库结构和现有项目。Electron 开发模式继续使用原 `data/`；生产模式改用系统 `userData/data`。
