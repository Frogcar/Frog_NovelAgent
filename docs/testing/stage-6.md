# 阶段 6 验收记录

验收日期：2026-07-11  
阶段状态：已完成

## 完成范围

- 用户可选择一个或多个创作会话，以及作品企划、设定或人物三种提炼类型。
- 模型输出受 Pydantic JSON Schema 验证；无效输出不会保存候选。
- 候选支持编辑、勾选批量接受和逐条拒绝；未确认候选不写入正式对象。
- `extracted_item_sources` 在消息粒度记录来源；正式对象通过 `sourceId` 回链候选。
- 接受操作使用即时写事务；重复确认返回既有正式对象，不产生重复数据。
- 已确认候选和作品企划预览会立即显示在当时的提炼页面；该独立页面已在阶段 14 移除。

## 自动验证

```powershell
npm run check
```

结果：23 项前端测试、4 项 Electron 测试、32 项后端测试通过；Prettier、Ruff、TypeScript、Python 编译检查和 Web 生产构建通过。

后端测试 `test_extraction_requires_review_and_acceptance_is_idempotent` 验证：候选在确认前不产生正式对象，确认一次后产生正式对象，重复确认不会产生第二条正式记录，并且保留两条来源消息。

## 现有数据迁移

开发数据库从 v3 升级到 v4，已创建备份：

`data/backups/pre-migration-v3-to-v4-20260710T230003Z.sqlite3`

迁移后 `PRAGMA user_version=4`，`extracted_item_sources` 表存在，2 个项目和 2 个会话仍保留。
