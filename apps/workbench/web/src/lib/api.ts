import type { Stat } from "./format";

export type RunKind = "backtest" | "event_study" | "tick_study" | "book" | "fill_check" | "swing" | "lead";
/** Which research period a run covers. Searches happen on development; validation is run once. */
export type Phase = "development" | "validation" | "holdout" | "full";

export interface TargetItem {
  key: string;
  label: string;
  value: number | null;
  bar: number;
  met: boolean;
}

/** The owner's four targets for one out-of-sample backtest (decision 0017). */
export interface Targets {
  items: TargetItem[];
  fills: "confirmed" | "failed" | "not checked";
  fills_run: string | null;
  met: number;
  of: number;
  all_met: boolean;
}

export interface RunRow {
  run_id: string;
  strategy: string;
  family: string;
  config: string;
  kind: RunKind;
  agent: string;
  branch: string;
  commit: string;
  dirty: boolean;
  scratch: boolean;
  status: string;
  started_at: string;
  period: { start: string; end: string };
  data_build_id: string;
  params: Record<string, string | number | boolean | null>;
  schema_ok: boolean;
  trades: number | null;
  net_1x: number | null;
  net_2x: number | null;
  gross: number | null;
  sharpe: number | null;
  total_net: number | null;
  t_stat_2x: number | null;
  phase: Phase | null;
  targets: Targets | null;
  sharpe_2x: number | null;
  drawdown_2x: number | null;
  total_net_2x: number | null;
  fill_check_passed: boolean | null;
  /** A lead run's verdict on its frozen bar. */
  lead_verdict?: LeadVerdict | null;
}

export type LeadVerdict = "pass" | "fail" | "too thin";

/** One strategy folder: what its strategy.yaml declares and how its candidate did. */
export interface StrategyInfo {
  strategy: string;
  status: string;
  state: string;
  owner: string | null;
  family: string;
  runs: number;
  candidate_config: string | null;
  candidate_run: RunRow | null;
  validation_run: RunRow | null;
  ready_for_paper: boolean;
}

export interface FillResult {
  trades: number;
  net_per_trade_1x: number | null;
  net_per_trade_2x: number | null;
  total_net_1x: number;
  total_net_2x: number;
  share_of_simulated_net_2x?: number | null;
}

export interface FillGroup {
  orders: number;
  covered: number;
  coverage: number | null;
  confirmed?: number | null;
  confirmed_after_5s?: number | null;
  in_full_size?: number | null;
  through_volume_multiple_median?: number;
  bid_fell_below_limit?: number | null;
  simulated?: FillResult;
  tick_rule_0s?: FillResult;
  tick_rule_5s?: FillResult;
  tick_rule_30s?: FillResult;
}

export interface UnfilledGroup {
  orders: number;
  covered: number;
  rule_missed_a_fill?: number | null;
  printed_at_the_limit_only?: number | null;
  at_the_limit_in_full_size?: number | null;
  if_touches_filled?: FillResult;
}

export interface FillPeriod {
  run: string;
  all: FillGroup;
  by_cap: Record<string, FillGroup>;
  by_rung?: Record<string, FillGroup>;
  before_2007: FillGroup;
  from_2007: FillGroup;
  unfilled: Record<string, { all: UnfilledGroup; by_cap: Record<string, UnfilledGroup> }>;
}

/** A fill check: a run's minute-bar fills compared with real trades (schema fill-check-1). */
export interface FillCheck {
  plan: string;
  main_delay_seconds: number;
  conditions_source: string;
  periods: Record<string, FillPeriod>;
  all_traded: FillGroup;
  verdict: {
    passed: boolean;
    bars: Record<string, boolean>;
    coverage: number;
    validation_net_per_trade_2x: number | null;
    share_of_simulated_net_2x: Record<string, number | null>;
  };
}

export interface Side {
  mean_return: number | null;
  median_return: number | null;
  win_rate: number | null;
  total_net: number;
  t_stat_daily: number | null;
  sharpe: number | null;
  annual_return_on_equity: number | null;
  max_drawdown: number | null;
}

