import json
import math

import pandas as pd
import pytest

from backtest import BacktestConfig
from main import run_strategy
from strategies.sma_crossover import generate_price_data


@pytest.fixture
def run(tmp_path, monkeypatch):
    def with_seed(seed):
        monkeypatch.setattr(
            "main.generate_price_data",
            lambda symbol: generate_price_data(symbol, seed=seed, end="2025-01-31"),
        )
        folder = tmp_path / str(seed)
        run_strategy(output_dir=folder)
        return (
            json.loads((folder / "metrics.json").read_text()),
            pd.read_csv(folder / "strategy_trades.csv"),
            pd.read_csv(folder / "equity.csv"),
        )

    return with_seed


def test_different_prices_give_different_results(run):
    results = [run(seed)[0] for seed in (1, 2, 3)]
    for name in (
        "final_equity",
        "final_cash",
        "total_return",
        "benchmark_return",
        "max_drawdown",
        "sharpe",
        "total_fees",
    ):
        assert len({result[name] for result in results}) == 3, name


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_results_can_be_rebuilt_from_the_trades_and_prices(run, seed):
    metrics, trades, curve = run(seed)
    prices = generate_price_data("AAPL", seed=seed, end="2025-01-31")
    config = BacktestConfig()
    start = config.initial_capital
    sign = trades["side"].map({"BUY": 1, "SELL": -1})
    fills = pd.DataFrame(
        {
            "units": (sign * trades["quantity"]).to_numpy(),
            "cash": -(
                sign * trades["price"] * trades["quantity"] + trades["fee"]
            ).to_numpy(),
        },
        index=pd.to_datetime(trades["timestamp"]),
    )
    running = fills.reindex(prices["timestamp"], fill_value=0).cumsum()
    cash = start + running["cash"].to_numpy()
    held = running["units"].to_numpy()
    equity = pd.Series(cash + held * prices["price"].to_numpy())

    entry = prices["open"].iloc[0] * (1 + config.slippage_rate)
    units = math.floor(
        min(start / (entry * (1 + config.fee_rate)), config.max_trade_value / entry)
    )
    benchmark = (
        start - units * entry * (1 + config.fee_rate) + units * prices["price"]
    )
    returns = equity / equity.shift(1) - 1
    sharpe = returns.mean() / returns.std() * math.sqrt(config.periods_per_year)

    assert curve["price"].tolist() == pytest.approx(prices["price"].tolist())
    assert curve["equity"].tolist() == pytest.approx(equity.tolist())
    assert curve["benchmark"].tolist() == pytest.approx(benchmark.tolist())
    assert metrics["trade_count"] == len(trades)
    assert metrics["open_quantity"] == pytest.approx(held[-1])
    assert metrics["total_fees"] == pytest.approx(trades["fee"].sum())
    assert metrics["final_cash"] == pytest.approx(cash[-1])
    assert metrics["final_equity"] == pytest.approx(equity.iloc[-1])
    assert metrics["total_return"] == pytest.approx(equity.iloc[-1] / start - 1)
    assert metrics["benchmark_return"] == pytest.approx(
        benchmark.iloc[-1] / start - 1
    )
    assert metrics["max_drawdown"] == pytest.approx(
        (equity / equity.cummax() - 1).min()
    )
    assert metrics["sharpe"] == pytest.approx(sharpe)
