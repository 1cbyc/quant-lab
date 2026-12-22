export type Source = 'simulated' | 'coinbase';

export interface Metrics {
  source: Source;
  symbol: string;
  initialCapital: number;
  finalEquity: number;
  finalCash: number;
  openQuantity: number;
  totalReturn: number;
  benchmarkReturn: number;
  maxDrawdown: number;
  sharpe: number | null;
  tradeCount: number;
  totalFees: number;
}

export interface EquityPoint {
  timestamp: string;
  equity: number;
  benchmark: number;
}

export interface Trade {
  id: number;
  timestamp: string;
  price: number;
  quantity: number;
  side: 'BUY' | 'SELL';
  fee: number;
}

export interface Problem {
  tradeId: number;
  problem: string;
}

export type Validation =
  | { status: 'unchecked' }
  | { status: 'passed' }
  | { status: 'failed'; problems: Problem[] };

export interface Backtest {
  metrics: Metrics;
  equity: EquityPoint[];
  trades: Trade[];
  validation: Validation;
}

export type Row = Readonly<Record<string, unknown>>;

export function isRow(value: unknown): value is Row {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function text(row: Row, key: string): string {
  const value = row[key];
  if (typeof value !== 'string' || value === '') {
    throw new Error(`"${key}" is missing`);
  }
  return value;
}

export function number(row: Row, key: string): number {
  const value = row[key];
  const parsed = typeof value === 'string' && value !== '' ? Number(value) : value;
  if (typeof parsed !== 'number' || !Number.isFinite(parsed)) {
    throw new Error(`"${key}" is not a number`);
  }
  return parsed;
}

function timestamp(row: Row, key: string): string {
  const value = text(row, key);
  const pattern = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/;
  if (!pattern.test(value) || Number.isNaN(Date.parse(`${value}Z`))) {
    throw new Error(`"${key}" is not a timestamp`);
  }
  return value;
}

export function parseMetrics(value: unknown): Metrics {
  if (!isRow(value)) {
    throw new Error('metrics are not an object');
  }
  const source = text(value, 'source');
  if (source !== 'simulated' && source !== 'coinbase') {
    throw new Error(`"source" is ${source}`);
  }
  return {
    source,
    symbol: text(value, 'symbol'),
    initialCapital: number(value, 'initial_capital'),
    finalEquity: number(value, 'final_equity'),
    finalCash: number(value, 'final_cash'),
    openQuantity: number(value, 'open_quantity'),
    totalReturn: number(value, 'total_return'),
    benchmarkReturn: number(value, 'benchmark_return'),
    maxDrawdown: number(value, 'max_drawdown'),
    sharpe: value['sharpe'] === null ? null : number(value, 'sharpe'),
    tradeCount: number(value, 'trade_count'),
    totalFees: number(value, 'total_fees'),
  };
}

export function parseEquityPoint(row: Row): EquityPoint {
  return {
    timestamp: timestamp(row, 'timestamp'),
    equity: number(row, 'equity'),
    benchmark: number(row, 'benchmark'),
  };
}

export function parseTrade(row: Row): Trade {
  const side = text(row, 'side');
  if (side !== 'BUY' && side !== 'SELL') {
    throw new Error(`"side" is ${side}`);
  }
  return {
    id: number(row, 'id'),
    timestamp: timestamp(row, 'timestamp'),
    price: number(row, 'price'),
    quantity: number(row, 'quantity'),
    side,
    fee: number(row, 'fee'),
  };
}

export function parseProblem(row: Row): Problem {
  return { tradeId: number(row, 'trade_id'), problem: text(row, 'problem') };
}

export function thin<T>(points: readonly T[], limit: number): T[] {
  const step = Math.ceil((points.length - 1) / (limit - 1));
  return step <= 1
    ? [...points]
    : points.filter((_, index) => (points.length - 1 - index) % step === 0);
}
