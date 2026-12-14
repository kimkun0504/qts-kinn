import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { RunRow } from "../lib/api";
import { isSuccess, ResultBadge } from "./Verdict";

const lead = (lead_verdict: RunRow["lead_verdict"]) => ({ kind: "lead", targets: null, fill_check_passed: null, lead_verdict }) as unknown as RunRow;

describe("a lead run's result", () => {
  it("shows its verdict on the frozen bar, not an empty cell", () => {
    render(<ResultBadge run={lead("too thin")} />);
    expect(screen.getByText("Too few trades")).toBeTruthy();
  });

  it("counts as a success only when it passed", () => {
    expect(isSuccess(lead("pass"))).toBe(true);
    expect(isSuccess(lead("fail"))).toBe(false);
    expect(isSuccess(lead(null))).toBe(false);
  });
});
