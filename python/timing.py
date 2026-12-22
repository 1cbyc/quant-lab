import numpy as np

YEAR = 252


def timed_profit(opens, closes, wanted, cost_rate, reset_bars=21):
    profit = np.zeros(len(closes))
    quantity = 0.0
    since_reset = 0
    for bar in range(len(closes)):
        if bar > 0:
            profit[bar] = quantity * (opens[bar] - closes[bar - 1])
        target = quantity
        if not wanted[bar]:
            target = 0.0
        elif quantity == 0 or bar % reset_bars == 0:
            target = 1 / opens[bar]
        profit[bar] -= abs(target - quantity) * opens[bar] * cost_rate
        quantity = target
        profit[bar] += quantity * (closes[bar] - opens[bar])
    return profit


def sharpe_from_sums(count, total, squares):
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = total / count
        variance = squares / count - mean**2
        sharpe = mean / np.sqrt(variance) * np.sqrt(YEAR)
        flat = variance <= 1e-18
    return np.where(count < YEAR, np.nan, np.where(flat, 0.0, sharpe))


def running_sums(profit):
    known = ~np.isnan(profit)
    filled = np.where(known, profit, 0.0)
    parts = np.stack([np.broadcast_to(known, filled.shape), filled, filled**2])
    twice = np.concatenate([parts, parts], axis=1)
    start = np.zeros_like(twice[:, :1])
    return np.concatenate([start, np.cumsum(twice, axis=1)], axis=1)


def leads(rules, holding):
    def sharpe(profit):
        known = ~np.isnan(profit)
        filled = np.where(known, profit, 0.0)
        return sharpe_from_sums(known.sum(0), filled.sum(0), (filled**2).sum(0))

    return sharpe(rules) - sharpe(holding)[:, None]


def reshuffled_leads(rules, holding, block=YEAR, samples=10_000, seed=0):
    days = len(rules)
    rule_sums, holding_sums = running_sums(rules), running_sums(holding)
    rng = np.random.default_rng(seed)
    lengths = np.full(-(-days // block), block)
    lengths[-1] = days - block * (len(lengths) - 1)
    draws = []
    for _ in range(samples):
        starts = rng.integers(0, days, size=len(lengths))
        rule = (rule_sums[:, starts + lengths] - rule_sums[:, starts]).sum(axis=1)
        held = (holding_sums[:, starts + lengths] - holding_sums[:, starts]).sum(axis=1)
        lead = sharpe_from_sums(*rule) - sharpe_from_sums(*held)[:, None]
        draws.append(np.nanmean(lead, axis=0))
    return np.array(draws)


def chance_of_luck(average, draws):
    best_by_luck = (draws - average).max(axis=1)
    return float((best_by_luck >= average.max()).mean())
