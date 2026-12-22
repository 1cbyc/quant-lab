import argparse
import csv
import json
import random
import re
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backtest import BacktestConfig, run_backtest
from daily_prices import add_cash, load_cash_growth, load_daily_prices
from findings import write_findings
from market_data import load_hourly_prices
from markets import DAILY_CANDIDATES, MARKETS, compare_markets, daily_profit
from research import CANDIDATES, TEST_DAYS, TRAIN_DAYS, walk_forward
from risk import compare_at_same_risk
from slow_research import judge, score_market, weekday_bars
from strategies.sma_crossover import generate_price_data, sma_crossover_strategy

DATA_DIR = Path(__file__).resolve().parent / "data"
FINDINGS = Path(__file__).resolve().parent.parent / "results" / "findings.json"
CRYPTO = BacktestConfig(lots_per_unit=1_000_000)
COINS = ["BTC-USD", "ETH-USD"]
COINS_START = datetime(2017, 1, 3)


def generate_trade_data(num_trades=100, output_dir=DATA_DIR):
    symbols = ["AAPL", "TSLA", "MSFT", "BTC-USD"]
    base_date = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    rows = [
        {
            "id": i + 1,
            "symbol": random.choice(symbols),
            "timestamp": (base_date + timedelta(minutes=i * 15)).isoformat(),
            "price": round(random.uniform(100, 500), 2),
            "quantity": random.randint(1, 10),
            "side": random.choice(["BUY", "SELL"]),
        }
        for i in range(num_trades)
    ]

    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "trades.csv"
    with output_file.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["id", "symbol", "timestamp", "price", "quantity", "side"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return output_file


def write_results(prices, source, output_dir, config=BacktestConfig()):
    result = run_backtest(sma_crossover_strategy(prices), config)

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "validation.csv").unlink(missing_ok=True)
    trades_file = output_dir / "strategy_trades.csv"
    result.trades.to_csv(trades_file, index=False)
    result.equity.to_csv(output_dir / "equity.csv", index=False)
    summary = {"source": source, **result.metrics_dict()}
    (output_dir / "metrics.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    return trades_file, result.metrics


def run_strategy(symbol="AAPL", output_dir=DATA_DIR):
    return write_results(generate_price_data(symbol), "simulated", output_dir)


def load_crypto(product, days, output_dir, until=None):
    now = datetime.now(timezone.utc)
    end = min(until + timedelta(days=1), now) if until else now
    prices, missing = load_hourly_prices(
        product, days, output_dir / "prices", now=end
    )
    print(f"{len(prices)} hourly {product} prices from coinbase, {missing} hours missing")
    return prices


def run_crypto(product="BTC-USD", days=365, output_dir=DATA_DIR):
    prices = load_crypto(product, days, output_dir)
    return write_results(prices, "coinbase", output_dir, CRYPTO)


def empty_folder(output_dir, period):
    folder = output_dir / "research" / period
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.csv"):
        old.unlink()
    return folder


def run_research(product="BTC-USD", days=1460, until=None, output_dir=DATA_DIR):
    prices = load_crypto(product, days, output_dir, until)
    period = f"{product}-until-{until:%Y-%m-%d}" if until else product
    folder = empty_folder(output_dir, period)

    report = {}
    for name in CANDIDATES:
        outcome = walk_forward(prices, name, CRYPTO)
        outcome.result.trades.to_csv(folder / f"{name}.csv", index=False)
        same_risk = compare_at_same_risk(outcome.result.equity, CRYPTO)
        report[name] = {
            **outcome.result.metrics_dict(),
            "same_risk": asdict(same_risk),
            "periods": outcome.periods,
        }
        metrics = outcome.result.metrics
        wins = sum(
            period["return"] > period["benchmark_return"] for period in outcome.periods
        )
        sharpe = "n/a" if metrics.sharpe is None else f"{metrics.sharpe:.2f}"
        print(
            f"{name:15} return {metrics.total_return:8.2%}"
            f"  buy and hold {metrics.benchmark_return:8.2%}"
            f"  drawdown {metrics.max_drawdown:8.2%}  sharpe {sharpe:>5}"
            f"  trades {metrics.trade_count:4}  fees ${metrics.total_fees:,.0f}"
            f"  beat it in {wins} of {len(outcome.periods)} periods"
        )
        print(
            f"{'at equal risk':15} profit ${same_risk.strategy_profit:,.0f}"
            f"  holding ${same_risk.holding_profit:,.0f}"
            f"  largest fall ${same_risk.strategy_drawdown:,.0f}"
            f"  holding ${same_risk.holding_drawdown:,.0f}"
            f"  difference ${same_risk.difference_low:,.0f}"
            f" to ${same_risk.difference_high:,.0f} in 90% of reshuffles"
        )
    (folder / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


def run_markets(until, output_dir=DATA_DIR):
    symbols = [symbol for group in MARKETS.values() for symbol in group]
    prices = {
        symbol: load_daily_prices(symbol, until, output_dir / "prices")
        for symbol in symbols
    }
    folder = empty_folder(output_dir, f"markets-until-{until:%Y-%m-%d}")
    report = {}
    for name in DAILY_CANDIDATES:
        profits = {}
        for symbol in symbols:
            result = walk_forward(
                prices[symbol], name, CRYPTO, candidates=DAILY_CANDIDATES
            ).result
            result.trades.to_csv(folder / f"{symbol}-{name}.csv", index=False)
            profits[symbol] = daily_profit(result.equity, CRYPTO)
        report[name] = compare_markets(profits, MARKETS)
        for group in ["all", *MARKETS]:
            row = report[name][group]
            print(
                f"{name} {group:13} ahead of equal-risk holding in"
                f" {row['ahead']:2} of {row['markets']:2}"
                f"  average edge {row['edge']:+.2f}"
                f"  90% range {row['low']:+.2f} to {row['high']:+.2f}"
            )
    (folder / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


def print_judgement(title, outcome):
    print(f"\n{title}, {outcome['markets']} markets from {outcome['first_day']}")
    print(f"chance the best rule is luck: {outcome['chance_best_is_luck']:.1%}")
    for rule, row in outcome["rules"].items():
        print(
            f"{rule:24} ahead in {row['ahead']:2}  lead {row['lead']:+.2f}"
            f" ({row['low']:+.2f} to {row['high']:+.2f})"
            f"  halves {row['first_half']:+.2f} {row['second_half']:+.2f}"
            f"  cheap {row['cheap']:+.2f}  above cash {row['above cash']:+.2f}"
        )


def run_slow(until, output_dir=DATA_DIR):
    growth = load_cash_growth(until, output_dir / "prices")
    symbols = [symbol for group in MARKETS.values() for symbol in group]
    prices = [load_daily_prices(s, until, output_dir / "prices") for s in symbols]
    days = (until + timedelta(days=1) - COINS_START).days
    for coin in COINS:
        hourly = load_crypto(coin, days, output_dir, until.replace(tzinfo=timezone.utc))
        prices.append(weekday_bars(hourly.assign(symbol=coin)))
    prices = [add_cash(frame, growth) for frame in prices]

    with ProcessPoolExecutor() as pool:
        count = len(prices)
        scored = list(pool.map(score_market, prices, [CRYPTO] * count))
        young = list(pool.map(score_market, prices[-2:], [CRYPTO] * 2, [12] * 2))

    folder = empty_folder(output_dir, f"slow-until-{until:%Y-%m-%d}")
    plain = {}
    for symbol, (_, results) in zip([*symbols, *COINS], scored):
        for rule, result in results.items():
            name = f"{symbol}-{rule.replace(' ', '-')}"
            result.trades.to_csv(folder / f"{name}.csv", index=False)
            plain[name] = result.metrics_dict()
    for coin, (_, results) in zip(COINS, young):
        for rule, result in results.items():
            name = f"{coin}-from-2nd-year-{rule.replace(' ', '-')}"
            result.trades.to_csv(folder / f"{name}.csv", index=False)
            plain[name] = result.metrics_dict()

    funds = {s: views for s, (views, _) in zip(symbols, scored)}
    crypto = {s: views for s, (views, _) in zip(COINS, scored[-2:])}
    crypto_young = {s: views for s, (views, _) in zip(COINS, young)}
    report = {
        "funds": judge(funds),
        "crypto after 5 years": judge(crypto),
        "crypto after 1 year": judge(crypto_young),
    }
    for title, outcome in report.items():
        print_judgement(title, outcome)
    (folder / "report.json").write_text(
        json.dumps({**report, "plain": plain}, indent=2, allow_nan=False) + "\n"
    )


def product_name(text):
    if not re.fullmatch(r"[A-Z0-9]+-[A-Z0-9]+", text):
        raise argparse.ArgumentTypeError("use a market name such as BTC-USD")
    return text


def utc_day(text):
    return datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=timezone.utc)


def main():
    parser = argparse.ArgumentParser(description="quant lab python layer")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("random", help="write dummy trades (default)")
    commands.add_parser("strategy", help="sma crossover on simulated prices")
    crypto = commands.add_parser("crypto", help="sma crossover on real hourly prices")
    crypto.add_argument("--product", type=product_name, default="BTC-USD")
    crypto.add_argument("--days", type=int, default=365)
    research = commands.add_parser(
        "research", help="compare slower strategies on prices they were not tuned on"
    )
    research.add_argument("--product", type=product_name, default="BTC-USD")
    research.add_argument("--days", type=int, default=1460)
    research.add_argument("--until", type=utc_day, help="last day to include, such as 2022-12-21")
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for name, about in [
        ("markets", "daily sma and ema on 55 stock, bond, commodity and other funds"),
        ("slow", "rules over months and years on the same funds, bitcoin and ethereum"),
        ("findings", "collect the saved reports into the file the dashboard shows"),
    ]:
        command = commands.add_parser(name, help=about)
        command.add_argument(
            "--until",
            type=utc_day,
            default=today - timedelta(days=1),
            help="last day to include, such as 2026-12-21",
        )
    args = parser.parse_args()

    if args.command == "strategy":
        trades_file, metrics = run_strategy()
    elif args.command == "crypto":
        if args.days < 2:
            parser.error("--days must be at least 2")
        trades_file, metrics = run_crypto(args.product, args.days)
    elif args.command in ("markets", "slow", "findings"):
        if args.until >= today:
            parser.error("--until must be a day that has finished")
        if args.command == "findings":
            written = write_findings(
                DATA_DIR / "research", FINDINGS, COINS, args.until, CRYPTO
            )
            print(f"findings written to {written}")
            return
        run = run_markets if args.command == "markets" else run_slow
        run(args.until.replace(tzinfo=None))
        return
    elif args.command == "research":
        if args.days < TRAIN_DAYS + TEST_DAYS:
            parser.error(f"--days must be at least {TRAIN_DAYS + TEST_DAYS}")
        run_research(args.product, args.days, args.until)
        return
    else:
        print(f"random trades written to {generate_trade_data()}")
        return

    sharpe = "n/a" if metrics.sharpe is None else f"{metrics.sharpe:.2f}"
    print(f"sma crossover on {metrics.symbol}")
    print(f"  trades:        {metrics.trade_count}")
    print(f"  final equity:  ${metrics.final_equity:,.2f}")
    print(f"  return:        {metrics.total_return:.2%}")
    print(f"  buy and hold:  {metrics.benchmark_return:.2%}")
    print(f"  max drawdown:  {metrics.max_drawdown:.2%}")
    print(f"  sharpe:        {sharpe}")
    print(f"  fees paid:     ${metrics.total_fees:,.2f}")
    print(f"trades written to {trades_file}")


if __name__ == "__main__":
    main()
