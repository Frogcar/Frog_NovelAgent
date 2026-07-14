import { request, requestWithoutBody } from "./client";

export type FormalStatus = "draft" | "approved" | "archived";
export type Planning = Record<string, string | null> & { localId: string; projectId: string; updatedAt: string };
export type CanonEntry = {
  localId: string;
  name: string;
  category: string;
  summary: string;
  content: string;
  status: FormalStatus;
  importance: number;
};
export type Character = {
  localId: string;
  name: string;
  aliases: string[];
  roleType: string;
  summary: string;
  coreGoal: string;
  conflict: string;
  growthArc: string;
  secretOrTwist: string;
  extraNotes: string;
  status: FormalStatus;
  importance: number;
};
export type Relationship = {
  localId: string;
  fromCharacterId: string;
  toCharacterId: string;
  relationshipType: string;
  description: string;
  status: FormalStatus;
};
export type StoryThread = {
  localId: string;
  type: "main" | "subplot" | "foreshadowing" | "promise";
  title: string;
  description: string;
  status: "planned" | "active" | "resolved" | "abandoned";
  importance: number;
};
export type ContextPreview = {
  snapshotId: string;
  inputBudget: number;
  estimatedTokens: number;
  wasTruncated: boolean;
  sections: Array<{ kind: string; title: string; content: string; reason: string; estimatedTokens: number }>;
  omitted: Array<{ title: string; reason: string }>;
};

export const getPlanning = (projectId: string) => request<Planning | null>(`/api/v1/projects/${projectId}/planning`);
export const savePlanning = (projectId: string, payload: Record<string, string>) =>
  request<Planning>(`/api/v1/projects/${projectId}/planning`, { method: "PUT", body: JSON.stringify(payload) });
export const listCanon = (projectId: string) => request<CanonEntry[]>(`/api/v1/projects/${projectId}/canon-entries`);
export const createCanon = (projectId: string, payload: Omit<CanonEntry, "localId">) =>
  request<CanonEntry>(`/api/v1/projects/${projectId}/canon-entries`, { method: "POST", body: JSON.stringify(payload) });
export const updateCanon = (id: string, payload: Omit<CanonEntry, "localId">) =>
  request<CanonEntry>(`/api/v1/projects/canon-entries/${id}`, { method: "PUT", body: JSON.stringify(payload) });
export const deleteCanon = (id: string) =>
  requestWithoutBody(`/api/v1/projects/canon-entries/${id}`, { method: "DELETE" });
export const listCharacters = (projectId: string) => request<Character[]>(`/api/v1/projects/${projectId}/characters`);
export const createCharacter = (projectId: string, payload: Omit<Character, "localId">) =>
  request<Character>(`/api/v1/projects/${projectId}/characters`, { method: "POST", body: JSON.stringify(payload) });
export const updateCharacter = (id: string, payload: Omit<Character, "localId">) =>
  request<Character>(`/api/v1/projects/characters/${id}`, { method: "PUT", body: JSON.stringify(payload) });
export const deleteCharacter = (id: string) =>
  requestWithoutBody(`/api/v1/projects/characters/${id}`, { method: "DELETE" });
export const listRelationships = (projectId: string) =>
  request<Relationship[]>(`/api/v1/projects/${projectId}/relationships`);
export const createRelationship = (projectId: string, payload: Omit<Relationship, "localId">) =>
  request<Relationship>(`/api/v1/projects/${projectId}/relationships`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateRelationship = (id: string, payload: Omit<Relationship, "localId">) =>
  request<Relationship>(`/api/v1/projects/relationships/${id}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
export const deleteRelationship = (id: string) =>
  requestWithoutBody(`/api/v1/projects/relationships/${id}`, { method: "DELETE" });
export const listThreads = (projectId: string) => request<StoryThread[]>(`/api/v1/projects/${projectId}/story-threads`);
export const createThread = (projectId: string, payload: Omit<StoryThread, "localId">) =>
  request<StoryThread>(`/api/v1/projects/${projectId}/story-threads`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const updateThread = (id: string, payload: Omit<StoryThread, "localId">) =>
  request<StoryThread>(`/api/v1/projects/story-threads/${id}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
export const deleteThread = (id: string) =>
  requestWithoutBody(`/api/v1/projects/story-threads/${id}`, { method: "DELETE" });
export const previewContext = (projectId: string) =>
  request<ContextPreview>(`/api/v1/projects/${projectId}/context-preview`, {
    method: "POST",
    body: JSON.stringify({}),
  });
