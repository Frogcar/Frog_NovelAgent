const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { _electron: electron, expect, test } = require("@playwright/test");

const projectRoot = path.resolve(__dirname, "..", "..", "..");
const electronExecutable = require("electron");

test.describe("Windows Electron desktop", () => {
  let electronApp;
  let page;
  let tempRoot;
  let rendererErrors;

  test.beforeEach(async () => {
    tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), "novel-agent-e2e-"));
    rendererErrors = [];
    electronApp = await electron.launch({
      executablePath: electronExecutable,
      args: [path.join(projectRoot, "apps", "desktop")],
      cwd: projectRoot,
      env: {
        ...process.env,
        NOVEL_AGENT_DATA_DIR: path.join(tempRoot, "data"),
        NOVEL_AGENT_LOG_DIR: path.join(tempRoot, "logs"),
        NOVEL_AGENT_USER_DATA_DIR: path.join(tempRoot, "user-data"),
      },
    });
    page = await electronApp.firstWindow();
    page.on("console", (message) => {
      if (message.type() === "error") rendererErrors.push(message.text());
    });
    page.on("pageerror", (error) => rendererErrors.push(error.message));
    await page.waitForLoadState("domcontentloaded");
    await expect(page.getByText("后端已连接", { exact: true })).toBeVisible();
  });

  test.afterEach(async () => {
    if (electronApp) await electronApp.close();
    if (tempRoot) fs.rmSync(tempRoot, { force: true, maxRetries: 10, recursive: true, retryDelay: 200 });
  });

  test("navigates the real desktop window with isolated storage", async () => {
    await page.getByRole("button", { name: "隐私与诊断" }).click();

    await expect(page).toHaveURL(/#\/support$/);
    await expect(page.getByRole("button", { name: "隐私与诊断" })).toHaveAttribute("aria-current", "page");
    await expect(page.getByRole("heading", { level: 2, name: "隐私与诊断" })).toBeVisible();
    await expect(page.getByText(/不包含正文、标题、对话/)).toBeVisible();
    await expect(page.getByText(/内容不会自动发送/)).toBeVisible();

    const runtimeState = await page.evaluate(async () => ({
      available: Boolean(window.novelRuntime),
      paths: await window.novelRuntime.getStoragePaths(),
    }));
    expect(runtimeState.available).toBe(true);
    expect(path.normalize(runtimeState.paths.dataDir)).toBe(path.normalize(path.join(tempRoot, "data")));
    expect(path.normalize(runtimeState.paths.logDir)).toBe(path.normalize(path.join(tempRoot, "logs")));

    await page.getByRole("button", { name: "导出诊断包" }).focus();
    await page.keyboard.press("Tab");
    await expect(page.getByLabel("反馈模板")).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: "复制反馈模板" })).toBeFocused();
    expect(rendererErrors).toEqual([]);
  });

  test("exports a diagnostic bundle through the real preload and IPC boundary", async () => {
    const destination = path.join(tempRoot, "desktop-test.noveldiagnostic");
    await electronApp.evaluate(({ dialog }, targetPath) => {
      dialog.showSaveDialog = async () => ({ canceled: false, filePath: targetPath });
    }, destination);
    await page.getByRole("button", { name: "隐私与诊断" }).click();

    await page.getByRole("button", { name: "导出诊断包" }).click();

    await expect(page.getByText("诊断包已保存为 desktop-test.noveldiagnostic")).toBeVisible();
    await expect.poll(() => fs.existsSync(destination)).toBe(true);
    const bytes = fs.readFileSync(destination);
    expect(bytes.length).toBeGreaterThan(100);
    expect(bytes.subarray(0, 2).toString("ascii")).toBe("PK");
    expect(rendererErrors).toEqual([]);
  });

  test("keeps the desktop workflow focused and the conversation columns independently scrollable", async () => {
    await expect(page.getByRole("heading", { level: 1, name: "首页" })).toBeVisible();
    await expect(page.getByRole("button", { name: "创建或选择项目" }).first()).toBeVisible();
    await expect(page.getByRole("button", { exact: true, name: "新建项目" })).toHaveCount(0);
    await expect(page.getByText("阶段 13：发布硬化与封闭测试", { exact: true })).toHaveCount(0);

    await page.getByRole("button", { name: "模型设置" }).click();
    await expect(page).toHaveURL(/#\/settings$/);
    await expect(page.getByRole("heading", { level: 2, name: "添加模型配置" })).toBeVisible();
    await expect(page.getByLabel("Provider 类型")).toHaveCount(0);
    await expect(page.getByLabel("请求超时（秒）")).toHaveCount(0);
    await expect(page.getByLabel("最大输出 Token")).toHaveCount(0);

    const runtime = await page.evaluate(() => window.novelRuntime.getConfig());
    const model = await apiRequest(runtime, "/api/v1/model-configs", {
      method: "POST",
      body: {
        name: "桌面回归 Mock",
        providerType: "mock",
        baseUrl: "mock://local",
        model: "mock-model",
        temperature: 0.3,
        isDefault: true,
      },
    });
    await apiRequest(runtime, `/api/v1/model-configs/${model.localId}/test`, { method: "POST" });
    const project = await apiRequest(runtime, "/api/v1/projects", {
      method: "POST",
      body: {
        title: "桌面三栏回归项目",
        genre: "悬疑",
        tags: ["桌面回归"],
        narrativePerspective: "第三人称",
        pace: "紧凑",
        targetLength: "长篇",
        summary: "用于验证创作对话固定布局和各区域独立滚动。",
        defaultModelConfigId: model.localId,
      },
    });
    const conversations = [];
    for (let index = 1; index <= 24; index += 1) {
      conversations.push(
        await apiRequest(runtime, `/api/v1/projects/${project.localId}/conversations`, {
          method: "POST",
          body: { title: `桌面回归会话 ${String(index).padStart(2, "0")}`, category: "brainstorm" },
        }),
      );
    }
    const selectedConversation = conversations[0];
    for (let index = 1; index <= 12; index += 1) {
      await apiRequest(runtime, `/api/v1/conversations/${selectedConversation.localId}/reply`, {
        accept: "text/event-stream",
        method: "POST",
        body: {
          content: `第 ${index} 条桌面滚动回归消息：补充人物动机、冲突升级、环境细节和章节转折。`.repeat(3),
        },
        responseType: "text",
      });
    }

    await page.reload();
    await expect(page.getByText("后端已连接", { exact: true })).toBeVisible();
    await page.evaluate(
      ({ conversationId, projectId }) => {
        window.location.hash = `#/projects/${encodeURIComponent(projectId)}/conversations/${encodeURIComponent(conversationId)}`;
      },
      { conversationId: selectedConversation.localId, projectId: project.localId },
    );

    await expect(page.getByRole("heading", { level: 2, name: selectedConversation.title })).toBeVisible();
    await expect(page.getByRole("heading", { level: 2, name: project.title })).toBeVisible();
    await expect(page.getByText(model.name, { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "AI 提炼项目内容与阶段" })).toBeVisible();
    await expect(page.getByText("会话信息", { exact: true })).toHaveCount(0);
    await expect(page.getByText("最近生成任务", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "提炼确认" })).toHaveCount(0);

    const layoutBeforeExtraction = await readScrollLayout(page);
    expect(layoutBeforeExtraction.bodyScrollable).toBe(false);
    expect(layoutBeforeExtraction.pageDisplay).toBe("grid");
    expect(layoutBeforeExtraction.columnCount).toBe(3);
    expect(layoutBeforeExtraction.sidebarFixedToViewport).toBe(true);
    expect(layoutBeforeExtraction.conversationListScrollable).toBe(true);
    expect(layoutBeforeExtraction.messageThreadScrollable).toBe(true);

    await page.getByRole("button", { name: "AI 提炼项目内容与阶段" }).click();
    await expect(page.getByText(/已提炼 5 项/)).toBeVisible();
    await expect(page.getByRole("button", { name: "写入项目" }).first()).toBeVisible();

    const scrollOffsets = await page.evaluate(() => {
      const conversationList = document.querySelector(".conversation-list");
      const messageThread = document.querySelector(".message-scroll");
      const inspector = document.querySelector(".conversation-inspector");
      if (!(conversationList instanceof HTMLElement)) throw new Error("会话列表滚动容器不存在");
      if (!(messageThread instanceof HTMLElement)) throw new Error("消息滚动容器不存在");
      if (!(inspector instanceof HTMLElement)) throw new Error("右侧栏滚动容器不存在");
      conversationList.scrollTop = 80;
      messageThread.scrollTop = 80;
      inspector.scrollTop = 80;
      return {
        body: document.scrollingElement?.scrollTop ?? -1,
        conversationList: conversationList.scrollTop,
        inspector: inspector.scrollTop,
        messageThread: messageThread.scrollTop,
        inspectorScrollable: inspector.scrollHeight > inspector.clientHeight,
      };
    });
    expect(scrollOffsets.body).toBe(0);
    expect(scrollOffsets.conversationList).toBeGreaterThan(0);
    expect(scrollOffsets.messageThread).toBeGreaterThan(0);
    expect(scrollOffsets.inspector).toBeGreaterThan(0);
    expect(scrollOffsets.inspectorScrollable).toBe(true);
    expect(rendererErrors).toEqual([]);
  });

  test("manages project skills and an isolated stage workspace through the desktop UI", async () => {
    const runtime = await page.evaluate(() => window.novelRuntime.getConfig());
    const model = await apiRequest(runtime, "/api/v1/model-configs", {
      method: "POST",
      body: {
        name: "阶段工作区 Mock",
        providerType: "mock",
        baseUrl: "mock://local",
        model: "mock-model",
        temperature: 0.3,
        isDefault: true,
      },
    });
    await apiRequest(runtime, `/api/v1/model-configs/${model.localId}/test`, { method: "POST" });
    const project = await apiRequest(runtime, "/api/v1/projects", {
      method: "POST",
      body: {
        title: "阶段桌面回归项目",
        genre: "悬疑",
        tags: ["阶段回归"],
        narrativePerspective: "第三人称",
        pace: "渐进加速",
        targetLength: "长篇",
        summary: "验证项目控制台、阶段独立工作区和项目级 Skill。",
        defaultModelConfigId: model.localId,
      },
    });
    const skill = await apiRequest(runtime, "/api/v1/skills/import", {
      method: "POST",
      body: {
        fileName: "stage-suspense.md",
        content: "# 阶段悬疑节奏\n\n逐步增加未知信息，转折必须由已知线索支撑。",
        category: "写作风格",
        description: "阶段工作区桌面回归 Skill",
      },
    });
    await apiRequest(runtime, `/api/v1/projects/${project.localId}/conversations`, {
      method: "POST",
      body: { title: "项目级独立会话", category: "brainstorm" },
    });

    await page.reload();
    await expect(page.getByText("后端已连接", { exact: true })).toBeVisible();
    await page.evaluate((projectId) => {
      window.location.hash = `#/projects/${encodeURIComponent(projectId)}`;
    }, project.localId);

    await expect(page.getByRole("heading", { level: 2, name: project.title })).toBeVisible();
    await expect(page.getByText("项目准备度", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { level: 3, name: "0%" })).toBeVisible();
    await expect(page.getByRole("button", { exact: true, name: "新建项目" })).toHaveCount(0);

    const skillCheckbox = page.getByRole("checkbox", { name: skill.name });
    await expect(skillCheckbox).not.toBeChecked();
    await skillCheckbox.click();
    await expect(skillCheckbox).toBeChecked();
    await expect
      .poll(async () =>
        (await apiRequest(runtime, `/api/v1/projects/${project.localId}/skills`)).map((item) => item.localId),
      )
      .toEqual([skill.localId]);

    await page.getByRole("button", { name: "添加阶段" }).click();
    await page.getByLabel("阶段名称").fill("第一幕·进入迷城");
    await page.getByLabel("预计章节").fill("12");
    await page.getByLabel("阶段摘要").fill("主角进入迷城并第一次确认循环规则。");
    await page.getByLabel("核心任务").fill("建立规则、制造误判，并留下现实侧线索。");
    await page.getByRole("button", { name: "创建阶段" }).click();

    let stageCard = page.locator(".project-stage-card").filter({ hasText: "第一幕·进入迷城" });
    await expect(stageCard).toBeVisible();
    await expect(stageCard.getByText("准备中", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { level: 3, name: "20%" })).toBeVisible();

    await stageCard.getByRole("button", { name: "编辑" }).click();
    await page.getByLabel("阶段名称").fill("第一幕·迷城入口");
    await page.getByLabel("阶段摘要").fill("主角穿过迷城入口，确认循环规则并主动追查。");
    await page.getByRole("button", { name: "保存修改" }).click();
    stageCard = page.locator(".project-stage-card").filter({ hasText: "第一幕·迷城入口" });
    await expect(stageCard).toBeVisible();

    await stageCard.getByRole("button", { name: "进入阶段" }).click();
    await expect(page).toHaveURL(/#\/projects\/[^/]+\/stages\/[^/]+$/);
    await expect(page.getByRole("heading", { level: 2, name: "第一幕·迷城入口" })).toBeVisible();
    const stageNavigation = page.getByRole("navigation", { name: "阶段工作区" });
    await expect(stageNavigation.getByRole("button", { name: "阶段控制台" })).toHaveAttribute("aria-current", "page");
    await expect(page.getByText("用于讨论当前阶段", { exact: true })).toBeVisible();
    await expect(page.getByText("六类阶段背景", { exact: true })).toBeVisible();
    await expect(page.getByText("基于对话和背景", { exact: true })).toBeVisible();

    await stageNavigation.getByRole("button", { name: "阶段对话" }).click();
    await page.getByRole("button", { name: "创建会话" }).click();
    await page.getByLabel("会话标题").fill("阶段专属对话");
    await page.getByRole("button", { exact: true, name: "创建" }).click();
    await expect(page.getByRole("heading", { level: 2, name: "阶段专属对话" })).toBeVisible();
    await expect(page.getByText("项目级独立会话", { exact: true })).toHaveCount(0);

    await page.getByLabel("发送给创作助手").fill("这个阶段的循环规则如何通过人物选择逐步揭示？");
    await page.getByRole("button", { exact: true, name: "发送" }).click();
    await expect(page.locator(".chat-message.user")).toHaveCount(1);
    await expect(page.locator(".chat-message.assistant:not(.provisional)")).toHaveCount(1);
    await expect(page.getByText("回复已完整保存到本地历史。", { exact: true })).toBeVisible();

    await stageNavigation.getByRole("button", { name: "背景管理" }).click();
    await page.getByRole("button", { name: "手动添加" }).click();
    await page.getByLabel("标题").fill("迷城循环规则");
    await page.getByLabel("类型").selectOption("rule");
    await page.getByLabel("内容").fill("每次错误选择都会让入口后退一层，只有主动承认误判才能前进。");
    await page.getByRole("button", { name: "保存背景" }).click();
    await expect(page.getByRole("heading", { level: 4, name: "迷城循环规则" })).toBeVisible();

    const [stage] = await apiRequest(runtime, `/api/v1/projects/${project.localId}/stages`);
    for (let index = 1; index <= 16; index += 1) {
      await apiRequest(runtime, `/api/v1/stages/${stage.localId}/background-items`, {
        method: "POST",
        body: {
          name: `滚动背景 ${String(index).padStart(2, "0")}`,
          category: index % 2 === 0 ? "worldview" : "note",
          summary: "",
          content: "用于验证阶段背景区域独立滚动，不带动主任务栏和整个窗口。",
          status: "approved",
          importance: 50,
        },
      });
    }
    const otherStage = await apiRequest(runtime, `/api/v1/projects/${project.localId}/stages`, {
      method: "POST",
      body: {
        stageNumber: 2,
        name: "第二幕·现实追兵",
        summary: "用于验证阶段章节隔离。",
        coreTask: "推进另一阶段。",
        expectedChapterCount: 1,
        transitionFrom: "离开迷城",
        transitionTo: "追查现实线索",
        status: "draft",
      },
    });
    const otherPlanning = await apiRequest(runtime, `/api/v1/stages/${otherStage.localId}/planning`, {
      method: "PUT",
      body: {
        stageGoal: "进入现实追查。",
        startState: "主角离开迷城。",
        endState: "发现现实追兵。",
        coreConflict: "现实证据与梦境记忆冲突。",
        mainLine: "沿现实痕迹追查。",
        mainCharacters: "主角、现实追兵",
        keyEvents: "发现现实身份。",
        worldProgression: "梦境规则影响现实。",
        foreshadowingPlan: "留下下一阶段入口。",
        emotionCurve: "警觉—确认",
        styleGuide: "现实悬疑",
        endingHook: "追兵主动现身。",
        chapterCount: 1,
        notes: "隔离回归数据。",
        userInstruction: "",
        status: "approved",
      },
    });
    const otherChapterTitle = "其他阶段章节·不应显示";
    await apiRequest(runtime, `/api/v1/projects/${project.localId}/chapter-plans`, {
      method: "POST",
      body: {
        stagePlanId: otherPlanning.localId,
        chapterNumber: 1,
        title: otherChapterTitle,
        chapterGoal: "验证章节隔离。",
        conflict: "",
        characters: "",
        keyEvents: "",
        revealedInfo: "",
        foreshadowingPlan: "",
        endingHook: "",
        notes: "",
        status: "approved",
      },
    });
    await page.reload();
    await expect(page.getByRole("heading", { level: 2, name: "第一幕·迷城入口" })).toBeVisible();
    await expect(page.locator(".background-card")).toHaveCount(17);
    const stageScroll = await readStageScrollLayout(page);
    expect(stageScroll.bodyScrollable).toBe(false);
    expect(stageScroll.regionScrollable).toBe(true);
    expect(stageScroll.regionOffset).toBeGreaterThan(0);
    expect(stageScroll.sidebarFixedToViewport).toBe(true);

    await page.getByRole("navigation", { name: "阶段工作区" }).getByRole("button", { name: "阶段规划" }).click();
    await expect(page.getByRole("heading", { level: 3, name: "阶段规划" })).toBeVisible();
    await page.getByLabel("本次额外补充").fill("中段加入一次由主角主动选择造成的误判。");
    await page.getByRole("button", { name: "生成规划" }).click();
    await expect(
      page.getByText("已根据阶段对话、已确认背景和本次补充生成规划。你可以继续修改。", { exact: true }),
    ).toBeVisible();
    await expect(page.getByLabel("阶段目标")).toHaveValue("确认梦境规则并做出不可逆选择。");
    await page.getByLabel("阶段目标").fill("确认迷城规则，并让主角主动承担误判后果。");
    await page.locator(".stage-planning-page select").selectOption("approved");
    await page.getByRole("button", { name: "保存规划" }).click();
    await expect(page.getByText("阶段规划已保存。", { exact: true })).toBeVisible();

    await page.getByRole("navigation", { name: "阶段工作区" }).getByRole("button", { name: "写作" }).click();
    await expect(page.getByRole("heading", { level: 3, name: "生成章节结构" })).toBeVisible();
    await expect(page.getByText(otherChapterTitle, { exact: true })).toHaveCount(0);
    await page
      .getByPlaceholder("本次拆章的额外要求，例如每三章安排一个小高潮。")
      .fill("每四章安排一次小高潮，保持线索递进。");
    await page.getByRole("button", { name: "生成章节结构" }).click();
    await expect(page.getByRole("heading", { level: 3, name: "审阅章节结构" })).toBeVisible();
    await expect(page.locator(".stage-chapter-list article")).toHaveCount(12);
    await expect(page.getByRole("heading", { exact: true, level: 4, name: "梦境线索 1" })).toBeVisible();
    await expect(page.getByText(otherChapterTitle, { exact: true })).toHaveCount(0);

    await page.getByRole("button", { name: "确认全部章节" }).click();
    const embeddedWriting = page.locator(".stage-writing-page .writing-page");
    await expect(embeddedWriting).toBeVisible();
    const chapterNavigator = embeddedWriting.getByRole("complementary", { name: "章节列表" });
    await expect(chapterNavigator.locator(".chapter-nav-list li")).toHaveCount(12);
    await expect(chapterNavigator.getByText(otherChapterTitle, { exact: true })).toHaveCount(0);
    await expect(
      embeddedWriting.locator(".writing-editor").getByRole("heading", { exact: true, level: 2, name: "梦境线索 1" }),
    ).toBeVisible();
    await expect(embeddedWriting.locator(".writing-page-header")).toHaveCount(0);

    const writingInspector = embeddedWriting.locator(".writing-inspector");
    await expect(writingInspector.getByText("项目级继承", { exact: true })).toBeVisible();
    await expect(writingInspector.getByRole("heading", { level: 3, name: "本次使用的 Skill" })).toBeVisible();
    await expect(writingInspector.getByText(skill.name, { exact: true })).toBeVisible();
    await expect(writingInspector.getByRole("checkbox")).toHaveCount(0);
    await expect(embeddedWriting.locator(".skill-selector")).toHaveCount(0);

    const currentStageChapters = await apiRequest(
      runtime,
      `/api/v1/projects/${project.localId}/chapters?stageId=${encodeURIComponent(stage.localId)}`,
    );
    const otherStageChapters = await apiRequest(
      runtime,
      `/api/v1/projects/${project.localId}/chapters?stageId=${encodeURIComponent(otherStage.localId)}`,
    );
    expect(currentStageChapters).toHaveLength(12);
    expect(otherStageChapters).toHaveLength(1);
    expect(otherStageChapters[0].title).toBe(otherChapterTitle);

    await page.getByRole("button", { name: "返回项目" }).click();
    stageCard = page.locator(".project-stage-card").filter({ hasText: "第一幕·迷城入口" });
    await expect(stageCard).toBeVisible();
    await expect(stageCard.getByText("17 背景", { exact: true })).toBeVisible();
    await expect(stageCard.getByText("1 对话", { exact: true })).toBeVisible();
    await expect(stageCard.getByText("规划已生成", { exact: true })).toBeVisible();
    await expect(page.getByRole("checkbox", { name: skill.name })).toBeChecked();
    expect(rendererErrors).toEqual([]);
  });
});

