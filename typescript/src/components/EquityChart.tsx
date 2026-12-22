import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { EquityPoint } from '../utils/backtest';
import { formatDay, formatDollars, formatTime } from '../utils/format';

const tick = { fill: 'var(--muted)', fontSize: 12 };

export default function EquityChart({ points }: { points: EquityPoint[] }) {
  return (
    <section aria-labelledby="equity">
      <h2 id="equity" className="text-lg font-semibold">
        Equity over time
      </h2>
      <div className="mt-4 h-80">
        <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 800, height: 320 }}>
          <LineChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis
              dataKey="timestamp"
              tickFormatter={formatDay}
              minTickGap={48}
              tick={tick}
              tickLine={false}
              stroke="var(--line)"
            />
            <YAxis
              domain={['auto', 'auto']}
              tickFormatter={(value: number) => `$${value.toLocaleString('en-US')}`}
              width={64}
              tick={tick}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              formatter={(value) => (typeof value === 'number' ? formatDollars(value) : value)}
              labelFormatter={(label) => (typeof label === 'string' ? formatTime(label) : label)}
              contentStyle={{ background: 'var(--surface)', borderColor: 'var(--line)' }}
              itemStyle={{ color: 'var(--ink)' }}
            />
            <Legend
              align="left"
              verticalAlign="top"
              height={32}
              iconType="plainline"
              formatter={(label) => <span className="text-ink">{label}</span>}
            />
            <Line
              name="Strategy"
              dataKey="equity"
              stroke="var(--strategy)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              name="Buy and hold"
              dataKey="benchmark"
              stroke="var(--benchmark)"
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
