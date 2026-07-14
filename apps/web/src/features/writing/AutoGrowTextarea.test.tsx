import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { AutoGrowTextarea } from "./AutoGrowTextarea";

describe("AutoGrowTextarea", () => {
  it("resizes to match wrapped content", () => {
    render(<ControlledTextarea />);
    const textarea = screen.getByRole("textbox", { name: "补充要求" });
    Object.defineProperty(textarea, "scrollHeight", { configurable: true, value: 84 });

    fireEvent.change(textarea, { target: { value: "需要自动换行的较长补充要求" } });

    expect(textarea).toHaveValue("需要自动换行的较长补充要求");
    expect(textarea).toHaveStyle({ height: "84px" });
  });
});

function ControlledTextarea() {
  const [value, setValue] = useState("");
  return <AutoGrowTextarea aria-label="补充要求" onChange={(event) => setValue(event.target.value)} value={value} />;
}
