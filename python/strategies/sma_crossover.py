import numpy as np
import pandas as pd


def generate_price_data(symbol, days=30, initial_price=100, seed=42, end=None):
    if end is None:
        end = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    dates = pd.date_range(end=end, periods=days * 24, freq="h")
    returns = np.random.RandomState(seed).normal(0, 0.02, len(dates))

    prices = [float(initial_price)]
    for change in returns[1:]:
        prices.append(max(prices[-1] * (1 + change), 1.0))

    return pd.DataFrame(
        {
            "timestamp": dates,
            "symbol": symbol,
            "open": [prices[0], *prices[:-1]],
            "price": prices,
        }
    )


def calculate_sma(prices, window):
    return prices.rolling(window=window).mean()


def sma_crossover_strategy(price_data, short_window=5, long_window=20):
    if not 0 < short_window < long_window:
        raise ValueError("short window must be positive and below the long window")

    result = price_data.copy()
    result["sma_short"] = calculate_sma(result["price"], short_window)
    result["sma_long"] = calculate_sma(result["price"], long_window)

    gap = result["sma_short"] - result["sma_long"]
    previous = gap.shift(1)
    result["signal"] = 0
    result.loc[(gap > 0) & (previous <= 0), "signal"] = 1
    result.loc[(gap < 0) & (previous >= 0), "signal"] = -1
    return result
