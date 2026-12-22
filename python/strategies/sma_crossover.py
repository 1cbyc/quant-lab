import numpy as np
import pandas as pd

from strategies.positions import sma_position, to_signals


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


def sma_crossover_strategy(price_data, short_window=5, long_window=20):
    position = sma_position(price_data["price"], short_window, long_window)
    return price_data.assign(signal=to_signals(position))
