import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ProportionInput } from "./ProportionInput";

describe("ProportionInput", () => {
  it("drops the zero left by clearing a field before typing a new share", async () => {
    const user = userEvent.setup();
    render(<ProportionInput total={6} />);
    const workshop = screen.getByLabelText("Taller");

    await user.clear(workshop);
    expect(workshop).toHaveValue(0);

    await user.type(workshop, "30");
    expect(workshop).toHaveDisplayValue("30");
    expect(screen.getByText("Suma 105 %: ajusta hasta llegar a 100 %")).toBeInTheDocument();
  });
});
