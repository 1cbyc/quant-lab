import numpy as np
import pandas as pd

from backtest import run_backtest
from markets import DAILY_CANDIDATES, MARKETS
from research import walk_forward
from risk import largest_fall
from strategies.positions import to_signals
from strategies.slow_rules import SLOW_RULES, month_ends
from timing import chance_of_luck, leads, reshuffled_leads, timed_profit

HISTORY_MONTHS = 60
CHEAP = 0.0002


def scored_rows(prices, history_months):
    ends = prices.index[month_ends(prices["timestamp"])]
    return prices.index > ends[history_months]


def positions_for(prices, config):
    found = {name: rule(prices) for name, rule in SLOW_RULES.items()}
    for name in DAILY_CANDIDATES:
        outcome = walk_forward(prices, name, config, candidates=DAILY_CANDIDATES)
        found[f"daily {name}"] = outcome.position.reindex(prices.index, fill_value=False)
    return found


def score_market(prices, config, history_months=HISTORY_MONTHS):
    rows = scored_rows(prices, history_months)
    scored = prices[rows]
    stamps = pd.DatetimeIndex(scored["timestamp"])
    costs = {"normal": config.fee_rate + config.slippage_rate, "cheap": CHEAP}
    opens, closes = scored["open"].to_numpy(), scored["price"].to_numpy()
    cash = scored["cash"].to_numpy()
    before = np.concatenate([cash[:1], cash[:-1]])
    views = {
        "normal": (opens, closes, costs["normal"]),
        "cheap": (opens, closes, costs["cheap"]),
        "above cash": (opens / before, closes / cash, costs["normal"]),
    }

    profits = {view: {} for view in views}
    plain = {}
    everything = {**positions_for(prices, config), "holding": prices["price"] > 0}
    for name, position in everything.items():
        wanted = position.shift(fill_value=False)[rows].to_numpy()
        for view, (first, last, cost) in views.items():
            profits[view][name] = timed_profit(first, last, wanted, cost)
        if name != "holding":
            signals = to_signals(position[rows])
            plain[name] = run_backtest(scored.assign(signal=signals), config)
    return {
        view: pd.DataFrame(columns, index=stamps) for view, columns in profits.items()
    }, plain


def stack(tested, view):
    frames = {symbol: result[view] for symbol, result in tested.items()}
    joined = pd.concat(frames, axis=1).sort_index()
    rules = [name for name in next(iter(frames.values())) if name != "holding"]
    cube = np.stack(
        [joined.xs(rule, axis=1, level=1)[list(frames)].to_numpy() for rule in rules],
        axis=2,
    )
    holding = joined.xs("holding", axis=1, level=1)[list(frames)].to_numpy()
    return rules, joined.index, cube, holding


def weekday_bars(hourly):
    days = hourly.groupby(hourly["timestamp"].dt.normalize())
    bars = days.agg(open=("open", "first"), price=("price", "last"), symbol=("symbol", "last"))
    bars = bars.reset_index()
    return bars[bars["timestamp"].dt.weekday < 5].reset_index(drop=True)


def judge(tested, samples=10_000):
    rules, days, cube, holding = stack(tested, "normal")
    symbols = list(tested)
    lead = leads(cube, holding)
    average = lead.mean(axis=0)
    draws = reshuffled_leads(cube, holding, samples=samples)
    low, high = np.quantile(draws, [0.05, 0.95], axis=0)
    falls = np.array(
        [
            [largest_fall(tested[symbol]["normal"][name]) for name in [*rules, "holding"]]
            for symbol in symbols
        ]
    )
    middle = len(days) // 2
    halves = [
        np.nanmean(leads(cube[part], holding[part]), axis=0)
        for part in (slice(0, middle), slice(middle, None))
    ]
    sides = {}
    for view in ("cheap", "above cash"):
        _, _, other, held = stack(tested, view)
        sides[view] = leads(other, held).mean(axis=0)

    table = {}
    for column, rule in enumerate(rules):
        table[rule] = {
            "ahead": int((lead[:, column] > 0).sum()),
            "smaller_fall": int((falls[:, column] < falls[:, -1]).sum()),
            "lead": float(average[column]),
            "low": float(low[column]),
            "high": float(high[column]),
            "first_half": float(halves[0][column]),
            "second_half": float(halves[1][column]),
            **{view: float(values[column]) for view, values in sides.items()},
            "groups": {
                group: {
                    "ahead": int((lead[picked, column] > 0).sum()),
                    "lead": float(lead[picked, column].mean()),
                }
                for group, members in MARKETS.items()
                if (picked := [symbols.index(s) for s in members if s in symbols])
            },
            "each": dict(zip(symbols, lead[:, column].tolist())),
        }
    return {
        "markets": len(symbols),
        "first_day": f"{days[0]:%Y-%m-%d}",
        "middle_day": f"{days[middle]:%Y-%m-%d}",
        "chance_best_is_luck": chance_of_luck(average, draws),
        "rules": table,
    }
