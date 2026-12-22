import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const app = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'typescript');
const port = process.env.PORT ?? '3179';
const data = await mkdtemp(path.join(tmpdir(), 'dashboard-check-'));

async function writeResults({ equity, change, price, problem }) {
  await writeFile(
    path.join(data, 'metrics.json'),
    JSON.stringify({
      source: 'simulated',
      symbol: `CHECK${equity}`,
      initial_capital: 1000,
      final_equity: equity,
      final_cash: equity / 2,
      open_quantity: 3,
      total_return: change,
      benchmark_return: change / 2,
      max_drawdown: -change / 4,
      sharpe: change * 3,
      trade_count: 1,
      total_fees: equity / 100,
    }),
  );
  await writeFile(
    path.join(data, 'equity.csv'),
    `timestamp,price,equity,benchmark\n2025-01-01T00:00:00,${price},${equity},${equity}\n`,
  );
  await writeFile(
    path.join(data, 'strategy_trades.csv'),
    `id,timestamp,price,quantity,side,fee\n1,2025-01-01T00:00:00,${price},3,BUY,1\n`,
  );
  await writeFile(
    path.join(data, 'validation.csv'),
    `trade_id,problem\n${problem === undefined ? '' : `1,${problem}\n`}`,
  );
}

async function visibleText() {
  const response = await fetch(`http://127.0.0.1:${port}`);
  const html = await response.text();
  assert.equal(response.status, 200, html.slice(0, 500));
  return html
    .replace(/<script[\s\S]*?<\/script>/g, '')
    .replace(/<!--.*?-->/g, '')
    .replace(/<[^>]+>/g, ' ');
}

async function waitUntilReady(server) {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    assert.equal(server.exitCode, null, 'the dashboard stopped, is the port free and the app built?');
    try {
      await fetch(`http://127.0.0.1:${port}`);
      return;
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }
  throw new Error('the dashboard did not start');
}

const cases = [
  {
    results: { equity: 1234.5, change: 0.2345, price: 77.31 },
    shown: ['CHECK1234.5', '$1,234.50', '$617.25', '+23.45%', '+11.73%', '-5.86%', '0.70', '$12.35', '$77.31', 'Every trade passed'],
  },
  {
    results: { equity: 876.4, change: -0.1236, price: 41.87, problem: 'planted problem' },
    shown: ['CHECK876.4', '$876.40', '$438.20', '-12.36%', '-6.18%', '+3.09%', '-0.37', '$8.76', '$41.87', 'planted problem'],
  },
];

const server = spawn(
  process.execPath,
  [path.join(app, 'node_modules', 'next', 'dist', 'bin', 'next'), 'start', '-p', port],
  { cwd: app, env: { ...process.env, QUANT_LAB_DATA_DIR: data }, stdio: 'inherit' },
);

try {
  await waitUntilReady(server);
  for (const [index, { results, shown }] of cases.entries()) {
    await writeResults(results);
    const text = await visibleText();
    for (const value of shown) {
      assert.ok(text.includes(value), `the dashboard does not show ${value} from its data`);
    }
    for (const value of cases[1 - index].shown) {
      assert.ok(!text.includes(value), `the dashboard shows ${value}, which is not in its data`);
    }
  }
  console.log('the dashboard shows what is in its data');
} finally {
  server.kill();
  await rm(data, { recursive: true, force: true });
}