export interface Metrics {
  sessions: number;
  trades: number;
  trades_per_session: number | null;
  gross_mean_return: number | null;
  mean_notional: number | null;
  slippage_1x: Side;
  slippage_2x: Side;
  cost_bps_of_notional: Record<string, number | null>;
  exit_reasons: Record<string, number>;
  by_year: Record<string, { trades: number; mean_return_1x: number; mean_return_2x: number; net_1x: number }>;
  counts: Record<string, number>;
  equity: number;
  /** Swing runs: the book marked at every close, which shows drawdowns that closed trades hide. */
  swing?: { marked_to_market?: { max_drawdown?: number | null } };
}

export interface BookSide {
  total_net: number;
  total_return: number;
  annual_return: number;
  annual_volatility: number;
  sharpe: number;
  t_stat_daily: number;
  max_drawdown: number;
  max_drawdown_pct: number;
}

/** Summary of a multi-day book (metrics schema book-metrics-1). */
export interface BookMetrics {
  sessions: number;
  account: number;
  fills?: number;
  slippage_1x: BookSide;
  slippage_2x: BookSide;
  by_year: Record<string, { return_1x: number; return_2x: number; net_1x: number }>;
  exposure: { gross_mean: number; gross_max: number; net_mean: number; long_names_mean: number; short_names_mean: number };
  turnover_annual: number;
  costs: { commission: number; fees: number; slippage: number; borrow: number; trading_bps_of_traded: number };
  attribution: { long_pnl: number; short_pnl: number; trading_costs: number; borrow: number };
  counts: Record<string, number>;
}

export interface Position {
  permaticker: number;
  symbol: string;
  sector: string;
  shares: number;
  price: number;
  value: number;
  weight: number;
}

export interface Three {
  gross: Stat;
  net_1x: Stat;
  net_2x: Stat;
}

export interface Study {
  events: number;
  sessions_with_events: number;
  curve: Record<string, Three>;
  mean_cost: { fees: number; slippage_1x: number };
  median_entry_price: number;
  capacity_limited_share: number;
  by_period: Record<string, { r_close: Three; r_60: Three }>;
  by_liquidity: Record<string, { r_close: Three; r_60: Three }>;
  by_time: Record<string, { r_close: Three; r_60: Three }>;
  by_year: Record<string, { r_close: Three; r_60: Three }>;
  counts: Record<string, number>;
}

export interface FillRule {
  fill_rate: number | null;
  net_per_fill: Stat;
  net_per_order: Stat;
  net_unfilled_if_bought_at_bid: number | null;
}

export interface TickGroup {
  orders: number;
  strict: FillRule;
  lenient: FillRule;
  market_at_ask: Stat;
}

export interface TickStudy {
  all: TickGroup;
  by_bucket: Record<string, TickGroup>;
  by_period: Record<string, TickGroup>;
  windows: number;
}

export interface Manifest {
  run_id: string;
  strategy: string;
  config: string;
  kind?: RunKind;
  agent: string;
  scratch: boolean;
  status: string;
  cost_calibration: string;
  data_build_id: string;
  period: { start: string; end: string };
  git: { commit: string; branch: string; dirty: boolean };
}

export interface RunDetail {
  manifest: Manifest;
  metrics?: Metrics | BookMetrics | null;
  study?: Study | null;
  exposure?: { date: string[]; equity: number[]; long_value: number[]; short_value: number[]; n_long: number[]; n_short: number[] };
  positions?: { date: string; count: number; rows: Position[] };
  fills?: number | null;
  tick_study?: TickStudy | null;
  fill_check?: FillCheck | null;
  phase?: Phase | null;
  targets?: Targets | null;
  equity?: { date: string[]; cum_net: number[]; cum_net_2x: number[] };
  histogram?: { counts: number[]; edges: number[] };
  /** A lead run: decision 0017's net a trade at 2× slippage, as the server holds it. */
  target_2x?: number;
}

export interface CompareStats {
  total: number;
  sharpe: number | null;
  worst_drawdown: number;
}

