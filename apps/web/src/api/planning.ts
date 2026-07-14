import { request } from "./client";

export type ChapterPlanStatus = "draft" | "approved" | "writing" | "completed";

export type ChapterPlan = {
  localId: string;
  projectId: string;
  stagePlanId: string | null;
  chapterNumber: number;
  title: string;
  chapterGoal: string;
  conflict: string;
  characters: string;
  keyEvents: string;
  revealedInfo: string;
  foreshadowingPlan: string;
  endingHook: string;
  notes: string;
  status: ChapterPlanStatus;
  sourceType: string;
  contextSnapshotId: string | null;
  generationRunId: string | null;
};

export type ChapterPlanInput = Omit<
  ChapterPlan,
  "localId" | "projectId" | "sourceType" | "contextSnapshotId" | "generationRunId"
>;

export const listChapterPlans = (projectId: string, stagePlanId?: string) =>
  request<ChapterPlan[]>(
    `/api/v1/projects/${projectId}/chapter-plans${stagePlanId ? `?stagePlanId=${encodeURIComponent(stagePlanId)}` : ""}`,
  );
export const createChapterPlan = (projectId: string, payload: ChapterPlanInput) =>
  request<ChapterPlan>(`/api/v1/projects/${projectId}/chapter-plans`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateChapterPlan = (id: string, payload: ChapterPlanInput) =>
  request<ChapterPlan>(`/api/v1/projects/chapter-plans/${id}`, { method: "PUT", body: JSON.stringify(payload) });
export const reorderChapterPlans = (projectId: string, orderedChapterPlanIds: string[], startChapterNumber: number) =>
  request<ChapterPlan[]>(`/api/v1/projects/${projectId}/chapter-plans/reorder`, {
    method: "POST",
    body: JSON.stringify({ orderedChapterPlanIds, startChapterNumber }),
  });
export const generateChapterPlans = (
  projectId: string,
  payload: { stagePlanId: string; chapterCount: number; startChapterNumber: number; instruction: string },
) =>
  request<ChapterPlan[]>(`/api/v1/projects/${projectId}/chapter-plans/generate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
