from dataclasses import dataclass

import numpy as np
import pandas as pd

from backtest import BacktestConfig


@dataclass(frozen=True)
class RiskComparison:
    holding_size: float
    strategy_profit: float
    holding_profit: float
    strategy_drawdown: float
    holding_drawdown: float
    ahead_in: float
    difference_low: float
    difference_high: float


def fixed_size_holding(prices, reset_bars, cost_rate):
    prices = np.asarray(prices, dtype=float)
    resets = np.arange(len(prices)) // reset_bars * reset_bars
    quantity = 1 / prices[resets]
    before = np.concatenate([[0.0], quantity[:-1]])
    moves = np.diff(prices, prepend=prices[0])
    return before * moves - np.abs(quantity - before) * prices * cost_rate


def largest_fall(profit):
    total = np.concatenate([[0.0], np.cumsum(profit)])
    return float((np.maximum.accumulate(total) - total).max())


def same_risk_profit(strategy, holding):
    deviation = holding.std()
    if not deviation > 0:
        raise ValueError("prices never moved, so risk cannot be matched")
    size = strategy.std() / deviation
    return size, holding * size


def resampled_days(count, block_days, rng):
    starts = rng.integers(0, count, size=-(-count // block_days))
    days = (starts[:, None] + np.arange(block_days)) % count
    return days.ravel()[:count]


def compare_at_same_risk(
    equity, config=BacktestConfig(), reset_days=30, block_days=60, samples=5_000, seed=0
):
    cost_rate = config.fee_rate + config.slippage_rate
    hourly = pd.DataFrame(
        {
            "strategy": equity["equity"].diff().fillna(
                equity["equity"].iloc[0] - config.initial_capital
            ),
            "holding": fixed_size_holding(equity["price"], reset_days * 24, cost_rate),
        }
    )
    daily = hourly.groupby(pd.to_datetime(equity["timestamp"]).dt.date).sum()
    strategy = daily["strategy"].to_numpy()
    unit_holding = daily["holding"].to_numpy()
    size, holding = same_risk_profit(strategy, unit_holding)

    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(samples):
        days = resampled_days(len(daily), block_days, rng)
        _, matched = same_risk_profit(strategy[days], unit_holding[days])
        differences.append(strategy[days].sum() - matched.sum())
    low, high = np.quantile(differences, [0.05, 0.95])

    return RiskComparison(
        holding_size=float(size),
        strategy_profit=float(strategy.sum()),
        holding_profit=float(holding.sum()),
        strategy_drawdown=largest_fall(strategy),
        holding_drawdown=largest_fall(holding),
        ahead_in=float(np.mean(np.array(differences) > 0)),
        difference_low=float(low),
        difference_high=float(high),
    )
