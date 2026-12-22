from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest

from market_data import load_hourly_prices

NOW = datetime(2025, 3, 1, 12, 34, tzinfo=timezone.utc)


class FakeExchange:
    def __init__(self, skip=(), bad=None):
        self.skip = set(skip)
        self.bad = bad or {}
        self.requests = []

    def __call__(self, url):
        query = parse_qs(urlparse(url).query)
        start, end = (
            datetime.fromisoformat(query[key][0]).replace(tzinfo=timezone.utc)
            for key in ("start", "end")
        )
        count = int((end - start) / timedelta(hours=1)) + 1
        assert count <= 300
        self.requests.append(count)
        stamps = [start + timedelta(hours=i) for i in range(count)]
        return [
            self.bad.get(s, [int(s.timestamp()), 90, 110, 100, 105, 1.5])
            for s in reversed(stamps)
            if s not in self.skip
        ]


def test_downloads_pages_in_time_order_and_skips_the_unfinished_hour(tmp_path):
    exchange = FakeExchange()
    prices, missing = load_hourly_prices("BTC-USD", 30, tmp_path, NOW, exchange)
    assert exchange.requests == [300, 300, 120]
    assert len(prices) == 720 and missing == 0
    assert prices["timestamp"].is_monotonic_increasing
    assert prices["timestamp"].iloc[-1] == datetime(2025, 3, 1, 11)
    assert prices.iloc[0][["open", "price"]].tolist() == [100, 105]


def test_only_new_hours_are_downloaded_again(tmp_path):
    load_hourly_prices("BTC-USD", 30, tmp_path, NOW, FakeExchange())
    again = FakeExchange()
    load_hourly_prices("BTC-USD", 30, tmp_path, NOW, again)
    assert again.requests == []
    later = FakeExchange()
    prices, _ = load_hourly_prices(
        "BTC-USD", 30, tmp_path, NOW + timedelta(hours=5), later
    )
    assert later.requests == [5]
    assert len(prices) == 720


def test_a_longer_history_is_downloaded_in_full(tmp_path):
    load_hourly_prices("BTC-USD", 2, tmp_path, NOW, FakeExchange())
    prices, _ = load_hourly_prices("BTC-USD", 10, tmp_path, NOW, FakeExchange())
    assert len(prices) == 240


def test_small_gaps_are_reported_and_large_gaps_are_rejected(tmp_path):
    hours = [datetime(2025, 2, 20, h, tzinfo=timezone.utc) for h in range(12)]
    _, missing = load_hourly_prices(
        "BTC-USD", 30, tmp_path / "a", NOW, FakeExchange(skip=hours[:3])
    )
    assert missing == 3
    with pytest.raises(ValueError, match="missing 12"):
        load_hourly_prices(
            "BTC-USD", 30, tmp_path / "b", NOW, FakeExchange(skip=hours)
        )


@pytest.mark.parametrize("values", [[90, 110, 0, 105], [90, 110, 100, 120]])
def test_bad_bars_are_rejected_and_not_cached(tmp_path, values):
    stamp = datetime(2025, 2, 28, tzinfo=timezone.utc)
    exchange = FakeExchange(bad={stamp: [int(stamp.timestamp()), *values, 1]})
    with pytest.raises(ValueError):
        load_hourly_prices("BTC-USD", 5, tmp_path, NOW, exchange)
    assert not list(tmp_path.iterdir())


def assert_every_hour(prices, days, end):
    last = end.replace(minute=0, tzinfo=None)
    hours = [last - timedelta(hours=back) for back in range(24 * days, 0, -1)]
    assert prices["timestamp"].tolist() == hours


def test_older_periods_join_the_saved_prices_without_a_hole(tmp_path):
    load_hourly_prices("BTC-USD", 5, tmp_path, NOW, FakeExchange())
    older = FakeExchange()
    prices, _ = load_hourly_prices(
        "BTC-USD", 5, tmp_path, NOW - timedelta(days=20), older
    )
    assert_every_hour(prices, 5, NOW - timedelta(days=20))
    assert sum(older.requests) == 24 * 20
    whole = FakeExchange()
    joined, _ = load_hourly_prices("BTC-USD", 25, tmp_path, NOW, whole)
    assert_every_hour(joined, 25, NOW)
    assert whole.requests == []


def test_a_later_period_fills_the_time_since_the_saved_prices(tmp_path):
    load_hourly_prices("BTC-USD", 5, tmp_path, NOW, FakeExchange())
    later = NOW + timedelta(days=20)
    load_hourly_prices("BTC-USD", 5, tmp_path, later, FakeExchange())
    again = FakeExchange()
    joined, _ = load_hourly_prices("BTC-USD", 25, tmp_path, later, again)
    assert_every_hour(joined, 25, later)
    assert again.requests == []


@pytest.mark.parametrize("problem", ["missing hours", "bad bar"])
def test_problems_between_two_periods_are_not_saved(tmp_path, problem):
    load_hourly_prices("BTC-USD", 5, tmp_path, NOW, FakeExchange())
    saved = (tmp_path / "BTC-USD-1h.csv").read_text()
    hours = [datetime(2025, 2, 15, h, tzinfo=timezone.utc) for h in range(12)]
    if problem == "missing hours":
        exchange = FakeExchange(skip=hours)
    else:
        bar = [int(hours[0].timestamp()), 90, 110, 100, 120, 1]
        exchange = FakeExchange(bad={hours[0]: bar})
    with pytest.raises(ValueError):
        load_hourly_prices("BTC-USD", 5, tmp_path, NOW - timedelta(days=20), exchange)
    assert (tmp_path / "BTC-USD-1h.csv").read_text() == saved
