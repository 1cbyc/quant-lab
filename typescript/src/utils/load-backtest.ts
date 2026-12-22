import { createReadStream } from 'node:fs';
import { access, readFile } from 'node:fs/promises';
import path from 'node:path';
import csv from 'csv-parser';
import {
  parseEquityPoint,
  parseMetrics,
  parseProblem,
  parseTrade,
  thin,
  type Backtest,
  type Row,
  type Validation,
} from './backtest';

const dataDir =
  process.env['QUANT_LAB_DATA_DIR'] ?? path.join(process.cwd(), '..', 'python', 'data');

async function exists(file: string): Promise<boolean> {
  try {
    await access(file);
    return true;
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') {
      return false;
    }
    throw error;
  }
}

async function readCsv<T>(name: string, parse: (row: Row) => T): Promise<T[]> {
  const rows: T[] = [];
  const source = createReadStream(path.join(dataDir, name));
  const parser = csv();
  source.on('error', (error) => parser.destroy(error));
  for await (const row of source.pipe(parser)) {
    rows.push(parse(row));
  }
  return rows;
}

async function loadValidation(): Promise<Validation> {
  if (!(await exists(path.join(dataDir, 'validation.csv')))) {
    return { status: 'unchecked' };
  }
  const problems = await readCsv('validation.csv', parseProblem);
  return problems.length === 0 ? { status: 'passed' } : { status: 'failed', problems };
}

export async function loadBacktest(): Promise<Backtest | null> {
  const metricsFile = path.join(dataDir, 'metrics.json');
  if (!(await exists(metricsFile))) {
    return null;
  }
  const [metrics, equity, trades, validation] = await Promise.all([
    readFile(metricsFile, 'utf8').then((contents) => parseMetrics(JSON.parse(contents))),
    readCsv('equity.csv', parseEquityPoint),
    readCsv('strategy_trades.csv', parseTrade),
    loadValidation(),
  ]);
  return { metrics, equity: thin(equity, 1000), trades, validation };
}
