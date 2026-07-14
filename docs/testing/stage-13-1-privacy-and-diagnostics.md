# 阶段 13.1：隐私说明与脱敏诊断验收

## 功能边界

- “隐私与诊断”页面说明本地存储、Windows Credential Manager 和第三方模型 Provider 的边界。
- 创作对话、规划和章节生成入口显示本次模型操作的数据发送提示。
- `.noveldiagnostic` 只在用户主动导出时保存，不自动上传。
- 当前没有正式反馈地址，页面只提供本地反馈模板并明确不会自动发送。

## 自动验证

```powershell
npm run check
```

结果：Web 40/40、Electron 8/8、Backend 46/46、Electron E2E 2/2，共 96 项测试通过；Prettier、Ruff、Python compile、TypeScript、Electron 检查和 Vite 生产构建通过。

诊断包专项测试把测试 Secret、项目标题和绝对数据路径写入数据库或原始日志，再解压检查 `README.txt` 与 `report.json`，确认三者均不存在；报告同时声明 `containsCredentials=false`、`containsProjectContent=false` 和 `rawLogIncluded=false`。

Renderer 手工验收：1280px 窗口为两列卡片，800px 窗口切换为单列且无横向溢出；导出按钮、反馈模板和复制按钮可以按顺序获得键盘焦点。活动导航使用 `aria-current="page"`，非 Electron 环境会在请求后端前明确提示诊断包只能从 Windows 桌面应用导出。

## 真实 Electron E2E

```powershell
npm run test:e2e:desktop
npm run check:release
```

Playwright 启动真实 Electron 可执行文件和 Sidecar，通过临时 `NOVEL_AGENT_USER_DATA_DIR`、`NOVEL_AGENT_DATA_DIR` 与 `NOVEL_AGENT_LOG_DIR` 隔离测试状态。覆盖：

- 侧边栏进入“隐私与诊断”、URL 状态、活动导航和关键隐私文案。
- preload 暴露状态与实际数据/日志目录严格等于临时目录。
- 导出按钮、反馈模板和复制按钮的键盘焦点顺序。
- 通过真实 preload/IPC 边界生成并写入 `.noveldiagnostic` ZIP。
- Renderer 控制台和页面异常为零。
- 退出后临时目录、Sidecar 进程均为零，工作区数据库修改时间不变。

## 待补充

- 正式反馈邮箱或网页地址。
- 正式发行者信息、Windows 品牌图标和代码签名。
- 阶段 13 后续数据库损坏、磁盘不足、性能和真实作者封闭测试。
