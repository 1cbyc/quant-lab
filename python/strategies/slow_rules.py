import pandas as pd

YEAR_BARS = 252


def month_ends(stamps):
    month = stamps.dt.to_period("M")
    return (month != month.shift(-1)) & (stamps.index < stamps.index[-1])


def monthly(prices, decide):
    ends = month_ends(prices["timestamp"])
    decisions = decide(prices[ends]).astype(float)
    return decisions.reindex(prices.index).ffill() == 1.0


def beats_cash(months):
    def decide(ends):
        return (ends["price"] / ends["price"].shift(months)) > (
            ends["cash"] / ends["cash"].shift(months)
        )

    return lambda prices: monthly(prices, decide)


def above_average(months):
    def decide(ends):
        return ends["price"] > ends["price"].rolling(months).mean()

    return lambda prices: monthly(prices, decide)


def below_average(months):
    def decide(ends):
        return ends["price"] < ends["price"].rolling(months).mean()

    return lambda prices: monthly(prices, decide)


def average_cross(short, long):
    def position(prices):
        price = prices["price"]
        return price.rolling(short).mean() > price.rolling(long).mean()

    return position


def breakout(high_bars, low_bars):
    def position(prices):
        price = prices["price"]
        state = pd.Series(float("nan"), index=price.index)
        state[price >= price.rolling(high_bars).max()] = 1.0
        state[price <= price.rolling(low_bars).min()] = 0.0
        return state.ffill() == 1.0

    return position


SLOW_RULES = {
    "3 month return": beats_cash(3),
    "6 month return": beats_cash(6),
    "12 month return": beats_cash(12),
    "10 month average": above_average(10),
    "50 and 200 day averages": average_cross(50, 200),
    "12 month high": breakout(YEAR_BARS, YEAR_BARS // 2),
    "2 year return": beats_cash(24),
    "3 year return": beats_cash(36),
    "5 year return": beats_cash(60),
    "3 year average": above_average(36),
    "below 3 year average": below_average(36),
    "below 5 year average": below_average(60),
}
