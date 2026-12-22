import type { Metrics } from '../utils/backtest';
import { formatDollars, formatPercent, formatQuantity } from '../utils/format';

export default function PortfolioMetrics({ metrics }: { metrics: Metrics }) {
  const supporting = [
    ['Buy and hold', formatPercent(metrics.benchmarkReturn)],
    ['Max drawdown', formatPercent(metrics.maxDrawdown)],
    ['Sharpe ratio', metrics.sharpe === null ? 'n/a' : metrics.sharpe.toFixed(2)],
    ['Trades', String(metrics.tradeCount)],
    ['Fees paid', formatDollars(metrics.totalFees)],
    ['Cash', formatDollars(metrics.finalCash)],
    ['Units held', formatQuantity(metrics.openQuantity)],
  ] as const;

  return (
    <section aria-labelledby="result" className="grid gap-8 md:grid-cols-[auto_1fr] md:gap-16">
      <div>
        <h2 id="result" className="text-sm text-muted">
          Final equity
        </h2>
        <p className="mt-1 text-4xl font-semibold">{formatDollars(metrics.finalEquity)}</p>
        <p className="mt-1 text-sm">
          <span className={metrics.totalReturn < 0 ? 'text-bad' : 'text-good'}>
            {formatPercent(metrics.totalReturn)}
          </span>{' '}
          <span className="text-muted">from {formatDollars(metrics.initialCapital)}</span>
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-x-8 gap-y-4 sm:grid-cols-4">
        {supporting.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="mt-0.5 font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
