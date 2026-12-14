import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { DataTable } from "./DataTable";
import { Skeleton, SkeletonRows } from "./Skeleton";

afterEach(cleanup);

describe("loading placeholders", () => {
  it("announce what is loading once, and hide their shapes from screen readers", () => {
    const { container } = render(<Skeleton label="Loading the run…" stats={3} rows={2} />);
    expect(screen.getByRole("status").textContent).toBe("Loading the run…");
    const shapes = container.querySelector('[aria-hidden="true"]');
    expect(shapes?.className).toContain("motion-safe:animate-pulse");
    expect(shapes?.querySelectorAll(".bg-line").length).toBe(3 * 2 + 1 + 2);
  });

  it("draw lines only for a list", () => {
    const { container } = render(<SkeletonRows label="Loading the studies…" rows={4} />);
    expect(container.querySelectorAll(".h-3\\.5").length).toBe(4);
    expect(container.querySelector(".h-6")).toBeNull();
  });

  it("stand in for a table's rows while they load, not its empty message", () => {
    const columns = [{ key: "a", header: "A", render: (r: { a: string }) => r.a }];
    const { rerender } = render(<DataTable columns={columns} rows={[]} rowKey={(r) => r.a} empty="No trades match." loading />);
    expect(screen.getByRole("status").textContent).toBe("Loading the rows…");
    expect(screen.queryByText("No trades match.")).toBeNull();
    rerender(<DataTable columns={columns} rows={[]} rowKey={(r) => r.a} empty="No trades match." loading={false} />);
    expect(screen.getByText("No trades match.")).toBeTruthy();
  });
});
