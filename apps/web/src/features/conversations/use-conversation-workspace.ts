import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Project } from "../../api/client";
import {
  archiveConversation,
  archiveConversationMessage,
  cancelGenerationJob,
  createConversation,
  createStageConversation,
  listConversationMessages,
  listConversations,
  listStageConversations,
  streamConversationReply,
  updateConversationMessage,
  type Conversation,
  type ConversationInput,
  type ConversationMessage,
  type GenerationEvent,
} from "../../api/conversations";
import { jobStatusLabels } from "./conversation-labels";
import type { StreamViewState } from "./ConversationThread";

const emptyStream: StreamViewState = {
  active: false,
  jobId: null,
  message: null,
  partialText: "",
  status: "",
};

type WorkspaceOptions = {
  onProjectChanged: () => Promise<void>;
  onSelectConversation: (conversationId?: string) => void;
  project: Project;
  routeConversationId?: string;
  stageId?: string;
};

export function useConversationWorkspace({
  onSelectConversation,
  onProjectChanged,
  project,
  routeConversationId,
  stageId,
}: WorkspaceOptions) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [stream, setStream] = useState<StreamViewState>(emptyStream);
  const streamController = useRef<AbortController | null>(null);

  const selectedConversation = useMemo(
    () => conversations.find((item) => item.localId === routeConversationId) ?? null,
    [conversations, routeConversationId],
  );

  const refreshConversations = useCallback(async () => {
    setLoadingConversations(true);
    try {
      const next = stageId ? await listStageConversations(stageId) : await listConversations(project.localId);
      setConversations(next);
      setError(null);
      const selectedExists = next.some((item) => item.localId === routeConversationId);
      const fallbackId = next[0]?.localId;
      if (!selectedExists && (routeConversationId || fallbackId)) onSelectConversation(fallbackId);
    } catch (loadError: unknown) {
      setError(readError(loadError, "读取创作会话失败"));
    } finally {
      setLoadingConversations(false);
    }
  }, [onSelectConversation, project.localId, routeConversationId, stageId]);

  const refreshConversationData = useCallback(async (conversationId: string) => {
    setLoadingMessages(true);
    try {
      const nextMessages = await listConversationMessages(conversationId);
      setMessages(nextMessages);
      setError(null);
    } catch (loadError: unknown) {
      setError(readError(loadError, "恢复会话历史失败"));
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  useEffect(() => {
    void refreshConversations();
  }, [refreshConversations]);

  useEffect(() => {
    if (routeConversationId) {
      void refreshConversationData(routeConversationId);
    } else {
      setMessages([]);
    }
  }, [refreshConversationData, routeConversationId]);

  useEffect(() => () => streamController.current?.abort(), []);

  async function create(input: ConversationInput) {
    setBusy(true);
    try {
      const created = stageId
        ? await createStageConversation(stageId, input)
        : await createConversation(project.localId, input);
      setConversations((current) => [created, ...current]);
      onSelectConversation(created.localId);
      setError(null);
    } catch (createError: unknown) {
      setError(readError(createError, "创建会话失败"));
    } finally {
      setBusy(false);
    }
  }

  async function archive(conversationId: string) {
    setBusy(true);
    try {
      await archiveConversation(conversationId);
      const next = conversations.filter((item) => item.localId !== conversationId);
      setConversations(next);
      if (routeConversationId === conversationId) onSelectConversation(next[0]?.localId);
      setError(null);
    } catch (archiveError: unknown) {
      setError(readError(archiveError, "归档会话失败"));
    } finally {
      setBusy(false);
    }
  }

  async function editMessage(messageId: string, content: string) {
    if (!selectedConversation) return;
    try {
      const updated = await updateConversationMessage(selectedConversation.localId, messageId, content);
      setMessages((current) => current.map((item) => (item.localId === updated.localId ? updated : item)));
      setError(null);
    } catch (updateError: unknown) {
      setError(readError(updateError, "编辑消息失败"));
    }
  }

  async function deleteMessage(messageId: string) {
    if (!selectedConversation) return;
    try {
      await archiveConversationMessage(selectedConversation.localId, messageId);
      setMessages((current) => current.filter((item) => item.localId !== messageId));
      await refreshConversations();
      setError(null);
    } catch (deleteError: unknown) {
      setError(readError(deleteError, "删除消息失败"));
    }
  }

  async function send(content: string) {
    if (!selectedConversation || stream.active) return;
    await runGeneration((signal) => streamConversationReply(selectedConversation.localId, content, signal));
  }

  async function cancel() {
    if (!stream.jobId) return;
    try {
      await cancelGenerationJob(stream.jobId);
      setStream((current) => ({ ...current, status: "正在停止" }));
    } catch (cancelError: unknown) {
      setError(readError(cancelError, "取消生成失败"));
    }
  }

  async function runGeneration(factory: (signal: AbortSignal) => AsyncGenerator<GenerationEvent>) {
    const conversationId = selectedConversation?.localId;
    if (!conversationId) return;
    const controller = new AbortController();
    streamController.current = controller;
    setStream({ ...emptyStream, active: true, status: jobStatusLabels.queued });
    setError(null);
    try {
      for await (const event of factory(controller.signal)) applyEvent(event);
    } catch (streamError: unknown) {
      if (!controller.signal.aborted) {
        setError(readError(streamError, "流式回复中断；作者消息可能已经保存，请重新进入当前会话查看。"));
      }
    } finally {
      if (!controller.signal.aborted) {
        await Promise.all([refreshConversationData(conversationId), refreshConversations(), onProjectChanged()]);
        setStream((current) => ({ ...current, active: false }));
      }
      if (streamController.current === controller) streamController.current = null;
    }
  }

  function applyEvent(event: GenerationEvent) {
    if (event.type === "job.created") {
      const sourceMessage = event.payload.sourceMessage as ConversationMessage | undefined;
      if (sourceMessage?.localId) {
        setMessages((current) =>
          current.some((item) => item.localId === sourceMessage.localId) ? current : [...current, sourceMessage],
        );
      }
    }
    if (event.type === "job.created" || event.type === "job.status_changed") {
      const status = event.payload.status as keyof typeof jobStatusLabels;
      setStream((current) => ({
        ...current,
        active: true,
        jobId: event.jobId,
        status: jobStatusLabels[status] ?? status,
      }));
    } else if (event.type === "generation.delta") {
      setStream((current) => ({ ...current, partialText: current.partialText + String(event.payload.text ?? "") }));
    } else if (event.type === "job.completed") {
      setStream({ ...emptyStream, message: "回复已完整保存到本地历史。", status: jobStatusLabels.completed });
    } else if (event.type === "job.failed" || event.type === "job.cancelled") {
      setStream((current) => ({
        ...current,
        active: false,
        jobId: event.jobId,
        message: String(event.payload.message ?? "生成未完成。"),
        status: event.type === "job.cancelled" ? jobStatusLabels.cancelled : jobStatusLabels.failed,
      }));
    }
  }

  return {
    archive,
    busy,
    cancel,
    conversations,
    create,
    deleteMessage,
    editMessage,
    error,
    loadingConversations,
    loadingMessages,
    messages,
    refreshConversations,
    selectedConversation,
    send,
    stream,
  };
}

function readError(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}