async function apiRequest(runtime, route, options = {}) {
  const response = await fetch(`${runtime.apiBaseUrl}${route}`, {
    method: options.method ?? "GET",
    headers: {
      Accept: options.accept ?? "application/json",
      Authorization: `Bearer ${runtime.authToken}`,
      "Content-Type": "application/json",
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const text = await response.text();
  if (!response.ok) throw new Error(`${options.method ?? "GET"} ${route} failed: ${response.status} ${text}`);
  if (options.responseType === "text" || !text) return text;
  return JSON.parse(text);
}

async function readScrollLayout(page) {
  return page.evaluate(() => {
    const pageElement = document.querySelector(".conversation-page");
    const appSidebar = document.querySelector(".sidebar");
    const conversationSidebar = document.querySelector(".conversation-sidebar");
    const messageThread = document.querySelector(".message-scroll");
    const inspector = document.querySelector(".conversation-inspector");
    const conversationList = document.querySelector(".conversation-list");
    if (!(pageElement instanceof HTMLElement)) throw new Error("创作对话页面不存在");
    if (!(appSidebar instanceof HTMLElement)) throw new Error("主任务栏不存在");
    if (!(conversationSidebar instanceof HTMLElement)) throw new Error("会话栏不存在");
    if (!(messageThread instanceof HTMLElement)) throw new Error("消息滚动容器不存在");
    if (!(inspector instanceof HTMLElement)) throw new Error("右侧栏不存在");
    if (!(conversationList instanceof HTMLElement)) throw new Error("会话列表滚动容器不存在");
    const sidebarBox = appSidebar.getBoundingClientRect();
    return {
      bodyScrollable: document.documentElement.scrollHeight > document.documentElement.clientHeight,
      columnCount: getComputedStyle(pageElement).gridTemplateColumns.split(" ").length,
      conversationListScrollable: conversationList.scrollHeight > conversationList.clientHeight,
      messageThreadScrollable: messageThread.scrollHeight > messageThread.clientHeight,
      pageDisplay: getComputedStyle(pageElement).display,
      sidebarFixedToViewport: Math.abs(sidebarBox.top) < 1 && Math.abs(sidebarBox.bottom - window.innerHeight) < 1,
    };
  });
}

async function readStageScrollLayout(page) {
  return page.evaluate(() => {
    const appSidebar = document.querySelector(".sidebar");
    const region = document.querySelector(".stage-workspace-content");
    if (!(appSidebar instanceof HTMLElement)) throw new Error("主任务栏不存在");
    if (!(region instanceof HTMLElement)) throw new Error("阶段内容滚动容器不存在");
    const sidebarBox = appSidebar.getBoundingClientRect();
    region.scrollTop = 120;
    return {
      bodyScrollable: document.documentElement.scrollHeight > document.documentElement.clientHeight,
      regionOffset: region.scrollTop,
      regionScrollable: region.scrollHeight > region.clientHeight,
      sidebarFixedToViewport: Math.abs(sidebarBox.top) < 1 && Math.abs(sidebarBox.bottom - window.innerHeight) < 1,
    };
  });
}
