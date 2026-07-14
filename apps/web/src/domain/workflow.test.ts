import { describe, expect, it } from "vitest";
import { makeProject } from "../test/fixtures";
import { getOverallProgress, getStepStatus } from "./workflow";

describe("project workflow", () => {
  it("derives six-step progress from workflow states instead of legacy counters", () => {
    const project = makeProject({
      draftedChapterCount: 99,
      progress: {
        ...makeProject().progress,
        completedSteps: 6,
        totalSteps: 6,
      },
    });

    expect(getStepStatus("stages", project)).toBe("未开始");
    expect(getStepStatus("stage_workspace", project)).toBe("未开始");
    expect(getOverallProgress(project)).toBe(17);
  });

  it("uses optional stage progress when the API provides it", () => {
    const project = makeProject({
      stageCount: 2,
      progress: {
        ...makeProject().progress,
        stageCreated: true,
        stagePlanningReady: true,
      },
    });

    expect(getStepStatus("stages", project)).toBe("已完成");
    expect(getStepStatus("stage_workspace", project)).toBe("已完成");
    expect(getOverallProgress(project)).toBe(50);
  });

  it("distinguishes a selected model from a tested model", () => {
    const project = makeProject({
      progress: {
        ...makeProject().progress,
        modelConfigured: true,
        modelReady: false,
      },
    });

    expect(getStepStatus("model", project)).toBe("待连接测试");
  });
});
