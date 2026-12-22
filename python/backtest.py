import math
from dataclasses import asdict, dataclass

import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    initial_capital: float = 10_000.0
    max_trade_value: float = 5_000.0
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    periods_per_year: int = 24 * 365


@dataclass(frozen=True)
class BacktestMetrics:
    symbol: str
    initial_capital: float
    final_equity: float
    final_cash: float
    open_quantity: int
    total_return: float
    benchmark_return: float
    max_drawdown: float
    sharpe: float | None
    trade_count: int
    total_fees: float


@dataclass(frozen=True)
class BacktestResult:
    trades: pd.DataFrame
    equity: pd.DataFrame
    metrics: BacktestMetrics

    def metrics_dict(self):
        return asdict(self.metrics)


TRADE_COLUMNS = [
    "id",
    "symbol",
    "signal_timestamp",
    "timestamp",
    "price",
    "quantity",
    "side",
    "fee",
]


def affordable_quantity(cash, price, config):
    by_cash = cash / (price * (1 + config.fee_rate))
    by_limit = config.max_trade_value / price
    return max(int(min(by_cash, by_limit)), 0)


def max_drawdown(equity):
    return float((equity / equity.cummax() - 1).min())


def sharpe_ratio(equity, periods_per_year):
    returns = equity.pct_change().dropna()
    deviation = returns.std()
    if len(returns) < 2 or not deviation > 0:
        return None
    return float(returns.mean() / deviation * math.sqrt(periods_per_year))


def benchmark_equity(prices, config):
    entry = prices.iloc[0] * (1 + config.slippage_rate)
    quantity = affordable_quantity(config.initial_capital, entry, config)
    cash = config.initial_capital - quantity * entry * (1 + config.fee_rate)
    return cash + quantity * prices


def run_backtest(signals, config=BacktestConfig()):
    if signals.empty:
        raise ValueError("cannot backtest an empty price series")
    if signals["symbol"].nunique() != 1:
        raise ValueError("backtest expects a single symbol")
    if signals["timestamp"].dt.tz is not None:
        raise ValueError("timestamps must be utc without a timezone")
    if not (
        signals["timestamp"].is_monotonic_increasing
        and signals["timestamp"].is_unique
    ):
        raise ValueError("prices must be in time order without repeated timestamps")
    if not ((signals["price"] > 0) & (signals["price"] < math.inf)).all():
        raise ValueError("prices must be positive and finite")

    symbol = signals["symbol"].iloc[0]
    cash = config.initial_capital
    quantity = 0
    total_fees = 0.0
    trades = []
    equity = []
    pending_signal = 0
    pending_timestamp = None

    for bar in signals.itertuples(index=False):
        order = 0
        if pending_signal == 1 and quantity == 0:
            fill = bar.price * (1 + config.slippage_rate)
            order = affordable_quantity(cash, fill, config)
        elif pending_signal == -1 and quantity > 0:
            fill = bar.price * (1 - config.slippage_rate)
            order = -quantity

        if order != 0:
            fee = abs(order) * fill * config.fee_rate
            cash -= order * fill + fee
            quantity += order
            total_fees += fee
            trades.append(
                {
                    "id": len(trades) + 1,
                    "symbol": symbol,
                    "signal_timestamp": pending_timestamp.isoformat(),
                    "timestamp": bar.timestamp.isoformat(),
                    "price": fill,
                    "quantity": abs(order),
                    "side": "BUY" if order > 0 else "SELL",
                    "fee": fee,
                }
            )

        equity.append(cash + quantity * bar.price)
        pending_signal = bar.signal
        pending_timestamp = bar.timestamp

    curve = pd.DataFrame(
        {
            "timestamp": [stamp.isoformat() for stamp in signals["timestamp"]],
            "price": signals["price"].to_numpy(),
            "equity": equity,
            "benchmark": benchmark_equity(signals["price"], config).to_numpy(),
        }
    )
    metrics = BacktestMetrics(
        symbol=symbol,
        initial_capital=config.initial_capital,
        final_equity=float(equity[-1]),
        final_cash=float(cash),
        open_quantity=int(quantity),
        total_return=float(equity[-1] / config.initial_capital - 1),
        benchmark_return=float(
            curve["benchmark"].iloc[-1] / config.initial_capital - 1
        ),
        max_drawdown=max_drawdown(curve["equity"]),
        sharpe=sharpe_ratio(curve["equity"], config.periods_per_year),
        trade_count=len(trades),
        total_fees=float(total_fees),
    )
    return BacktestResult(
        trades=pd.DataFrame(trades, columns=TRADE_COLUMNS),
        equity=curve,
        metrics=metrics,
    )