export interface CompareData {
  runs: { run_id: string; start: string; end: string; lab?: { algorithm: string | null; period: string | null; daily: boolean } | null }[];
  dates: string[];
  curves: number[][];
  together: number[] | null;
  overlap: {
    start: string;
    end: string;
    sessions: number;
    weeks: number;
    correlation: (number | null)[][];
    alone: CompareStats[];
    together: CompareStats;
  } | null;
}

export interface Overfitting {
  backtests: number;
  best_run: string;
  best_sharpe_annual: number;
  expected_max_sharpe_annual: number;
  deflated_sharpe: number;
  probabilistic_sharpe: number;
  pbo: { pbo: number; splits: number; trials_compared: number } | null;
  sharpes: Record<string, number>;
}

export interface Family {
  family: string;
  runs: number;
  counted: number;
  scratch: number;
  abandoned: number;
  prior_trials: number;
  trials: number;
  by_agent: Record<string, number>;
  overfitting: Overfitting | null;
}

export type Group = "works" | "testing" | "closed";

/** One idea on the board: a strategy's record, or a variant of it still being tested. */
export interface BoardRow {
  strategy: string;
  idea: string;
  title: string;
  owner: string;
  horizon: string | null;
  family: string;
  trials: number | null;
  result: string | null;
  summary: string | null;
  verdict: string;
  label: string;
  group: Group;
  variant: boolean;
  paper: boolean;
  stats?: { label: string; value: string }[];
  settle?: { text: string; state: "running" | "open" }[];
}

export interface Board {
  rows: BoardRow[];
  others: { strategy: string; agent: string; runs: number; status: string }[];
  waiting: { strategy: string; text: string }[];
  counts: Record<Group, number>;
}

export interface StudyRow {
  strategy: string;
  strategy_title: string;
  name: string;
  when: string;
  trials: number | null;
  result: string | null;
  verdict: string;
}

export interface PeriodStats {
  trades: number | null;
  signals: number | null;
  net: number | null;
  net_2x: number | null;
  total: number | null;
  total_2x: number | null;
  sharpe: number | null;
  sharpe_2x: number | null;
  drawdown: number | null;
  win_rate: number | null;
  median: number | null;
  weekly_t?: number | null;
  spread_crossed: number | null;
  /** A lead run's verdict on its frozen bar, and whether it passed but loses at 2×. */
  verdict?: LeadVerdict | null;
  fragile?: boolean;
}

/** One period a strategy's record names (holdout, search years...) and the run behind it. */
export interface Period {
  key: string;
  label: string;
  note: string | null;
  config: string;
  run_id: string | null;
  kind?: RunKind | null;
  start?: string;
  end?: string;
  equity?: number;
  stats: PeriodStats | null;
  months: [string, number][];
  targets: TargetItem[] | null;
}

export interface Evidence {
  when: string;
  title: string;
  kind: "found" | "passed" | "failed" | "running" | "open";
  text: string;
}

export interface Variant {
  rule: string;
  evidence: string;
  a_year: number;
  sharpe: number;
  drawdown: number;
  worst_year: number;
}

export interface StrategyRecord {
  title?: string;
  idea?: string;
  horizon?: string;
  result?: string;
  summary?: string;
  short?: string;
  paper?: string;
  chart_note?: string;
  fills?: string;
  weaknesses?: string[];
  variants?: Variant[];
  variants_note?: string;
  variants_footnote?: string;
  evidence?: Evidence[];
}

export interface StrategyPageData {
  strategy: string;
  family: string;
  owner: string | null;
  status: string;
  verdict: string;
  label: string;
  group: Group;
  trials: number;
  runs: number;
  record: StrategyRecord;
  studies: StudyRow[];
  periods: Period[];
  has_report: boolean;
  has_hypothesis: boolean;
  has_documents?: boolean;
}

