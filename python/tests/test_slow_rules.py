import numpy as np
import pandas as pd
import pytest

from backtest import BacktestConfig, run_backtest
from daily_prices import add_cash
from slow_research import judge, score_market
from strategies.positions import to_signals
from strategies.slow_rules import SLOW_RULES
from timing import chance_of_luck, leads, reshuffled_leads, timed_profit


def market(seed=1, days=2600):
    rng = np.random.default_rng(seed)
    price = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, days)))
    stamps = pd.Series(pd.bdate_range("2010-01-04", periods=days))
    growth = pd.Series(1.0001 ** np.arange(days), index=pd.DatetimeIndex(stamps))
    opens = np.concatenate([[100.0], price[:-1]]) * 1.001
    return add_cash(
        pd.DataFrame({"timestamp": stamps, "open": opens, "price": price, "symbol": "X"}),
        growth,
    )


@pytest.mark.parametrize("name", SLOW_RULES)
def test_rules_never_use_later_prices(name):
    prices = market()
    full = SLOW_RULES[name](prices)
    assert full.any() and not full.all()
    for cut in (1500, 1507, 2111):
        early = SLOW_RULES[name](prices[:cut])
        assert early[:-1].tolist() == full[: cut - 1].tolist()


def test_monthly_rule_changes_only_after_a_month_end():
    prices = market()
    position = SLOW_RULES["3 month return"](prices)
    month = prices["timestamp"].dt.month
    changed = position != position.shift(fill_value=False)
    assert (month[changed] != month.shift(-1)[changed]).all()


def test_timed_profit_matches_the_backtest_for_one_trade():
    prices = market(days=60)
    position = pd.Series(False, index=prices.index)
    position[10:30] = True
    config = BacktestConfig(lots_per_unit=10**9, slippage_rate=0)
    result = run_backtest(prices.assign(signal=to_signals(position)), config)
    wanted = position.shift(fill_value=False).to_numpy()
    profit = timed_profit(
        prices["open"].to_numpy(), prices["price"].to_numpy(), wanted, 0.001, 10**6
    )
    assert 5_000 * profit.sum() == pytest.approx(
        result.metrics.final_equity - config.initial_capital, abs=1e-3
    )


def test_always_in_the_market_has_no_lead():
    prices = market()
    opens, closes = prices["open"].to_numpy(), prices["price"].to_numpy()
    wanted = np.ones(len(prices), dtype=bool)
    profit = timed_profit(opens, closes, wanted, 0.0015)[:, None]
    assert leads(profit[:, :, None], profit) == pytest.approx(0)


def edges(extra):
    rng = np.random.default_rng(5)
    holding = rng.normal(0, 1, (2500, 4))
    rules = holding[:, :, None] + rng.normal(0, 0.5, (2500, 4, 6))
    rules[:, :, 2] += extra
    average = leads(rules, holding).mean(axis=0)
    return average, reshuffled_leads(rules, holding, samples=300)


def test_only_a_real_edge_beats_luck_across_all_rules():
    assert chance_of_luck(*edges(0)) > 0.05
    average, draws = edges(0.2)
    assert average.argmax() == 2
    assert chance_of_luck(average, draws) < 0.05


def test_every_rule_is_judged_together():
    config = BacktestConfig(lots_per_unit=1_000_000)
    tested = {s: score_market(market(i), config)[0] for i, s in enumerate(["SPY", "TLT"])}
    outcome = judge(tested, samples=20)
    assert len(outcome["rules"]) == len(SLOW_RULES) + 2
    assert outcome["markets"] == 2
    assert 0 <= outcome["chance_best_is_luck"] <= 1
