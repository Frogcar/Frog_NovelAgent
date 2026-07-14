import { getRuntimeConfig, readErrorMessage, request, requestWithoutBody } from "./client";

export type ConversationCategory = "brainstorm" | "character" | "worldbuilding" | "plot" | "general";

export type Conversation = {
  localId: string;
  projectId: string;
  stageId?: string | null;
  category: ConversationCategory;
  title: string;
  messageCount: number;
  lastMessageAt: string | null;
  createdAt: string;
  updatedAt: string;
  deletedAt: string | null;
};

export type ConversationInput = { title: string; category: ConversationCategory };

export type ConversationMessage = {
  localId: string;
  projectId: string;
  conversationId: string;
  role: "user" | "assistant" | "system";
  content: string;
  status: "completed" | "failed" | "cancelled";
  generationRunId: string | null;
  tokenUsage: { inputTokens?: number; outputTokens?: number } | null;
  modelConfigId: string | null;
  createdAt: string;
  updatedAt: string;
  deletedAt: string | null;
};

export type GenerationJobStatus =
  | "queued"
  | "preparing_context"
  | "requesting_model"
  | "streaming"
  | "validating"
  | "saving"
  | "completed"
  | "failed"
  | "cancelled"
  | "interrupted";

export type GenerationJob = {
  localId: string;
  projectId: string;
  conversationId: string | null;
  sourceMessageId: string | null;
  taskType: string;
  status: GenerationJobStatus;
  cancelRequested: boolean;
  latestRunId: string | null;
  providerType: string | null;
  model: string | null;
  inputTokens: number | null;
  outputTokens: number | null;
  errorCode: string | null;
  errorSummary: string | null;
  startedAt: string | null;
  finishedAt: string | null;
  createdAt: string;
  updatedAt: string;
};

export type GenerationEvent = {
  eventId: string;
  jobId: string;
  type: string;
  timestamp: string;
  sequence: number;
  payload: Record<string, unknown>;
};

export function listConversations(projectId: string): Promise<Conversation[]> {
  return request(`/api/v1/projects/${projectId}/conversations`);
}

export function createConversation(projectId: string, payload: ConversationInput): Promise<Conversation> {
  return request(`/api/v1/projects/${projectId}/conversations`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listStageConversations(stageId: string): Promise<Conversation[]> {
  return request(`/api/v1/stages/${stageId}/conversations`);
}

export function createStageConversation(stageId: string, payload: ConversationInput): Promise<Conversation> {
  return request(`/api/v1/stages/${stageId}/conversations`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateConversation(localId: string, payload: Partial<ConversationInput>): Promise<Conversation> {
  return request(`/api/v1/conversations/${localId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function archiveConversation(localId: string): Promise<void> {
  await requestWithoutBody(`/api/v1/conversations/${localId}`, { method: "DELETE" });
}

export function listConversationMessages(conversationId: string): Promise<ConversationMessage[]> {
  return request(`/api/v1/conversations/${conversationId}/messages?limit=200`);
}

export function updateConversationMessage(
  conversationId: string,
  messageId: string,
  content: string,
): Promise<ConversationMessage> {
  return request(`/api/v1/conversations/${conversationId}/messages/${messageId}`, {
    method: "PATCH",
    body: JSON.stringify({ content }),
  });
}

export async function archiveConversationMessage(conversationId: string, messageId: string): Promise<void> {
  await requestWithoutBody(`/api/v1/conversations/${conversationId}/messages/${messageId}`, { method: "DELETE" });
}

export function listGenerationJobs(conversationId: string): Promise<GenerationJob[]> {
  return request(`/api/v1/conversations/${conversationId}/generation-jobs?limit=50`);
}

export async function cancelGenerationJob(jobId: string): Promise<void> {
  await request(`/api/v1/generation-jobs/${jobId}/cancel`, { method: "POST" });
}

export function streamConversationReply(
  conversationId: string,
  content: string,
  signal?: AbortSignal,
): AsyncGenerator<GenerationEvent> {
  return streamEvents(
    `/api/v1/conversations/${conversationId}/reply`,
    { method: "POST", body: JSON.stringify({ content }) },
    signal,
  );
}

export function retryGenerationJob(jobId: string, signal?: AbortSignal): AsyncGenerator<GenerationEvent> {
  return streamEvents(`/api/v1/generation-jobs/${jobId}/retry`, { method: "POST" }, signal);
}

async function* streamEvents(path: string, init: RequestInit, signal?: AbortSignal): AsyncGenerator<GenerationEvent> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}${path}`, {
    ...init,
    signal,
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${runtime.authToken}`,
    },
  });
  if (!response.ok) throw new Error(await readErrorMessage(response));
  if (!response.body) throw new Error("模型服务没有返回可读取的流。");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const data = block
          .split(/\r?\n/)
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n");
        if (data) yield JSON.parse(data) as GenerationEvent;
      }
      if (done) return;
    }
  } finally {
    reader.releaseLock();
  }
}
