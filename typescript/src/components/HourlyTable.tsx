import { verdict, type HourlyTest } from '../utils/findings';
import { formatDate, formatWholeDollars } from '../utils/format';

const verdicts = {
  better: 'Ahead',
  worse: 'Behind',
  unclear: 'Within luck',
};

export default function HourlyTable({ tests, labelledBy }: { tests: HourlyTest[]; labelledBy: string }) {
  return (
    <div className="relative mt-4 overflow-x-auto" tabIndex={0} role="region" aria-labelledby={labelledBy}>
      <table className="w-full text-sm whitespace-nowrap tabular-nums">
        <thead>
          <tr className="border-b border-line text-muted">
            <th scope="col" className="py-2 pr-4 text-left font-normal">Market</th>
            <th scope="col" className="px-4 py-2 text-left font-normal">Period</th>
            <th scope="col" className="px-4 py-2 text-left font-normal">Rule</th>
            <th scope="col" className="px-4 py-2 text-right font-normal">Rule made</th>
            <th scope="col" className="px-4 py-2 text-right font-normal">Holding made</th>
            <th scope="col" className="px-4 py-2 text-right font-normal">Likely range of the gap</th>
            <th scope="col" className="py-2 pl-4 text-left font-normal">Verdict</th>
          </tr>
        </thead>
        <tbody>
          {tests.map((test) => (
            <tr key={`${test.market}-${test.lastDay}-${test.rule}`} className="border-b border-line">
              <th scope="row" className="py-2 pr-4 text-left font-normal">{test.market}</th>
              <td className="px-4 py-2">{formatDate(test.firstDay)} to {formatDate(test.lastDay)}</td>
              <td className="px-4 py-2">{test.rule}</td>
              <td className="px-4 py-2 text-right font-medium">{formatWholeDollars(test.result)}</td>
              <td className="px-4 py-2 text-right">{formatWholeDollars(test.holdingResult)}</td>
              <td className="px-4 py-2 text-right text-muted">
                {formatWholeDollars(test.low)} to {formatWholeDollars(test.high)}
              </td>
              <td className="py-2 pl-4">{verdicts[verdict(test)]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
