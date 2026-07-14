# ADR-0003：版本化迁移与系统凭据存储

- 状态：已接受
- 日期：2026-07-10

## 背景

原型数据库使用启动时 `CREATE TABLE IF NOT EXISTS`，没有版本记录、迁移回滚或 SQLite 并发配置，并把模型 API Key 明文保存在 `model_configs.apiKey`。

## 决策

- 使用项目内 Python 迁移机制，`PRAGMA user_version` 与 `schema_migrations` 同步记录版本。
- 每次升级现有库前使用 SQLite Backup API 创建一致性备份。
- 迁移在 `BEGIN IMMEDIATE` 事务中执行，失败回滚 Schema 和数据。
- 首发凭据适配使用 Python `keyring` 的 Windows Credential Manager 后端。
- 凭据引用格式为 `model-config:{localId}`。
- 旧 Key 必须写入并回读验证成功后，才能在同一迁移中重建 `model_configs` 并移除 `apiKey` 列。
- 迁移失败时删除本次复制的凭据，原数据库和备份保留原值。
- 迁移成功后清空迁移前备份中的 `apiKey` 并执行 `VACUUM`；项目与非秘密数据继续保留。
- 所有连接开启外键、WAL、`busy_timeout=5000` 和 `synchronous=NORMAL`。
- SQL 集中到 Repository；服务层负责事务边界、业务校验与外部凭据补偿。

## 领域基础

Schema v2 增加：

- `generation_jobs`
- `generation_runs`
- `context_snapshots`
- `chapters`
- `chapter_revisions`
- `background_item_character_links`
- `background_item_chapter_links`

旧 `chapter_drafts` 和 JSON ID 字段暂时保留兼容。迁移会把可识别的旧草稿转换为 Chapter/Revision，并把能解析且目标存在的 JSON ID 写入关联表；无法识别的值保留在原字段，不静默删除。
