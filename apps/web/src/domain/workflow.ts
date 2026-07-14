import type { Project } from "../api/client";

export type WorkflowRoute = "projects" | "dashboard" | "settings" | "conversations";

export type WorkflowStep = {
  key: string;
  label: string;
  routeHint: WorkflowRoute;
  description: string;
  example: string;
  outputs: string[];
  checks: string[];
  actionLabel: string;
  available: boolean;
};

export const workflowSteps: WorkflowStep[] = [
  {
    key: "project",
    label: "创建项目",
    routeHint: "projects",
    description: "先为整本小说建立项目。只需标题和一个初步想法，其他内容可以通过对话逐步补齐。",
    example: "建立《雨夜邮路》项目，先不急着填写完整设定。",
    outputs: ["作品标题", "初始简介", "独立的本地创作空间"],
    checks: ["能与其他作品区分", "知道下一步从项目对话开始"],
    actionLabel: "创建或选择项目",
    available: true,
  },
  {
    key: "model",
    label: "连接模型",
    routeHint: "settings",
    description: "配置兼容 OpenAI 接口的模型并完成连接测试。项目对话和所有阶段都会使用该模型。",
    example: "填写接口地址、API Key 和模型名称，然后测试连接。",
    outputs: ["已测试的项目默认模型", "安全保存的本地凭据"],
    checks: ["连接测试成功", "项目已选择默认模型"],
    actionLabel: "打开模型设置",
    available: true,
  },
  {
    key: "conversation",
    label: "项目对话",
    routeHint: "conversations",
    description: "围绕整本小说讨论主题、冲突、人物和整体走向；这里不讨论单个阶段的细节。",
    example: "我想写一本关于梦境邮差的悬疑小说，核心代价是携物入梦会改变现实。",
    outputs: ["整本小说的对话历史", "可提炼的核心想法"],
    checks: ["讨论范围是整本小说", "知道内容确认后才写入项目"],
    actionLabel: "进入项目对话",
    available: true,
  },
  {
    key: "project_plan",
    label: "沉淀项目内容",
    routeHint: "dashboard",
    description: "从项目对话提炼作品企划、故事主线、主要人物、世界观和大致阶段。",
    example: "确认整本书的核心冲突、主角目标、世界规则和上中下三段走向。",
    outputs: ["作品企划", "故事主线", "主要人物", "世界观"],
    checks: ["提炼结果经过作者确认", "阶段只保持粗粒度"],
    actionLabel: "查看项目控制台",
    available: true,
  },
  {
    key: "stages",
    label: "建立小说阶段",
    routeHint: "dashboard",
    description: "把整本小说拆成若干阶段。每个阶段拥有独立上下文，既方便管理，也避免对话过长。",
    example: "上部进入梦境、中部追查现实、下部完成反转。",
    outputs: ["可编辑阶段", "阶段目标和过渡", "独立阶段工作区"],
    checks: ["每个阶段边界明确", "可以进入任一阶段继续创作"],
    actionLabel: "管理小说阶段",
    available: true,
  },
  {
    key: "stage_workspace",
    label: "阶段创作",
    routeHint: "dashboard",
    description: "在每个阶段内依次完成阶段对话、背景提炼、阶段规划和正文写作。",
    example: "先讨论上部细节，提炼规则和伏笔，再单独生成上部规划。",
    outputs: ["阶段背景", "阶段规划", "阶段章节与正文"],
    checks: ["对话只提炼背景", "规划在独立页面生成"],
    actionLabel: "进入阶段工作区",
    available: true,
  },
];

export function getStepStatus(stepKey: string, project: Project | null) {
  if (!project) return stepKey === "project" ? "可开始" : "等待项目";
  const progress: Record<string, boolean> = {
    project: true,
    model: project.progress.modelReady,
    conversation: project.progress.conversationStarted,
    project_plan: project.progress.projectPlanEstablished,
    stages: Boolean(project.progress.stageCreated),
    stage_workspace: Boolean(project.progress.stagePlanningReady),
  };
  if (stepKey === "model" && project.progress.modelConfigured && !project.progress.modelReady) return "待连接测试";
  return progress[stepKey] ? "已完成" : "未开始";
}

export function getCompletedSteps(project: Project | null) {
  return workflowSteps.filter((step) => getStepStatus(step.key, project) === "已完成").length;
}

export function getOverallProgress(project: Project | null) {
  return Math.round((getCompletedSteps(project) / workflowSteps.length) * 100);
}
