import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppSidebar } from "./AppSidebar";

describe("AppSidebar", () => {
  it("exposes the active page to assistive technology", () => {
    render(<AppSidebar activeRoute="support" health={null} healthError={null} onNavigate={vi.fn()} />);

    expect(screen.getByRole("button", { name: "隐私与诊断" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "首页" })).not.toHaveAttribute("aria-current");
    expect(screen.queryByRole("button", { name: "提炼确认" })).not.toBeInTheDocument();
  });
});