export interface Trade {
  day: string;
  symbol: string;
  quantity: number;
  entry_price: number;
  exit_price: number;
  notional: number;
  net: number;
  net_2x: number;
  exit_reason: string;
  tag: string;
  /** The trade's return after costs: net over notional, or the run's own figure for a lead run. */
  return?: number | null;
}

/** A run's trades. A lead run's are returns, not dollars (``dollars`` false), with the side the
 *  rule trades; a finished run with no trades has none (``dollars`` null). */
export interface TradeList {
  count: number;
  dollars?: boolean | null;
  side?: "long" | "short" | null;
  rows: Trade[];
}

export interface PaperPosition {
  symbol: string;
  signal_day: string;
  entry_day: string | null;
  entry_open: number | null;
  last: number | null;
  change: number | null;
  benchmark: number | null;
  sessions: number;
  books: string[];
  kept: boolean | null;
  note: string | null;
}

export interface PaperBook {
  name: string;
  account: number | null;
  slots: number | null;
  quality: boolean;
  exit: { average: number; max_sessions: number } | null;
  open: number;
  unrealised: number;
  hedged: number | null;
  trades: number;
  net: number;
  net_2x: number;
  mean: number | null;
}

export interface PaperSnapshot {
  schema: string;
  last_session: string | null;
  hold: number | null;
  benchmark?: string;
  buy_next_open: { symbol: string; note: string | null; kept?: boolean | null; jump?: number; volume?: number; market_cap?: number; signal_close?: number }[];
  sell_next_open: { symbol: string; books: string[] }[];
  sell_next_close: { symbol: string; books: string[] }[];
  positions: PaperPosition[];
  books: PaperBook[];
  followed: {
    signals: number;
    finished: number;
    mean_gross: number | null;
    winners: number;
    vs_benchmark?: number | null;
    passed: { finished: number; mean_gross: number } | null;
    failed: { finished: number; mean_gross: number } | null;
  };
}

export interface LedgerSummary {
  signals: number;
  closed: number;
  open: number;
  waiting: number;
  mean: number | null;
  winners: number;
  profit: number;
  alternative: number | null;
  alternative_count: number;
  over_benchmark: number | null;
  set_aside: number;
  set_aside_closed: number;
  set_aside_mean: number | null;
  borrow_recorded: number;
  /** The after-hours long's fills: quotes found at the reading, their cost, opening crosses. */
  quoted?: number;
  quote_checked?: number;
  ask_cost?: number | null;
  cross?: number;
  cross_checked?: number;
}

export interface LedgerHead {
  schema: "paper-ledger-1";
  name: string;
  title: string;
  strategy: string;
  side: "long" | "short";
  /** "evening": read after results (the after-hours ledgers); "daily": read each session. */
  layout?: "evening" | "daily";
  rule: string;
  /** What the research measured for the alternative's cost, when it did (the long's ask). */
  measured_cost?: number | null;
  alternative: string;
  benchmark: string | null;
  stake: number;
  command: string;
  schedule: string;
  updated: string;
  evenings: number;
  last_evening: string | null;
  summary: LedgerSummary;
}

export interface LedgerRow {
  day: string;
  symbol: string;
  market_cap: number | null;
  entry_day: string | null;
  entry: number | null;
  exit_day: string | null;
  exit: number | null;
  gross: number | null;
  net: number | null;
  alternative: number | null;
  benchmark: number | null;
  status: "open" | "closed" | "waiting";
  set_aside: boolean;
  move: number | null;
  accepted?: string | null;
  thin?: boolean;
  borrow?: string | null;
  footprint?: number | null;
  volume_ratio?: number | null;
  stopped?: boolean;
  ask?: number | null;
  ask_cost?: number | null;
  quoted?: boolean | null;
  cross?: boolean | null;
}

export interface LedgerEvening {
  day: string;
  filers: number | null;
  looked_at: number;
  signals: number;
  share?: number | null;
  note: string | null;
}

export interface LedgerPage extends LedgerHead {
  rows: LedgerRow[];
  curve: { day: string; symbol: string; total: number }[];
  evening_rows: LedgerEvening[];
}

