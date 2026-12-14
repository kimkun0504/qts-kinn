import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RunListRow } from "../lib/lab";
import { ErrorBoundary, isStaleChunk, reloadOnce } from "./ErrorBoundary";
import { finished, queueOf } from "./RunningRuns";
import { Shortcuts } from "./Shortcuts";

afterEach(cleanup);

const run = (run_id: string, state: RunListRow["state"]): RunListRow => ({
  run_id,
  algorithm: "mine",
  description: "",
  created_at: "",
  state,
  stage: null,
  error: null,
  trial: true,
  period: null,
  headline: null,
});

describe("the shell", () => {
  it("notices runs that were going and have ended", () => {
    const before = [run("a", "running"), run("b", "queued"), run("c", "complete")];
    const now = [run("a", "complete"), run("b", "running"), run("c", "complete"), run("d", "failed")];
    expect(finished(before, now).map((r) => r.run_id)).toEqual(["a"]);
  });

  it("counts a waiting run as going and names the queue", () => {
    expect(finished([run("a", "waiting")], [run("a", "cancelled")]).map((r) => r.run_id)).toEqual(["a"]);
    expect(queueOf([run("c", "waiting"), run("b", "waiting"), run("a", "running")])).toMatchObject({ run: { run_id: "a" }, label: "Running mine", behind: 2 });
    expect(queueOf([run("c", "waiting"), run("b", "waiting"), run("a", "complete")])).toMatchObject({ run: { run_id: "b" }, label: "2 Lab runs waiting", behind: 0 });
    expect(queueOf([run("a", "complete")])).toBeNull();
  });

  it("lists the shortcuts and closes on Escape", () => {
    const onClose = vi.fn();
    render(<Shortcuts open onClose={onClose} />);
    expect(screen.getByRole("dialog", { name: "Keyboard shortcuts" })).toBeTruthy();
    expect(screen.getByText("Go to Screener")).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("keeps a page's error inside the page", () => {
    const Broken = () => {
      throw new Error("bad numbers");
    };
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    render(
      <ErrorBoundary>
        <Broken />
      </ErrorBoundary>,
    );
    expect(screen.getByText("This page stopped with an error")).toBeTruthy();
    expect(screen.getByText("bad numbers")).toBeTruthy();
  });

  it("reloads once for a file a rebuild renamed, never in a loop", () => {
    expect(isStaleChunk(new Error("Failed to fetch dynamically imported module: http://x/assets/Lab-1.js"))).toBe(true);
    expect(isStaleChunk(new Error("bad numbers"))).toBe(false);
    const kept = new Map<string, string>();
    const storage = { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v) };
    expect(reloadOnce(100_000, storage)).toBe(true);
    expect(reloadOnce(110_000, storage)).toBe(false);
    expect(reloadOnce(140_000, storage)).toBe(true);
  });
});
