import type { GetServerSideProps, InferGetServerSidePropsType } from 'next';
import Head from 'next/head';
import HourlyTable from '../components/HourlyTable';
import MarketGrid from '../components/MarketGrid';
import PageHeader from '../components/PageHeader';
import RuleTable from '../components/RuleTable';
import { bestRule, countOf, verdict, type Findings, type TestedRules } from '../utils/findings';
import { formatDate, formatRate, formatWholeDollars, formatWholePercent } from '../utils/format';
import { loadFindings } from '../utils/load-findings';

type Props = { status: 'ready'; findings: Findings } | { status: 'unreadable' };

export const getServerSideProps: GetServerSideProps<Props> = async ({ res }) => {
  try {
    return { props: { status: 'ready', findings: await loadFindings() } };
  } catch (error) {
    console.error('could not read the findings', error);
    res.statusCode = 500;
    return { props: { status: 'unreadable' } };
  }
};

function CryptoRules({ tested, index }: { tested: TestedRules; index: number }) {
  const spans = [...new Set(tested.rules.map((rule) => rule.span))].join(' and ');
  const clear = tested.rules.filter((rule) => verdict(rule) === 'better').length;
  const id = `crypto-${index}`;
  return (
    <section aria-labelledby={id}>
      <h3 id={id} className="font-medium">
        Rules over {spans}, scored from {formatDate(tested.firstDay)}
      </h3>
      <p className="mt-1 max-w-prose text-muted">
        {countOf(clear, tested.rules.length)} rules led by more than luck could explain.
        {tested.rules.some((rule) => rule.span === 'years') &&
          ' These rules need five years of prices before they can be scored, so there is too little history here to judge them.'}
      </p>
      <RuleTable tested={tested} labelledBy={id} />
    </section>
  );
}

function Report({ findings }: { findings: Findings }) {
  const { funds, crypto, hourly } = findings;
  const count = funds.markets.length;
  const best = bestRule(funds.rules);
  const winners = funds.rules.filter((rule) => rule.lead > 0).length;
  const hourlyAhead = hourly.filter((test) => test.result > test.holdingResult).length;
  const hourlyClear = hourly.filter((test) => verdict(test) === 'better').length;
  const cost = formatRate(findings.costPerFill);

  return (
    <>
      <h1 className="max-w-3xl text-3xl font-semibold text-balance">
        {countOf(winners, funds.rules.length)} rules beat holding on average across {count} funds
      </h1>
      <div className="mt-4 max-w-prose space-y-3">
        <p>
          Each rule decides when to be in a market and when to sit in cash. It is compared with
          holding the same market the whole time, after paying {cost} on every trade. Prices run to{' '}
          {formatDate(findings.lastDay)}.
        </p>
        <p>
          The best rule was &ldquo;{best.label}&rdquo;. It beat holding on {best.ahead} of {count} funds. The typical fund returned{' '}
          {formatWholePercent(best.typicalReturn)} with it and {formatWholePercent(funds.holdingReturn)}{' '}
          when simply held. Its worst fall was smaller on {best.smallerFall} of {count}, partly
          because it spends time out of the market.
        </p>
      </div>

      <div className="mt-12 space-y-14">
        <section aria-labelledby="funds">
          <h2 id="funds" className="text-xl font-semibold">Every rule on {count} funds</h2>
          <p className="mt-1 max-w-prose text-muted">
            Stocks, bonds, commodities, currencies and property. Lead is the average gap over
            holding. The likely range is where it landed in 90 of 100 reshuffles of the same history.
          </p>
          <RuleTable tested={funds} labelledBy="funds" />
        </section>

        <section aria-labelledby="crypto">
          <h2 id="crypto" className="text-xl font-semibold">Bitcoin and Ethereum</h2>
          <p className="mt-1 max-w-prose text-muted">
            Only two markets, and they tend to move together, so this is weaker evidence than the funds.
          </p>
          <div className="mt-6 space-y-10">
            {crypto.map((tested, index) => (
              <CryptoRules key={tested.firstDay} tested={tested} index={index} />
            ))}
            <section aria-labelledby="hourly">
              <h3 id="hourly" className="font-medium">Rules on hourly prices</h3>
              <p className="mt-1 max-w-prose text-muted">
                Profit or loss from {formatWholeDollars(findings.startingCash)}, next to a holding with
                the same day-to-day risk. {countOf(hourlyAhead, hourly.length)} tests ended ahead.{' '}
                {countOf(hourlyClear, hourly.length)} did so by more than luck could explain.
              </p>
              <HourlyTable tests={hourly} labelledBy="hourly" />
            </section>
          </div>
        </section>

        <section aria-labelledby="markets">
          <h2 id="markets" className="text-xl font-semibold">Every market</h2>
          <p className="mt-1 max-w-prose text-muted">
            The lead over holding for each rule on each market.{' '}
            <span className="whitespace-nowrap">
              <span aria-hidden="true" className="mr-1 inline-block size-2.5 rounded-full bg-ahead" />
              Blue is ahead
            </span>{' '}
            and{' '}
            <span className="whitespace-nowrap">
              <span aria-hidden="true" className="mr-1 inline-block size-2.5 rounded-full bg-behind" />
              orange is behind.
            </span>
          </p>
          <MarketGrid findings={findings} labelledBy="markets" />
        </section>

        <section aria-labelledby="method" className="max-w-prose">
          <h2 id="method" className="text-xl font-semibold">How to read this</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5">
            <li>
              Lead is the rule&apos;s yearly Sharpe ratio, which is return for the risk taken, minus
              holding&apos;s. Zero means the rule added nothing.
            </li>
            <li>
              Funds are scored after their first five years of prices. The earliest score is from{' '}
              {formatDate(funds.firstDay)}.
            </li>
            <li>
              Lead uses the same position size for the rule and for holding. Typical return does not:
              holding buys once at the start, so it depends heavily on the first day&apos;s price.
              Judge a rule by its lead.
            </li>
            <li>
              With this many rules, one can look good by chance. If none of them had any real lead,
              the best would still look at least this good {formatWholePercent(findings.chanceBestIsLuck)} of
              the time on the funds.
            </li>
            <li>The rules only buy or sit in cash. Betting on falls was not tested.</li>
          </ul>
        </section>
      </div>
    </>
  );
}

export default function FindingsPage(props: InferGetServerSidePropsType<typeof getServerSideProps>) {
  return (
    <>
      <Head>
        <title>Findings | Quant Lab</title>
        <meta name="description" content="Which trading rules beat holding, and which did not" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <PageHeader />
      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-8">
        {props.status === 'ready' ? (
          <Report findings={props.findings} />
        ) : (
          <>
            <h1 className="text-2xl font-semibold">Findings</h1>
            <p className="mt-4">
              The findings could not be read. Restore <code>results/findings.json</code> from the
              repository, then reload this page.
            </p>
          </>
        )}
      </main>
    </>
  );
}
