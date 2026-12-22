import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const app = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'typescript');
const { chromium } = createRequire(path.join(app, 'package.json'))('playwright-core');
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
    `timestamp,price,equity,benchmark\n${[0, 1, 2]
      .map((hour) => `2025-01-01T0${hour}:00:00,${price},${equity + 10 + hour},${equity + 20 + hour}\n`)
      .join('')}`,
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

async function readDashboard(page) {
  const response = await page.goto(`http://127.0.0.1:${port}`, { waitUntil: 'networkidle' });
  assert.equal(response.status(), 200);
  const text = await page.locator('main').innerText();
  const plot = await page.locator('.recharts-cartesian-grid').boundingBox();
  assert.ok(plot, 'the equity chart is missing');
  await page.mouse.move(plot.x + plot.width / 2, plot.y + plot.height / 2);
  const tooltip = page.locator('.recharts-tooltip-wrapper');
  await tooltip.getByText('Strategy').waitFor();
  return { text, chart: await tooltip.innerText() };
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
    chart: ['$1,245.50', '$1,255.50'],
  },
  {
    results: { equity: 876.4, change: -0.1236, price: 41.87, problem: 'planted problem' },
    shown: ['CHECK876.4', '$876.40', '$438.20', '-12.36%', '-6.18%', '+3.09%', '-0.37', '$8.76', '$41.87', 'planted problem'],
    chart: ['$887.40', '$897.40'],
  },
];

const browser = await chromium.launch({ channel: 'chrome' });
const server = spawn(
  process.execPath,
  [path.join(app, 'node_modules', 'next', 'dist', 'bin', 'next'), 'start', '-p', port],
  { cwd: app, env: { ...process.env, QUANT_LAB_DATA_DIR: data }, stdio: 'inherit' },
);

try {
  await waitUntilReady(server);
  const page = await browser.newPage();
  for (const [index, { results, shown, chart }] of cases.entries()) {
    await writeResults(results);
    const seen = await readDashboard(page);
    const text = seen.text;
    for (const value of chart) {
      assert.ok(seen.chart.includes(value), `the chart does not show ${value} from its data`);
    }
    for (const value of shown) {
      assert.ok(text.includes(value), `the dashboard does not show ${value} from its data`);
    }
    for (const value of cases[1 - index].shown) {
      assert.ok(!text.includes(value), `the dashboard shows ${value}, which is not in its data`);
    }
  }
  console.log('the dashboard shows what is in its data');
} finally {
  await browser.close();
  server.kill();
  await rm(data, { recursive: true, force: true });
}
