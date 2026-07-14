export type HealthStatus = {
  status: string;
  service: string;
  apiVersion: string;
  instanceId: string;
  time: string;
};

export type Project = {
  localId: string;
  defaultModelConfigId: string | null;
  title: string;
  genre: string;
  tags: string[];
  narrativePerspective: string;
  pace: string;
  targetLength: string;
  summary: string;
  currentStage: string;
  backgroundItemCount: number;
  characterCount: number;
  worldBuildingItemCount: number;
  foreshadowingCount: number;
  plannedChapterCount: number;
  draftedChapterCount: number;
  completedChapterCount: number;
  stageCount?: number;
  progress: ProjectProgress;
  updatedAt: string;
  createdAt: string;
  deletedAt: string | null;
};

export type ProjectProgress = {
  projectCreated: boolean;
  modelConfigured: boolean;
  modelReady: boolean;
  conversationStarted: boolean;
  projectPlanEstablished: boolean;
  stageCreated?: boolean;
  stagePlanningReady?: boolean;
  chapterPlanned: boolean;
  draftGenerated: boolean;
  chapterApproved: boolean;
  completedSteps: number;
  totalSteps: number;
};

export type ProjectInput = {
  title: string;
  genre: string;
  tags: string[];
  narrativePerspective: string;
  pace: string;
  targetLength: string;
  summary: string;
  defaultModelConfigId: string | null;
};

export type ProjectListOptions = {
  query?: string;
  status?: "active" | "archived" | "all";
  sortBy?: "updatedAt" | "createdAt" | "title";
  sortOrder?: "asc" | "desc";
};

export type ModelConfig = {
  localId: string;
  name: string;
  providerType: string;
  baseUrl: string;
  apiKeyConfigured: boolean;
  apiKeyMasked: string;
  model: string;
  temperature: number;
  capabilities: ProviderCapabilities;
  lastTestStatus: "untested" | "success" | "failed";
  lastTestedAt: string | null;
  lastTestErrorCode: ProviderErrorCode | null;
  isOfficial: boolean;
  isDefault: boolean;
  updatedAt: string;
};

export type ModelConfigInput = {
  name: string;
  baseUrl: string;
  apiKey?: string;
  model: string;
  temperature: number;
  isDefault: boolean;
};

export type ProviderCapabilities = {
  streaming: boolean;
  structuredOutput: boolean;
  usageReporting: boolean;
  contextWindowTokens: number | null;
  maxOutputTokens: number | null;
  source: string;
};

export type ProviderErrorCode =
  | "invalid_credentials"
  | "invalid_base_url"
  | "model_not_found"
  | "capability_unsupported"
  | "rate_limited"
  | "context_too_large"
  | "provider_timeout"
  | "provider_unavailable"
  | "invalid_provider_response"
  | "cancelled"
  | "unknown_provider_error";

export type ModelConnectionTest = {
  success: boolean;
  testedAt: string;
  providerType: string;
  model: string;
  modelInfo: { modelId: string; displayName: string; ownedBy: string | null } | null;
  capabilities: ProviderCapabilities;
  errorCode: ProviderErrorCode | null;
  message: string;
  retryable: boolean;
};

let runtimeConfigPromise: Promise<NovelRuntimeConfig> | null = null;

export async function getHealthStatus(): Promise<HealthStatus> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}/health`);

  if (!response.ok) {
    throw new Error(`后端健康检查失败：HTTP ${response.status}`);
  }

  return response.json() as Promise<HealthStatus>;
}

export async function listProjects(options: ProjectListOptions = {}): Promise<Project[]> {
  const searchParams = new URLSearchParams();
  if (options.query) searchParams.set("query", options.query);
  if (options.status) searchParams.set("status", options.status);
  if (options.sortBy) searchParams.set("sortBy", options.sortBy);
  if (options.sortOrder) searchParams.set("sortOrder", options.sortOrder);
  const query = searchParams.toString();
  return request<Project[]>(`/api/v1/projects${query ? `?${query}` : ""}`);
}

export async function createProject(payload: ProjectInput): Promise<Project> {
  return request<Project>("/api/v1/projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateProject(localId: string, payload: Partial<ProjectInput>): Promise<Project> {
  return request<Project>(`/api/v1/projects/${localId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function archiveProject(localId: string): Promise<void> {
  await requestWithoutBody(`/api/v1/projects/${localId}`, {
    method: "DELETE",
  });
}

export async function restoreProject(localId: string): Promise<Project> {
  return request<Project>(`/api/v1/projects/${localId}/restore`, {
    method: "POST",
  });
}

export async function listModelConfigs(): Promise<ModelConfig[]> {
  return request<ModelConfig[]>("/api/v1/model-configs");
}

export async function createModelConfig(payload: ModelConfigInput): Promise<ModelConfig> {
  return request<ModelConfig>("/api/v1/model-configs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateModelConfig(localId: string, payload: Partial<ModelConfigInput>): Promise<ModelConfig> {
  return request<ModelConfig>(`/api/v1/model-configs/${localId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function testModelConfig(localId: string): Promise<ModelConnectionTest> {
  return request<ModelConnectionTest>(`/api/v1/model-configs/${localId}/test`, { method: "POST" });
}

export async function archiveModelConfig(localId: string): Promise<void> {
  await requestWithoutBody(`/api/v1/model-configs/${localId}`, { method: "DELETE" });
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${runtime.authToken}`,
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export async function requestWithoutBody(path: string, init?: RequestInit): Promise<void> {
  const runtime = await getRuntimeConfig();
  const response = await fetch(`${runtime.apiBaseUrl}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${runtime.authToken}`,
      ...init?.headers,
    },
  });

  if (!response.ok) {
    const message = await readErrorMessage(response);
    throw new Error(message);
  }
}

export async function readErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string; message?: string };
    return payload.message ?? payload.detail ?? `请求失败：HTTP ${response.status}`;
  } catch {
    return `请求失败：HTTP ${response.status}`;
  }
}

export function resetRuntimeConfig() {
  runtimeConfigPromise = null;
}

export async function getRuntimeConfig(): Promise<NovelRuntimeConfig> {
  if (!runtimeConfigPromise) {
    runtimeConfigPromise = window.novelRuntime
      ? window.novelRuntime.getConfig()
      : Promise.resolve({
          apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8765",
          apiVersion: "v1",
          authToken: import.meta.env.VITE_API_TOKEN ?? (import.meta.env.DEV ? "novel-agent-dev-token" : ""),
          instanceId: "browser-development",
        });
  }
  return runtimeConfigPromise;
}
