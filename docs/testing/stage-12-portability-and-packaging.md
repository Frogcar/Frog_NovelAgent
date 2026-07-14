# 阶段 12：备份、导出与 Windows 发布验收

## 自动门禁

```powershell
npm run check
```

结果：Web 35/35、Electron 8/8、Backend 45/45，共 88 项测试通过；Prettier、Ruff、Python compile、TypeScript 和 Vite 生产构建通过。

覆盖重点：

- 单章、全书、仅确认稿和包含草稿的 Markdown 导出。
- Windows 安全文件名以及导出内容不包含模型秘密或内部配置。
- SQLite 一致性备份、清单哈希、篡改拒绝、核心数据恢复和恢复前安全快照。
- Electron 文件扩展名/大小边界、系统对话框和 Sidecar 日志轮转。

## Windows 成品验证

```powershell
npm run build:windows
npm run verify:windows-package
```

构建生成 PyInstaller Sidecar、Electron 解包目录和 NSIS x64 安装包。验证使用临时 `APPDATA`/`LOCALAPPDATA`、显式 `NOVEL_AGENT_USER_DATA_DIR` 和安装目录，运行阶段把 `PATH` 限制为 Windows System32：

1. 创建 Schema v8 测试项目。
2. 静默安装 NSIS 包并启动已安装应用。
3. 等待内置 Sidecar 就绪，关闭桌面应用。
4. 再次覆盖安装同一安装包。
5. 检查数据库已迁移到 v9、完整性正常、外键异常为 0、测试项目仍存在。
6. 运行安装包卸载器，确认卸载不删除用户数据，且不留下 Sidecar、快捷方式或卸载记录。
7. 恢复环境变量并删除临时目录，不访问开发数据库或真实 `%APPDATA%`。

最终结果：两次检查均为 `version=9 integrity=ok projects=1 foreignKeys=0`；关闭桌面主进程后 Sidecar 无残留，真实用户目录、快捷方式和卸载项均未被测试创建。

发布前非阻塞事项：阶段 13 补充正式作者/发行者元数据、Windows 品牌图标和代码签名。
