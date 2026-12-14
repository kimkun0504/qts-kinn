import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { LabSettings, RunDetail, StockRow } from "../lib/lab";
import { Lab } from "./Lab";

afterEach(cleanup);

// jsdom does not lay text out; the editor measures it.
beforeAll(() => {
  const empty = () => ({ length: 0, item: () => null, [Symbol.iterator]: [][Symbol.iterator] }) as unknown as DOMRectList;
  Range.prototype.getClientRects = empty;
  Range.prototype.getBoundingClientRect = () => new DOMRect();
});

const DEFAULTS: LabSettings = {
  period: "search",
  start: null,
  end: null,
  universe: { min_market_cap: 50e6, max_market_cap: null, min_price: 2, min_dollar_volume: 250_000, exclude_blank_checks: false },
  entry: { mode: "signal", top_n: 10, rank_order: "highest" },
  exit: { hold_days: 20, stop_loss: null, take_profit: null },
  book: { position_size: 2000, max_positions: 20 },
};
const RUN = "20261118T190102Z_two_up_1a2b3c4d";
const CODE = "def signal(data):\n    return data.returns > 0\n";
const stock = (ticker: string, profit: number): StockRow => ({
  ticker,
  name: `${ticker} Inc`,
  sector: "Energy",
  trades: 2,
  wins: profit > 0 ? 2 : 0,
  win_rate: profit > 0 ? 1 : 0,
  mean_net: profit / 4000,
  total_net: profit / 2000,
  profit,
  book_trades: 2,
  book_profit: profit,
  mean_over: 0,
  best: 0.1,
  worst: -0.1,
  last_entry: "2015-06-01",
});
const detail: RunDetail = {
  run_id: RUN,
  status: { state: "complete", stage: "Done", progress: 1 },
  manifest: { algorithm: "two_up", description: "", created_at: "2026-11-18T19:01:02+00:00", code_sha256: "a".repeat(64), data_build_id: "b1" },
  summary: {
    trades: 4,
    headline: "4 trades, +1.00% a trade after costs",
    lookahead: { passed: false, checked: ["2015-03-02"], detail: "signal(data) changed when the data was cut off" },
    mean_net: 0.01,
    mean_net_2x: -0.002,
    fragile: true,
    win_rate: 0.5,
    stocks: 2,
    taken: 4,
    skipped: 0,
    book_profit: 80,
    capital: 40000,
    exits: { hold: 4 },
    histogram: { edges: [-0.5, 0, 0.5], counts: [1, 3] },
    settings: DEFAULTS,
    trial_number: 1,
  },
};
const routes: Record<string, unknown> = {
  "/api/lab/meta": {
    fields: [{ name: "close", description: "The close", known: "that day" }],
    periods: [{ name: "search", start: "2010-01-01", end: "2017-12-31", label: "2010–2017 (search years)" }],
    defaults: DEFAULTS,
    last_entry: "2023-10-13",
    max_hold: 250,
    max_code: 200000,
    active_run: null,
    folder: "/x/lab",
  },
  "/api/lab/templates": [],
  "/api/lab/algorithms": [{ name: "two_up", description: "Two up days", updated: "2026-11-18T19:00:00Z", runs: 1, trials: 1, last_run: null }],
  "/api/lab/algorithms/two_up": { name: "two_up", code: CODE, description: "", settings_in_code: null },
  "/api/lab/algorithms/two_up/history": [{ version: "20261118T204100000000Z", saved_at: "2026-11-18T20:41:00+00:00", lines: 2, characters: 40, first_line: "def signal(data): # the old one" }],
  "/api/lab/algorithms/two_up/history/20261118T204100000000Z": { version: "20261118T204100000000Z", code: "def signal(data): # the old one\n    return data.close > 0\n" },
  "/api/lab/runs?algorithm=two_up": [
    {
      run_id: RUN,
      algorithm: "two_up",
      description: "",
      created_at: "2026-11-18T19:01:02+00:00",
      state: "complete",
      stage: "Done",
      error: null,
      trial: true,
      period: "2010–2017",
      headline: "4 trades",
    },
  ],
  [`/api/lab/runs/${RUN}`]: detail,
  [`/api/lab/runs/${RUN}/stocks`]: [stock("WIN", 120), stock("LOSE", -40)],
  [`/api/lab/runs/${RUN}/equity`]: { dates: ["2015-01-02", "2015-01-05"], profit: [0, 80], drawdown: [0, 0], spy: [0, 10], positions: [1, 1], capital: 40000 },
};

