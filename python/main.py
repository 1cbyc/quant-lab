import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backtest import run_backtest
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


def run_strategy(symbol="AAPL", output_dir=DATA_DIR):
    result = run_backtest(sma_crossover_strategy(generate_price_data(symbol)))

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "validation.csv").unlink(missing_ok=True)
    trades_file = output_dir / "strategy_trades.csv"
    result.trades.to_csv(trades_file, index=False)
    result.equity.to_csv(output_dir / "equity.csv", index=False)
    (output_dir / "metrics.json").write_text(
        json.dumps(result.metrics_dict(), indent=2, allow_nan=False) + "\n"
    )
    return trades_file, result.metrics


def main():
    parser = argparse.ArgumentParser(description="quant lab python layer")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["random", "strategy"],
        default="random",
        help="random writes dummy trades, strategy runs the sma crossover backtest",
    )
    args = parser.parse_args()

    if args.command == "random":
        print(f"random trades written to {generate_trade_data()}")
        return

    trades_file, metrics = run_strategy()
    sharpe = "n/a" if metrics.sharpe is None else f"{metrics.sharpe:.2f}"
    print(f"sma crossover on simulated {metrics.symbol} prices")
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
