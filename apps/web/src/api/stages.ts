import { request, requestWithoutBody } from "./client";

export type StageStatus = "draft" | "active" | "completed" | "archived";

export type Stage = {
  localId: string;
  projectId: string;
  stageNumber: number;
  name: string;
  summary: string;
  coreTask: string;
  expectedChapterCount: number;
  transitionFrom: string;
  transitionTo: string;
  status: StageStatus;
  conversationCount: number;
  backgroundCount: number;
  planningReady: boolean;
  plannedChapterCount: number;
  draftedChapterCount: number;
  createdAt: string;
  updatedAt: string;
};

export type StageInput = Pick<
  Stage,
  "name" | "summary" | "coreTask" | "expectedChapterCount" | "transitionFrom" | "transitionTo" | "status"
> & { stageNumber?: number };

export const listStages = (projectId: string) => request<Stage[]>(`/api/v1/projects/${projectId}/stages`);
export const getStage = (stageId: string) => request<Stage>(`/api/v1/stages/${stageId}`);
export const createStage = (projectId: string, payload: StageInput) =>
  request<Stage>(`/api/v1/projects/${projectId}/stages`, { method: "POST", body: JSON.stringify(payload) });
export const updateStage = (stageId: string, payload: Partial<StageInput>) =>
  request<Stage>(`/api/v1/stages/${stageId}`, { method: "PATCH", body: JSON.stringify(payload) });
export const archiveStage = (stageId: string) => requestWithoutBody(`/api/v1/stages/${stageId}`, { method: "DELETE" });

export type StageBackgroundCategory = "worldview" | "rule" | "foreshadowing" | "character" | "style" | "note";
export type StageBackground = {
  localId: string;
  projectId: string;
  stageId: string;
  name: string;
  category: StageBackgroundCategory;
  summary: string;
  content: string;
  status: "draft" | "approved" | "archived";
  importance: number;
  sourceType: string;
  sourceId: string | null;
  createdAt: string;
  updatedAt: string;
};

export type StageBackgroundInput = Omit<
  StageBackground,
  "localId" | "projectId" | "stageId" | "sourceType" | "sourceId" | "createdAt" | "updatedAt"
>;

export const listStageBackgrounds = (stageId: string) =>
  request<StageBackground[]>(`/api/v1/stages/${stageId}/background-items`);
export const createStageBackground = (stageId: string, payload: StageBackgroundInput) =>
  request<StageBackground>(`/api/v1/stages/${stageId}/background-items`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateStageBackground = (id: string, payload: StageBackgroundInput) =>
  request<StageBackground>(`/api/v1/stage-background-items/${id}`, { method: "PUT", body: JSON.stringify(payload) });
export const archiveStageBackground = (id: string) =>
  requestWithoutBody(`/api/v1/stage-background-items/${id}`, { method: "DELETE" });

export type StagePlanning = {
  localId: string;
  projectId: string;
  stageId: string;
  stageGoal: string;
  startState: string;
  endState: string;
  coreConflict: string;
  mainLine: string;
  mainCharacters: string;
  keyEvents: string;
  worldProgression: string;
  foreshadowingPlan: string;
  emotionCurve: string;
  styleGuide: string;
  endingHook: string;
  chapterCount: number;
  notes: string;
  userInstruction: string;
  status: "draft" | "approved" | "completed" | "archived";
  updatedAt: string;
};

export type StagePlanningInput = Omit<StagePlanning, "localId" | "projectId" | "stageId" | "updatedAt">;
export const getStagePlanning = (stageId: string) =>
  request<StagePlanning | null>(`/api/v1/stages/${stageId}/planning`);
export const saveStagePlanning = (stageId: string, payload: StagePlanningInput) =>
  request<StagePlanning>(`/api/v1/stages/${stageId}/planning`, { method: "PUT", body: JSON.stringify(payload) });
export const generateStagePlanning = (stageId: string, instruction: string) =>
  request<StagePlanning>(`/api/v1/stages/${stageId}/planning/generate`, {
    method: "POST",
    body: JSON.stringify({ instruction }),
  });
