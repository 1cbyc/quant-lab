import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parseEquityPoint, parseMetrics, parseTrade, thin } from './backtest.ts';

const trade = {
  id: '1',
  timestamp: '2025-01-01T10:00:00',
  price: '100.5',
  quantity: '3',
  side: 'BUY',
  fee: '0.3',
};

const metrics = {
  source: 'simulated',
  symbol: 'AAPL',
  initial_capital: 10000,
  final_equity: 9000,
  final_cash: 4000,
  open_quantity: 50,
  total_return: -0.1,
  benchmark_return: 0,
  max_drawdown: -0.2,
  sharpe: null,
  trade_count: 3,
  total_fees: 12,
};

test('parses a trade row', () => {
  assert.deepEqual(parseTrade(trade), {
    id: 1,
    timestamp: '2025-01-01T10:00:00',
    price: 100.5,
    quantity: 3,
    side: 'BUY',
    fee: 0.3,
  });
});

test('rejects missing numbers and unknown sides', () => {
  assert.throws(() => parseTrade({ ...trade, price: '' }), /price/);
  assert.throws(() => parseTrade({ ...trade, side: 'HOLD' }), /side/);
});

test('keeps an unavailable sharpe ratio as null', () => {
  assert.equal(parseMetrics(metrics).sharpe, null);
  assert.throws(() => parseMetrics({ ...metrics, sharpe: undefined }), /sharpe/);
});

test('rejects malformed timestamps', () => {
  for (const timestamp of ['yesterday', '2025-13-45T10:00:00', '2025-01-01T10:00:00+01:00']) {
    assert.throws(() => parseTrade({ ...trade, timestamp }), /timestamp/);
    assert.throws(() => parseEquityPoint({ timestamp, equity: '1', benchmark: '1' }), /timestamp/);
  }
});

test('rejects an unknown price source', () => {
  assert.throws(() => parseMetrics({ ...metrics, source: 'guess' }), /source/);
});

test('thins long series but keeps the latest point', () => {
  const points = Array.from({ length: 8760 }, (_, index) => index);
  const thinned = thin(points, 1000);
  assert.ok(thinned.length <= 1000 && thinned.length > 900);
  assert.equal(thinned.at(-1), 8759);
  assert.deepEqual(thin([1, 2, 3], 1000), [1, 2, 3]);
});
