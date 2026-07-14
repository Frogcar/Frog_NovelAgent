import { useState } from "react";
import type { ModelConfig, Project } from "../api/client";
import type { Conversation } from "../api/conversations";
import type { Stage } from "../api/stages";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ConversationSidebar } from "../features/conversations/ConversationSidebar";
import { StageExtractionPanel } from "../features/conversations/StageExtractionPanel";
import { ConversationThread } from "../features/conversations/ConversationThread";
import { useConversationWorkspace } from "../features/conversations/use-conversation-workspace";
import "../features/conversations/conversations.css";

type Props = {
  modelConfigs: ModelConfig[];
  onProjectChanged: () => Promise<void>;
  onSelectConversation: (conversationId?: string) => void;
  project: Project;
  selectedConversationId?: string;
  stage: Stage;
};

export function StageConversationPage(props: Props) {
  const [archiveTarget, setArchiveTarget] = useState<Conversation | null>(null);
  const workspace = useConversationWorkspace({
    onSelectConversation: props.onSelectConversation,
    onProjectChanged: props.onProjectChanged,
    project: props.project,
    routeConversationId: props.selectedConversationId,
    stageId: props.stage.localId,
  });
  const model = props.modelConfigs.find((item) => item.localId === props.project.defaultModelConfigId) ?? null;
  const canSend = model?.lastTestStatus === "success";

  return (
    <div className="stage-conversation-page">
      <section className="conversation-page">
        <ConversationSidebar
          busy={workspace.busy || workspace.stream.active}
          conversations={workspace.conversations}
          loading={workspace.loadingConversations}
          onArchive={setArchiveTarget}
          onCreate={workspace.create}
          onSelect={props.onSelectConversation}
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
            <StageExtractionPanel
              busy={workspace.busy || workspace.stream.active}
              conversationId={workspace.selectedConversation.localId}
              messageCount={workspace.selectedConversation.messageCount}
              stage={props.stage}
            />
          </>
        ) : (
          <div className="conversation-workspace-empty" role="status">
            <strong>创建或选择一个阶段对话</strong>
            <span>这里的讨论只服务于当前阶段，不会和整本小说的项目对话混在一起。</span>
          </div>
        )}
        <ConfirmDialog
          busy={workspace.busy}
          confirmLabel="确认归档"
          description={`归档“${archiveTarget?.title ?? ""}”后，不再显示在活动对话中。`}
          onCancel={() => setArchiveTarget(null)}
          onConfirm={() => {
            if (archiveTarget) void workspace.archive(archiveTarget.localId);
            setArchiveTarget(null);
          }}
          open={Boolean(archiveTarget)}
          title="归档阶段对话？"
        />
      </section>
    </div>
  );
}
