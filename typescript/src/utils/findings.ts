import { isRow, number, text, type Row } from './backtest.ts';

const SPANS = ['days', 'months', 'years'] as const;
export type Span = (typeof SPANS)[number];

export interface RuleResult {
  name: string;
  label: string;
  span: Span;
  lead: number;
  low: number;
  high: number;
  ahead: number;
  smallerFall: number;
  typicalReturn: number;
  each: Record<string, number>;
}

export interface TestedRules {
  firstDay: string;
  holdingReturn: number;
  markets: string[];
  rules: RuleResult[];
}

export interface HourlyTest {
  market: string;
  rule: string;
  firstDay: string;
  lastDay: string;
  result: number;
  holdingResult: number;
  low: number;
  high: number;
}

export interface Findings {
  lastDay: string;
  costPerFill: number;
  startingCash: number;
  chanceBestIsLuck: number;
  groups: { name: string; markets: string[] }[];
  funds: TestedRules;
  crypto: TestedRules[];
  hourly: HourlyTest[];
}

function row(value: unknown, name: string): Row {
  if (!isRow(value)) {
    throw new Error(`"${name}" is not an object`);
  }
  return value;
}

function list(value: unknown, name: string): unknown[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(`"${name}" is not a filled list`);
  }
  return value;
}

function day(source: Row, key: string): string {
  const value = text(source, key);
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) {
    throw new Error(`"${key}" is not a day`);
  }
  return value;
}

function parseSpan(source: Row): Span {
  const value = text(source, 'span');
  const span = SPANS.find((known) => known === value);
  if (span === undefined) {
    throw new Error(`"span" is ${value}`);
  }
  return span;
}

function parseRule(value: unknown): RuleResult {
  const source = row(value, 'rule');
  const each = row(source['each'], 'each');
  return {
    name: text(source, 'name'),
    label: text(source, 'label'),
    span: parseSpan(source),
    lead: number(source, 'lead'),
    low: number(source, 'low'),
    high: number(source, 'high'),
    ahead: number(source, 'ahead'),
    smallerFall: number(source, 'smaller_fall'),
    typicalReturn: number(source, 'typical_return'),
    each: Object.fromEntries(Object.keys(each).map((market) => [market, number(each, market)])),
  };
}

function parseTestedRules(value: unknown): TestedRules {
  const source = row(value, 'tested rules');
  const rules = list(source['rules'], 'rules').map(parseRule);
  const markets = Object.keys(rules[0]?.each ?? {});
  for (const rule of rules) {
    if (
      Object.keys(rule.each).length !== markets.length ||
      markets.some((market) => rule.each[market] === undefined)
    ) {
      throw new Error(`"${rule.name}" was not tested on the same markets as the other rules`);
    }
  }
  return {
    firstDay: day(source, 'first_day'),
    holdingReturn: number(source, 'holding_return'),
    markets,
    rules,
  };
}

function parseHourly(value: unknown): HourlyTest {
  const source = row(value, 'hourly');
  return {
    market: text(source, 'market'),
    rule: text(source, 'rule'),
    firstDay: day(source, 'first_day'),
    lastDay: day(source, 'last_day'),
    result: number(source, 'result'),
    holdingResult: number(source, 'holding_result'),
    low: number(source, 'low'),
    high: number(source, 'high'),
  };
}

export function parseFindings(value: unknown): Findings {
  const source = row(value, 'findings');
  const funds = row(source['funds'], 'funds');
  const groups = row(source['groups'], 'groups');
  return {
    lastDay: day(source, 'last_day'),
    costPerFill: number(source, 'cost_per_fill'),
    startingCash: number(source, 'starting_cash'),
    chanceBestIsLuck: number(funds, 'chance_best_is_luck'),
    groups: Object.entries(groups).map(([name, markets]) => ({
      name,
      markets: list(markets, name).map((market) => {
        if (typeof market !== 'string' || market === '') {
          throw new Error(`"${name}" has a market without a name`);
        }
        return market;
      }),
    })),
    funds: parseTestedRules(funds),
    crypto: list(source['crypto'], 'crypto').map(parseTestedRules),
    hourly: list(source['hourly'], 'hourly').map(parseHourly),
  };
}

export function bestRule(rules: readonly RuleResult[]): RuleResult {
  return rules.reduce((best, rule) => (rule.lead > best.lead ? rule : best));
}

export function verdict({ low, high }: { low: number; high: number }): 'better' | 'worse' | 'unclear' {
  if (low > 0) {
    return 'better';
  }
  return high < 0 ? 'worse' : 'unclear';
}

export function countOf(count: number, total: number): string {
  return count === 0 ? `None of the ${total}` : `${count} of the ${total}`;
}
