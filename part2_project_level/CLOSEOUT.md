# Phase 1 close-out (2026-10-12)

**Question:** can a spot-only, long-only, unleveraged, halal-consistent crypto strategy built on Binance-listed coins beat simply holding BTC, tested honestly on 2017-2024 data?

**Answer: no, not with anything we tested. Phase 1 is closed as a negative result.** The locked 2025-2026 data was never opened, because nothing earned it.

## What was tested (all rules written before each run, real costs, dead coins included)
| Step | Idea | Outcome |
|---|---|---|
| 3 | Breakout momentum, up to 10 coins | 0.67x, worst drop -97%. Failed |
| 4a/4b | Price/volume traits predicting pumps | No out-of-sample signal. Failed |
| 4c | Basket with sell targets | Targets cost money vs 12-month hold. Failed |
| 3c | Intraday spikes and standing sell orders | Spikes exist, limit sells no better than holding (upper bound). Failed |
| 4e | Six paper-based traits | No trait consistent across 2020-21 and 2022-23. Failed |
| 6 | Share of projects reaching big peaks | Descriptive: 5x peaks in 56-75% of 2020 entries, 2-3% of 2022 entries |
| 7 | Entry-day traits vs peak, within entry year | Two weak traits passed (cooled-off projects peaked higher) |
| 8 | Money test of those two traits, costs, vs BTC | No better than buying every liquid project; lost to BTC. Failed |

## What it proved
- The payoff shape is real: a small share of projects have giant peaks, and they drive basket returns.
- Nothing on price, volume, trend, sell targets or paper traits found those winners in advance in a way that survives costs, later years, or the BTC benchmark.
- A trait can correlate with a peak and still lose money, because holding or selling after the peak gives most of it back.
- Calendar year (the market cycle) explains more of the outcome than any project trait.

## What it did not prove
- That no edge exists. Untested: fundamentals (unlocks, team, funding, developer activity), pre-listing data, other exchanges, shorter horizons with order-book data.
- Anything about the 2025-2026 period.

## Known gaps (matter only if reopened)
- Step 8 removed the non-project tokens; earlier steps did not (under 1% of coins).
- Halal token screen not written; Kraken fees, listings, Quebec availability and order minimums not checked.
- Trait direction in Step 8 came from the same years; the locked data is the only clean test.

## If reopened
1. One-month CoinGecko Analyst probe (about $129) to check dead-coin coverage and point-in-time history.
2. Only if that passes: fundamentals traits in the Step 7 / Step 8 framework, same pre-registered rules.
3. Never join or predict pump-and-dumps (manipulation; halal and ethics flag).

## Where things are
RESULTS.md (every table), README.md (how to run), scripts and tests in the repo root and tests/, older steps in Azhan-Amc/Crypto-Universe.
