import { describe, expect, it } from "vitest";
import { frameFor } from "./TradeCharts";

describe("frameFor", () => {
  it("keeps the wide frame for trades held for weeks", () => {
    expect(frameFor([-0.3, 0.1, 0.6, 0.9, -0.1]).step).toBe(0.1);
  });
  it("narrows for overnight returns, so they are not one or two bars", () => {
    const overnight = Array.from({ length: 100 }, (_, i) => (i - 50) / 1000);
    expect(frameFor(overnight).step).toBe(0.02);
  });
  it("keeps the wide frame when more than one trade in twenty falls outside", () => {
    const mixed = [...Array.from({ length: 90 }, () => 0.01), ...Array.from({ length: 10 }, () => 0.8)];
    expect(frameFor(mixed).step).toBe(0.1);
  });
  it("has a frame for no trades", () => {
    expect(frameFor([]).step).toBe(0.1);
  });
});
