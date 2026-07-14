# 数据库 Schema v2

## 迁移版本

| 版本 | 名称 | 内容 |
|---|---|---|
| 1 | `legacy_schema_baseline` | 接管并验证原型 Schema，建立迁移记录表 |
| 2 | `credentials_and_domain_foundation` | 系统凭据、领域基础表、约束、索引和 SQLite 配置 |

## 运行配置

```text
foreign_keys = ON
journal_mode = WAL
synchronous = NORMAL
busy_timeout = 5000 ms
```

## 主要约束

- 同一项目未删除 Chapter 的 `chapterNumber` 唯一。
- 同一 Chapter 的 `revisionNumber` 唯一。
- 活动模型配置最多一个默认项。
- Generation Job 的非空幂等键在项目内唯一。
- 章节、修订和任务状态使用 CHECK 约束。
- Temperature、Token、超时、字数等数值使用范围约束。

## 密钥

`model_configs` 只保存 `secretRef`。Key 的新增和替换流程：

```text
写入 Windows Credential Manager
→ 回读并逐字节验证
→ 提交 SQLite secretRef
→ 返回脱敏值
```

数据库提交失败时，创建操作删除新凭据；替换操作恢复旧凭据。

## 兼容字段

- `chapter_drafts`：保留供旧版本兼容，v2 会转换到 `chapters/chapter_revisions`。
- `background_items.relatedCharacterIds/relatedChapterIds`：保留原 JSON，同时把有效关系写入关联表。
- `projects.currentStage`：保留兼容但不作为进度真相，也不能通过项目 PATCH 修改。
