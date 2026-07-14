import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Skill } from "../api/skills";
import type { Stage } from "../api/stages";
import { makeProject } from "../test/fixtures";
import { ProjectDashboardPage } from "./ProjectDashboardPage";

const apiMocks = vi.hoisted(() => ({
  createStage: vi.fn(),
  getPlanning: vi.fn(),
  listCanon: vi.fn(),
  listCharacters: vi.fn(),
  listProjectSkills: vi.fn(),
  listSkills: vi.fn(),
  listStages: vi.fn(),
  listThreads: vi.fn(),
  replaceProjectSkills: vi.fn(),
  updateStage: vi.fn(),
}));

vi.mock("../api/memory", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/memory")>()),
  getPlanning: apiMocks.getPlanning,
  listCanon: apiMocks.listCanon,
  listCharacters: apiMocks.listCharacters,
  listThreads: apiMocks.listThreads,
}));

vi.mock("../api/skills", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/skills")>()),
  listProjectSkills: apiMocks.listProjectSkills,
  listSkills: apiMocks.listSkills,
  replaceProjectSkills: apiMocks.replaceProjectSkills,
}));

vi.mock("../api/stages", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/stages")>()),
  createStage: apiMocks.createStage,
  listStages: apiMocks.listStages,
  updateStage: apiMocks.updateStage,
}));

const skill: Skill = {
  localId: "skill-1",
  name: "悬疑节奏",
  category: "writing",
  description: "控制线索披露节奏",
  content: "测试内容",
  enabled: true,
  fileName: "mystery.md",
  contentHash: "hash",
  sizeBytes: 100,
  estimatedTokens: 30,
  sourceType: "imported",
  securityWarnings: [],
  importedAt: "2026-07-13T08:00:00+00:00",
  createdAt: "2026-07-13T08:00:00+00:00",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

const stage: Stage = {
  localId: "stage-1",
  projectId: "project-1",
  stageNumber: 1,
  name: "上部·离开故乡",
  summary: "主角离开熟悉环境。",
  coreTask: "建立主要矛盾",
  expectedChapterCount: 8,
  transitionFrom: "平静生活",
  transitionTo: "进入险境",
  status: "draft",
  conversationCount: 0,
  backgroundCount: 0,
  planningReady: false,
  plannedChapterCount: 0,
  draftedChapterCount: 0,
  createdAt: "2026-07-13T08:00:00+00:00",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

describe("ProjectDashboardPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.listStages.mockResolvedValue([stage]);
    apiMocks.listSkills.mockResolvedValue([skill]);
    apiMocks.listProjectSkills.mockResolvedValue([]);
    apiMocks.getPlanning.mockResolvedValue(null);
    apiMocks.listThreads.mockResolvedValue([]);
    apiMocks.listCharacters.mockResolvedValue([]);
    apiMocks.listCanon.mockResolvedValue([]);
    apiMocks.replaceProjectSkills.mockResolvedValue([skill]);
    apiMocks.createStage.mockResolvedValue({ ...stage, localId: "stage-2", stageNumber: 2 });
  });

  it("loads the project console and persists project-level Skill selection", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(await screen.findByRole("heading", { name: "长夜邮差" })).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "悬疑节奏" }));

    await waitFor(() => expect(apiMocks.replaceProjectSkills).toHaveBeenCalledWith("project-1", ["skill-1"]));
    expect(screen.getByText("已启用 1 个")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "返回项目列表" })).toHaveClass("console-back");
    expect(screen.queryByText("创作控制台")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "编辑" })).toHaveClass("stage-edit-action");
  });

  it("creates a stage from the project console", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole("button", { name: "添加阶段" }));
    await user.type(screen.getByLabelText("阶段名称"), "中部·深入旧案");
    await user.click(screen.getByRole("button", { name: "创建阶段" }));

    await waitFor(() =>
      expect(apiMocks.createStage).toHaveBeenCalledWith(
        "project-1",
        expect.objectContaining({ name: "中部·深入旧案" }),
      ),
    );
  });
});

function renderPage() {
  return render(
    <ProjectDashboardPage
      onBackToProjects={vi.fn()}
      onOpenConversation={vi.fn()}
      onOpenProjectPlanning={vi.fn()}
      onOpenStage={vi.fn()}
      project={makeProject()}
    />,
  );
}
