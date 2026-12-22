import type { Validation } from '../utils/backtest';

export default function ValidationStatus({ validation }: { validation: Validation }) {
  switch (validation.status) {
    case 'unchecked':
      return <p className="text-muted">The Haskell validator has not checked these trades yet.</p>;
    case 'passed':
      return <p className="text-good">✓ Every trade passed the Haskell validator.</p>;
    case 'failed':
      return (
        <div className="text-bad">
          <p>✕ The Haskell validator found problems. Do not trust these results.</p>
          <ul className="mt-2 list-disc pl-5">
            {validation.problems.map(({ tradeId, problem }) => (
              <li key={`${tradeId}-${problem}`}>
                Trade {tradeId}: {problem}
              </li>
            ))}
          </ul>
        </div>
      );
  }
}
