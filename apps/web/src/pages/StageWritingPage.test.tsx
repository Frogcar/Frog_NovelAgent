import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ChapterPlan } from "../api/planning";
import type { Stage, StagePlanning } from "../api/stages";
import { makeProject } from "../test/fixtures";
import { StageWritingPage } from "./StageWritingPage";

const apiMocks = vi.hoisted(() => ({
  generateChapterPlans: vi.fn(),
  getStagePlanning: vi.fn(),
  listChapterPlans: vi.fn(),
  updateChapterPlan: vi.fn(),
  writingPage: vi.fn(),
}));

vi.mock("../api/planning", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/planning")>()),
  generateChapterPlans: apiMocks.generateChapterPlans,
  listChapterPlans: apiMocks.listChapterPlans,
  updateChapterPlan: apiMocks.updateChapterPlan,
}));

vi.mock("../api/stages", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/stages")>()),
  getStagePlanning: apiMocks.getStagePlanning,
}));

vi.mock("./WritingPage", () => ({
  WritingPage: (props: Record<string, unknown>) => {
    apiMocks.writingPage(props);
    return <div data-testid="embedded-writing-desk">嵌入式写作台</div>;
  },
}));

const stage: Stage = {
  localId: "stage-1",
  projectId: "project-1",
  stageNumber: 1,
  name: "上部·离开故乡",
  summary: "主角离开熟悉环境。",
  coreTask: "建立主要矛盾",
  expectedChapterCount: 6,
  transitionFrom: "平静生活",
  transitionTo: "进入险境",
  status: "active",
  conversationCount: 1,
  backgroundCount: 2,
  planningReady: true,
  plannedChapterCount: 0,
  draftedChapterCount: 0,
  createdAt: "2026-07-13T08:00:00+00:00",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

const planning: StagePlanning = {
  localId: "stage-planning-1",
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
  chapterCount: 2,
  notes: "",
  userInstruction: "",
  status: "approved",
  updatedAt: "2026-07-13T08:00:00+00:00",
};

const otherStageChapter: ChapterPlan = makeChapterPlan({
  localId: "chapter-plan-3",
  stagePlanId: "other-stage-plan",
  chapterNumber: 3,
  title: "旧阶段末章",
  status: "approved",
});

const generatedChapters = [
  makeChapterPlan({ localId: "chapter-plan-4", chapterNumber: 4, title: "进入旧邮局" }),
  makeChapterPlan({ localId: "chapter-plan-5", chapterNumber: 5, title: "空信封" }),
];

describe("StageWritingPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.getStagePlanning.mockResolvedValue(planning);
    apiMocks.listChapterPlans.mockResolvedValue([otherStageChapter]);
    apiMocks.generateChapterPlans.mockResolvedValue(generatedChapters);
    apiMocks.updateChapterPlan.mockImplementation(async (_id: string, payload: ChapterPlan) => ({
      ...payload,
      localId: _id,
      projectId: "project-1",
      sourceType: "manual",
      contextSnapshotId: null,
      generationRunId: null,
    }));
  });

  it("requires the stage planning to be confirmed before chapter generation", async () => {
    const user = userEvent.setup();
    const onOpenPlanning = vi.fn();
    apiMocks.getStagePlanning.mockResolvedValue({ ...planning, status: "draft" });

    render(<StageWritingPage onOpenPlanning={onOpenPlanning} project={makeProject()} stage={stage} />);

    expect(await screen.findByRole("heading", { name: "确认阶段规划后再拆章" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "审阅阶段规划" }));
    expect(onOpenPlanning).toHaveBeenCalledOnce();
  });

  it("generates, confirms, and opens the stage-scoped writing desk", async () => {
    const user = userEvent.setup();
    render(<StageWritingPage onOpenPlanning={vi.fn()} project={makeProject()} stage={stage} />);

    expect(await screen.findByRole("heading", { name: "生成章节结构" })).toBeInTheDocument();
    await user.type(screen.getByPlaceholderText("本次拆章的额外要求，例如每三章安排一个小高潮。"), "加强结尾悬念");
    await user.click(screen.getByRole("button", { name: "生成章节结构" }));

    await waitFor(() =>
      expect(apiMocks.generateChapterPlans).toHaveBeenCalledWith("project-1", {
        stagePlanId: "stage-planning-1",
        chapterCount: 2,
        startChapterNumber: 4,
        instruction: "加强结尾悬念",
      }),
    );
    expect(await screen.findByRole("heading", { name: "审阅章节结构" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "确认全部章节" }));
    await waitFor(() => expect(apiMocks.updateChapterPlan).toHaveBeenCalledTimes(2));
    expect(await screen.findByTestId("embedded-writing-desk")).toBeInTheDocument();
    expect(apiMocks.writingPage).toHaveBeenLastCalledWith(
      expect.objectContaining({ embedded: true, stageId: "stage-1", stagePlanId: "stage-planning-1" }),
    );
  });
});

function makeChapterPlan(overrides: Partial<ChapterPlan>): ChapterPlan {
  return {
    localId: "chapter-plan-1",
    projectId: "project-1",
    stagePlanId: "stage-planning-1",
    chapterNumber: 1,
    title: "雨夜来客",
    chapterGoal: "引出旧案",
    conflict: "主角拒绝调查",
    characters: "主角、老邮差",
    keyEvents: "收到空信封",
    revealedInfo: "父亲来过邮局",
    foreshadowingPlan: "第三个信箱",
    endingHook: "午夜钟声",
    notes: "",
    status: "draft",
    sourceType: "generated",
    contextSnapshotId: null,
    generationRunId: null,
    ...overrides,
  };
}
