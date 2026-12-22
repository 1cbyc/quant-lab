import { Fragment } from 'react';
import type { Findings } from '../utils/findings';
import { formatLead } from '../utils/format';

function shade(lead: number): string {
  const strength = Math.min(Math.abs(lead), 1) * 60;
  return `color-mix(in oklab, var(${lead > 0 ? '--ahead' : '--behind'}) ${strength}%, transparent)`;
}

export default function MarketGrid({ findings, labelledBy }: { findings: Findings; labelledBy: string }) {
  const columns = findings.funds.rules;
  const crypto = findings.crypto.flatMap((tested) => tested.rules);
  const leadFor = (rule: string, market: string) =>
    [...columns, ...crypto].find((result) => result.name === rule && market in result.each)?.each[market];
  const groups = [
    ...findings.groups,
    { name: 'Crypto', markets: findings.crypto[0]?.markets ?? [] },
  ];

  return (
    <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="region" aria-labelledby={labelledBy}>
      <table className="w-full border-separate border-spacing-0.5 text-xs tabular-nums">
        <thead>
          <tr className="align-bottom text-muted">
            <th scope="col" className="sticky left-0 bg-page pr-2 text-left font-normal">Market</th>
            {columns.map((rule) => (
              <th key={rule.name} scope="col" className="px-1 pb-1 font-normal" title={rule.label}>
                <span className="inline-block rotate-180 whitespace-nowrap [writing-mode:vertical-rl]">
                  {rule.name}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groups.map((group) => (
            <Fragment key={group.name}>
              <tr>
                <th scope="colgroup" colSpan={columns.length + 1} className="pt-4 pb-1 text-left text-sm font-medium">
                  <span className="sticky left-0 inline-block">{group.name}</span>
                </th>
              </tr>
              {group.markets.map((market) => (
                <tr key={market}>
                  <th scope="row" className="sticky left-0 bg-page pr-2 text-left font-normal whitespace-nowrap">
                    {market}
                  </th>
                  {columns.map((rule) => {
                    const lead = leadFor(rule.name, market);
                    return lead === undefined ? (
                      <td key={rule.name} className="px-1 py-1.5 text-center text-muted">n/a</td>
                    ) : (
                      <td
                        key={rule.name}
                        className="px-1 py-1.5 text-center"
                        style={{ background: shade(lead) }}
                        title={`${market}, ${rule.label}: ${formatLead(lead)}`}
                      >
                        {formatLead(lead)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
