import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Chapter } from "../api/writing";
import { makeProject } from "../test/fixtures";
import { WritingPage } from "./WritingPage";

const api = vi.hoisted(() => ({
  listChapters: vi.fn(),
  listChapterPlans: vi.fn(),
  listMemoryCandidates: vi.fn().mockResolvedValue([]),
  listRevisions: vi.fn().mockResolvedValue([]),
  listChapterBatches: vi.fn().mockResolvedValue([]),
  listProjectSkills: vi.fn().mockResolvedValue([]),
}));

vi.mock("../api/writing", () => ({
  approveChapter: vi.fn(),
  cancelChapterGeneration: vi.fn(),
  listChapters: api.listChapters,
  listMemoryCandidates: api.listMemoryCandidates,
  listRevisions: api.listRevisions,
  restoreChapterRevision: vi.fn(),
  reviewMemoryCandidate: vi.fn(),
  saveChapterDraft: vi.fn(),
  streamChapterGeneration: vi.fn(),
}));

vi.mock("../api/planning", () => ({ listChapterPlans: api.listChapterPlans }));
vi.mock("../api/skills", () => ({ listProjectSkills: api.listProjectSkills }));
vi.mock("../api/chapter-batches", () => ({
  cancelChapterBatch: vi.fn(),
  createChapterBatch: vi.fn(),
  getChapterBatch: vi.fn(),
  listChapterBatches: api.listChapterBatches,
  streamChapterBatch: vi.fn(),
}));

afterEach(() => {
  vi.clearAllMocks();
  delete window.novelUnsavedGuard;
});

describe("WritingPage", () => {
  it("guides an empty writing desk back to approved chapter planning", async () => {
    api.listChapters.mockResolvedValue([]);
    api.listChapterPlans.mockResolvedValue([]);
    const onOpenPlanning = vi.fn();
    render(<WritingPage project={makeProject()} onBackToProjects={vi.fn()} onOpenPlanning={onOpenPlanning} />);

    expect(await screen.findByText("还没有可写章节")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "打开章节规划" }));
    expect(onOpenPlanning).toHaveBeenCalledOnce();
  });

  it("blocks desktop navigation while the editor has unsaved content", async () => {
    api.listChapters.mockResolvedValue([chapter]);
    api.listChapterPlans.mockResolvedValue([]);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<WritingPage project={makeProject()} onBackToProjects={vi.fn()} onOpenPlanning={vi.fn()} />);

    const editor = await screen.findByRole("textbox", { name: "章节正文" });
    fireEvent.change(editor, { target: { value: "尚未保存的新内容" } });
    await waitFor(() => expect(window.novelUnsavedGuard).toBeTypeOf("function"));
    expect(window.novelUnsavedGuard?.()).toBe(false);
    expect(confirm).toHaveBeenCalledOnce();
  });

  it("filters the embedded desk by stage and inherits project Skills as read-only context", async () => {
    api.listChapters.mockResolvedValue([]);
    api.listChapterPlans.mockResolvedValue([]);
    api.listProjectSkills.mockResolvedValue([
      {
        localId: "skill-1",
        name: "悬疑节奏",
        enabled: true,
      },
    ]);

    render(
      <WritingPage
        embedded
        onBackToProjects={vi.fn()}
        onOpenPlanning={vi.fn()}
        project={makeProject()}
        stageId="stage-1"
        stagePlanId="stage-plan-1"
      />,
    );

    await waitFor(() => expect(api.listChapters).toHaveBeenCalledWith("project-1", "stage-1"));
    expect(api.listChapterPlans).toHaveBeenCalledWith("project-1", "stage-plan-1");
    expect(api.listProjectSkills).toHaveBeenCalledWith("project-1");
    expect(await screen.findByText("悬疑节奏")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "悬疑节奏" })).not.toBeInTheDocument();
  });

  it("shows multi-chapter generation in the stage writing desk", async () => {
    api.listChapters.mockResolvedValue([
      chapter,
      { ...chapter, localId: "chapter-2", chapterNumber: 2, title: "第二章" },
    ]);
    api.listChapterPlans.mockResolvedValue([]);

    render(
      <WritingPage
        embedded
        onBackToProjects={vi.fn()}
        onOpenPlanning={vi.fn()}
        project={makeProject()}
        stageId="stage-1"
        stagePlanId="stage-plan-1"
      />,
    );

    await userEvent.click(await screen.findByRole("button", { name: "连续生成多章" }));
    const selection = screen.getByRole("group", { name: "选择按顺序生成的章节" });
    expect(selection).toBeInTheDocument();
    expect(within(selection).getAllByRole("checkbox")).toHaveLength(2);
    expect(screen.getByText(/连续生成会按章分别发送对应规划/)).toHaveClass("batch-create-note");
    expect(screen.getByRole("textbox", { name: "统一补充要求（可选）" })).toHaveClass("auto-grow-textarea");
    expect(screen.getByRole("button", { name: "开始连续生成" })).toHaveClass("primary-action");
    expect(screen.getByRole("button", { name: "取消" })).toHaveClass("secondary-action");
  });

  it("previews the selected historical revision in the editor", async () => {
    const current = {
      ...chapter.currentRevision!,
      localId: "revision-2",
      revisionNumber: 2,
      content: "current revision",
    };
    const historical = {
      ...chapter.currentRevision!,
      localId: "revision-1",
      revisionNumber: 1,
      content: "first revision",
    };
    api.listChapters.mockResolvedValue([{ ...chapter, currentRevisionId: current.localId, currentRevision: current }]);
    api.listChapterPlans.mockResolvedValue([]);
    api.listRevisions.mockResolvedValue([current, historical]);

    render(<WritingPage project={makeProject()} onBackToProjects={vi.fn()} onOpenPlanning={vi.fn()} />);

    const editor = await screen.findByRole("textbox", { name: "章节正文" });
    await waitFor(() => expect(editor).toHaveValue("current revision"));
    expect(screen.getByRole("textbox", { name: "本次生成要求" })).toHaveClass("auto-grow-textarea");
    await userEvent.click(screen.getByRole("button", { name: /版本 1/ }));
    const previewStatus = await screen.findByRole("status");
    expect(previewStatus).toHaveTextContent("正在查看版本 1");
    expect(previewStatus.parentElement).toHaveClass("editor-top");
    expect(editor).toHaveValue("first revision");
    expect(editor).toBeDisabled();

    await userEvent.click(screen.getByRole("button", { name: "返回当前版本" }));
    expect(editor).toHaveValue("current revision");
    expect(editor).not.toBeDisabled();
  });
});

const chapter: Chapter = {
  localId: "chapter-1",
  projectId: "project-1",
  chapterPlanId: "plan-1",
  chapterNumber: 1,
  title: "雨夜来客",
  status: "draft",
  currentRevisionId: "revision-1",
  approvedRevisionId: null,
  currentRevision: {
    localId: "revision-1",
    chapterId: "chapter-1",
    revisionNumber: 1,
    content: "旧内容",
    summary: "",
    origin: "manual",
    generationRunId: null,
    parentRevisionId: null,
    wordCount: 3,
    createdAt: "2026-01-01T00:00:00Z",
    updatedAt: "2026-01-01T00:00:00Z",
    usedSkills: [],
  },
};
