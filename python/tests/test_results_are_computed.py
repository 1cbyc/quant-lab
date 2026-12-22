import json

import pandas as pd
import pytest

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
def test_metrics_can_be_rebuilt_from_the_trades_and_prices(run, seed):
    metrics, trades, curve = run(seed)
    sign = trades["side"].map({"BUY": 1, "SELL": -1})
    held = (sign * trades["quantity"]).sum()
    spent = (sign * trades["price"] * trades["quantity"] + trades["fee"]).sum()
    cash = metrics["initial_capital"] - spent
    equity = cash + held * curve["price"].iloc[-1]

    assert metrics["trade_count"] == len(trades)
    assert metrics["open_quantity"] == pytest.approx(held)
    assert metrics["total_fees"] == pytest.approx(trades["fee"].sum())
    assert metrics["final_cash"] == pytest.approx(cash)
    assert metrics["final_equity"] == pytest.approx(equity)
    assert metrics["total_return"] == pytest.approx(
        equity / metrics["initial_capital"] - 1
    )
    peak = curve["equity"].cummax()
    assert metrics["max_drawdown"] == pytest.approx((curve["equity"] / peak - 1).min())
