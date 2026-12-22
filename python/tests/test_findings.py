import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from backtest import BacktestConfig
from findings import LABELS, SPANS, build_findings, write_findings
from main import COINS
from markets import MARKETS
from strategies.slow_rules import SLOW_RULES

PUBLISHED = Path(__file__).resolve().parents[2] / "results" / "findings.json"
RULES = [rule for rules in SPANS.values() for rule in rules]


def judged(symbols, rng):
    rules = {}
    for rule in RULES:
        each = dict(zip(symbols, rng.normal(0, 0.2, len(symbols)).tolist()))
        lead = float(np.mean(list(each.values())))
        rules[rule] = {
            "ahead": sum(value > 0 for value in each.values()),
            "smaller_fall": 1,
            "lead": lead,
            "low": lead - 0.1,
            "high": lead + 0.1,
            "each": each,
        }
    return {"first_day": "2001-02-03", "chance_best_is_luck": 0.25, "rules": rules}


def slow_report():
    rng = np.random.default_rng(4)
    funds = [symbol for group in MARKETS.values() for symbol in group]
    coins = ["BTC-USD", "ETH-USD"]
    names = [*funds, *coins, *(f"{coin}-from-2nd-year" for coin in coins)]
    return {
        "funds": judged(funds, rng),
        "crypto after 1 year": judged(coins, rng),
        "crypto after 5 years": judged(coins, rng),
        "plain": {
            f"{name}-{rule.replace(' ', '-')}": {
                "total_return": float(number),
                "benchmark_return": float(number * 2),
            }
            for rule in RULES
            for number, name in enumerate(names)
        },
    }


def hourly_report(coin):
    same_risk = {
        "strategy_profit": 5.0,
        "holding_profit": 4.0,
        "difference_low": -3.0,
        "difference_high": 2.0,
    }
    test = {
        "symbol": coin,
        "same_risk": same_risk,
        "periods": [{"start": "2020-01-02T03:00:00"}],
    }
    return {rule: test for rule in ("sma", "ema", "mean_reversion")}


def test_every_rule_has_one_span_and_a_label():
    assert sorted(RULES) == sorted([*SLOW_RULES, "daily sma", "daily ema"])
    assert sorted(LABELS) == sorted(RULES)


def test_findings_come_from_the_reports():
    slow = slow_report()
    found = build_findings(
        slow, [("2022-12-21", hourly_report("BTC-USD"))], "2025-01-31", BacktestConfig()
    )
    for shown, rule in zip(found["funds"]["rules"], RULES, strict=True):
        assert shown["lead"] == pytest.approx(slow["funds"]["rules"][rule]["lead"], abs=1e-6)
        assert shown["typical_return"] == 27
    assert found["funds"]["holding_return"] == 54
    young, old = found["crypto"]
    assert {rule["span"] for rule in young["rules"]} == {"days", "months"}
    assert {rule["span"] for rule in old["rules"]} == {"years"}
    assert young["rules"][0]["typical_return"] == 57.5
    assert old["rules"][0]["typical_return"] == 55.5
    assert found["hourly"][0]["first_day"] == "2020-01-02"
    assert found["hourly"][2]["rule"] == "Mean reversion"


def test_a_missing_report_changes_nothing(tmp_path):
    target = tmp_path / "findings.json"
    target.write_text("kept")
    with pytest.raises(SystemExit):
        write_findings(tmp_path, target, ["BTC-USD"], datetime(2025, 1, 31), BacktestConfig())
    assert target.read_text() == "kept"


def test_asking_for_the_older_period_lists_each_hourly_test_once(tmp_path):
    for coin in COINS:
        folder = tmp_path / f"{coin}-until-2022-12-21"
        folder.mkdir()
        (folder / "report.json").write_text(json.dumps(hourly_report(coin)))
    slow = tmp_path / "slow-until-2022-12-21"
    slow.mkdir()
    (slow / "report.json").write_text(json.dumps(slow_report()))
    target = write_findings(
        tmp_path, tmp_path / "out.json", COINS, datetime(2022, 12, 21), BacktestConfig()
    )
    hourly = json.loads(target.read_text())["hourly"]
    assert len(hourly) == len(COINS) * 3


def test_published_summaries_match_the_published_markets():
    published = json.loads(PUBLISHED.read_text())
    assert published["groups"] == {
        "US stocks": MARKETS["us stocks"],
        "Other stocks": MARKETS["other stocks"],
        "Bonds": MARKETS["bonds"],
        "Commodities": MARKETS["commodities"],
        "Currencies": MARKETS["currencies"],
        "Real estate": MARKETS["real estate"],
    }
    funds = [symbol for members in MARKETS.values() for symbol in members]
    young, old = published["crypto"]
    for tested, markets in [(published["funds"], funds), (young, COINS), (old, COINS)]:
        for rule in tested["rules"]:
            assert list(rule["each"]) == markets
            leads = list(rule["each"].values())
            assert rule["lead"] == pytest.approx(np.mean(leads), abs=2e-6)
            assert rule["ahead"] == sum(lead > 0 for lead in leads)
            assert rule["low"] <= rule["high"]
            assert 0 <= rule["smaller_fall"] <= len(leads)
