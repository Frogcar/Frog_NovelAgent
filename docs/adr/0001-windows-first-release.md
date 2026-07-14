# ADR-0001：Windows 作为首发平台

- 状态：已接受
- 日期：2026-07-10

## 背景

桌面端需要明确首发验收环境，以便确定本地凭据库、Sidecar 打包、安装包和全新机器验证方案。用户已确认首发仅支持 Windows。

## 决策

- 首发平台为 Windows 10/11 x64。
- 开发脚本允许使用 Windows PowerShell 和 `.venv\Scripts\python.exe`。
- API Key 的首发系统凭据实现使用 Windows Credential Manager。
- Sidecar 最小技术验证和最终安装包首先以 Windows x64 为验收目标。
- macOS 不进入首发范围；未来支持时必须新增 ADR，并补充 Keychain、签名、公证和安装验证。

## 影响

- 阶段 0–2 的自动化命令只承诺在 Windows 上可重复执行。
- 不在业务领域层写入 Windows 专属逻辑；平台差异限制在桌面生命周期、凭据和打包适配层。
- 不把“Windows 首发”解释为允许忽略跨平台路径、时间和数据格式的基本兼容性。
