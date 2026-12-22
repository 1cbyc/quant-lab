import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { parseFindings, type Findings } from './findings';

const file =
  process.env['QUANT_LAB_FINDINGS_FILE'] ||
  path.join(process.cwd(), '..', 'results', 'findings.json');

export async function loadFindings(): Promise<Findings> {
  return parseFindings(JSON.parse(await readFile(file, 'utf8')));
}
