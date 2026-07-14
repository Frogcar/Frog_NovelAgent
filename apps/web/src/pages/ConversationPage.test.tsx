import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Conversation, ConversationMessage, GenerationEvent } from "../api/conversations";
import type { ExtractedItem } from "../api/extractions";
import { makeModelConfig, makeProject } from "../test/fixtures";
import { ConversationPage } from "./ConversationPage";

const apiMocks = vi.hoisted(() => ({
  archiveConversation: vi.fn(),
  archiveConversationMessage: vi.fn(),
  cancelGenerationJob: vi.fn(),
  createConversation: vi.fn(),
  createExtraction: vi.fn(),
  acceptExtractedItems: vi.fn(),
  listConversationMessages: vi.fn(),
  listConversations: vi.fn(),
  listExtractedItems: vi.fn(),
  rejectExtractedItem: vi.fn(),
  streamConversationReply: vi.fn(),
  updateConversationMessage: vi.fn(),
  updateExtractedItem: vi.fn(),
}));

vi.mock("../api/conversations", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/conversations")>()),
  ...apiMocks,
}));

vi.mock("../api/extractions", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/extractions")>()),
  acceptExtractedItems: apiMocks.acceptExtractedItems,
  createExtraction: apiMocks.createExtraction,
  listExtractedItems: apiMocks.listExtractedItems,
  rejectExtractedItem: apiMocks.rejectExtractedItem,
  updateExtractedItem: apiMocks.updateExtractedItem,
}));

const conversation: Conversation = {
  localId: "conversation-1",
  projectId: "project-1",
  category: "brainstorm",
  title: "讨论开篇冲突",
  messageCount: 2,
  lastMessageAt: null,
  createdAt: "2026-07-10T03:00:00+00:00",
  updatedAt: "2026-07-10T03:00:00+00:00",
  deletedAt: null,
};

const userMessage: ConversationMessage = {
  localId: "message-user",
  projectId: "project-1",
  conversationId: "conversation-1",
  role: "user",
  content: "主角为什么必须进入旧邮局？",
  status: "completed",
  generationRunId: null,
  tokenUsage: null,
  modelConfigId: null,
  createdAt: "2026-07-10T03:01:00+00:00",
  updatedAt: "2026-07-10T03:01:00+00:00",
  deletedAt: null,
};

const assistantMessage: ConversationMessage = {
  ...userMessage,
  localId: "message-assistant",
  role: "assistant",
  content: "旧邮局里保存着能证明他父亲清白的最后一封信。",
  generationRunId: "run-1",
  modelConfigId: "model-1",
};

const extractedItem: ExtractedItem = {
  localId: "extracted-1",
  projectId: "project-1",
  sourceType: "conversation_extraction",
  sourceId: "conversation-1",
  targetType: "project_plan",
  title: "开篇规划",
  category: "故事方向",
  summary: "主角进入旧邮局寻找证据。",
  content: "第一幕围绕旧邮局与父亲清白展开。",
  structuredPayload: {},
  status: "pending",
  acceptedTargetId: null,
  reviewedAt: null,
  sourceConversationIds: ["conversation-1"],
  sourceMessageIds: ["message-user", "message-assistant"],
  createdAt: "2026-07-10T03:01:00+00:00",
  updatedAt: "2026-07-10T03:01:01+00:00",
};

