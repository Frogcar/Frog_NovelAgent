import { request } from "./client";

export type ExtractionType = "project_planning" | "settings" | "characters" | "stage_background" | "project_workspace";
export type ExtractedItemStatus = "pending" | "accepted" | "rejected";
export type ExtractedTargetType = "project_plan" | "background_item" | "character" | "story_thread" | "stage";

export type ExtractedItem = {
  localId: string;
  projectId: string;
  stageId?: string | null;
  sourceType: string;
  sourceId: string | null;
  targetType: ExtractedTargetType;
  title: string;
  category: string;
  summary: string;
  content: string;
  structuredPayload: Record<string, string>;
  status: ExtractedItemStatus;
  acceptedTargetId: string | null;
  reviewedAt: string | null;
  sourceConversationIds: string[];
  sourceMessageIds: string[];
  createdAt: string;
  updatedAt: string;
};

export type ProjectPlanning = Record<
  | "localId"
  | "projectId"
  | "oneSentenceSummary"
  | "sellingPoints"
  | "mainConflict"
  | "protagonistGoal"
  | "antagonistOrObstacle"
  | "tone"
  | "targetReaders"
  | "narrativePerspective"
  | "paceNotes"
  | "endingDirection"
  | "extraNotes"
  | "sourceType"
  | "updatedAt",
  string
> & { sourceId: string | null };

export function listExtractedItems(projectId: string): Promise<ExtractedItem[]> {
  return request(`/api/v1/projects/${projectId}/extracted-items`);
}

export function createExtraction(projectId: string, extractionType: ExtractionType, conversationIds: string[]) {
  return request<ExtractedItem[]>(`/api/v1/projects/${projectId}/extractions`, {
    method: "POST",
    body: JSON.stringify({ extractionType, conversationIds }),
  });
}

export function updateExtractedItem(
  itemId: string,
  changes: Partial<Pick<ExtractedItem, "title" | "category" | "summary" | "content">>,
) {
  return request<ExtractedItem>(`/api/v1/extracted-items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify(changes),
  });
}

export function rejectExtractedItem(itemId: string) {
  return request<ExtractedItem>(`/api/v1/extracted-items/${itemId}/reject`, { method: "POST" });
}

export function acceptExtractedItems(projectId: string, extractedItemIds: string[]) {
  return request<ExtractedItem[]>(`/api/v1/projects/${projectId}/extracted-items/accept`, {
    method: "POST",
    body: JSON.stringify({ extractedItemIds }),
  });
}

export function getProjectPlanning(projectId: string): Promise<ProjectPlanning | null> {
  return request(`/api/v1/projects/${projectId}/project-planning`);
}

export function listStageExtractedItems(stageId: string): Promise<ExtractedItem[]> {
  return request(`/api/v1/stages/${stageId}/extracted-items`);
}

export function createStageExtraction(stageId: string, conversationIds: string[]) {
  return request<ExtractedItem[]>(`/api/v1/stages/${stageId}/extractions`, {
    method: "POST",
    body: JSON.stringify({ extractionType: "stage_background", conversationIds }),
  });
}

export function acceptStageExtractedItems(stageId: string, extractedItemIds: string[]) {
  return request<ExtractedItem[]>(`/api/v1/stages/${stageId}/extracted-items/accept`, {
    method: "POST",
    body: JSON.stringify({ extractedItemIds }),
  });
}
