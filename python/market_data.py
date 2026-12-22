import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

API = "https://api.exchange.coinbase.com/products/{product}/candles"
HEADERS = {"User-Agent": "price-loader/1.0"}
HOUR = timedelta(hours=1)
CANDLES_PER_REQUEST = 300
MAX_MISSING_SHARE = 0.01
PRICE_COLUMNS = ["low", "high", "open", "price"]
COLUMNS = ["timestamp", *PRICE_COLUMNS, "volume"]


def fetch_json(url, attempts=4):
    request = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except OSError as error:
            status = getattr(error, "code", None)
            retryable = status is None or status == 429 or status >= 500
            if not retryable or attempt == attempts - 1:
                raise
            time.sleep(2**attempt)


def fetch_candles(product, start, end, get=fetch_json):
    rows = []
    while start < end:
        last = min(start + HOUR * (CANDLES_PER_REQUEST - 1), end - HOUR)
        query = urllib.parse.urlencode(
            {
                "granularity": 3600,
                "start": start.isoformat(),
                "end": last.isoformat(),
            }
        )
        rows += get(f"{API.format(product=urllib.parse.quote(product))}?{query}")
        start = last + HOUR

    candles = pd.DataFrame(rows, columns=COLUMNS)
    candles["timestamp"] = pd.to_datetime(candles["timestamp"], unit="s")
    return candles


def check_candles(candles, start, end):
    prices = candles[PRICE_COLUMNS].to_numpy(dtype=float)
    if not (np.isfinite(prices).all() and (prices > 0).all()):
        raise ValueError("price data has a price that is not a positive number")
    body = candles[["open", "price"]]
    if (body.min(axis=1) < candles["low"]).any() or (
        body.max(axis=1) > candles["high"]
    ).any():
        raise ValueError("price data has a bar outside its own low and high")

    expected = int((end - start) / HOUR)
    missing = expected - len(candles)
    if missing > expected * MAX_MISSING_SHARE:
        raise ValueError(f"price data is missing {missing} of {expected} hours")
    return missing


def load_hourly_prices(product, days, cache_dir, now=None, get=fetch_json):
    now = now or datetime.now(timezone.utc)
    end = now.astimezone(timezone.utc).replace(
        minute=0, second=0, microsecond=0, tzinfo=None
    )
    start = end - timedelta(days=days)
    cache = cache_dir / f"{product}-1h.csv"

    candles = pd.DataFrame(columns=COLUMNS)
    if cache.exists():
        candles = pd.read_csv(cache, parse_dates=["timestamp"])

    needed = [(start, end)]
    if not candles.empty:
        first = candles["timestamp"].min().to_pydatetime()
        last = candles["timestamp"].max().to_pydatetime() + HOUR
        needed = [(start, first), (last, end)]
        if first <= start + HOUR:
            needed = needed[1:]
    needed = [(since, until) for since, until in needed if since < until]

    frames = [fetch_candles(product, since, until, get) for since, until in needed]
    frames = [frame for frame in [candles, *frames] if not frame.empty]
    if not frames:
        raise ValueError(f"no prices returned for {product}")
    candles = (
        pd.concat(frames)
        .drop_duplicates("timestamp", keep="last")
        .sort_values("timestamp")
    )

    selected = candles[
        (candles["timestamp"] >= start) & (candles["timestamp"] < end)
    ].reset_index(drop=True)
    missing = check_candles(selected, start, end)

    if needed:
        saved_from = min(start, candles["timestamp"].min())
        saved_to = max(end, candles["timestamp"].max() + HOUR)
        check_candles(candles, saved_from, saved_to)
        cache_dir.mkdir(parents=True, exist_ok=True)
        partial = cache.with_suffix(".tmp")
        candles.to_csv(partial, index=False)
        partial.replace(cache)

    selected.insert(1, "symbol", product)
    return selected, missing
