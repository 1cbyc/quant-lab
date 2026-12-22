import pandas as pd


def sma_position(prices, short_window, long_window):
    check_windows(short_window, long_window)
    short = prices.rolling(short_window).mean()
    return short > prices.rolling(long_window).mean()


def ema_position(prices, short_window, long_window):
    check_windows(short_window, long_window)
    short = prices.ewm(span=short_window, adjust=False, min_periods=long_window).mean()
    long = prices.ewm(span=long_window, adjust=False, min_periods=long_window).mean()
    return short > long


def mean_reversion_position(prices, window, entry):
    if window < 2 or entry <= 0:
        raise ValueError("window must be at least 2 and entry must be positive")
    rolling = prices.rolling(window)
    score = (prices - rolling.mean()) / rolling.std()
    state = pd.Series(float("nan"), index=prices.index)
    state[score <= -entry] = 1.0
    state[score >= 0] = 0.0
    return state.ffill() == 1.0


def check_windows(short_window, long_window):
    if not 0 < short_window < long_window:
        raise ValueError("short window must be positive and below the long window")


def to_signals(position):
    held = position.astype(int)
    return held.diff().fillna(held).astype(int)
