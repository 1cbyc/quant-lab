import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { bestRule, countOf, parseFindings, verdict } from './findings.ts';
import { formatLead } from './format.ts';

const published: unknown = JSON.parse(
  await readFile(new URL('../../../results/findings.json', import.meta.url), 'utf8'),
);

function changed(from: string | RegExp, to: string): unknown {
  const contents = JSON.stringify(published);
  const edited = contents.replace(from, to);
  assert.notEqual(edited, contents);
  return JSON.parse(edited);
}

test('reads the published findings', () => {
  const findings = parseFindings(published);
  const markets = findings.groups.flatMap((group) => group.markets);
  assert.deepEqual([...findings.funds.markets].sort(), markets.sort());
  assert.ok(findings.funds.rules.every((rule) => rule.lead <= bestRule(findings.funds.rules).lead));
});

test('rejects findings with missing or uneven parts', () => {
  assert.throws(() => parseFindings(changed('"lead":', '"other":')), /lead/);
  assert.throws(() => parseFindings(changed('"span":"days"', '"span":"hours"')), /span/);
  for (const day of ['2025-13-01', '2025-02-29', 'soon']) {
    assert.throws(() => parseFindings(changed(/"last_day":"[^"]+"/, `"last_day":"${day}"`)), /last_day/);
  }
  assert.throws(() => parseFindings(changed('["SPY",', '[null,')), /without a name/);
  assert.throws(() => parseFindings(changed(/"hourly":\[.*\]/, '"hourly":[]')), /hourly/);
  assert.throws(() => parseFindings(changed('"SPY":', '"OTHER":')), /same markets/);
});

test('only calls a result clear when its whole range is on one side of zero', () => {
  assert.equal(verdict({ low: 0.1, high: 0.4 }), 'better');
  assert.equal(verdict({ low: -0.4, high: -0.1 }), 'worse');
  assert.equal(verdict({ low: -0.1, high: 0.4 }), 'unclear');
});

test('says none instead of zero', () => {
  assert.equal(countOf(0, 14), 'None of the 14');
  assert.equal(countOf(3, 14), '3 of the 14');
});

test('gives a lead a sign unless it rounds to zero', () => {
  assert.deepEqual([0.234, -0.234, 0.001, -0.001].map(formatLead), ['+0.23', '-0.23', '0.00', '0.00']);
});
