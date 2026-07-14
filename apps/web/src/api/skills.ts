import { request, requestWithoutBody } from "./client";

export type Skill = {
  localId: string;
  name: string;
  category: string;
  description: string;
  content: string;
  enabled: boolean;
  fileName: string;
  contentHash: string;
  sizeBytes: number;
  estimatedTokens: number;
  sourceType: string;
  securityWarnings: string[];
  importedAt: string | null;
  createdAt: string;
  updatedAt: string;
};

export const listSkills = (enabledOnly = false) =>
  request<Skill[]>(`/api/v1/skills${enabledOnly ? "?enabledOnly=true" : ""}`);

export const importSkill = (payload: { fileName: string; content: string; category: string; description: string }) =>
  request<Skill>("/api/v1/skills/import", { method: "POST", body: JSON.stringify(payload) });

export const updateSkill = (skillId: string, payload: Partial<Pick<Skill, "enabled" | "category" | "description">>) =>
  request<Skill>(`/api/v1/skills/${skillId}`, { method: "PATCH", body: JSON.stringify(payload) });

export const archiveSkill = (skillId: string) => requestWithoutBody(`/api/v1/skills/${skillId}`, { method: "DELETE" });

export const listProjectSkills = (projectId: string) => request<Skill[]>(`/api/v1/projects/${projectId}/skills`);

export const replaceProjectSkills = (projectId: string, skillIds: string[]) =>
  request<Skill[]>(`/api/v1/projects/${projectId}/skills`, {
    method: "PUT",
    body: JSON.stringify({ skillIds }),
  });
