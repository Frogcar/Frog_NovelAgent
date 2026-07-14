# ADR-0002：本地 Sidecar 启动身份与安全边界

- 状态：已接受
- 日期：2026-07-10

## 背景

固定端口、复用任意健康服务、无认证 API 和依赖系统 Python 会让桌面端误连无关进程、泄露本地数据或无法在全新机器运行。

## 决策

- Electron 每次启动从 `127.0.0.1` 分配随机可用端口。
- 每次启动生成 256 位随机 Bearer 令牌和 UUID 实例 ID。
- 健康检查必须同时匹配 `novel-agent-backend`、API `v1` 和实例 ID。
- 除 `/health` 外的 `/api/v1/*` 与 `/internal/*` 全部校验启动令牌。
- 端口、令牌、实例 ID、数据目录和 Renderer Origin 通过子进程环境传入，不写入命令行、数据库或日志。
- Renderer 只能通过 sandbox preload 获得运行配置、后端状态订阅和重启操作。
- 开发数据写入项目 `data/`；生产数据写入 Electron `userData/data`。
- 优雅关闭先调用受认证端点，超时后只终止当前 Electron 创建的子进程。
- Windows Sidecar 使用 PyInstaller 单文件技术验证；正式安装包整合留到阶段 12。

## 安全基线

- `contextIsolation: true`
- `nodeIntegration: false`
- `sandbox: true`
- CSP 限制脚本、对象、连接和 frame ancestor。
- 禁止 Renderer 任意导航和新窗口；外部 HTTP(S) 链接交给系统浏览器。
- 生产环境关闭 DevTools。
- Electron 使用 43.1.0，npm 完整审计为 0。

## 影响

- 本地 API 不是可直接暴露到云端的安全模型。
- 浏览器独立调试使用固定开发令牌，只允许回环地址。
- 每次 Sidecar 重启都会更换端口、令牌和实例 ID，Renderer 必须清理运行配置缓存。
