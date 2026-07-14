# ADR-0009：Windows 打包与数据可携带性

- 状态：已接受
- 日期：2026-07-13

## 决策

- 首发只构建 Windows 10/11 x64 NSIS 安装包，Electron 主进程携带 PyInstaller 单文件 FastAPI Sidecar，用户机器不要求安装 Node.js 或 Python。
- 正式数据固定保存到 `%APPDATA%\NovelAgent\data`，日志保存到 `%APPDATA%\NovelAgent\logs`；安装和覆盖安装不删除用户数据。
- Renderer 不接触任意文件路径，只经最小 preload 调用系统保存/打开对话框；主进程限制扩展名、建议文件名和备份大小。
- Markdown 是面向作者的文本导出；`.novelbackup` 是应用级完整数据库快照。两者都不包含 Windows Credential Manager 中的模型凭据。
- 恢复采用先验证、再迁移、再原子替换的顺序，并在替换前保留安全快照。生成任务运行时禁止备份和恢复，避免跨任务状态不一致。

## 后果

- 发布产物可在运行时 `PATH` 不含 Python/Node 的 Windows 环境中启动，覆盖安装继续使用同一用户数据目录。
- 备份用于同版本或较新应用恢复，不允许把更新 Schema 的备份降级恢复到旧应用。
- 应用签名、品牌图标、诊断包与真实作者封闭测试留到阶段 13。
