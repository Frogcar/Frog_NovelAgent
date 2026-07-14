# 阶段 4 验收记录

验收日期：2026-07-10  
阶段状态：已完成

## 完成范围

- `ModelProvider` 统一接口与 OpenAI-compatible 适配器。
- 非流式、流式、结构化能力入口和用量类型。
- 保守模型能力描述与持久化。
- 11 类标准 Provider 错误，覆盖 Key、URL、模型、限流、超时和异常响应。
- Mock Provider 的成功、慢流、断流、无效 JSON、限流与超时场景。
- 模型配置新增、编辑、归档、连接测试和测试状态 UI。
- API Key 仅写入系统凭据，编辑时输入框为空，响应和列表只返回尾部脱敏值。
- 项目默认模型的已就绪、未测试、失败和归档缺失提示。

## 自动验证

```powershell
npm run check
npm run build:sidecar
npm run verify:sidecar
.\.venv\Scripts\python.exe -m pip check
npm audit --omit=dev
```

结果：

- 前端行为测试：13 项通过。
- Electron 进程测试：4 项通过。
- 后端服务、迁移、Provider 和 API 测试：21 项通过。
- Prettier、Ruff、TypeScript、Electron 语法和 Python 编译检查：通过。
- Vite 生产构建：通过。
- Sidecar 重新构建成功，产物 16,972,807 字节；清空系统 Python 路径后的身份、认证和优雅关闭验证通过。
- Python 依赖无破损；npm 生产依赖审计 0 漏洞。

## HTTP 闭环验收

使用独立临时数据目录启动 FastAPI 和 Vite，调用真实 `/api/v1`：

```text
创建 Mock 配置
→ apiKeyConfigured=false
→ POST /model-configs/{id}/test
→ success=true，modelId=mock-model
→ structuredOutput=true
→ 重新列表读取 lastTestStatus=success
→ 软归档配置
```

全程不访问现有开发数据库，也不使用真实 API Key。

## 浏览器验收说明

本轮应用内浏览器被客户端策略阻止访问 `127.0.0.1:5173`，未取得 320/768/1024/1440 的可视化截图。模型设置的表单、连接测试、密钥不回显和归档确认由 3 项新增行为测试覆盖；TypeScript 和生产构建通过。待浏览器本地访问恢复后补做视觉回归，不影响阶段 4 的功能验收。

## 数据兼容

- 无数据库迁移，Schema 仍为 v2。
- 现有数据库仍为 5 个项目、2 个模型配置，两个配置的测试状态保持 `untested`。
- `model_configs` 仍无 `apiKey` 列；本阶段未读取或替换现有真实 Key。
