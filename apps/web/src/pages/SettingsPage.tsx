import { useState } from "react";
import {
  archiveModelConfig,
  createModelConfig,
  testModelConfig,
  updateModelConfig,
  type ModelConfig,
  type ModelConfigInput,
} from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ModelConfigForm } from "../features/model-settings/ModelConfigForm";
import { ModelConfigList } from "../features/model-settings/ModelConfigList";
import "../features/model-settings/model-settings.css";

type SettingsPageProps = {
  modelConfigs: ModelConfig[];
  onSaved: () => Promise<void>;
};

export function SettingsPage({ modelConfigs, onSaved }: SettingsPageProps) {
  const [editing, setEditing] = useState<ModelConfig | null>(null);
  const [saving, setSaving] = useState(false);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [archiveTarget, setArchiveTarget] = useState<ModelConfig | null>(null);
  const [archiving, setArchiving] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; message: string } | null>(null);

  async function saveModel(payload: ModelConfigInput) {
    setSaving(true);
    setNotice(null);
    try {
      if (editing) {
        await updateModelConfig(editing.localId, payload);
      } else {
        await createModelConfig(payload);
      }
      setEditing(null);
      setNotice({ tone: "success", message: "配置已安全保存。请运行连接测试确认模型可用。" });
      await onSaved();
    } catch (error: unknown) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "保存模型配置失败" });
    } finally {
      setSaving(false);
    }
  }

  async function testConnection(config: ModelConfig) {
    setTestingId(config.localId);
    setNotice(null);
    try {
      const result = await testModelConfig(config.localId);
      setNotice({ tone: result.success ? "success" : "error", message: result.message });
      await onSaved();
    } catch (error: unknown) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "连接测试失败" });
    } finally {
      setTestingId(null);
    }
  }

  async function confirmArchive() {
    if (!archiveTarget) return;
    setArchiving(true);
    try {
      await archiveModelConfig(archiveTarget.localId);
      setEditing((current) => (current?.localId === archiveTarget.localId ? null : current));
      setArchiveTarget(null);
      setNotice({ tone: "success", message: "模型配置已归档，关联项目会提示重新选择。" });
      await onSaved();
    } catch (error: unknown) {
      setNotice({ tone: "error", message: error instanceof Error ? error.message : "归档模型配置失败" });
    } finally {
      setArchiving(false);
    }
  }

  return (
    <section className="model-settings-page">
      <div className="privacy-note" role="note">
        <strong>本地密钥保护</strong>
        <span>API Key 保存在 Windows 凭据管理器；界面和本地数据库都不会保存或回显完整 Key。</span>
      </div>
      {notice && (
        <p className={`model-notice ${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
          {notice.message}
        </p>
      )}
      <div className="two-column-page model-settings-grid">
        <ModelConfigForm
          config={editing}
          key={`${editing?.localId ?? "new"}:${modelConfigs.length}`}
          onCancel={() => setEditing(null)}
          onSubmit={saveModel}
          saving={saving}
        />
        <ModelConfigList
          configs={modelConfigs}
          onArchive={setArchiveTarget}
          onEdit={setEditing}
          onTest={(config) => void testConnection(config)}
          testingId={testingId}
        />
      </div>
      <ConfirmDialog
        busy={archiving}
        confirmLabel="确认归档"
        description={`归档“${archiveTarget?.name ?? ""}”后，使用它的项目会提示重新选择模型，配置和项目数据不会被永久删除。`}
        onCancel={() => setArchiveTarget(null)}
        onConfirm={() => void confirmArchive()}
        open={Boolean(archiveTarget)}
        title="归档这个模型配置？"
      />
    </section>
  );
}
