import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { makeModelConfig } from "../test/fixtures";
import { SettingsPage } from "./SettingsPage";

const apiMocks = vi.hoisted(() => ({
  archiveModelConfig: vi.fn(),
  createModelConfig: vi.fn(),
  testModelConfig: vi.fn(),
  updateModelConfig: vi.fn(),
}));

vi.mock("../api/client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/client")>()),
  ...apiMocks,
}));

describe("SettingsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMocks.createModelConfig.mockResolvedValue(makeModelConfig());
    apiMocks.updateModelConfig.mockResolvedValue(makeModelConfig());
    apiMocks.archiveModelConfig.mockResolvedValue(undefined);
    apiMocks.testModelConfig.mockResolvedValue({
      success: true,
      testedAt: "2026-07-10T02:00:00+00:00",
      providerType: "mock",
      model: "mock-model",
      modelInfo: { modelId: "mock-model", displayName: "内置 Mock 模型", ownedBy: "novel-agent" },
      capabilities: makeModelConfig().capabilities,
      errorCode: null,
      message: "连接成功，模型可以使用。",
      retryable: false,
    });
  });

  it("creates an OpenAI-compatible config without exposing provider or request limits", async () => {
    const user = userEvent.setup();
    const refresh = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(<SettingsPage modelConfigs={[]} onSaved={refresh} />);

    expect(screen.queryByLabelText("Provider 类型")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("请求超时（秒）")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("最大输出 Token")).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("配置名称"), "写作模型");
    await user.type(screen.getByLabelText("API Key"), "sk-test-only");
    await user.type(screen.getByLabelText("模型名"), "writer-model");
    await user.click(screen.getByRole("button", { name: "保存配置" }));

    await waitFor(() =>
      expect(apiMocks.createModelConfig).toHaveBeenCalledWith(
        expect.objectContaining({
          apiKey: "sk-test-only",
          baseUrl: "https://api.openai.com/v1",
          model: "writer-model",
        }),
      ),
    );
    expect(apiMocks.createModelConfig.mock.calls[0][0]).not.toHaveProperty("providerType");
    expect(apiMocks.createModelConfig.mock.calls[0][0]).not.toHaveProperty("maxTokens");
    expect(apiMocks.createModelConfig.mock.calls[0][0]).not.toHaveProperty("requestTimeoutSeconds");

    rerender(<SettingsPage modelConfigs={[makeModelConfig({ name: "写作模型" })]} onSaved={refresh} />);
    await user.click(screen.getByRole("button", { name: "测试连接" }));
    await waitFor(() => expect(apiMocks.testModelConfig).toHaveBeenCalledWith("model-1"));
    expect(await screen.findByText("连接成功，模型可以使用。")).toBeInTheDocument();
  });

  it("never renders the full key and leaves it blank when editing", async () => {
    const user = userEvent.setup();
    const fullKey = "sk-this-must-never-appear";
    render(
      <SettingsPage
        modelConfigs={[
          makeModelConfig({ apiKeyConfigured: true, apiKeyMasked: "••••pear", providerType: "openai_compatible" }),
        ]}
        onSaved={vi.fn().mockResolvedValue(undefined)}
      />,
    );

    expect(screen.queryByText(fullKey)).not.toBeInTheDocument();
    expect(screen.getByText("••••pear")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "编辑" }));
    expect(screen.getByLabelText("API Key")).toHaveValue("");
    expect(document.body.textContent).not.toContain(fullKey);
  });

  it("confirms archive before changing linked project availability", async () => {
    const user = userEvent.setup();
    render(<SettingsPage modelConfigs={[makeModelConfig()]} onSaved={vi.fn().mockResolvedValue(undefined)} />);

    await user.click(screen.getByRole("button", { name: "归档" }));
    expect(screen.getByRole("dialog", { name: "归档这个模型配置？" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "确认归档" }));
    await waitFor(() => expect(apiMocks.archiveModelConfig).toHaveBeenCalledWith("model-1"));
  });
});
