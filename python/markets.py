import numpy as np
import pandas as pd

from risk import fixed_size_holding, resampled_days
from strategies.positions import ema_position, sma_position

MARKETS = {
    "us stocks": "SPY QQQ DIA IWM MDY XLK XLF XLE XLV XLI XLP XLY XLU XLB".split(),
    "other stocks": "EFA EEM EWJ EWG EWU EWC EWA EWZ EWH EWY EWT EWW FXI INDA".split(),
    "bonds": "SHY IEF TLT TIP LQD HYG AGG EMB MUB".split(),
    "commodities": "GLD SLV USO UNG DBC DBA DBB".split(),
    "currencies": "FXE FXY FXB FXF FXA FXC UUP".split(),
    "real estate": "VNQ IYR RWX VNQI".split(),
}
DAILY_WINDOWS = [(1, 5), (2, 10), (3, 20), (5, 30), (10, 50)]
DAILY_CANDIDATES = {
    "sma": (sma_position, DAILY_WINDOWS),
    "ema": (ema_position, DAILY_WINDOWS),
}
RESET_BARS = 21
YEAR = 252


def daily_profit(equity, config):
    profit = equity["equity"].diff()
    profit.iloc[0] = equity["equity"].iloc[0] - config.initial_capital
    cost_rate = config.fee_rate + config.slippage_rate
    return pd.DataFrame(
        {
            "strategy": profit.to_numpy(),
            "holding": fixed_size_holding(equity["price"], RESET_BARS, cost_rate),
        },
        index=pd.to_datetime(equity["timestamp"]),
    )


def yearly_sharpe(profit):
    known = ~np.isnan(profit)
    count = known.sum(axis=0)
    filled = np.where(known, profit, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = filled.sum(axis=0) / count
        variance = (filled**2).sum(axis=0) / count - mean**2
        return np.where(
            (count >= YEAR) & (variance > 0), mean / np.sqrt(variance), np.nan
        ) * np.sqrt(YEAR)


def compare_markets(profits, groups, block_days=60, samples=2_000, seed=0):
    strategy = pd.DataFrame({name: p["strategy"] for name, p in profits.items()})
    holding = pd.DataFrame({name: p["holding"] for name, p in profits.items()})
    names = list(strategy.columns)
    strategy, holding = strategy.to_numpy(), holding.to_numpy()
    edge = yearly_sharpe(strategy) - yearly_sharpe(holding)

    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(samples):
        days = resampled_days(len(strategy), block_days, rng)
        draws.append(yearly_sharpe(strategy[days]) - yearly_sharpe(holding[days]))
    draws = np.array(draws)

    def summary(members):
        columns = [names.index(name) for name in members]
        averages = np.nanmean(draws[:, columns], axis=1)
        low, high = np.nanquantile(averages, [0.05, 0.95])
        return {
            "markets": len(columns),
            "ahead": int((edge[columns] > 0).sum()),
            "edge": float(edge[columns].mean()),
            "low": float(low),
            "high": float(high),
        }

    return {
        "all": summary(names),
        **{group: summary(members) for group, members in groups.items()},
        "each": {name: summary([name]) for name in names},
    }