let calls: { url: string; init?: RequestInit }[] = [];
let findings: unknown[] = [];
beforeEach(() => {
  calls = [];
  findings = [];
  localStorage.clear();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, init });
      if (url === "/api/lab/check") return new Response(JSON.stringify({ findings }));
      if (url === "/api/lab/library") return new Response(JSON.stringify([]));
      if (url.includes("/trades?")) return new Response(JSON.stringify({ total: 1, offset: 0, limit: 100, rows: [] }));
      if (url === "/api/lab/session") return new Response(JSON.stringify({ token: "tok" }));
      if (init?.method === "POST") return new Response(JSON.stringify({ run_id: RUN, status: { state: "queued" } }), { status: 202 });
      const found = routes[url];
      return found === undefined ? new Response(JSON.stringify({ error: "no" }), { status: 404 }) : new Response(JSON.stringify(found));
    }),
  );
});

describe("the Lab", () => {
  it("shows the algorithm, its warnings and its best and worst stocks", async () => {
    render(<Lab name="two_up" onOpen={() => undefined} />);
    expect(await screen.findByRole("heading", { name: "two_up" })).toBeTruthy();
    expect(await screen.findByText("The code looks ahead")).toBeTruthy();
    expect(screen.getByText("Fragile")).toBeTruthy();
    expect(await screen.findByText("Best stocks")).toBeTruthy();
    expect(screen.getAllByText("WIN").length).toBeGreaterThan(0);
    expect(screen.getAllByText("LOSE").length).toBeGreaterThan(0);
  });

  it("opens a stock's trades from the stocks table", async () => {
    render(<Lab name="two_up" onOpen={() => undefined} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Stocks/ }));
    const panel = (await screen.findByText("Every stock it traded")).closest("section") as HTMLElement;
    expect(within(panel).getByRole("link", { name: "LOSE" }).getAttribute("href")).toBe("#/stock/LOSE/2015-06-01");
    fireEvent.click(within(panel).getByText("LOSE Inc"));
    expect(await screen.findByText("Trades in LOSE")).toBeTruthy();
    await waitFor(() => expect(calls.some((c) => c.url.includes("/trades?ticker=LOSE"))).toBe(true));
  });

  it("runs with the token and only the settings that changed", async () => {
    const onOpen = vi.fn();
    render(<Lab name="two_up" onOpen={onOpen} />);
    fireEvent.change(await screen.findByLabelText(/Hold/), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    await waitFor(() => expect(onOpen).toHaveBeenCalledWith("two_up", RUN));
    const post = calls.find((c) => c.init?.method === "POST");
    expect((post?.init?.headers as Record<string, string>)["X-Kinn-Token"]).toBe("tok");
    expect(JSON.parse(String(post?.init?.body))).toEqual({ algorithm: "two_up", code: CODE, settings: { exit: { hold_days: 5 } } });
  });

  it("asks before running the same code and settings again, and runs on a yes", async () => {
    const onOpen = vi.fn();
    const fetched = globalThis.fetch as ReturnType<typeof vi.fn>;
    const inner = fetched.getMockImplementation()!;
    fetched.mockImplementation(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST" && url === "/api/lab/runs" && !JSON.parse(String(init.body)).again) {
        calls.push({ url, init });
        return new Response(JSON.stringify({ error: "This code with these settings has run before, with the same result. Running it again adds a trial.", ran_before: RUN }), { status: 409 });
      }
      return inner(url, init);
    });
    render(<Lab name="two_up" onOpen={onOpen} />);
    await waitFor(() => expect((screen.getByRole("button", { name: "Run" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText(/has run before/)).toBeTruthy();
    expect(onOpen).not.toHaveBeenCalledWith("two_up", RUN);
    fireEvent.click(screen.getByRole("button", { name: "Run again" }));
    await waitFor(() => expect(onOpen).toHaveBeenCalledWith("two_up", RUN));
    const posts = calls.filter((c) => c.init?.method === "POST" && c.url === "/api/lab/runs");
    expect(JSON.parse(String(posts.at(-1)?.init?.body)).again).toBe(true);
  });

  it("sends a sweep and says how many settings it runs", async () => {
    const onOpen = vi.fn();
    render(<Lab name="two_up" onOpen={onOpen} />);
    fireEvent.change(await screen.findByLabelText("Try several"), { target: { value: "exit.hold_days" } });
    fireEvent.change(screen.getByLabelText(/Values/), { target: { value: "5, 10, 20" } });
    expect(screen.getByText("3 settings on the same signals; each counts as a trial.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Run 3" }));
    await waitFor(() => expect(onOpen).toHaveBeenCalledWith("two_up", RUN));
    const post = calls.find((c) => c.init?.method === "POST" && c.url.endsWith("/runs"));
    expect(JSON.parse(String(post?.init?.body)).sweep).toEqual({ field: "exit.hold_days", values: [5, 10, 20] });
  });

  it("lists the algorithms without opening one, and opens one on a click", async () => {
    const onOpen = vi.fn();
    render(<Lab onOpen={onOpen} />);
    fireEvent.click(await screen.findByText("two_up"));
    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onOpen).toHaveBeenCalledWith("two_up", undefined);
  });

  it("goes back to the list from an algorithm", async () => {
    const onOpen = vi.fn();
    render(<Lab name="two_up" onOpen={onOpen} />);
    fireEvent.click(await screen.findByRole("button", { name: "Lab" }));
    expect(onOpen).toHaveBeenCalledWith(undefined, undefined);
  });

  it("blocks Run while the code check finds an error, and says where", async () => {
    findings = [{ severity: "error", message: "Syntax error: invalid syntax", line: 1, column: 0, end_line: 1, end_column: 3 }];
    render(<Lab name="two_up" onOpen={() => undefined} />);
    expect(await screen.findByText(/1 error, line 1/, undefined, { timeout: 3000 })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText(/Fix line 1 first/)).toBeTruthy();
    expect(calls.some((c) => c.url === "/api/lab/runs" && c.init?.method === "POST")).toBe(false);
  });

  it("never writes a field into the code: the Data tab only shows and copies", async () => {
    const writeText = vi.fn(() => Promise.resolve());
    Object.assign(navigator, { clipboard: { writeText } });
    render(<Lab name="two_up" onOpen={() => undefined} />);
    const editor = await screen.findByRole("textbox", { name: "two_up.py" });
    const before = editor.textContent;
    fireEvent.click(screen.getByRole("tab", { name: "Data" }));
    fireEvent.click(screen.getByText("close", { selector: "code" }));
    fireEvent.click(screen.getByRole("button", { name: "Copy data.close" }));
    expect(writeText).toHaveBeenCalledWith("data.close");
    expect(screen.getAllByRole("status").map((el) => el.textContent)).toContain("Copied data.close");
    expect(editor.textContent).toBe(before);
  });

  it("restores an earlier version into the editor without saving it", async () => {
    render(<Lab name="two_up" onOpen={() => undefined} />);
    await screen.findByRole("textbox", { name: "two_up.py" });
    fireEvent.click(screen.getByRole("tab", { name: "History" }));
    fireEvent.click(await screen.findByText("def signal(data): # the old one"));
    fireEvent.click(await screen.findByRole("button", { name: "Restore this version" }));
    expect(await screen.findByText(/Restored the version saved/)).toBeTruthy();
    expect(screen.getByText("Unsaved changes")).toBeTruthy();
    expect(calls.some((c) => c.init?.method === "PUT")).toBe(false);
  });

  it("refuses a bad setting before running", async () => {
    render(<Lab name="two_up" onOpen={() => undefined} />);
    fireEvent.change(await screen.findByLabelText(/Hold/), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText("Hold: from 1 to 250.")).toBeTruthy();
    expect(calls.some((c) => c.init?.method === "POST")).toBe(false);
  });
});

describe("the run queue", () => {
  it("lists the run going first, then the waiting runs oldest first", async () => {
    const { queueRows } = await import("./Lab");
    const row = (run_id: string, state: string, created_at: string) =>
      ({ run_id, state, created_at, algorithm: "a", description: "", stage: null, error: null, trial: false, period: null, headline: null }) as never;
    const rows = queueRows([row("w2", "waiting", "2026-11-19T03:00"), row("done", "complete", "2026-11-19T00:00"), row("w1", "waiting", "2026-11-19T02:00"), row("go", "running", "2026-11-19T01:00")]);
    expect(rows.map((r) => r.run_id)).toEqual(["go", "w1", "w2"]);
  });
});
