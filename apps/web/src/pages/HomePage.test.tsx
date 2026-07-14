import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { makeModelConfig, makeProject } from "../test/fixtures";
import { HomePage } from "./HomePage";

function renderHome(projects = [makeProject()]) {
  const actions = {
    onNavigateProjects: vi.fn(),
    onOpenConversation: vi.fn(),
    onOpenProject: vi.fn(),
    onOpenSettings: vi.fn(),
  };
  render(<HomePage loading={false} modelConfigs={[makeModelConfig()]} projects={projects} {...actions} />);
  return actions;
}

describe("HomePage", () => {
  it("shows progressive workflow guidance with the project-planning term", () => {
    renderHome();

    expect(screen.getByRole("heading", { name: "推荐创作流程" })).toBeInTheDocument();
    expect(screen.getByText("当前进度")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /沉淀项目内容/ })).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "已完成 1 / 6 个步骤" })).toHaveValue(17);
    expect(screen.getByText("先聊清楚，再确认写入")).toBeInTheDocument();
  });

  it("opens the selected actionable workflow steps", async () => {
    const user = userEvent.setup();
    const actions = renderHome();

    await user.click(screen.getByRole("button", { name: /项目对话/ }));
    await user.click(screen.getByRole("button", { name: "进入项目对话" }));
    expect(actions.onOpenConversation).toHaveBeenCalledWith("project-1");

    await user.click(screen.getByRole("button", { name: /沉淀项目内容/ }));
    await user.click(screen.getByRole("button", { name: "查看项目控制台" }));
    expect(actions.onOpenProject).toHaveBeenCalledWith("project-1");
  });

  it("guides an empty workspace to create or select a project", async () => {
    const user = userEvent.setup();
    const actions = renderHome([]);

    expect(screen.getByText("0%")).toBeInTheDocument();
    const projectActions = screen.getAllByRole("button", { name: "创建或选择项目" });
    expect(projectActions).toHaveLength(2);
    await user.click(projectActions[0]);
    expect(actions.onNavigateProjects).toHaveBeenCalledOnce();
  });

  it("opens the stage workspace from the simplified workflow", async () => {
    const user = userEvent.setup();
    const actions = renderHome();

    await user.click(screen.getByRole("button", { name: /阶段创作/ }));
    await user.click(screen.getByRole("button", { name: "进入阶段工作区" }));
    expect(actions.onOpenProject).toHaveBeenCalledWith("project-1");
  });
});
