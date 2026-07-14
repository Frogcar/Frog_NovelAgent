import { CheckCircle2, CircleAlert, CircleHelp } from "lucide-react";
import type { ModelConfig, ProviderErrorCode } from "../../api/client";
import { formatDateTime } from "../../utils/format";

const errorMessages: Record<ProviderErrorCode, string> = {
  invalid_credentials: "API Key 无效或权限不足",
  invalid_base_url: "Base URL 不是兼容接口",
  model_not_found: "没有找到此模型",
  capability_unsupported: "模型缺少所需能力",
  rate_limited: "服务正在限流，可稍后重试",
  context_too_large: "请求超过上下文限制",
  provider_timeout: "模型服务响应超时，可检查网络后重试",
  provider_unavailable: "模型服务暂时不可用",
  invalid_provider_response: "模型服务响应格式异常",
  cancelled: "连接测试已取消",
  unknown_provider_error: "未知模型服务错误",
};

type ModelConfigListProps = {
  configs: ModelConfig[];
  onArchive: (config: ModelConfig) => void;
  onEdit: (config: ModelConfig) => void;
  onTest: (config: ModelConfig) => void;
  testingId: string | null;
};

export function ModelConfigList({ configs, onArchive, onEdit, onTest, testingId }: ModelConfigListProps) {
  return (
    <div className="list-panel model-config-list">
      <div className="list-heading">
        <div>
          <h2>已保存配置</h2>
          <p>{configs.length} 个有效配置</p>
        </div>
      </div>
      {configs.length === 0 ? (
        <div className="model-empty" role="status">
          <CircleHelp aria-hidden="true" size={24} />
          <strong>还没有模型配置</strong>
          <span>填写兼容 OpenAI 接口的 Base URL、API Key 与模型名后保存。</span>
        </div>
      ) : (
        configs.map((config) => (
          <article className="data-card model-config-card" key={config.localId}>
            <header>
              <div>
                <h3>{config.name}</h3>
              </div>
              <StatusBadge config={config} />
            </header>
            <div className="model-endpoint">
              <strong>{config.model}</strong>
              <span title={config.baseUrl}>{config.baseUrl}</span>
            </div>
            <dl>
              <div>
                <dt>API Key</dt>
                <dd>
                  {config.apiKeyConfigured
                    ? config.apiKeyMasked
                    : config.providerType === "mock"
                      ? "无需配置"
                      : "未配置"}
                </dd>
              </div>
              <div>
                <dt>默认</dt>
                <dd>{config.isDefault ? "是" : "否"}</dd>
              </div>
            </dl>
            {config.lastTestStatus !== "untested" && (
              <div className="test-summary">
                <span>{config.lastTestedAt ? `测试于 ${formatDateTime(config.lastTestedAt)}` : "已有测试结果"}</span>
                {config.lastTestErrorCode ? (
                  <strong>{errorMessages[config.lastTestErrorCode]}</strong>
                ) : (
                  <CapabilitySummary config={config} />
                )}
              </div>
            )}
            <div className="card-actions">
              <button
                className="secondary-action"
                disabled={testingId !== null}
                onClick={() => onTest(config)}
                type="button"
              >
                {testingId === config.localId ? "测试中..." : "测试连接"}
              </button>
              <button
                className="ghost-action"
                disabled={testingId !== null}
                onClick={() => onEdit(config)}
                type="button"
              >
                编辑
              </button>
              <button
                className="ghost-action danger-text"
                disabled={testingId !== null}
                onClick={() => onArchive(config)}
                type="button"
              >
                归档
              </button>
            </div>
          </article>
        ))
      )}
    </div>
  );
}

function StatusBadge({ config }: { config: ModelConfig }) {
  if (config.lastTestStatus === "success") {
    return (
      <span className="model-status success">
        <CheckCircle2 aria-hidden="true" size={15} />
        连接成功
      </span>
    );
  }
  if (config.lastTestStatus === "failed") {
    return (
      <span className="model-status failed">
        <CircleAlert aria-hidden="true" size={15} />
        连接失败
      </span>
    );
  }
  return (
    <span className="model-status untested">
      <CircleHelp aria-hidden="true" size={15} />
      未测试
    </span>
  );
}

function CapabilitySummary({ config }: { config: ModelConfig }) {
  const capabilities = [
    config.capabilities.streaming && "流式输出",
    config.capabilities.structuredOutput && "结构化输出",
    config.capabilities.usageReporting && "用量读取",
  ].filter(Boolean);
  return <strong>{capabilities.length ? capabilities.join(" · ") : "使用保守能力集"}</strong>;
}
