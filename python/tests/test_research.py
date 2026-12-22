import math

import pandas as pd
import pytest

import research
from backtest import BacktestConfig
from research import CANDIDATES, walk_forward
from strategies.positions import (
    ema_position,
    mean_reversion_position,
    sma_position,
    to_signals,
)
from strategies.sma_crossover import generate_price_data

POSITIONS = [
    (sma_position, (5, 20)),
    (ema_position, (5, 20)),
    (mean_reversion_position, (20, 1.5)),
]


@pytest.mark.parametrize(("position_for", "setting"), POSITIONS)
def test_positions_never_use_later_prices(position_for, setting):
    prices = generate_price_data("TEST", end="2025-01-31")["price"]
    full = position_for(prices, *setting)
    assert full.any() and not full.all()
    for cut in (50, 301, 500):
        assert full[:cut].tolist() == position_for(prices[:cut], *setting).tolist()


def test_mean_reversion_buys_the_dip_and_sells_at_the_average():
    prices = pd.Series([10.0, 10, 10, 10, 7, 8, 11, 11])
    position = mean_reversion_position(prices, 4, 1.4)
    assert position.tolist() == [False] * 4 + [True, True, False, False]


def test_signals_mark_changes_and_an_opening_position():
    position = pd.Series([True, True, False, False, True])
    assert to_signals(position).tolist() == [1, 0, -1, 0, 1]


def two_regimes():
    hours = 24 * 40
    wave = [100 + 10 * math.sin(2 * math.pi * i / 48) for i in range(hours)]
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=hours, freq="h"),
            "symbol": "TEST",
            "price": wave,
        }
    )


def test_settings_are_chosen_from_training_prices_only():
    config = BacktestConfig(lots_per_unit=1_000)
    prices = two_regimes()
    original = walk_forward(prices, "sma", config, 20, 10, FAST)
    changed = prices.copy()
    last_test = changed["timestamp"] >= "2025-01-31"
    changed.loc[last_test, "price"] = [
        50 + i * 0.1 for i in range(int(last_test.sum()))
    ]
    altered = walk_forward(changed, "sma", config, 20, 10, FAST)

    assert [p["setting"] for p in original.periods] == [
        p["setting"] for p in altered.periods
    ]
    assert original.periods[0] == altered.periods[0]
    assert original.periods[1]["return"] != altered.periods[1]["return"]


def test_settings_never_see_the_prices_they_are_scored_on(monkeypatch):
    seen = []
    score = research.training_score

    def record(prices, position, config):
        seen.append((prices["timestamp"].min(), prices["timestamp"].max()))
        return score(prices, position, config)

    monkeypatch.setattr(research, "training_score", record)
    outcome = walk_forward(two_regimes(), "sma", BacktestConfig(), 20, 10, FAST)
    hour = pd.Timedelta(hours=1)
    expected = [
        (start - pd.Timedelta(days=20), start - hour)
        for start in (pd.Timestamp(period["start"]) for period in outcome.periods)
        for _ in FAST["sma"][1]
    ]
    assert seen == expected


FAST = {"sma": (sma_position, [(2, 6), (4, 24)])}


def test_only_unseen_prices_are_scored():
    outcome = walk_forward(two_regimes(), "sma", train_days=20, test_days=10, candidates=FAST)
    assert outcome.result.equity["timestamp"].iloc[0] == "2025-01-21T00:00:00"
    assert len(outcome.result.equity) == 24 * 20
    growth = math.prod(1 + period["return"] for period in outcome.periods)
    assert growth - 1 == pytest.approx(outcome.result.metrics.total_return)


def test_too_little_history_is_rejected():
    with pytest.raises(ValueError, match="history"):
        walk_forward(two_regimes(), "sma")


def test_every_candidate_runs():
    prices = generate_price_data("TEST", days=460, end="2025-01-31")
    for name in CANDIDATES:
        assert len(walk_forward(prices, name).periods) == 1
