import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeProject } from "../test/fixtures";
import { MemoryPage } from "./MemoryPage";

const api = vi.hoisted(() => ({
  createCanon: vi.fn(),
  createCharacter: vi.fn(),
  createRelationship: vi.fn(),
  createThread: vi.fn(),
  deleteCanon: vi.fn(),
  deleteCharacter: vi.fn(),
  deleteRelationship: vi.fn(),
  deleteThread: vi.fn(),
  getPlanning: vi.fn(),
  listCanon: vi.fn(),
  listCharacters: vi.fn(),
  listRelationships: vi.fn(),
  listThreads: vi.fn(),
  savePlanning: vi.fn(),
  updateCanon: vi.fn(),
  updateCharacter: vi.fn(),
  updateRelationship: vi.fn(),
  updateThread: vi.fn(),
}));

vi.mock("../api/memory", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/memory")>()),
  ...api,
}));

describe("MemoryPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.getPlanning.mockResolvedValue(null);
    api.listCanon.mockResolvedValue(canonEntries);
    api.listCharacters.mockResolvedValue([]);
    api.listRelationships.mockResolvedValue([]);
    api.listThreads.mockResolvedValue([]);
    api.createCanon.mockResolvedValue(canonEntries[0]);
    api.deleteCanon.mockResolvedValue(undefined);
  });

  it("returns to the project console and limits category previews to three entries", async () => {
    const user = userEvent.setup();
    const onBackToDashboard = vi.fn();
    render(<MemoryPage onBackToDashboard={onBackToDashboard} project={makeProject()} />);

    await user.click(await screen.findByRole("button", { name: "返回项目控制台" }));
    expect(onBackToDashboard).toHaveBeenCalledOnce();
    expect(screen.getByText("世界条目 1")).toBeInTheDocument();
    expect(screen.getByText("世界条目 3")).toBeInTheDocument();
    expect(screen.queryByText("世界条目 4")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "查看全部 4 条" }));
    expect(await screen.findByRole("heading", { name: "世界观" })).toBeInTheDocument();
    expect(screen.getByText("世界条目 4")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "返回作品企划" })).toBeInTheDocument();
  });

  it("adds an entry from a modal instead of an inline form", async () => {
    const user = userEvent.setup();
    render(<MemoryPage onBackToDashboard={vi.fn()} project={makeProject()} />);
    const heading = await screen.findByRole("heading", { name: "世界观" });
    const card = heading.closest("section");
    expect(card).not.toBeNull();

    await user.click(within(card!).getByRole("button", { name: "新增" }));
    const dialog = screen.getByRole("dialog", { name: "新增世界观" });
    await user.type(within(dialog).getByLabelText("名称"), "新世界");
    await user.type(within(dialog).getByLabelText("分类"), "worldview");
    await user.type(within(dialog).getByLabelText("摘要"), "新的世界设定");
    await user.click(within(dialog).getByRole("button", { name: "确认保存" }));

    await waitFor(() =>
      expect(api.createCanon).toHaveBeenCalledWith(
        "project-1",
        expect.objectContaining({ name: "新世界", category: "worldview", summary: "新的世界设定" }),
      ),
    );
  });

  it("requires confirmation before permanently deleting an entry", async () => {
    const user = userEvent.setup();
    render(<MemoryPage onBackToDashboard={vi.fn()} project={makeProject()} />);

    await user.click(await screen.findByRole("button", { name: "删除 世界条目 1" }));
    expect(screen.getByRole("dialog", { name: "确认直接删除？" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "直接删除" }));
    await waitFor(() => expect(api.deleteCanon).toHaveBeenCalledWith("canon-1"));
  });
});

const canonEntries = Array.from({ length: 4 }, (_, index) => ({
  localId: `canon-${index + 1}`,
  name: `世界条目 ${index + 1}`,
  category: "worldview",
  summary: `摘要 ${index + 1}`,
  content: "",
  status: "approved" as const,
  importance: 50,
}));
