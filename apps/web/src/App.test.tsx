import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeModelConfig, makeProject } from "./test/fixtures";
import { App } from "./App";

const mocks = vi.hoisted(() => ({
  getHealthStatus: vi.fn(),
  listModelConfigs: vi.fn(),
  listProjects: vi.fn(),
  navigate: vi.fn(),
}));

vi.mock("./api/client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api/client")>()),
  getHealthStatus: mocks.getHealthStatus,
  listModelConfigs: mocks.listModelConfigs,
  listProjects: mocks.listProjects,
}));

vi.mock("./app/routing", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./app/routing")>()),
  useHashRoute: () => ({ navigate: mocks.navigate, route: { page: "home" as const } }),
}));

describe("App home shell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.getHealthStatus.mockResolvedValue({
      status: "ok",
      service: "noval-agent-backend",
      apiVersion: "v1",
      instanceId: "test-instance",
      time: "2026-07-13T06:00:00+00:00",
    });
    mocks.listProjects.mockResolvedValue([makeProject()]);
    mocks.listModelConfigs.mockResolvedValue([makeModelConfig()]);
  });

  it("keeps the home action in the content and removes the duplicate global action and phase banner", async () => {
    render(<App />);

    await waitFor(() => expect(mocks.listProjects).toHaveBeenCalledOnce());
    expect(screen.getByRole("heading", { name: "首页" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "创建或选择项目" }).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "新建项目" })).not.toBeInTheDocument();
    expect(screen.queryByText("阶段 13：发布硬化与封闭测试")).not.toBeInTheDocument();
  });
});
