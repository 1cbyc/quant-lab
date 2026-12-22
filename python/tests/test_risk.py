import numpy as np
import pandas as pd
import pytest

from backtest import BacktestConfig
from risk import compare_at_same_risk, fixed_size_holding, largest_fall

FREE = BacktestConfig(fee_rate=0, slippage_rate=0)


def curve(profit, prices):
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=len(prices), freq="h"),
            "price": prices,
            "equity": FREE.initial_capital + np.cumsum(profit),
        }
    )


def wandering_prices(hours=24 * 300):
    steps = np.random.default_rng(1).normal(0.0001, 0.01, hours)
    return 100 * np.exp(np.cumsum(steps))


def test_holding_is_reset_to_the_same_size_and_pays_for_it():
    profit = fixed_size_holding([100, 200, 200, 100], 2, 0.01)
    assert profit == pytest.approx([-0.01, 1.0, -0.01, -0.5])


def test_largest_fall_counts_losses_from_the_start():
    assert largest_fall([-5, 10, -3, -4]) == 7
    assert largest_fall([-8, 10]) == 8


def test_holding_compared_with_itself_is_a_tie():
    prices = wandering_prices()
    profit = 3_000 * fixed_size_holding(prices, 24 * 30, 0)
    outcome = compare_at_same_risk(curve(profit, prices), FREE, samples=50)
    assert outcome.holding_size == pytest.approx(3_000)
    assert outcome.holding_profit == pytest.approx(outcome.strategy_profit)
    assert outcome.holding_drawdown == pytest.approx(outcome.strategy_drawdown)
    assert outcome.difference_high == pytest.approx(0, abs=1e-6)


def test_steady_extra_profit_is_credited_to_the_strategy():
    prices = wandering_prices()
    profit = 3_000 * fixed_size_holding(prices, 24 * 30, 0) + 1
    outcome = compare_at_same_risk(curve(profit, prices), FREE, samples=50)
    assert outcome.strategy_profit - outcome.holding_profit == pytest.approx(len(prices))
    assert outcome.ahead_in == 1


def test_flat_prices_are_rejected():
    with pytest.raises(ValueError, match="never moved"):
        compare_at_same_risk(curve(np.zeros(48), np.full(48, 100.0)), FREE)
