import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeModelConfig, makeProject } from "../test/fixtures";
import { ProjectsPage } from "./ProjectsPage";

const apiMocks = vi.hoisted(() => ({
  archiveProject: vi.fn(),
  createProject: vi.fn(),
  listProjects: vi.fn(),
  restoreProject: vi.fn(),
  updateProject: vi.fn(),
}));

vi.mock("../api/client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/client")>()),
  ...apiMocks,
}));

describe("ProjectsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.listProjects.mockResolvedValue([makeProject()]);
    apiMocks.archiveProject.mockResolvedValue(undefined);
    apiMocks.restoreProject.mockResolvedValue(makeProject());
    apiMocks.updateProject.mockResolvedValue(makeProject());
  });

  it("searches, confirms archive, and restores without deleting project data", async () => {
    const user = userEvent.setup();
    const refreshActiveProjects = vi.fn().mockResolvedValue(undefined);
    render(<ProjectsPage modelConfigs={[]} onActiveProjectsChanged={refreshActiveProjects} onOpenProject={vi.fn()} />);

    expect(await screen.findByText("长夜邮差")).toBeInTheDocument();

    await user.type(screen.getByRole("searchbox", { name: "搜索项目" }), "悬疑");
    await user.click(screen.getByRole("button", { name: "搜索" }));
    await waitFor(() =>
      expect(apiMocks.listProjects).toHaveBeenCalledWith(expect.objectContaining({ query: "悬疑", status: "active" })),
    );

    await user.click(screen.getByRole("button", { name: "归档" }));
    expect(screen.getByRole("dialog", { name: "归档这个项目？" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "确认归档" }));
    await waitFor(() => expect(apiMocks.archiveProject).toHaveBeenCalledWith("project-1"));
    expect(refreshActiveProjects).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "已归档" }));
    await waitFor(() =>
      expect(apiMocks.listProjects).toHaveBeenCalledWith(expect.objectContaining({ status: "archived" })),
    );
    await user.click(screen.getByRole("button", { name: "恢复项目" }));
    await waitFor(() => expect(apiMocks.restoreProject).toHaveBeenCalledWith("project-1"));
  });

  it("loads an active project into the edit form", async () => {
    const user = userEvent.setup();
    render(
      <ProjectsPage
        modelConfigs={[]}
        onActiveProjectsChanged={vi.fn().mockResolvedValue(undefined)}
        onOpenProject={vi.fn()}
      />,
    );

    await user.click(await screen.findByRole("button", { name: "编辑" }));

    expect(screen.getByRole("heading", { name: "编辑项目" })).toBeInTheDocument();
    expect(screen.getByLabelText("作品标题")).toHaveValue("长夜邮差");
  });

  it("saves edits with the selected default model", async () => {
    const user = userEvent.setup();
    render(
      <ProjectsPage
        modelConfigs={[makeModelConfig()]}
        onActiveProjectsChanged={vi.fn().mockResolvedValue(undefined)}
        onOpenProject={vi.fn()}
      />,
    );

    await user.click(await screen.findByRole("button", { name: "编辑" }));
    expect(screen.getByRole("option", { name: /本地测试模型.*已就绪/ })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("默认模型"), "model-1");
    await user.click(screen.getByRole("button", { name: "保存修改" }));

    await waitFor(() =>
      expect(apiMocks.updateProject).toHaveBeenCalledWith(
        "project-1",
        expect.objectContaining({ defaultModelConfigId: "model-1", title: "长夜邮差" }),
      ),
    );
  });
});
