import json

import pandas as pd
import pytest

import main
from backtest import BacktestConfig, run_backtest
from strategies.sma_crossover import generate_price_data, sma_crossover_strategy

FREE = BacktestConfig(
    initial_capital=1_000, max_trade_value=1_000, fee_rate=0, slippage_rate=0
)


def bars(prices, signals):
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2025-01-01", periods=len(prices), freq="h"),
            "symbol": "TEST",
            "price": [float(p) for p in prices],
            "signal": signals,
        }
    )


def test_fills_on_the_bar_after_the_signal():
    result = run_backtest(bars([100, 125, 150], [1, 0, 0]), FREE)
    trade = result.trades.iloc[0]
    assert trade["price"] == 125
    assert trade["signal_timestamp"] < trade["timestamp"]


def test_signal_on_the_last_bar_is_not_filled():
    assert run_backtest(bars([100, 100], [0, 1]), FREE).trades.empty


def test_open_position_counts_towards_equity():
    metrics = run_backtest(bars([100, 100, 110], [1, 0, 0]), FREE).metrics
    assert metrics.final_cash == 0
    assert metrics.open_quantity == 10
    assert metrics.final_equity == 1_100
    assert metrics.total_return == pytest.approx(0.1)


def test_costs_reduce_equity_by_the_expected_amount():
    config = BacktestConfig(
        initial_capital=1_000, max_trade_value=500, fee_rate=0.01, slippage_rate=0
    )
    metrics = run_backtest(bars([100, 100, 100], [1, -1, 0]), config).metrics
    assert metrics.total_fees == pytest.approx(10)
    assert metrics.final_equity == pytest.approx(990)


def test_slippage_worsens_both_fills():
    config = BacktestConfig(
        initial_capital=1_000, max_trade_value=1_000, fee_rate=0, slippage_rate=0.01
    )
    prices = run_backtest(bars([100, 100, 100], [1, -1, 0]), config).trades["price"]
    assert list(prices) == pytest.approx([101, 99])


def test_drawdown_uses_the_running_peak():
    metrics = run_backtest(bars([100, 100, 200, 150], [1, 0, 0, 0]), FREE).metrics
    assert metrics.max_drawdown == pytest.approx(-0.25)


def test_flat_equity_has_no_sharpe():
    assert run_backtest(bars([100, 100, 100], [0, 0, 0]), FREE).metrics.sharpe is None


@pytest.mark.parametrize("prices", [[100, 0], [100, float("nan")], [100, float("inf")]])
def test_bad_prices_are_rejected(prices):
    with pytest.raises(ValueError):
        run_backtest(bars(prices, [0, 0]), FREE)


def test_repeated_timestamps_are_rejected():
    prices = bars([100, 100], [1, 0])
    prices["timestamp"] = prices["timestamp"].iloc[0]
    with pytest.raises(ValueError, match="repeated"):
        run_backtest(prices, FREE)


def test_timestamps_with_a_timezone_are_rejected():
    prices = bars([100, 100], [1, 0])
    prices["timestamp"] = prices["timestamp"].dt.tz_localize("UTC")
    with pytest.raises(ValueError, match="timezone"):
        run_backtest(prices, FREE)


def test_sharpe_uses_only_the_returns_between_bars():
    equity = pd.Series([1_000.0, 1_000.0, 1_100.0])
    metrics = run_backtest(bars([100, 100, 110], [1, 0, 0]), FREE).metrics
    returns = equity.pct_change().dropna()
    expected = returns.mean() / returns.std() * FREE.periods_per_year**0.5
    assert metrics.sharpe == pytest.approx(expected)


def test_crossover_signals_mark_each_cross_once():
    prices = bars([5, 4, 3, 2, 3, 5, 7, 5, 2, 1], [0] * 10).drop(columns="signal")
    signals = sma_crossover_strategy(prices, 2, 3)["signal"].tolist()
    assert signals == [0, 0, 0, 0, 0, 1, 0, 0, -1, 0]


def test_signals_do_not_change_when_later_prices_are_added():
    prices = generate_price_data("TEST", end="2025-01-31")
    full = sma_crossover_strategy(prices)["signal"]
    partial = sma_crossover_strategy(prices.iloc[:300])["signal"]
    assert full.iloc[:300].tolist() == partial.tolist()


def test_simulated_prices_end_at_the_current_utc_hour():
    before = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    last = generate_price_data("TEST", days=1)["timestamp"].iloc[-1]
    after = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    assert before <= last <= after


def test_strategy_keeps_buys_within_the_trade_limit():
    result = run_backtest(sma_crossover_strategy(generate_price_data("TEST")))
    buys = result.trades[result.trades["side"] == "BUY"]
    value = buys["price"] * buys["quantity"]
    assert len(value) > 0
    assert (value <= BacktestConfig().max_trade_value).all()


def test_cash_reconciles_with_the_trade_log():
    result = run_backtest(sma_crossover_strategy(generate_price_data("TEST")))
    trades = result.trades
    direction = trades["side"].map({"BUY": -1, "SELL": 1})
    flows = direction * trades["price"] * trades["quantity"] - trades["fee"]
    assert 10_000 + flows.sum() == pytest.approx(result.metrics.final_cash)


def test_run_strategy_writes_outputs_and_clears_the_old_validation(tmp_path):
    (tmp_path / "validation.csv").write_text("stale")
    trades_file, metrics = main.run_strategy(output_dir=tmp_path)
    assert not (tmp_path / "validation.csv").exists()
    assert len(pd.read_csv(trades_file)) == metrics.trade_count
    assert json.loads((tmp_path / "metrics.json").read_text())["symbol"] == "AAPL"
    assert len(pd.read_csv(tmp_path / "equity.csv")) == 720


def test_fills_at_the_open_when_there_is_one():
    prices = bars([100, 125], [1, 0]).assign(open=[90.0, 110.0])
    assert run_backtest(prices, FREE).trades.iloc[0]["price"] == 110


def test_fractional_units_are_bought_when_allowed():
    config = BacktestConfig(
        initial_capital=1_000,
        max_trade_value=1_000,
        fee_rate=0,
        slippage_rate=0,
        lots_per_unit=1_000,
    )
    result = run_backtest(bars([4_000, 4_000, 5_000], [1, 0, 0]), config)
    assert result.trades.iloc[0]["quantity"] == 0.25
    assert result.metrics.final_equity == 1_250
