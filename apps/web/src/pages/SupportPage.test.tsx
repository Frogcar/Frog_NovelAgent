import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SupportPage } from "./SupportPage";

const portabilityMocks = vi.hoisted(() => ({
  createDiagnosticBundle: vi.fn(),
  saveWithDesktopDialog: vi.fn(),
}));

vi.mock("../api/portability", () => portabilityMocks);

describe("SupportPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.novelRuntime = {} as Window["novelRuntime"];
    portabilityMocks.createDiagnosticBundle.mockResolvedValue({
      fileName: "diagnostic.noveldiagnostic",
      bytes: new Uint8Array([1, 2, 3]),
    });
    portabilityMocks.saveWithDesktopDialog.mockResolvedValue({ canceled: false, fileName: "saved.noveldiagnostic" });
  });

  it("explains model transmission boundaries and exports a diagnostic bundle", async () => {
    const user = userEvent.setup();
    render(<SupportPage />);

    expect(screen.getByText("当前会话历史和本次输入。")).toBeInTheDocument();
    expect(screen.getByText(/不包含正文、标题、对话/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "导出诊断包" }));

    await waitFor(() => expect(portabilityMocks.createDiagnosticBundle).toHaveBeenCalledOnce());
    expect(portabilityMocks.saveWithDesktopDialog).toHaveBeenCalledWith(
      expect.objectContaining({ fileName: "diagnostic.noveldiagnostic" }),
    );
    expect(await screen.findByText(/诊断包已保存为 saved.noveldiagnostic/)).toBeInTheDocument();
  });

  it("states that feedback remains local without a configured destination", () => {
    render(<SupportPage />);
    expect(screen.getByText(/当前尚未配置对外反馈地址/)).toBeInTheDocument();
    expect((screen.getByLabelText("反馈模板") as HTMLTextAreaElement).value).toContain("操作步骤");
  });

  it("stops before requesting diagnostics outside the Windows desktop runtime", async () => {
    const user = userEvent.setup();
    window.novelRuntime = undefined;
    render(<SupportPage />);

    await user.click(screen.getByRole("button", { name: "导出诊断包" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("诊断包只能在 Windows 桌面应用中导出");
    expect(portabilityMocks.createDiagnosticBundle).not.toHaveBeenCalled();
  });
});
