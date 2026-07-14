import { describe, expect, it } from "vitest";
import { parseHashRoute, resolveInitialRoute, routeToHash } from "./routing";

describe("hash routing", () => {
  it("restores a selected project from the URL", () => {
    expect(parseHashRoute("#/projects/project%20one")).toEqual({
      page: "dashboard",
      projectId: "project one",
    });
  });

  it("falls back to home for unknown routes", () => {
    expect(parseHashRoute("#/unknown")).toEqual({ page: "home" });
  });

  it("builds stable hashes for top-level and project routes", () => {
    expect(routeToHash({ page: "projects" })).toBe("#/projects");
    expect(routeToHash({ page: "dashboard", projectId: "项目 1" })).toBe("#/projects/%E9%A1%B9%E7%9B%AE%201");
  });

  it("restores the selected conversation from the URL", () => {
    const route = parseHashRoute("#/projects/project-1/conversations/conversation-2");
    expect(route).toEqual({ page: "conversations", projectId: "project-1", conversationId: "conversation-2" });
    expect(routeToHash(route)).toBe("#/projects/project-1/conversations/conversation-2");
  });

  it("redirects the retired extraction page into the project conversation", () => {
    const route = parseHashRoute("#/projects/project-1/extractions");
    expect(route).toEqual({ page: "conversations", projectId: "project-1" });
    expect(routeToHash(route)).toBe("#/projects/project-1/conversations");
  });

  it("redirects the retired project-level stage planning page", () => {
    const route = parseHashRoute("#/projects/project-1/story-planning");
    expect(route).toEqual({ page: "dashboard", projectId: "project-1" });
    expect(routeToHash(route)).toBe("#/projects/project-1");
  });

  it("redirects the retired project-level writing page", () => {
    const route = parseHashRoute("#/projects/project-1/writing");
    expect(route).toEqual({ page: "dashboard", projectId: "project-1" });
    expect(routeToHash(route)).toBe("#/projects/project-1");
  });

  it.each([
    ["#/projects/project-1/stages/stage-1", { page: "stage_dashboard", projectId: "project-1", stageId: "stage-1" }],
    [
      "#/projects/project-1/stages/stage-1/backgrounds",
      { page: "stage_backgrounds", projectId: "project-1", stageId: "stage-1" },
    ],
    [
      "#/projects/project-1/stages/stage-1/planning",
      { page: "stage_planning", projectId: "project-1", stageId: "stage-1" },
    ],
    [
      "#/projects/project-1/stages/stage-1/writing",
      { page: "stage_writing", projectId: "project-1", stageId: "stage-1" },
    ],
  ] as const)("round-trips the stage workspace route %s", (hash, route) => {
    expect(parseHashRoute(hash)).toEqual(route);
    expect(routeToHash(route)).toBe(hash);
  });

  it("restores a selected stage conversation and safely encodes its identifiers", () => {
    const route = {
      page: "stage_conversations" as const,
      projectId: "项目 1",
      stageId: "阶段 1",
      conversationId: "对话 1",
    };
    const hash = routeToHash(route);

    expect(hash).toBe(
      "#/projects/%E9%A1%B9%E7%9B%AE%201/stages/%E9%98%B6%E6%AE%B5%201/conversations/%E5%AF%B9%E8%AF%9D%201",
    );
    expect(parseHashRoute(hash)).toEqual(route);
  });

  it("restores the global Skill manager", () => {
    expect(parseHashRoute("#/skills")).toEqual({ page: "skills" });
    expect(routeToHash({ page: "skills" })).toBe("#/skills");
  });

  it("restores the desktop backup and export tools", () => {
    expect(parseHashRoute("#/data-tools")).toEqual({ page: "data_tools" });
    expect(routeToHash({ page: "data_tools" })).toBe("#/data-tools");
  });

  it("restores the privacy and diagnostics page", () => {
    expect(parseHashRoute("#/support")).toEqual({ page: "support" });
    expect(routeToHash({ page: "support" })).toBe("#/support");
  });

  it("restores the last route when a new application window has no hash", () => {
    expect(resolveInitialRoute("", "#/projects/saved-project")).toEqual({
      page: "dashboard",
      projectId: "saved-project",
    });
  });
});
