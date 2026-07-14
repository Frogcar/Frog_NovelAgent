# 阶段 2 验收记录

验收日期：2026-07-10  
阶段状态：已完成

## 完成内容

- Schema v1/v2 版本化迁移和迁移记录。
- 迁移前一致性备份、事务回滚和失败恢复路径。
- Windows Credential Manager 密钥适配与明文迁移。
- WAL、外键、busy timeout、同步级别、约束和索引。
- GenerationJob、GenerationRun、ContextSnapshot、Chapter、ChapterRevision 基础表。
- 旧章节草稿和 JSON 关系兼容迁移。
- Project/ModelConfig Repository 与服务事务边界。

## 自动验证

```powershell
npm run check
npm run build:sidecar
npm run verify:sidecar
```

结果：

- 前端测试：10 项通过。
- Electron 测试：4 项通过。
- 后端测试：12 项通过。
- 格式、静态检查、Python 编译和 Web 构建：通过。
- 含 Keyring 的单文件 Sidecar 构建和无 Python 路径验证：通过。

## 迁移测试

- 空库升级到 v2：通过。
- 旧库升级、备份和项目保留：通过。
- 凭据写入失败：原数据库保持 v0 和明文，备份存在。
- 成功迁移备份：Key 清空并 `VACUUM`，秘密字节不再出现。
- 旧 ChapterDraft 转换为 Chapter/Revision：通过。
- 有效 JSON 关系写入关联表且原 JSON 保留：通过。
- 重复活动章节编号：被唯一约束拒绝。
- 新建和替换 Key：SQLite 无 `apiKey` 列，只保存 `secretRef`。

## 现有数据库升级结果

- 备份：`data/backups/pre-migration-v0-to-v2-20260710T044557Z.sqlite3`。
- 主库完整性：`ok`。
- 外键违规：0。
- 项目：5 → 5。
- 模型配置：2 → 2。
- Schema：0 → 2。
- Journal：`delete` → `wal`。
- `apiKey` 列：已移除。
- 系统凭据回读：2/2。
- 备份项目：5；备份非空 Key：0。

## 数据兼容

没有删除项目、模型配置或兼容表。旧 Key 已从主库和迁移备份中移除，凭据保存在当前 Windows 用户的 Credential Manager 中。
