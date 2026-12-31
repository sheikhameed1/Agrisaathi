import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LargePinKeypad } from "../components/auth/LargePinKeypad";

describe("LargePinKeypad", () => {
  it("appends digits up to maxLength and handles backspace", () => {
    const onChange = vi.fn();
    render(<LargePinKeypad value="12" onChange={onChange} maxLength={6} />);

    fireEvent.click(screen.getByRole("button", { name: "5" }));
    expect(onChange).toHaveBeenCalledWith("125");

    fireEvent.click(screen.getByRole("button", { name: "Backspace" }));
    expect(onChange).toHaveBeenCalledWith("1");

    fireEvent.click(screen.getByRole("button", { name: "Clear PIN" }));
    expect(onChange).toHaveBeenCalledWith("");
  });
});
