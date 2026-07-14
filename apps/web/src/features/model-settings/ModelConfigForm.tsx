import { FormEvent, useEffect, useState } from "react";
import type { ModelConfig, ModelConfigInput } from "../../api/client";
import { NumberField } from "./NumberField";

type ModelFormState = Omit<ModelConfigInput, "apiKey" | "temperature"> & {
  apiKey: string;
  temperature: string;
};

const emptyForm: ModelFormState = {
  name: "",
  baseUrl: "https://api.openai.com/v1",
  apiKey: "",
  model: "",
  temperature: "0.7",
  isDefault: true,
};

type ModelConfigFormProps = {
  config: ModelConfig | null;
  onCancel: () => void;
  onSubmit: (payload: ModelConfigInput) => Promise<void>;
  saving: boolean;
};

export function ModelConfigForm({ config, onCancel, onSubmit, saving }: ModelConfigFormProps) {
  const [form, setForm] = useState<ModelFormState>(emptyForm);

  useEffect(() => {
    setForm(
      config
        ? {
            name: config.name,
            baseUrl: config.baseUrl,
            apiKey: "",
            model: config.model,
            temperature: String(config.temperature),
            isDefault: config.isDefault,
          }
        : emptyForm,
    );
  }, [config]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void onSubmit({
      ...form,
      name: form.name.trim(),
      baseUrl: form.baseUrl.trim(),
      apiKey: form.apiKey.trim() || undefined,
      model: form.model.trim(),
      temperature: Number(form.temperature),
    });
  }

  const isLegacyMock = config?.providerType === "mock";
  const needsApiKey = !isLegacyMock && !config?.apiKeyConfigured;

  return (
    <form className="settings-form model-config-form" onSubmit={handleSubmit}>
      <div className="form-heading">
        <div>
          <h2>{config ? "编辑模型配置" : "添加模型配置"}</h2>
          <p>{config ? "留空 API Key 会保留系统凭据中的原值。" : "保存后再运行连接测试，不会自动发送小说内容。"}</p>
        </div>
        {config && (
          <button className="link-button" disabled={saving} onClick={onCancel} type="button">
            取消编辑
          </button>
        )}
      </div>
      <label htmlFor="model-config-name">
        配置名称
        <input
          id="model-config-name"
          onChange={(event) => setForm({ ...form, name: event.target.value })}
          placeholder="我的写作模型"
          required
          value={form.name}
        />
      </label>
      <label htmlFor="model-base-url">
        Base URL
        <input
          id="model-base-url"
          onChange={(event) => setForm({ ...form, baseUrl: event.target.value })}
          placeholder="https://api.example.com/v1"
          readOnly={isLegacyMock}
          required
          value={form.baseUrl}
        />
      </label>
      <label htmlFor="model-api-key">
        API Key
        <input
          autoComplete="new-password"
          id="model-api-key"
          onChange={(event) => setForm({ ...form, apiKey: event.target.value })}
          placeholder={isLegacyMock ? "内置测试模型不需要 Key" : config ? "留空则不更换" : "输入后保存到系统凭据"}
          readOnly={isLegacyMock}
          required={needsApiKey}
          type="password"
          value={form.apiKey}
        />
      </label>
      <label htmlFor="model-name">
        模型名
        <input
          id="model-name"
          onChange={(event) => setForm({ ...form, model: event.target.value })}
          placeholder="例如：gpt-4.1"
          required
          value={form.model}
        />
      </label>
      <NumberField
        label="Temperature"
        max="2"
        min="0"
        step="0.1"
        value={form.temperature}
        onChange={(temperature) => setForm({ ...form, temperature })}
      />
      <label className="checkbox-row" htmlFor="model-is-default">
        <input
          checked={form.isDefault}
          id="model-is-default"
          onChange={(event) => setForm({ ...form, isDefault: event.target.checked })}
          type="checkbox"
        />
        设为新项目默认模型
      </label>
      <button className="primary-action" disabled={saving} type="submit">
        {saving ? "保存中..." : config ? "保存修改" : "保存配置"}
      </button>
    </form>
  );
}
