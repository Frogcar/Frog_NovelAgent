import type { ModelConfig, Project } from "../../api/client";
import type { Conversation } from "../../api/conversations";
import { ProjectExtractionPanel } from "./ProjectExtractionPanel";

type ConversationInspectorProps = {
  busy: boolean;
  conversation: Conversation;
  model: ModelConfig | null;
  onOpenSettings: () => void;
  project: Project;
};

export function ConversationInspector({
  busy,
  conversation,
  model,
  onOpenSettings,
  project,
}: ConversationInspectorProps) {
  return (
    <aside className="conversation-inspector" aria-label="当前会话提炼与项目信息">
      <section>
        <span className="inspector-eyebrow">当前项目</span>
        <h2>{project.title}</h2>
        <p>{project.summary || "项目简介尚未填写。"}</p>
      </section>

      <section className="inspector-model">
        <div className="inspector-section-heading">
          <h3>当前模型</h3>
          <button className="link-button" disabled={busy} onClick={onOpenSettings} type="button">
            模型设置
          </button>
        </div>
        {model ? (
          <div className={model.lastTestStatus === "success" ? "model-ready" : "model-not-ready"}>
            <strong>{model.name}</strong>
            <span>
              {model.model} · {model.lastTestStatus === "success" ? "已就绪" : "未就绪"}
            </span>
          </div>
        ) : (
          <p className="model-not-ready">项目默认模型缺失，请先重新选择。</p>
        )}
        <small>发送消息时只会附带当前会话历史，不会自动附加项目的其他内容。</small>
      </section>

      <ProjectExtractionPanel
        conversationId={conversation.localId}
        disabled={busy || model?.lastTestStatus !== "success"}
        messageCount={conversation.messageCount}
        projectId={project.localId}
      />
    </aside>
  );
}