export interface StockHit {
  permaticker: number;
  ticker: string | null;
  name: string | null;
  exchange: string | null;
  category: string | null;
  sector: string | null;
  industry: string | null;
  first: string | null;
  last: string | null;
  delisted: boolean;
  matched?: string;
}

export interface StockTrade {
  source: "run" | "lab" | "paper";
  id: string;
  label: string;
  detail: string | null;
  kind: string | null;
  symbol: string;
  signal_day: string | null;
  entry_day: string | null;
  entry: number | null;
  exit_day: string | null;
  exit: number | null;
  net: number | null;
  note: string | null;
  side: "long" | "short";
}

export interface StockPageData extends StockHit {
  schema: "stock-1";
  query: string;
  location: string | null;
  siccode: string | null;
  symbols: { symbol: string; from: string | null; to: string | null }[];
  others: StockHit[];
  sealed_from: string;
  prices: {
    date: string[];
    open: (number | null)[];
    high: (number | null)[];
    low: (number | null)[];
    close: (number | null)[];
    factor: (number | null)[];
    volume: (number | null)[];
    market_cap: (number | null)[];
    market_value?: (number | null)[];
    adv20: (number | null)[];
    symbol: string[];
  };
  events: { date: string; codes: string; results: boolean }[];
  trades: StockTrade[];
  financials?: Financials;
  insiders?: Insiders | null;
}

export interface InsiderTrade {
  filed: string;
  symbol: string;
  side: "buy" | "sell";
  shares: number | null;
  amount: number | null;
  traded_from: string | null;
  traded_to: string | null;
  insider: string | null;
  role: string;
  accession: string;
}

export interface Insiders {
  first: string | null;
  last: string | null;
  count: number;
  rows: InsiderTrade[];
}

export interface FinancialPeriod {
  period: string;
  filed: string | null;
  revenueusd: number | null;
  gp: number | null;
  opinc: number | null;
  netinccmnusd: number | null;
  epsusd: number | null;
  ncfo: number | null;
  capex: number | null;
  fcf: number | null;
  cashnequsd: number | null;
  debtusd: number | null;
  equityusd: number | null;
  sharesbas: number | null;
}

export interface Financials {
  currency: string;
  quarterly: FinancialPeriod[];
  trailing: FinancialPeriod[];
}

export interface DataCatalog {
  schema: "data-catalog-1";
  build: {
    id: string;
    created_at: string | null;
    data_version: string | null;
    bars_id: string | null;
    sharadar_snapshot: string | null;
    panel: { daily_rows?: number; panel_rows?: number; years?: number[]; splits?: Record<string, number> };
  };
  builds: { id: string; created_at: string | null; data_version: string | null; bars_id: string | null; current: boolean }[];
  calendar: { first: string | null; last: string | null; sessions: number };
  companies: { total: number; delisted: number; categories: [string, number][]; sectors: [string, number][] };
  tables: { name: string; path: string; files: number; rows: number | null; bytes: number; note: string }[];
  bars: { name: string; path: string; files: number; years: string[] }[];
  inputs: { name: string; built: boolean; input_id?: string; version?: string; rows?: number; first?: string; last?: string; built_at?: string; basis?: string }[];
  seal: { holdout_start: string; reads: number; last: string | null };
}

async function get<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return (await response.json()) as T;
}

export interface CostLeg {
  side: "buy" | "sell";
  fill: "auction" | "marketable";
  shares: number;
  value: number;
  commission: number;
  fees: number;
  slippage: number;
}

export interface CostEstimate {
  legs: CostLeg[];
  cost: number;
  cost_2x: number;
  bps: number;
  bps_2x: number;
  model: string;
  price: number;
  adv: number | null;
  half_spread_bps: number;
  auction_bps: number;
  sizes: { value: number; bps: number; bps_2x: number }[];
  prices: { price: number; bps: number; bps_2x: number }[];
}

export interface CostQuote {
  ticker: string;
  name: string | null;
  date: string;
  price: number;
  adv: number | null;
}

