import { getRuntimeConfig, readErrorMessage, request } from "./client";
import type { GenerationEvent } from "./conversations";

export type ChapterBatchItem = {
  localId: string;
  chapterId: string;
  chapterNumber: number;
  chapterTitle: string;
  position: number;
  status: "pending" | "running" | "completed" | "failed" | "skipped" | "cancelled";
  generationJobId: string | null;
  revisionId: string | null;
  errorSummary: string | null;
};

export type ChapterBatch = {
  localId: string;
  projectId: string;
  status: "queued" | "running" | "paused" | "completed" | "cancelled";
  instruction: string;
  selectedSkillIds: string[];
  currentItemId: string | null;
  cancelRequested: boolean;
  completedCount: number;
  skippedCount: number;
  totalCount: number;
  errorSummary: string | null;
  items: ChapterBatchItem[];
};

export const listChapterBatches = (projectId: string) =>
  request<ChapterBatch[]>(`/api/v1/projects/${projectId}/chapter-batches`);
export const getChapterBatch = (batchId: string) => request<ChapterBatch>(`/api/v1/chapter-batches/${batchId}`);
export const createChapterBatch = (
  projectId: string,
  payload: { chapterIds: string[]; instruction: string; selectedSkillIds: string[] },
) =>
  request<ChapterBatch>(`/api/v1/projects/${projectId}/chapter-batches`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const cancelChapterBatch = (batchId: string) =>
  request<ChapterBatch>(`/api/v1/chapter-batches/${batchId}/cancel`, { method: "POST" });

export const streamChapterBatch = (batchId: string, action: "run" | "retry" | "skip", signal: AbortSignal) =>
  streamBatchEvents(`/api/v1/chapter-batches/${batchId}/${action}`, signal);

async function* streamBatchEvents(path: string, signal: AbortSignal): AsyncGenerator<GenerationEvent> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}${path}`, {
    method: "POST",
    signal,
    headers: { Accept: "text/event-stream", Authorization: `Bearer ${runtime.authToken}` },
  });
  if (!response.ok) throw new Error(await readErrorMessage(response));
  if (!response.body) throw new Error("连续生成任务没有返回可读取的事件流。");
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
