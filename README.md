> **Licensing update (31 October 2026):** The current policy requires prior written permission for reuse and a separate agreement for AI training. See [LICENSE](LICENSE). Earlier grants remain valid for previously licensed material; [LICENSE.previous](LICENSE.previous) preserves those terms. Any older license descriptions below describe the previous policy. Contact [ei@nsisong.com](mailto:ei@nsisong.com).

# Quant Lab

Quant Lab tests trading strategies on past prices. Python runs the backtest on real hourly crypto prices or simulated ones, Haskell checks every trade against the risk rules, and a TypeScript dashboard shows the result next to buy and hold.

It is for research only and does not place real trades.

---

## Vision
The project is a cross-language quant research system:
- **Python** → Data & Strategy Layer  
  - Fetch/generate data, run backtests, test ML-driven strategies.
- **Haskell** → Validation & Rules Layer  
  - Enforce correctness, prevent invalid trades, risk checks, and guarantee no bad logic passes through.
- **TypeScript** → Dashboard & UI Layer  
  - Visualize results, strategies, and backtests with an interactive web dashboard.

**The philosophy is:** 
- **Python for flexibility** (quick strategy experiments).  
- **Haskell for safety** (make it impossible to run with bad data).  
- **TypeScript for clarity** (see results in a clean UI).  

---

## Running it
You need Python 3.11+, Node 22.18+, and GHC with Cabal ([GHCup](https://www.haskell.org/ghcup/) installs both).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
./run.sh crypto
cd typescript && npm install && npm run dev
```

`./run.sh crypto` backtests an SMA crossover on a year of real hourly BTC-USD prices from Coinbase. Add `--product ETH-USD` or `--days 90` to change that. Prices are kept in `python/data/prices`, so later runs only download new hours. Plain `./run.sh` uses simulated prices and needs no network.

Either way, the Haskell validator then checks every trade. The run stops with an error if any trade breaks a rule. The dashboard at http://localhost:3000 shows the result.

`./run.sh research` compares slower SMA, EMA and mean reversion strategies on four years of prices. Settings are picked from one year, then scored on the next 90 days, and this repeats to the present. Only the 90-day stretches count, so no strategy is judged on prices it was tuned on. Add `--days 2180 --until 2022-12-21` to test an older period. Each strategy is also compared with a holding of the same day-to-day risk, reset to a fixed dollar size every 30 days. The report is saved in `python/data/research`.

Two more commands ask whether a rule beats holding the same market at the same level of risk:

- `./run.sh markets` runs the daily SMA and EMA strategies on 55 US-listed funds covering stocks, bonds, commodities, currencies and property.
- `./run.sh slow` runs 12 fixed rules that work over months and years on the same funds, with Bitcoin and Ethereum reported separately. It also shows how likely it is that the best rule only got lucky.

Both download daily prices from Yahoo's unofficial chart feed, which can change or stop without notice. Prices stay in `python/data/prices` and are not part of this repository.

### Findings
The dashboard's [Findings page](http://localhost:3000/findings) shows how every rule did on every market, losers included. It works straight after `cd typescript && npm install && npm run dev`, because its results are saved in [results/findings.json](results/findings.json).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/findings-dark.png">
  <img alt="The findings page, listing each rule with its lead over holding, how many funds it beat holding on, and its typical return" src="results/findings-light.png">
</picture>

That file is written by the research code, never by hand. To make it again, run these with the dates shown:

```sh
for coin in BTC-USD ETH-USD; do
  ./run.sh research --product $coin --until 2026-12-21
  ./run.sh research --product $coin --days 2180 --until 2022-12-21
done
./run.sh slow --until 2026-12-21
./run.sh findings --until 2026-12-21
```

**What the backtest assumes**
- A signal is filled at the next bar's price, never the bar that produced it.
- Every fill pays a 0.1% fee and 0.05% slippage. Real fees depend on the exchange and account.
- A position can be at most $5,000 when bought, from $10,000 of starting cash.
- Buy and hold is measured with the same limits and entry costs.

**Tests**
```sh
(cd python && ../.venv/bin/python -m pytest)
(cd haskell && cabal test)
(cd typescript && npm run typecheck && npm test)
```

---

## Tech Stack
- Python 3.11+ (pandas, numpy).
- Haskell (GHC + Cabal/Stack, with `cassava` CSV library).  
- TypeScript (Next.js, React, Recharts for visualization).  

---

## Documentation
- Check releases to see versions of what I've done
- I would make sure to keep daily commits small and descriptive (since i have decided it'd be open source).  

---