async function answer<T>(url: string): Promise<T> {
  const response = await fetch(url);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error((body as { error?: string }).error ?? `${url} answered ${response.status}`);
  return body as T;
}

export interface ClosesData {
  series: { symbol: string; name: string | null; date: string[]; close: (number | null)[] }[];
  missing: string[];
  sealed_from: string;
}

export interface MarketRow {
  symbol: string;
  name: string;
  close: number | null;
  day?: number | null;
  week?: number | null;
  month?: number | null;
  quarter?: number | null;
  year_to_date?: number | null;
  year?: number | null;
  three_years?: number | null;
}

export interface MarketsData {
  schema: string;
  on: string;
  first: string;
  last: string;
  groups: { title: string; rows: MarketRow[] }[];
  correlation?: { symbols: string[]; matrix: (number | null)[][]; sessions: number };
  breadth: { date: string; advancing: number; declining: number; traded: number }[];
}

export interface ScreenAhead {
  schema: string;
  on: string;
  through: string;
  known: Record<string, boolean>;
  spy: Record<string, number>;
  columns: string[];
  rows: (string | number | null)[][];
}

export interface ScreenData {
  schema: string;
  on: string;
  first: string;
  last: string;
  columns: string[];
  rows: (string | number | null)[][];
}

export const api = {
  runs: () => get<RunRow[]>("/api/runs"),
  families: () => get<Family[]>("/api/families"),
  strategies: () => get<StrategyInfo[]>("/api/strategies"),
  info: () => get<{ runs_dir: string }>("/api/info"),
  run: (id: string) => get<RunDetail>(`/api/runs/${encodeURIComponent(id)}`),
  costs: (query: Record<string, string>) => answer<CostEstimate>(`/api/costs?${new URLSearchParams(query).toString()}`),
  costQuote: (symbol: string) => answer<CostQuote>(`/api/costs/${encodeURIComponent(symbol)}`),
  compare: (ids: string[]) => get<CompareData>(`/api/compare?ids=${encodeURIComponent(ids.join(","))}`),
  board: () => get<Board>("/api/board"),
  studies: () => get<StudyRow[]>("/api/studies"),
  strategy: (name: string) => get<StrategyPageData>(`/api/strategy/${encodeURIComponent(name)}`),
  documents: (name: string) => get<StrategyDocuments>(`/api/strategy/${encodeURIComponent(name)}/documents`),
  paper: (name: string) => get<PaperSnapshot>(`/api/strategy/${encodeURIComponent(name)}/paper`),
  trades: (runId: string) => get<TradeList>(`/api/trades/${encodeURIComponent(runId)}`),
  ledgers: () => get<LedgerHead[]>("/api/ledgers"),
  data: () => get<DataCatalog>("/api/data"),
  stocks: (query: string) => get<StockHit[]>(`/api/stocks?q=${encodeURIComponent(query)}`),
  stock: (symbol: string, hint?: string) => get<StockPageData>(`/api/stock/${encodeURIComponent(symbol)}${hint ? (/^\d+$/.test(hint) ? `?pt=${hint}` : `?on=${encodeURIComponent(hint)}`) : ""}`),
  ledger: (name: string) => get<LedgerPage>(`/api/ledgers/${encodeURIComponent(name)}`),
  closes: (symbols: string[]) => get<ClosesData>(`/api/closes?symbols=${encodeURIComponent(symbols.join(","))}`),
  markets: () => get<MarketsData>("/api/markets"),
  guide: (name: string) => get<{ name: string; text: string }>(`/api/guide/${encodeURIComponent(name)}`),
  screenAhead: (on: string) => get<ScreenAhead>(`/api/screen/ahead?on=${encodeURIComponent(on)}`),
  screen: (on?: string) => get<ScreenData>(`/api/screen${on ? `?on=${encodeURIComponent(on)}` : ""}`),
};

export type StrategyDocuments = {
  report: string | null;
  hypothesis: string | null;
  /** HOLDOUT.md, FILLS.md, PAPER.md and any other plan written beside the report. */
  others?: { name: string; label: string; text: string }[];
};
