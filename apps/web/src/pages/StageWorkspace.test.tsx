import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Stage, StageBackground, StagePlanning } from "../api/stages";
import { StageLayout } from "../features/stages/StageLayout";
import { makeModelConfig, makeProject } from "../test/fixtures";
import { StageBackgroundPage } from "./StageBackgroundPage";
import { StageConversationPage } from "./StageConversationPage";
import { StagePlanningPage } from "./StagePlanningPage";

const apiMocks = vi.hoisted(() => ({
  archiveStageBackground: vi.fn(),
  createStageBackground: vi.fn(),
  generateStagePlanning: vi.fn(),
  getStagePlanning: vi.fn(),
  listConversations: vi.fn(),
  listStageBackgrounds: vi.fn(),
  listStageConversations: vi.fn(),
  saveStagePlanning: vi.fn(),
}));

vi.mock("../api/stages", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/stages")>()),
  archiveStageBackground: apiMocks.archiveStageBackground,
  createStageBackground: apiMocks.createStageBackground,
  generateStagePlanning: apiMocks.generateStagePlanning,
  getStagePlanning: apiMocks.getStagePlanning,
  listStageBackgrounds: apiMocks.listStageBackgrounds,
  saveStagePlanning: apiMocks.saveStagePlanning,
}));

vi.mock("../api/conversations", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/conversations")>()),
  listConversations: apiMocks.listConversations,
  listStageConversations: apiMocks.listStageConversations,
}));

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
  status: "active",
  conversationCount: 0,
  backgroundCount: 0,
  planningReady: false,
  plannedChapterCount: 0,
  draftedChapterCount: 0,
  createdAt: "2026-07-13T08:00:00+00:00",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

const background: StageBackground = {
  localId: "background-1",
  projectId: "project-1",
  stageId: "stage-1",
  name: "旧邮局夜间规则",
  category: "rule",
  summary: "",
  content: "午夜后不能打开第三个信箱。",
  status: "approved",
  importance: 50,
  sourceType: "manual",
  sourceId: null,
  createdAt: "2026-07-13T08:00:00+00:00",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

const planning: StagePlanning = {
  localId: "planning-1",
  projectId: "project-1",
  stageId: "stage-1",
  stageGoal: "主角决定调查父亲旧案",
  startState: "主角仍在逃避",
  endState: "主角主动追查",
  coreConflict: "真相与安全冲突",
  mainLine: "发现旧邮局线索",
  mainCharacters: "主角与老邮差",
  keyEvents: "进入旧邮局",
  worldProgression: "确认梦境规则",
  foreshadowingPlan: "留下空信封",
  emotionCurve: "缓慢升压",
  styleGuide: "克制悬疑",
  endingHook: "收到父亲来信",
  chapterCount: 8,
  notes: "",
  userInstruction: "增加一次误判",
  status: "draft",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

describe("Stage workspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.listStageBackgrounds.mockResolvedValue([]);
    apiMocks.createStageBackground.mockResolvedValue(background);
    apiMocks.archiveStageBackground.mockResolvedValue(undefined);
    apiMocks.getStagePlanning.mockResolvedValue(null);
    apiMocks.generateStagePlanning.mockResolvedValue(planning);
    apiMocks.saveStagePlanning.mockResolvedValue(planning);
    apiMocks.listStageConversations.mockResolvedValue([]);
    apiMocks.listConversations.mockResolvedValue([]);
  });

  it("marks the active Stage tab and navigates within the stage workspace", async () => {
    const user = userEvent.setup();
    const onNavigate = vi.fn();
    render(
      <StageLayout active="backgrounds" onBack={vi.fn()} onNavigate={onNavigate} stage={stage}>
        <p>背景内容</p>
      </StageLayout>,
    );

    expect(screen.getByRole("button", { name: "背景管理" })).toHaveAttribute("aria-current", "page");
    await user.click(screen.getByRole("button", { name: "阶段规划" }));
    expect(onNavigate).toHaveBeenCalledWith("planning");
  });

  it("adds a manual background to the current stage", async () => {
    const user = userEvent.setup();
    render(<StageBackgroundPage stage={stage} />);

    await user.click(screen.getByRole("button", { name: "手动添加" }));
    await user.type(screen.getByLabelText("标题"), background.name);
    await user.selectOptions(screen.getByLabelText("类型"), "rule");
    await user.type(screen.getByLabelText("内容"), background.content);
    await user.click(screen.getByRole("button", { name: "保存背景" }));

    await waitFor(() =>
      expect(apiMocks.createStageBackground).toHaveBeenCalledWith(
        "stage-1",
        expect.objectContaining({ name: background.name, category: "rule", content: background.content }),
      ),
    );
    expect(screen.getByRole("heading", { name: background.name })).toBeInTheDocument();
  });

  it("generates and saves planning for the current stage", async () => {
    const user = userEvent.setup();
    render(<StagePlanningPage stage={stage} />);

    await user.type(screen.getByLabelText("本次额外补充"), "增加一次误判");
    await user.click(screen.getByRole("button", { name: "生成规划" }));
    await waitFor(() => expect(apiMocks.generateStagePlanning).toHaveBeenCalledWith("stage-1", "增加一次误判"));
    expect(screen.getByLabelText("阶段目标")).toHaveValue(planning.stageGoal);

    await user.click(screen.getByRole("button", { name: "保存规划" }));
    await waitFor(() =>
      expect(apiMocks.saveStagePlanning).toHaveBeenCalledWith(
        "stage-1",
        expect.objectContaining({ stageGoal: planning.stageGoal, userInstruction: "增加一次误判" }),
      ),
    );
  });

  it("loads conversations from the stage scope instead of the project scope", async () => {
    render(
      <StageConversationPage
        modelConfigs={[makeModelConfig()]}
        onProjectChanged={vi.fn().mockResolvedValue(undefined)}
        onSelectConversation={vi.fn()}
        project={makeProject({ defaultModelConfigId: "model-1" })}
        stage={stage}
      />,
    );

    await waitFor(() => expect(apiMocks.listStageConversations).toHaveBeenCalledWith("stage-1"));
    expect(apiMocks.listConversations).not.toHaveBeenCalled();
    expect(screen.getByText("创建或选择一个阶段对话")).toBeInTheDocument();
  });
});
