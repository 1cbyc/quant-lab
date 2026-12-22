import type { Trade } from '../utils/backtest';
import { formatDollars, formatQuantity, formatTime } from '../utils/format';

export default function TradeTable({ trades }: { trades: Trade[] }) {
  return (
    <section aria-labelledby="trades">
      <h2 id="trades" className="text-lg font-semibold">
        Trades
      </h2>
      {trades.length === 0 ? (
        <p className="mt-4 text-muted">The strategy made no trades.</p>
      ) : (
        <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-labelledby="trades">
          <table className="w-full text-sm whitespace-nowrap tabular-nums">
            <thead>
              <tr className="border-b border-line text-muted">
                <th scope="col" className="py-2 pr-4 text-left font-normal">ID</th>
                <th scope="col" className="px-4 py-2 text-left font-normal">Time</th>
                <th scope="col" className="px-4 py-2 text-left font-normal">Side</th>
                <th scope="col" className="px-4 py-2 text-right font-normal">Price</th>
                <th scope="col" className="px-4 py-2 text-right font-normal">Quantity</th>
                <th scope="col" className="px-4 py-2 text-right font-normal">Value</th>
                <th scope="col" className="py-2 pl-4 text-right font-normal">Fee</th>
              </tr>
            </thead>
            <tbody>
              {trades.map((trade) => (
                <tr key={trade.id} className="border-b border-line">
                  <td className="py-2 pr-4">{trade.id}</td>
                  <td className="px-4 py-2">{formatTime(trade.timestamp)}</td>
                  <td className="px-4 py-2">{trade.side === 'BUY' ? 'Buy' : 'Sell'}</td>
                  <td className="px-4 py-2 text-right">{formatDollars(trade.price)}</td>
                  <td className="px-4 py-2 text-right">{formatQuantity(trade.quantity)}</td>
                  <td className="px-4 py-2 text-right">
                    {formatDollars(trade.price * trade.quantity)}
                  </td>
                  <td className="py-2 pl-4 text-right">{formatDollars(trade.fee)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
