import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { makeProject } from "../test/fixtures";
import { DataToolsPage } from "./DataToolsPage";

const api = vi.hoisted(() => ({
  createApplicationBackup: vi.fn(),
  exportProjectMarkdown: vi.fn(),
  listChapters: vi.fn(),
  restartAfterRestore: vi.fn(),
  restoreApplicationBackup: vi.fn(),
  saveWithDesktopDialog: vi.fn(),
}));

vi.mock("../api/portability", () => ({
  createApplicationBackup: api.createApplicationBackup,
  exportProjectMarkdown: api.exportProjectMarkdown,
  restartAfterRestore: api.restartAfterRestore,
  restoreApplicationBackup: api.restoreApplicationBackup,
  saveWithDesktopDialog: api.saveWithDesktopDialog,
}));
vi.mock("../api/writing", () => ({ listChapters: api.listChapters }));

beforeEach(() => {
  vi.clearAllMocks();
  api.listChapters.mockResolvedValue([chapter]);
  api.saveWithDesktopDialog.mockResolvedValue({ canceled: false, fileName: "saved-file.md" });
  window.novelRuntime = {
    getConfig: vi.fn(),
    getStoragePaths: vi.fn().mockResolvedValue({ dataDir: "C:\\AppData\\NovelAgent\\data", logDir: "logs" }),
    onBackendStatus: vi.fn(() => vi.fn()),
    openBackup: vi.fn().mockResolvedValue({
      canceled: false,
      fileName: "safe.novelbackup",
      bytes: new Uint8Array([1, 2, 3]),
    }),
    restartBackend: vi.fn(),
    saveFile: vi.fn(),
  };
});

afterEach(() => {
  delete window.novelRuntime;
});

describe("DataToolsPage", () => {
  it("exports full-book Markdown through the desktop save boundary", async () => {
    api.exportProjectMarkdown.mockResolvedValue({ fileName: "book.md", bytes: new Uint8Array([4]) });
    const user = userEvent.setup();
    render(<DataToolsPage onRestored={vi.fn()} projects={[makeProject()]} />);

    await user.click(await screen.findByRole("button", { name: /导出全书/ }));
    expect(api.exportProjectMarkdown).toHaveBeenCalledWith("project-1", {
      chapterId: undefined,
      includeDrafts: false,
    });
    expect(api.saveWithDesktopDialog).toHaveBeenCalledOnce();
    expect(await screen.findByText(/已导出/)).toBeInTheDocument();
  });

  it("requires confirmation, restores, restarts the Sidecar and refreshes projects", async () => {
    api.restoreApplicationBackup.mockResolvedValue({
      schemaVersion: 9,
      projectCount: 2,
      chapterCount: 5,
      skillCount: 1,
      safetyBackupName: "pre-restore.sqlite3",
      restartRequired: true,
    });
    const onRestored = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<DataToolsPage onRestored={onRestored} projects={[makeProject()]} />);

    await user.click(await screen.findByRole("button", { name: /选择备份恢复/ }));
    expect(screen.getByRole("dialog", { name: "恢复完整备份？" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "确认恢复并重启" }));
    await waitFor(() => expect(api.restoreApplicationBackup).toHaveBeenCalledOnce());
    expect(api.restartAfterRestore).toHaveBeenCalledOnce();
    expect(onRestored).toHaveBeenCalledOnce();
    expect(await screen.findByText(/恢复完成/)).toBeInTheDocument();
  });
});

const chapter = {
  localId: "chapter-1",
  projectId: "project-1",
  chapterPlanId: "plan-1",
  chapterNumber: 1,
  title: "雨夜",
  status: "approved",
  currentRevisionId: "revision-1",
  approvedRevisionId: "revision-1",
  currentRevision: null,
};