describe("ConversationPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.listConversations.mockResolvedValue([conversation]);
    apiMocks.listConversationMessages.mockResolvedValue([]);
    apiMocks.listExtractedItems.mockResolvedValue([]);
    apiMocks.archiveConversation.mockResolvedValue(undefined);
    apiMocks.archiveConversationMessage.mockResolvedValue(undefined);
    apiMocks.cancelGenerationJob.mockResolvedValue(undefined);
    apiMocks.updateConversationMessage.mockResolvedValue(userMessage);
    apiMocks.createExtraction.mockResolvedValue([extractedItem]);
    apiMocks.updateExtractedItem.mockResolvedValue(extractedItem);
    apiMocks.acceptExtractedItems.mockResolvedValue([{ ...extractedItem, status: "accepted" }]);
    apiMocks.rejectExtractedItem.mockResolvedValue({ ...extractedItem, status: "rejected" });
  });

  it("creates a categorized conversation from the empty state", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    apiMocks.listConversations.mockResolvedValue([]);
    apiMocks.createConversation.mockResolvedValue(conversation);
    renderPage({ onSelectConversation: onSelect, selectedConversationId: undefined });

    await user.click(await screen.findByRole("button", { name: "创建会话" }));
    await user.type(screen.getByLabelText("会话标题"), "讨论开篇冲突");
    await user.selectOptions(screen.getByLabelText("分类"), "plot");
    await user.click(screen.getByRole("button", { name: "创建" }));

    await waitFor(() =>
      expect(apiMocks.createConversation).toHaveBeenCalledWith("project-1", {
        title: "讨论开篇冲突",
        category: "plot",
      }),
    );
    expect(onSelect).toHaveBeenCalledWith("conversation-1");
  });

  it("renders streamed deltas and restores the completed local history", async () => {
    const user = userEvent.setup();
    apiMocks.listConversationMessages.mockResolvedValueOnce([]).mockResolvedValue([userMessage, assistantMessage]);
    apiMocks.streamConversationReply.mockImplementation(() => successfulEvents());
    const onProjectChanged = vi.fn().mockResolvedValue(undefined);
    renderPage({ onProjectChanged });

    await user.type(await screen.findByLabelText("发送给创作助手"), userMessage.content);
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText(assistantMessage.content)).toBeInTheDocument();
    expect(apiMocks.streamConversationReply).toHaveBeenCalledWith(
      "conversation-1",
      userMessage.content,
      expect.any(AbortSignal),
    );
    expect(onProjectChanged).toHaveBeenCalled();
    expect(screen.getByText("回复已完整保存到本地历史。")).toBeInTheDocument();
  });

  it("cancels an active stream and labels partial text as unsaved", async () => {
    const user = userEvent.setup();
    let release: (() => void) | undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    apiMocks.streamConversationReply.mockImplementation(() => cancelledEvents(gate));
    apiMocks.cancelGenerationJob.mockImplementation(async () => release?.());
    renderPage();

    await user.type(await screen.findByLabelText("发送给创作助手"), "测试取消");
    await user.click(screen.getByRole("button", { name: "发送" }));
    expect(await screen.findByText("部分回复")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "停止" }));

    await waitFor(() => expect(apiMocks.cancelGenerationJob).toHaveBeenCalledWith("job-1"));
    expect(await screen.findByText("未保存的中断回复")).toBeInTheDocument();
    expect(screen.getByText("生成已取消；作者消息已保存，未完成回复未写入历史。")).toBeInTheDocument();
  });

  it("extracts and confirms candidates inside the selected conversation", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(await screen.findByText("当前项目")).toBeInTheDocument();
    expect(screen.getByText("当前模型")).toBeInTheDocument();
    expect(screen.queryByText("会话信息")).not.toBeInTheDocument();
    expect(screen.queryByText("最近生成任务")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "AI 提炼项目内容与阶段" }));
    await waitFor(() =>
      expect(apiMocks.createExtraction).toHaveBeenCalledWith("project-1", "project_workspace", ["conversation-1"]),
    );
    expect(await screen.findByDisplayValue("开篇规划")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "写入项目" }));
    await waitFor(() =>
      expect(apiMocks.updateExtractedItem).toHaveBeenCalledWith(
        "extracted-1",
        expect.objectContaining({ title: "开篇规划" }),
      ),
    );
    expect(apiMocks.acceptExtractedItems).toHaveBeenCalledWith("project-1", ["extracted-1"]);
  });

  it("keeps the conversation list, messages, and inspector as separate scroll regions", async () => {
    const { container } = renderPage();

    await screen.findByText("当前项目");
    const sidebar = container.querySelector<HTMLElement>(".conversation-sidebar");
    const conversationList = container.querySelector<HTMLElement>(".conversation-list");
    const messageScroll = container.querySelector<HTMLElement>(".message-scroll");
    const inspector = container.querySelector<HTMLElement>(".conversation-inspector");

    expect(sidebar).not.toBeNull();
    expect(conversationList).not.toBeNull();
    expect(messageScroll).not.toBeNull();
    expect(inspector).not.toBeNull();
    const conversationCss = readFileSync(
      resolve(process.cwd(), "src/features/conversations/conversations.css"),
      "utf8",
    );
    const shellCss = readFileSync(resolve(process.cwd(), "src/styles.css"), "utf8");
    expect(cssRule(conversationCss, ".conversation-sidebar")).toContain("overflow: hidden");
    expect(cssRule(conversationCss, ".conversation-list")).toContain("overflow-y: auto");
    expect(cssRule(conversationCss, ".message-scroll")).toContain("overflow-y: auto");
    expect(cssRule(conversationCss, ".conversation-inspector")).toContain("overflow-y: auto");
    expect(cssRule(shellCss, ".app-shell")).toContain("height: 100vh");
    expect(cssRule(shellCss, ".page-content.conversation-mode")).toContain("overflow: hidden");
  });
});

function cssRule(css: string, selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return [...css.matchAll(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`, "g"))].map((match) => match[1]).join("\n");
}

function renderPage(overrides: Partial<React.ComponentProps<typeof ConversationPage>> = {}) {
  const project = makeProject({
    defaultModelConfigId: "model-1",
    progress: { ...makeProject().progress, modelConfigured: true, modelReady: true },
  });
  return render(
    <ConversationPage
      modelConfigs={[makeModelConfig()]}
      onBackToProjects={vi.fn()}
      onOpenSettings={vi.fn()}
      onProjectChanged={vi.fn().mockResolvedValue(undefined)}
      onSelectConversation={vi.fn()}
      project={project}
      selectedConversationId="conversation-1"
      {...overrides}
    />,
  );
}

async function* successfulEvents(): AsyncGenerator<GenerationEvent> {
  yield event("job.created", { status: "queued", sourceMessage: userMessage });
  yield event("generation.delta", { text: "旧邮局里保存着" }, 1);
  yield event("job.completed", { status: "completed", message: assistantMessage }, 2);
}

async function* cancelledEvents(gate: Promise<void>): AsyncGenerator<GenerationEvent> {
  yield event("job.created", { status: "queued", sourceMessage: userMessage });
  yield event("generation.delta", { text: "部分回复" }, 1);
  await gate;
  yield event("job.cancelled", { message: "生成已取消；作者消息已保存，未完成回复未写入历史。" }, 2);
}

function event(type: string, payload: Record<string, unknown>, sequence = 0): GenerationEvent {
  return {
    eventId: `event-${sequence}`,
    jobId: "job-1",
    type,
    timestamp: "2026-07-10T03:01:00+00:00",
    sequence,
    payload,
  };
}
