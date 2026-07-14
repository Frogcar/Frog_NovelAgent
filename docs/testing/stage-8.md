# 阶段 8 验收记录

验收日期：2026-07-11  
阶段状态：已完成

## 完成范围

- 手动创建、编辑和批准阶段规划、章节规划。
- 使用项目默认 Provider 生成阶段候选；指定阶段、起始编号和 N 章生成章节候选。
- AI 生成内容始终为草稿；未批准规划不会进入正文生成。
- 章节编号使用项目级有效记录唯一索引；重排使用即时写事务和临时编号避免交换冲突。
- 每次成功 AI 生成均保存 Generation Job、Generation Run 和 ContextSnapshot；章节记录回链 Run/Snapshot。
- 首页推荐流程、侧边栏和项目控制台均可进入阶段与章节规划页面。

## 自动与独立验证

```powershell
npm run check
```

结果：Web 9 个测试文件、25 项测试通过；Electron 4 项测试通过；后端 34 项测试通过；Prettier、Ruff、TypeScript、Python 编译和 Vite 生产构建通过。

独立子 agent 使用临时数据库验证：

- 指定 2 章严格生成 `[4, 5]` 两条草稿。
- 重排后顺序与请求一致，编号连续且无重复。
- ContextSnapshot 包含唯一的当前 `stage_plan` 区块和活跃故事线。
- GenerationRun 的 Snapshot 引用与生成章节一致。
- `PRAGMA integrity_check=ok`。

## 真实数据迁移

开发数据库由 v6 升级到 v7，迁移前备份：

`data/backups/pre-migration-v6-to-v7-20260711T130149Z.sqlite3`

迁移后 Schema v7、完整性检查 `ok`、外键异常 0、有效章节规划重复编号 0，原有 2 个项目保留。
