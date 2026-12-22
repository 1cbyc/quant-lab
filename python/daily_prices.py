import urllib.parse
from datetime import timedelta, timezone

import pandas as pd

from market_data import fetch_json

API = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?{query}"
COLUMNS = ["timestamp", "open", "price"]
LARGEST_GAP = pd.Timedelta(days=12)


def fetch_daily(symbol, until, get=fetch_json):
    end = until.replace(tzinfo=timezone.utc) + timedelta(days=1)
    query = urllib.parse.urlencode(
        {"period1": 0, "period2": int(end.timestamp()), "interval": "1d"}
    )
    answer = get(API.format(symbol=urllib.parse.quote(symbol), query=query))
    result = answer["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    raw = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(
                pd.Series(result["timestamp"]) + result["meta"]["gmtoffset"], unit="s"
            ).dt.normalize(),
            "open": quote["open"],
            "close": quote["close"],
            "price": result["indicators"]["adjclose"][0]["adjclose"],
        }
    ).dropna()
    raw["open"] *= raw["price"] / raw["close"]
    return raw.loc[raw["timestamp"] <= pd.Timestamp(until), COLUMNS]


def load_cash_growth(until, cache_dir, get=fetch_json):
    cache = cache_dir / f"bills-until-{until:%Y-%m-%d}.csv"
    if cache.exists():
        rates = pd.read_csv(cache, parse_dates=["timestamp"])
    else:
        rates = fetch_daily("^IRX", until, get)
        cache_dir.mkdir(parents=True, exist_ok=True)
        rates.to_csv(cache, index=False)
    rate = rates.set_index("timestamp")["price"].clip(lower=0) / 100
    days = rate.index.to_series().diff().dt.days.fillna(0)
    return (1 + rate.shift(fill_value=0) * days / 365).cumprod()


def add_cash(prices, growth):
    stamps = pd.DatetimeIndex(prices["timestamp"])
    return prices.assign(cash=growth.reindex(stamps, method="ffill").to_numpy())


def check_daily(symbol, prices, until):
    if prices.empty:
        raise ValueError(f"no prices returned for {symbol}")
    if not (prices[["open", "price"]] > 0).all(axis=None):
        raise ValueError(f"{symbol} has a price that is not positive")
    stamps = prices["timestamp"]
    if not (stamps.is_monotonic_increasing and stamps.is_unique):
        raise ValueError(f"{symbol} has repeated or unordered days")
    if stamps.diff().max() > LARGEST_GAP:
        raise ValueError(f"{symbol} has a gap of {stamps.diff().max().days} days")
    if pd.Timestamp(until) - stamps.iloc[-1] > LARGEST_GAP:
        raise ValueError(f"{symbol} prices stop at {stamps.iloc[-1]:%Y-%m-%d}")


def load_daily_prices(symbol, until, cache_dir, get=fetch_json):
    cache = cache_dir / f"{symbol}-1d-until-{until:%Y-%m-%d}.csv"
    if cache.exists():
        prices = pd.read_csv(cache, parse_dates=["timestamp"])
    else:
        prices = fetch_daily(symbol, until, get).reset_index(drop=True)
    check_daily(symbol, prices, until)
    if not cache.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        partial = cache.with_suffix(".tmp")
        prices.to_csv(partial, index=False)
        partial.replace(cache)
    return prices.assign(symbol=symbol)
