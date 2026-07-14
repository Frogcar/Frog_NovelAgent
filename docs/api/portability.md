# 导出、备份与恢复 API

所有接口均位于 `/api/v1`，只接受桌面 Sidecar 启动时生成的 Bearer Token。

## Markdown 导出

`GET /projects/{projectId}/export/markdown`

查询参数：

- `chapterId`：可选；指定时只导出该章，否则按章节顺序导出全书。
- `includeDrafts`：默认 `false`，只导出已确认修订；设为 `true` 时可使用当前草稿。

响应为 UTF-8 Markdown，并通过 `X-Export-Filename` 返回建议文件名。内容只包含作品文本，不包含模型配置、运行记录、内部路径或凭据。

## 完整备份

`GET /maintenance/backup`

响应为 `.novelbackup` ZIP，固定包含 `manifest.json` 和 `database.sqlite3`。数据库快照由 SQLite Backup API 创建；模型凭据位于 Windows Credential Manager，不进入备份包。存在运行中的生成任务时返回 `409`。

## 恢复备份

`POST /maintenance/restore`

请求体为 `.novelbackup` 原始字节，`Content-Type: application/octet-stream`，最大 256 MiB。恢复前依次校验容器结构、格式版本、SHA-256、SQLite 完整性、外键、必要表和 Schema 版本，再迁移到当前版本。替换前在生产数据目录的 `backups` 子目录创建安全快照；完成后桌面端重启 Sidecar。

## 脱敏诊断包

`GET /maintenance/diagnostics`

响应为 `.noveldiagnostic` ZIP，固定包含 `report.json` 和 `README.txt`。报告包含版本、操作系统、Sidecar 形态、磁盘剩余空间、数据库大小、Schema、完整性、外键异常数、各类记录数量、任务状态数量和日志级别统计。

诊断包不包含项目标题、正文、对话、Prompt、Skill 内容、原始日志、API Key、Sidecar 令牌或本机绝对路径。文件只在用户主动点击导出时生成，不自动上传。
