import type { ModelConfig, Project } from "../api/client";

export function makeModelConfig(overrides: Partial<ModelConfig> = {}): ModelConfig {
  return {
    localId: "model-1",
    name: "本地测试模型",
    providerType: "mock",
    baseUrl: "mock://local",
    apiKeyConfigured: false,
    apiKeyMasked: "",
    model: "mock-model",
    temperature: 0.7,
    capabilities: {
      streaming: true,
      structuredOutput: true,
      usageReporting: true,
      contextWindowTokens: 32768,
      maxOutputTokens: 8192,
      source: "mock",
    },
    lastTestStatus: "success",
    lastTestedAt: "2026-07-10T02:00:00+00:00",
    lastTestErrorCode: null,
    isOfficial: false,
    isDefault: true,
    updatedAt: "2026-07-10T02:00:00+00:00",
    ...overrides,
  };
}

export function makeProject(overrides: Partial<Project> = {}): Project {
  return {
    localId: "project-1",
    defaultModelConfigId: null,
    title: "长夜邮差",
    genre: "悬疑",
    tags: ["群像"],
    narrativePerspective: "第三人称有限视角",
    pace: "慢热",
    targetLength: "30 万字",
    summary: "一封无法投递的信，连接起失踪十年的旧案。",
    currentStage: "project_created",
    backgroundItemCount: 0,
    characterCount: 0,
    worldBuildingItemCount: 0,
    foreshadowingCount: 0,
    plannedChapterCount: 0,
    draftedChapterCount: 0,
    completedChapterCount: 0,
    progress: {
      projectCreated: true,
      modelConfigured: false,
      modelReady: false,
      conversationStarted: false,
      projectPlanEstablished: false,
      chapterPlanned: false,
      draftGenerated: false,
      chapterApproved: false,
      completedSteps: 1,
      totalSteps: 7,
    },
    createdAt: "2026-07-10T01:00:00+00:00",
    updatedAt: "2026-07-10T02:00:00+00:00",
    deletedAt: null,
    ...overrides,
  };
}
