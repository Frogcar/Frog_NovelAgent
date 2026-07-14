import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { BackendRecoveryBanner } from "./BackendRecoveryBanner";

describe("BackendRecoveryBanner", () => {
  it("explains data safety and provides a keyboard-accessible restart action", async () => {
    const user = userEvent.setup();
    const onRestart = vi.fn();
    render(<BackendRecoveryBanner message="本地后端意外退出。" onRestart={onRestart} restarting={false} />);

    expect(screen.getByRole("alert")).toHaveTextContent("已经提交的数据仍安全保存在本机");
    await user.tab();
    expect(screen.getByRole("button", { name: "重启本地服务" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(onRestart).toHaveBeenCalledOnce();
  });
});
