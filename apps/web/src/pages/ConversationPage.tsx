import { useState } from "react";
import type { ModelConfig, Project } from "../api/client";
import type { Conversation } from "../api/conversations";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ConversationInspector } from "../features/conversations/ConversationInspector";
import { ConversationSidebar } from "../features/conversations/ConversationSidebar";
import { ConversationThread } from "../features/conversations/ConversationThread";
import { useConversationWorkspace } from "../features/conversations/use-conversation-workspace";
import "../features/conversations/conversations.css";

type ConversationPageProps = {
  modelConfigs: ModelConfig[];
  onBackToProjects: () => void;
  onOpenSettings: () => void;
  onProjectChanged: () => Promise<void>;
  onSelectConversation: (conversationId?: string) => void;
  project: Project | null;
  selectedConversationId?: string;
};

export function ConversationPage(props: ConversationPageProps) {
  if (!props.project) {
    return (
      <section className="empty-state">
        <h2>未选择项目</h2>
        <p>请先从项目列表打开一个小说项目，再进入创作对话。</p>
        <button className="primary-action" onClick={props.onBackToProjects} type="button">
          返回项目列表
        </button>
      </section>
    );
  }
  return <ConversationWorkspace {...props} project={props.project} />;
}

function ConversationWorkspace({
  modelConfigs,
  onOpenSettings,
  onProjectChanged,
  onSelectConversation,
  project,
  selectedConversationId,
}: ConversationPageProps & { project: Project }) {
  const [archiveTarget, setArchiveTarget] = useState<Conversation | null>(null);
  const workspace = useConversationWorkspace({
    onSelectConversation,
    onProjectChanged,
    project,
    routeConversationId: selectedConversationId,
  });
  const model = modelConfigs.find((item) => item.localId === project.defaultModelConfigId) ?? null;
  const canSend = Boolean(model?.lastTestStatus === "success");

  return (
    <section className="conversation-page">
      <ConversationSidebar
        busy={workspace.busy || workspace.stream.active}
        conversations={workspace.conversations}
        loading={workspace.loadingConversations}
        onArchive={setArchiveTarget}
        onCreate={workspace.create}
        onSelect={onSelectConversation}
        selectedId={workspace.selectedConversation?.localId}
      />

      {workspace.selectedConversation ? (
        <>
          <ConversationThread
            canSend={canSend}
            error={workspace.error}
            loading={workspace.loadingMessages}
            messages={workspace.messages}
            onCancel={workspace.cancel}
            onDeleteMessage={workspace.deleteMessage}
            onEditMessage={workspace.editMessage}
            onSend={workspace.send}
            stream={workspace.stream}
            title={workspace.selectedConversation.title}
          />
          <ConversationInspector
            busy={workspace.busy || workspace.stream.active}
            conversation={workspace.selectedConversation}
            model={model}
            onOpenSettings={onOpenSettings}
            project={project}
          />
        </>
      ) : (
        <div className="conversation-workspace-empty" role="status">
          <strong>创建或选择一个创作会话</strong>
          <span>左侧会话按项目隔离，历史消息会在应用重启后恢复。</span>
        </div>
      )}

      <ConfirmDialog
        busy={workspace.busy}
        confirmLabel="确认归档"
        description={`归档“${archiveTarget?.title ?? ""}”后，历史消息仍保留在本机，但不会继续显示在活动会话中。`}
        onCancel={() => setArchiveTarget(null)}
        onConfirm={() => {
          if (archiveTarget) void workspace.archive(archiveTarget.localId);
          setArchiveTarget(null);
        }}
        open={Boolean(archiveTarget)}
        title="归档这个创作会话？"
      />
    </section>
  );
}
