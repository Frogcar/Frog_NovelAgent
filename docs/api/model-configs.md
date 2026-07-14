# Model Configs API（阶段 4）

模型配置接口使用 `/api/v1/model-configs`，均需要本次 Electron 启动生成的 Bearer 令牌。

## 配置字段

- `providerType`：`openai_compatible | mock`。旧数据中的 `custom` 继续按 OpenAI-compatible 读取。
- `baseUrl`：兼容服务的 API 根地址；Mock 固定为 `mock://local`。
- `model`：供应商模型 ID。
- `requestTimeoutSeconds`：1–600 秒。
- `apiKey`：只允许在创建或替换时写入；响应永不返回该字段。
- `apiKeyConfigured` / `apiKeyMasked`：只说明是否已保存以及尾部脱敏值。
- `capabilities`：最近测试得到的能力描述；未知兼容服务使用保守能力集。
- `lastTestStatus`、`lastTestedAt`、`lastTestErrorCode`：最近测试结果。

## 连接测试

`POST /api/v1/model-configs/{id}/test`

OpenAI-compatible 适配器请求配置 Base URL 下的 `/models`，验证认证和模型 ID。该操作不会发送项目、对话或正文内容。成功响应包含模型信息和能力；预期的 Provider 失败返回 HTTP 200 与 `success: false`，并将结果写回配置，便于项目进度和 UI 恢复。

标准错误码：

```text
invalid_credentials, invalid_base_url, model_not_found,
capability_unsupported, rate_limited, context_too_large,
provider_timeout, provider_unavailable, invalid_provider_response,
cancelled, unknown_provider_error
```

原始上游错误体不返回前端，也不得包含在普通日志中。

## Mock Provider

Mock 不需要 API Key，默认模型 `mock-model` 可完成成功连接。测试模型名还可复现：

- `mock-invalid-key`
- `mock-invalid-url`
- `mock-model-missing`
- `mock-rate-limited`
- `mock-timeout`
- `mock-slow`
- `mock-interrupted`
- `mock-invalid-json`

这些场景供后续生成工作流和端到端测试使用，不访问远程服务。
