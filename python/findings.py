import json
from statistics import median

from markets import DAILY_CANDIDATES, MARKETS
from research import CANDIDATES
from strategies.slow_rules import SLOW_RULES

MONTH_RULES = [
    "3 month return",
    "6 month return",
    "12 month return",
    "10 month average",
    "50 and 200 day averages",
    "12 month high",
]
DAY_RULES = [f"daily {name}" for name in DAILY_CANDIDATES]
YEAR_RULES = [name for name in SLOW_RULES if name not in MONTH_RULES]
SPANS = {"days": DAY_RULES, "months": MONTH_RULES, "years": YEAR_RULES}
LABELS = {
    "daily sma": "Daily SMA, retuned quarterly",
    "daily ema": "Daily EMA, retuned quarterly",
    "3 month return": "Beat cash over 3 months",
    "6 month return": "Beat cash over 6 months",
    "12 month return": "Beat cash over 12 months",
    "10 month average": "Above its 10-month average",
    "50 and 200 day averages": "50-day average above 200-day",
    "12 month high": "Buy 12-month high, sell 6-month low",
    "2 year return": "Beat cash over 2 years",
    "3 year return": "Beat cash over 3 years",
    "5 year return": "Beat cash over 5 years",
    "3 year average": "Above its 3-year average",
    "below 3 year average": "Below its 3-year average",
    "below 5 year average": "Below its 5-year average",
}
COPIED = ["lead", "low", "high", "ahead", "smaller_fall", "each"]


def shown(name):
    words = name.replace("_", " ").split()
    words = [word.upper() if word in ("sma", "ema", "us") else word for word in words]
    text = " ".join(words)
    return text[0].upper() + text[1:]


def rounded(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    return value


def tested_rules(outcome, plain, label, spans):
    symbols = list(next(iter(outcome["rules"].values()))["each"])

    def typical(rule, measure):
        names = [f"{label.format(symbol)}-{rule.replace(' ', '-')}" for symbol in symbols]
        return median(plain[name][measure] for name in names)

    rules = [
        {
            "name": shown(rule),
            "label": LABELS[rule],
            "span": span,
            **{key: outcome["rules"][rule][key] for key in COPIED},
            "typical_return": typical(rule, "total_return"),
        }
        for span in spans
        for rule in SPANS[span]
    ]
    return {
        "first_day": outcome["first_day"],
        "holding_return": typical(SPANS[spans[0]][0], "benchmark_return"),
        "rules": rules,
    }


def hourly_tests(reports):
    return [
        {
            "market": report[rule]["symbol"],
            "rule": shown(rule),
            "first_day": report[rule]["periods"][0]["start"][:10],
            "last_day": last_day,
            "result": report[rule]["same_risk"]["strategy_profit"],
            "holding_result": report[rule]["same_risk"]["holding_profit"],
            "low": report[rule]["same_risk"]["difference_low"],
            "high": report[rule]["same_risk"]["difference_high"],
        }
        for last_day, report in reports
        for rule in CANDIDATES
    ]


def build_findings(slow, hourly, last_day, config):
    plain = slow["plain"]
    young = tested_rules(
        slow["crypto after 1 year"], plain, "{}-from-2nd-year", ["days", "months"]
    )
    old = tested_rules(slow["crypto after 5 years"], plain, "{}", ["years"])
    return rounded(
        {
            "last_day": last_day,
            "cost_per_fill": config.fee_rate + config.slippage_rate,
            "starting_cash": config.initial_capital,
            "groups": {shown(group): members for group, members in MARKETS.items()},
            "funds": {
                "chance_best_is_luck": slow["funds"]["chance_best_is_luck"],
                **tested_rules(slow["funds"], plain, "{}", list(SPANS)),
            },
            "crypto": [young, old],
            "hourly": hourly_tests(hourly),
        }
    )


def read_report(folder):
    file = folder / "report.json"
    if not file.exists():
        raise SystemExit(f"{file} is missing, see the findings section of README.md")
    return json.loads(file.read_text())


def write_findings(research_dir, target, coins, until, config):
    last_day = f"{until:%Y-%m-%d}"
    hourly = [
        (end, read_report(research_dir / f"{coin}-until-{end}"))
        for end in dict.fromkeys(["2022-12-21", last_day])
        for coin in coins
    ]
    slow = read_report(research_dir / f"slow-until-{last_day}")
    findings = build_findings(slow, hourly, last_day, config)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(findings, indent=1, allow_nan=False) + "\n")
    return target
