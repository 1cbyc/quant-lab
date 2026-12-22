import type { RuleResult, TestedRules } from '../utils/findings';
import { formatLead, formatWholePercent } from '../utils/format';

interface Scale {
  low: number;
  high: number;
}

function scaleFor(rules: readonly RuleResult[]): Scale {
  const step = 0.1;
  return {
    low: Math.floor(Math.min(0, ...rules.map((rule) => rule.low)) / step) * step,
    high: Math.ceil(Math.max(0, ...rules.map((rule) => rule.high)) / step) * step,
  };
}

function place(value: number, { low, high }: Scale): string {
  return `${((value - low) / (high - low)) * 100}%`;
}

function Range({ rule, scale }: { rule: RuleResult; scale: Scale }) {
  return (
    <div className="relative h-6" aria-hidden="true">
      <div className="absolute inset-y-0 w-px bg-muted" style={{ left: place(0, scale) }} />
      <div
        className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-benchmark"
        style={{
          left: place(rule.low, scale),
          right: `calc(${place(scale.high, scale)} - ${place(rule.high, scale)})`,
        }}
      />
      <div
        className={`absolute top-1/2 size-2.5 -translate-1/2 rounded-full ring-2 ring-page ${
          rule.lead > 0 ? 'bg-ahead' : 'bg-behind'
        }`}
        style={{ left: place(rule.lead, scale) }}
      />
    </div>
  );
}

export default function RuleTable({ tested, labelledBy }: { tested: TestedRules; labelledBy: string }) {
  const rules = [...tested.rules].sort((a, b) => b.lead - a.lead);
  const scale = scaleFor(rules);
  const count = tested.markets.length;
  return (
    <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="region" aria-labelledby={labelledBy}>
      <table className="w-full sm:min-w-4xl text-sm tabular-nums">
        <thead>
          <tr className="border-b border-line align-bottom text-muted">
            <th scope="col" className="min-w-36 py-2 pr-3 text-left font-normal">Rule</th>
            <th scope="col" className="w-60 px-3 py-2 font-normal max-sm:hidden">
              <span className="sr-only">Chart of the lead over holding</span>
              <span className="relative block h-5" aria-hidden="true">
                <span className="absolute pr-2 whitespace-nowrap" style={{ right: `calc(${place(scale.high, scale)} - ${place(0, scale)})` }}>
                  Worse
                </span>
                <span className="absolute pl-2 whitespace-nowrap" style={{ left: place(0, scale) }}>
                  Better
                </span>
              </span>
            </th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Lead</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Likely range</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Beat holding</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Smaller worst fall</th>
            <th scope="col" className="py-2 pl-4 text-right font-normal">Typical return</th>
          </tr>
        </thead>
        <tbody>
          {rules.map((rule) => (
            <tr key={rule.name} className="border-b border-line">
              <th scope="row" className="min-w-36 py-2 pr-3 text-left font-normal">{rule.label}</th>
              <td className="px-3 py-2 max-sm:hidden"><Range rule={rule} scale={scale} /></td>
              <td className="px-3 py-2 text-right font-medium">{formatLead(rule.lead)}</td>
              <td className="px-3 py-2 text-right whitespace-nowrap text-muted">
                {formatLead(rule.low)} to {formatLead(rule.high)}
              </td>
              <td className="px-3 py-2 text-right whitespace-nowrap">{rule.ahead} of {count}</td>
              <td className="px-3 py-2 text-right whitespace-nowrap">{rule.smallerFall} of {count}</td>
              <td className="py-2 pl-4 text-right">{formatWholePercent(rule.typicalReturn)}</td>
            </tr>
          ))}
          <tr className="border-b border-line font-medium">
            <th scope="row" className="min-w-36 py-2 pr-3 text-left font-medium">Just holding</th>
            <td className="max-sm:hidden" />
            <td className="px-3 py-2 text-right">{formatLead(0)}</td>
            <td />
            <td />
            <td />
            <td className="py-2 pl-4 text-right">{formatWholePercent(tested.holdingReturn)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}
