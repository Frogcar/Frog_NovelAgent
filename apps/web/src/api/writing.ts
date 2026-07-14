import { getRuntimeConfig, readErrorMessage, request } from "./client";
import type { GenerationEvent } from "./conversations";

export type ChapterRevision = {
  localId: string;
  chapterId: string;
  revisionNumber: number;
  content: string;
  summary: string;
  origin: "generated" | "manual" | "restored";
  generationRunId: string | null;
  parentRevisionId: string | null;
  wordCount: number;
  createdAt: string;
  updatedAt: string;
  usedSkills: Array<{ localId: string; name: string; category: string; contentHash: string; estimatedTokens: number }>;
};

export type Chapter = {
  localId: string;
  projectId: string;
  chapterPlanId: string | null;
  chapterNumber: number;
  title: string;
  status: "planned" | "generating" | "draft" | "reviewing" | "approved";
  currentRevisionId: string | null;
  approvedRevisionId: string | null;
  currentRevision: ChapterRevision | null;
};

export type MemoryCandidate = {
  localId: string;
  kind: "chapter_summary" | "timeline_event" | "character_state";
  title: string;
  content: string;
  status: "pending" | "accepted" | "rejected";
};

export const listChapters = (projectId: string, stageId?: string) =>
  request<Chapter[]>(
    `/api/v1/projects/${projectId}/chapters${stageId ? `?stageId=${encodeURIComponent(stageId)}` : ""}`,
  );
export const listRevisions = (chapterId: string) =>
  request<ChapterRevision[]>(`/api/v1/chapters/${chapterId}/revisions`);
export const saveChapterDraft = (chapterId: string, content: string, summary = "") =>
  request<ChapterRevision>(`/api/v1/chapters/${chapterId}/draft`, {
    method: "PUT",
    body: JSON.stringify({ content, summary }),
  });
export const restoreChapterRevision = (chapterId: string, revisionId: string) =>
  request<ChapterRevision>(`/api/v1/chapters/${chapterId}/revisions/${revisionId}/restore`, { method: "POST" });
export const approveChapter = (chapterId: string) =>
  request<Chapter>(`/api/v1/chapters/${chapterId}/approve`, { method: "POST" });
export const listMemoryCandidates = (chapterId: string) =>
  request<MemoryCandidate[]>(`/api/v1/chapters/${chapterId}/memory-candidates`);
export const reviewMemoryCandidate = (candidateId: string, accept: boolean) =>
  request<MemoryCandidate>(`/api/v1/chapter-memory-candidates/${candidateId}/${accept ? "accept" : "reject"}`, {
    method: "POST",
  });
export const cancelChapterGeneration = (jobId: string) =>
  request(`/api/v1/chapter-generation-jobs/${jobId}/cancel`, { method: "POST" });

export async function* streamChapterGeneration(
  chapterId: string,
  instruction: string,
  selectedSkillIds: string[],
  signal: AbortSignal,
): AsyncGenerator<GenerationEvent> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}/api/v1/chapters/${chapterId}/generate`, {
    method: "POST",
    body: JSON.stringify({ instruction, selectedSkillIds }),
    signal,
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${runtime.authToken}`,
    },
  });
  if (!response.ok) throw new Error(await readErrorMessage(response));
  if (!response.body) throw new Error("模型服务没有返回可读取的章节生成流。");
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
