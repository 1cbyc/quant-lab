from dataclasses import dataclass

import pandas as pd

from backtest import BacktestConfig, BacktestResult, run_backtest
from strategies.positions import (
    ema_position,
    mean_reversion_position,
    sma_position,
    to_signals,
)

SLOW_WINDOWS = [(24, 120), (48, 240), (72, 480), (120, 720), (240, 1200)]
TRAIN_DAYS = 365
TEST_DAYS = 90
CANDIDATES = {
    "sma": (sma_position, SLOW_WINDOWS),
    "ema": (ema_position, SLOW_WINDOWS),
    "mean_reversion": (
        mean_reversion_position,
        [(72, 2.0), (168, 2.0), (168, 3.0), (336, 2.0), (336, 3.0)],
    ),
}


@dataclass(frozen=True)
class WalkForward:
    result: BacktestResult
    periods: list[dict]
    position: pd.Series


def period_starts(timestamps, train_days, test_days):
    train = pd.Timedelta(days=train_days)
    step = pd.Timedelta(days=test_days)
    end = timestamps.iloc[-1] + pd.Timedelta(hours=1)
    count = (end - timestamps.iloc[0] - train) // step
    if count < 1:
        raise ValueError("not enough history for one training and one test period")
    return [end - step * remaining for remaining in range(count, 0, -1)]


def training_score(prices, position, config):
    result = run_backtest(prices.assign(signal=to_signals(position)), config)
    sharpe = result.metrics.sharpe
    return float("-inf") if sharpe is None else sharpe


def walk_forward(
    prices,
    name,
    config=BacktestConfig(),
    train_days=TRAIN_DAYS,
    test_days=TEST_DAYS,
    candidates=None,
):
    position_for, settings = (candidates or CANDIDATES)[name]
    positions = {
        setting: position_for(prices["price"], *setting) for setting in settings
    }
    stamps = prices["timestamp"]
    starts = period_starts(stamps, train_days, test_days)
    chosen_positions = []
    choices = []

    for start in starts:
        training = (stamps >= start - pd.Timedelta(days=train_days)) & (stamps < start)
        testing = (stamps >= start) & (stamps < start + pd.Timedelta(days=test_days))
        best = max(
            settings,
            key=lambda setting: training_score(
                prices[training], positions[setting][training], config
            ),
        )
        chosen_positions.append(positions[best][testing])
        choices.append(best)

    position = pd.concat(chosen_positions)
    unseen = prices.loc[position.index]
    result = run_backtest(unseen.assign(signal=to_signals(position)), config)

    periods = []
    curve_times = pd.to_datetime(result.equity["timestamp"])
    before = {"equity": config.initial_capital, "benchmark": config.initial_capital}
    for start, best in zip(starts, choices):
        rows = result.equity[
            (curve_times >= start) & (curve_times < start + pd.Timedelta(days=test_days))
        ]
        after = rows[["equity", "benchmark"]].iloc[-1]
        periods.append(
            {
                "start": start.isoformat(),
                "setting": list(best),
                "return": float(after["equity"] / before["equity"] - 1),
                "benchmark_return": float(after["benchmark"] / before["benchmark"] - 1),
            }
        )
        before = after
    return WalkForward(result=result, periods=periods, position=position)
