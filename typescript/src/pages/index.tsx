import type { GetServerSideProps, InferGetServerSidePropsType } from 'next';
import Head from 'next/head';
import EquityChart from '../components/EquityChart';
import PageHeader from '../components/PageHeader';
import PortfolioMetrics from '../components/PortfolioMetrics';
import TradeTable from '../components/TradeTable';
import ValidationStatus from '../components/ValidationStatus';
import type { Backtest } from '../utils/backtest';
import { loadBacktest } from '../utils/load-backtest';

type Props =
  | { status: 'ready'; backtest: Backtest }
  | { status: 'missing' }
  | { status: 'unreadable' };

export const getServerSideProps: GetServerSideProps<Props> = async ({ res }) => {
  try {
    const backtest = await loadBacktest();
    return { props: backtest === null ? { status: 'missing' } : { status: 'ready', backtest } };
  } catch (error) {
    console.error('could not read the backtest results', error);
    res.statusCode = 500;
    return { props: { status: 'unreadable' } };
  }
};

export default function Home(props: InferGetServerSidePropsType<typeof getServerSideProps>) {
  return (
    <>
      <Head>
        <title>Backtest | Quant Lab</title>
        <meta name="description" content="Strategy research and backtesting" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <PageHeader />
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-8">
        <h1 className="text-2xl font-semibold">Backtest</h1>
        {props.status === 'ready' ? (
          <>
            <p className="mt-1 text-muted">
              SMA crossover on {props.backtest.metrics.symbol}, using{' '}
              {props.backtest.metrics.source === 'coinbase'
                ? 'hourly prices from Coinbase'
                : 'simulated prices'}
            </p>
            <div className="mt-8 space-y-12">
              <PortfolioMetrics metrics={props.backtest.metrics} />
              <ValidationStatus validation={props.backtest.validation} />
              <EquityChart points={props.backtest.equity} />
              <TradeTable trades={props.backtest.trades} />
            </div>
          </>
        ) : (
          <p className="mt-8">
            {props.status === 'missing'
              ? 'There are no backtest results yet.'
              : 'The backtest results could not be read.'}{' '}
            Run <code>./run.sh</code> from the project folder, then reload this page.
          </p>
        )}
      </main>
    </>
  );
}
