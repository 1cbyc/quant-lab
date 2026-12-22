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
const findingsFile = path.join(data, 'findings.json');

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

function rule(name, span, lead, counts, each) {
  return {
    name,
    label: `label of ${name}`,
    span,
    lead,
    low: lead - 0.31,
    high: lead + 0.42,
    ahead: counts[0],
    smaller_fall: counts[1],
    typical_return: lead * 3,
    each,
  };
}

async function writeFindings({ lead, made, day, counts }) {
  const tested = (span, markets) => ({
    first_day: day,
    holding_return: lead * 5,
    rules: [
      rule(`first ${made}`, span, lead, counts, Object.fromEntries(markets.map((market) => [market, lead * 2]))),
      rule(`second ${made}`, span, lead / 2, counts, Object.fromEntries(markets.map((market) => [market, lead / 4]))),
    ],
  });
  await writeFile(
    findingsFile,
    JSON.stringify({
      last_day: day,
      cost_per_fill: 0.0021,
      starting_cash: made * 2,
      groups: { Planted: [`FUND${made}`, 'OTHER'] },
      funds: { chance_best_is_luck: Math.abs(lead), ...tested('months', [`FUND${made}`, 'OTHER']) },
      crypto: [tested('days', ['COIN']), tested('years', ['COIN'])],
      hourly: [
        {
          market: 'COIN',
          rule: 'planted',
          first_day: day,
          last_day: day,
          result: made,
          holding_result: made / 2,
          low: made - 100,
          high: made + 100,
        },
      ],
    }),
  );
}

async function readFindings(page) {
  const response = await page.goto(`http://127.0.0.1:${port}/findings`, { waitUntil: 'networkidle' });
  assert.equal(response.status(), 200);
  return page.locator('main').innerText();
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

const findingsCases = [
  {
    findings: { lead: 0.44, made: 5120, day: '2011-03-04', counts: [31, 37] },
    shown: ['2 of the 2 rules beat holding', 'label of first 5120', '+0.44', '+0.13 to +0.86', '31 of 2', '37 of 2', '132%', '220%', '44%', 'FUND5120', '+0.88', '+0.11', '$5,120', '$2,560', '$10,240', '4 Mar 2011', 'Ahead'],
  },
  {
    findings: { lead: -0.52, made: -7340, day: '2013-06-07', counts: [43, 48] },
    shown: ['None of the 2 rules beat holding', 'label of first -7340', '-0.52', '-0.83 to -0.10', '43 of 2', '48 of 2', '-156%', '-260%', '52%', 'FUND-7340', '-1.04', '-0.13', '-$7,340', '-$3,670', '-$14,680', '7 Jun 2013', 'Behind'],
  },
];

const browser = await chromium.launch({ channel: 'chrome' });
const server = spawn(
  process.execPath,
  [path.join(app, 'node_modules', 'next', 'dist', 'bin', 'next'), 'start', '-p', port],
  { cwd: app, env: { ...process.env, QUANT_LAB_DATA_DIR: data, QUANT_LAB_FINDINGS_FILE: findingsFile }, stdio: 'inherit' },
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
  for (const [index, { findings, shown }] of findingsCases.entries()) {
    await writeFindings(findings);
    const text = await readFindings(page);
    for (const value of shown) {
      assert.ok(text.includes(value), `the findings page does not show ${value} from its data`);
    }
    for (const value of findingsCases[1 - index].shown) {
      const pattern = new RegExp(`(?<![-\\d])${value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`);
      assert.ok(!pattern.test(text), `the findings page shows ${value}, which is not in its data`);
    }
  }
  console.log('the dashboard shows what is in its data');
} finally {
  await browser.close();
  server.kill();
  await rm(data, { recursive: true, force: true });
}
