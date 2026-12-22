from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from daily_prices import load_daily_prices
from markets import MARKETS, compare_markets, yearly_sharpe

UNTIL = datetime(2025, 1, 7)


def answer(closes=(100, 102, 51, 52), adjusted=(50, 51, 51, 52), days=(2, 3, 6, 7)):
    stamps = [int(pd.Timestamp(2025, 1, day, 14, 30).timestamp()) for day in days]
    return {
        "chart": {
            "result": [
                {
                    "meta": {"gmtoffset": -18000},
                    "timestamp": stamps,
                    "indicators": {
                        "quote": [{"open": [c - 1 for c in closes], "close": closes}],
                        "adjclose": [{"adjclose": adjusted}],
                    },
                }
            ]
        }
    }


def test_splits_and_dividends_are_adjusted_in_both_prices(tmp_path):
    prices = load_daily_prices("X", UNTIL, tmp_path, lambda url: answer())
    assert prices["price"].tolist() == [50, 51, 51, 52]
    assert prices["open"].tolist() == pytest.approx([49.5, 50.5, 50, 51])
    assert prices["timestamp"].iloc[0] == pd.Timestamp("2025-01-02")


def test_days_after_the_end_are_dropped_and_saved_prices_reused(tmp_path):
    first = load_daily_prices("X", datetime(2025, 1, 6), tmp_path, lambda url: answer())
    assert len(first) == 3

    def offline(url):
        raise AssertionError("should not download again")

    again = load_daily_prices("X", datetime(2025, 1, 6), tmp_path, offline)
    pd.testing.assert_frame_equal(first, again)


@pytest.mark.parametrize(
    "bad", [answer(adjusted=(50, -1, 51, 52)), answer(days=(2, 3, 3, 7))]
)
def test_bad_prices_are_rejected_and_not_saved(tmp_path, bad):
    with pytest.raises(ValueError):
        load_daily_prices("X", UNTIL, tmp_path, lambda url: bad)
    assert not list(tmp_path.iterdir())


def profits(extra, count=6, days=1500):
    rng = np.random.default_rng(3)
    index = pd.date_range("2015-01-01", periods=days, freq="B")
    found = {}
    for number in range(count):
        holding = rng.normal(0.02, 1, days)
        found[f"m{number}"] = pd.DataFrame(
            {"strategy": holding * 2 + extra, "holding": holding}, index=index
        )
    found["m0"] = found["m0"].iloc[400:]
    return found


def test_a_scaled_copy_of_holding_has_no_edge():
    outcome = compare_markets(profits(0), {"g": ["m0", "m1"]}, samples=50)
    assert outcome["all"]["edge"] == pytest.approx(0, abs=1e-9)
    assert outcome["all"]["high"] == pytest.approx(0, abs=1e-9)


def test_a_real_edge_is_seen_in_every_market():
    outcome = compare_markets(profits(0.5), {"g": ["m0", "m1"]}, samples=50)
    assert outcome["all"]["ahead"] == outcome["all"]["markets"] == 6
    assert outcome["all"]["low"] > 0
    assert outcome["g"]["markets"] == 2


def test_short_histories_are_not_scored():
    assert np.isnan(yearly_sharpe(np.ones((100, 1)))).all()


def test_no_market_is_listed_twice():
    listed = [symbol for group in MARKETS.values() for symbol in group]
    assert len(listed) == len(set(listed))
