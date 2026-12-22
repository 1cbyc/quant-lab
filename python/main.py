import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backtest import BacktestConfig, run_backtest
from market_data import load_hourly_prices
from strategies.sma_crossover import generate_price_data, sma_crossover_strategy

DATA_DIR = Path(__file__).resolve().parent / "data"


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


def run_crypto(product="BTC-USD", days=365, output_dir=DATA_DIR):
    prices, missing = load_hourly_prices(product, days, output_dir / "prices")
    print(f"{len(prices)} hourly {product} prices from coinbase, {missing} hours missing")
    config = BacktestConfig(lots_per_unit=1_000_000)
    return write_results(prices, "coinbase", output_dir, config)


def main():
    parser = argparse.ArgumentParser(description="quant lab python layer")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("random", help="write dummy trades (default)")
    commands.add_parser("strategy", help="sma crossover on simulated prices")
    crypto = commands.add_parser("crypto", help="sma crossover on real hourly prices")
    crypto.add_argument("--product", default="BTC-USD")
    crypto.add_argument("--days", type=int, default=365)
    args = parser.parse_args()

    if args.command == "strategy":
        trades_file, metrics = run_strategy()
    elif args.command == "crypto":
        if args.days < 2:
            parser.error("--days must be at least 2")
        trades_file, metrics = run_crypto(args.product, args.days)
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
