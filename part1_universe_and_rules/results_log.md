# Crypto asymmetric + momentum research - results log

Public copy: the entries on a market-regime filter (Step 4d), which belongs to a separate study, were removed. Nothing else was changed.

One entry per step, newest at the bottom. Never edit an old entry: add a new one that says what changed.
Locked rules are in protocol.md.

## Decisions so far

| Date | Decision | Why |
|---|---|---|
| 2026-10-11 | Project = venture-style discovery + momentum, tested alone and combined, with a locked final test | Avoid survivorship bias, look-ahead bias and data snooping |
| 2026-10-11 | CoinGecko free (Demo) API NOT used as the history source | Its docs limit Demo-plan history to the past 365 days |
| 2026-10-11 | Data source = Binance public data archive (data.binance.vision), daily candles | Free, no key, keeps old pairs. Checked by hand: BCCUSDT has monthly files from 2017-11 to 2018-11 even though it stopped trading |
| 2026-10-11 | Trading venue = Kraken (spot only, long only) | Where Azhan can trade from Quebec. Kraken Canada has no margin or derivatives |
| 2026-10-11 | Study period 2020-2024, final test 2025-01 to 2026-09 locked | See protocol.md |

## Step 0 - which coins exist, and how many died (DONE)

Scripts used: fetch_symbols.py, summarize_universe.py, fix_quotes.py, summarize_coins.py

Pair level (before the quote fix): 3745 pairs in the archive, 3732 with data, latest month 2026-09.
62 pairs have gaps in their months. 56 leveraged tokens flagged.
Share of pairs that had data in a year and have since stopped trading: about 90% for 2017-2018, 80% for 2021, 54% for 2024.
This overstates coins dying, because Binance retired whole groups of pairs (BTC-quoted, BUSD-quoted) while the coins kept trading.

Quote fix: 132 pairs had an unrecognised quote currency. fix_quotes.py assigned 129 of them (PAX, BKRW, THB, USD, IDRT, USDS, UST, VAI, BVND, GYEN, AED, KZT, RLUSD, SOL and "U").
The other 3 have no data. A backup of the file was saved (binance_symbols_1d.csv.bak). The coin tables did not change after the fix.

Coin level (after the fix): 3591 pairs kept, merged into 800 coins. 298 coins ended (37.2%).
Left out: 56 leveraged tokens, 85 pairs with a stablecoin or fiat base.

| Year | Coins with data | Newly listed | Ended that year | Of these, ended by now | % ended by now |
|---|---|---|---|---|---|
| 2017 | 97 | 97 | 0 | 66 | 68.0% |
| 2018 | 156 | 59 | 8 | 109 | 69.9% |
| 2019 | 187 | 39 | 10 | 119 | 63.6% |
| 2020 | 299 | 122 | 20 | 173 | 57.9% |
| 2021 | 409 | 130 | 32 | 227 | 55.5% |
| 2022 | 417 | 40 | 46 | 212 | 50.8% |
| 2023 | 405 | 34 | 41 | 174 | 43.0% |
| 2024 | 427 | 63 | 43 | 139 | 32.6% |
| 2025 | 484 | 100 | 51 | 98 | 20.2% |
| 2026 | 549 | 116 | 47 | 47 | 8.6% |

Coins that never had a USDT pair, by listing year (all of them ended, apart from 1 in 2020):

| Listing year | Coins listed | Never had USDT pair | Never-USDT that ended |
|---|---|---|---|
| 2017 | 97 | 38 | 38 |
| 2018 | 59 | 20 | 20 |
| 2019 | 39 | 3 | 3 |
| 2020 | 122 | 18 | 17 |
| 2021 | 130 | 20 | 20 |
| 2022 | 40 | 3 | 3 |
| 2023 | 34 | 0 | 0 |
| 2024 | 63 | 1 | 1 |
| 2025 | 100 | 1 | 0 |
| 2026 | 116 | 1 | 0 |

Observations:
- Survivorship bias is large: about two thirds of the coins that traded in 2017 no longer trade.
- A USDT-only universe hides many failures for early cohorts. This is why the study starts in 2020.
- Binance only lists coins it vets, so this universe understates how often crypto projects in general fail.
- The pair name LUNAUSDT has continuous files from 2020-08 to 2026-09 but its 2022-05 file is about half the usual size.
  Probably the original token collapsed and the name was reused (inference, not verified). Checked in Step 2.

## Step 2a - price download (DONE 2026-10-11)

Script: fetch_prices.py. It stops at 2024-12 on purpose: the locked test period (2025-01 to 2026-09) was never downloaded.
- Study universe: 480 USDT pairs (no leveraged tokens, no stablecoin bases). 215 more pairs skipped because they only start after 2024-12.
- Price files on disk: 480 of 480. Failed: 0. Unreadable rows: 0.
- 531,529 daily rows, from 2017-08-17 to 2024-12-31. Check: BTCUSDT 2,694 rows.
- 4 pairs have at least one missing month.

## Step 2b - base rates (DONE 2026-10-11)

Script: base_rates.py (definitions are in its header, fixed before running). Descriptive only, no strategy.
12,046 coin-months from 408 pairs: the 1st of each month 2020-01 to 2023-12, each followed for 365 days.
Per-observation file: data/base_rates_obs.csv (reused in Step 3).

### Table 1 - all snapshots pooled, by liquidity level

| Min USDT/day | Coin-months | Coins | Delisted in window | Lost 80%+ | Fail incl. delisted | Ended 5x+ | Ended 10x+ | Touched 5x+ | Touched 10x+ | Median end | Mean end | Beat BTC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 12046 | 408 | 6.7% | 9.4% | 14.8% | 7.3% | 3.6% | 15.6% | 7.6% | 0.84x | 2.36x | 21.0% |
| 100,000 | 11837 | 405 | 6.3% | 9.5% | 14.6% | 6.8% | 3.3% | 15.1% | 7.1% | 0.82x | 2.22x | 20.5% |
| 1,000,000 | 8708 | 394 | 5.3% | 12.0% | 16.2% | 4.9% | 2.1% | 11.8% | 5.0% | 0.67x | 1.74x | 19.6% |

### Table 2 - by start year (market regimes differ a lot)

| Min USDT/day | Start year | Coin-months | Lost 80%+ | Ended 5x+ | Touched 5x+ | Median end | Beat BTC | BTC avg end |
|---|---|---|---|---|---|---|---|---|
| none | 2020 | 1446 | 0.3% | 44.5% | 70.5% | 4.22x | 50.2% | 4.62x |
| none | 2021 | 2747 | 23.6% | 3.8% | 14.4% | 0.35x | 28.5% | 0.71x |
| none | 2022 | 3807 | 10.6% | 0.3% | 1.3% | 0.55x | 13.1% | 1.11x |
| none | 2023 | 4046 | 1.9% | 3.1% | 10.3% | 1.19x | 12.7% | 2.29x |
| 100,000 | 2020 | 1283 | 0.4% | 44.3% | 72.0% | 4.21x | 50.4% | 4.62x |
| 100,000 | 2021 | 2744 | 23.6% | 3.8% | 14.4% | 0.35x | 28.4% | 0.71x |
| 100,000 | 2022 | 3794 | 10.6% | 0.3% | 1.3% | 0.55x | 13.1% | 1.11x |
| 100,000 | 2023 | 4016 | 1.9% | 3.1% | 10.4% | 1.18x | 12.6% | 2.29x |
| 1,000,000 | 2020 | 686 | 0.4% | 40.7% | 68.1% | 3.77x | 46.4% | 4.62x |
| 1,000,000 | 2021 | 2596 | 24.7% | 2.7% | 11.6% | 0.33x | 26.0% | 0.71x |
| 1,000,000 | 2022 | 2986 | 12.7% | 0.3% | 1.1% | 0.49x | 13.1% | 1.11x |
| 1,000,000 | 2023 | 2440 | 1.0% | 3.0% | 9.3% | 1.15x | 13.1% | 2.29x |

### Table 3 - by coin age at the snapshot

| Min USDT/day | Age | Coin-months | Lost 80%+ | Ended 5x+ | Touched 5x+ | Median end |
|---|---|---|---|---|---|---|
| none | under 180 days | 1994 | 18.3% | 10.5% | 23.8% | 0.71x |
| none | 180 days to 2 years | 5702 | 9.7% | 9.5% | 18.1% | 0.74x |
| none | over 2 years | 4350 | 4.9% | 3.0% | 8.6% | 0.96x |
| 100,000 | under 180 days | 1908 | 19.1% | 9.6% | 23.1% | 0.66x |
| 100,000 | 180 days to 2 years | 5595 | 9.9% | 8.8% | 17.4% | 0.73x |
| 100,000 | over 2 years | 4334 | 4.9% | 3.0% | 8.6% | 0.96x |
| 1,000,000 | under 180 days | 1475 | 24.1% | 7.1% | 16.7% | 0.45x |
| 1,000,000 | 180 days to 2 years | 4081 | 12.6% | 5.4% | 12.4% | 0.57x |
| 1,000,000 | over 2 years | 3152 | 5.6% | 3.3% | 8.7% | 0.88x |

### Table 4 - effect of the reused-name split

| Min USDT/day | Series | Coin-months | Ended 5x+ | Ended 10x+ | Touched 5x+ | Touched 10x+ | Mean end |
|---|---|---|---|---|---|---|---|
| none | raw | 12046 | 7.4% | 3.8% | 15.7% | 7.8% | 6.15x |
| none | split | 12046 | 7.3% | 3.6% | 15.6% | 7.6% | 2.36x |
| 100,000 | raw | 11837 | 6.9% | 3.4% | 15.2% | 7.2% | 4.89x |
| 100,000 | split | 11837 | 6.8% | 3.3% | 15.1% | 7.1% | 2.22x |
| 1,000,000 | raw | 8708 | 4.9% | 2.2% | 11.8% | 5.0% | 1.75x |
| 1,000,000 | split | 8708 | 4.9% | 2.1% | 11.8% | 5.0% | 1.74x |

### Table 5 - coins that touched 5x: how did they end? (all start years pooled)

| Min USDT/day | Coin-months that touched 5x | Ended below 1x | Ended below 2x |
|---|---|---|---|
| none | 1882 | 3.1% | 16.6% |
| 100,000 | 1784 | 3.3% | 17.4% |
| 1,000,000 | 1029 | 5.1% | 19.0% |

### Table 6 - series cut by the split rule: 4 jumps of 5x+ in one day, 4 data gaps

| Pair | Jump date | Close before | Close after | Ratio | USDT vol before | USDT vol after |
|---|---|---|---|---|---|---|
| LUNAUSDT | 2022-05-31 | 5e-05 | 8.87 | 177400.0x | 21,343,991 | 489,342,863 |
| COCOSUSDT | 2021-01-23 | 0.000695 | 0.9003 | 1295.4x | 694,600 | 31,509,370 |
| DREPUSDT | 2021-04-02 | 0.026288 | 2.828 | 107.6x | 1,987,667 | 143,616,020 |
| UNFIUSDT | 2022-06-07 | 3.419 | 18.876 | 5.5x | 43,024,093 | 649,687,005 |

Data gaps: CVCUSDT (154 days, before 2023-05-12), FTTUSDT (311 days, before 2023-09-22), KEYUSDT (28 days, before 2023-03-10), VENUSDT (88 days, before 2018-10-19)

### Observations

- The pooled 5x rate (7.3%) is mostly one regime. About 640 of the roughly 880 coin-months that ended 5x+ started in 2020, and 2020 starts are only 12% of all observations. Starting in 2022, 0.3% ended 5x+.
- The median coin lost money for 2021 and 2022 starts (0.35x and 0.55x). Pooled, only 21% of coin-months beat BTC (50% / 28% / 13% / 13% by start year).
- 2021 starts: 14.4% touched 5x but only 3.8% ended 5x+, so most of those round-tripped. The pooled Table 5 hides this because 2020 starts dominate it.
- Young coins have fatter tails both ways (under 180 days: 18.3% lost 80%+, 23.8% touched 5x), but age and regime are mixed together here.
- The liquid subset (1,000,000 USDT/day or more) has worse odds than the full set: 4.9% ended 5x+ (vs 7.3%), 12.0% lost 80%+ (vs 9.4%), median 0.67x (vs 0.84x).
- The split rule confirmed the reused name: LUNAUSDT closed at 5e-05 and the next day at 8.87 (inference: a new token took the name). It cut the mean end multiple from 6.15x to 2.36x but moved the 5x rate by only 0.1 point.
- COCOS and DREP look like token swaps (not verified). UNFI (5.5x, volume up 15x) looks like a real pump the rule cut by mistake. Rule left unchanged: changing it now would be a new variant.
- FTT's 311-day gap is a real trading halt, so the pre-gap piece correctly counts as a coin that ended.

## Purpose and scope (clarified by the user 2026-10-11)

- Phase 1, the only subject of this project: research, build and validate a crypto capital-building engine. Two hypotheses tested separately first (early discovery of asymmetric winners; explosive momentum with systematic exits), combined only if the evidence supports it.
- Out of scope here: portfolio allocation, quality-portfolio rules, transfer-of-capital rules, fund-manager or career planning. Phase 2 (what to do with the capital) is a separate project, designed only if Phase 1 succeeds.
- Fixed constraints: spot only, long only, no leverage, halal-compliant, point-in-time data, delisted coins included, realistic costs, out-of-sample validation, locked final test.
- Added to every future result: worst drop and the share of years ending down 50% or more, because a 97% drawdown would end the engine.

## Roadmap after Step 2b (updated 2026-10-11)

- Step 3: momentum alone (daily breakouts, liquid coins). Rules locked below. IN PROGRESS.
- Step 3b (queued, new data needed): coins that only reach Binance after they are already big. Needs price history from before the listing (DEX or CoinGecko/CMC data). Separate experiment, counted as a new variant.
- Step 3c (queued): intraday spike-and-fade coins (3x-5x then back within hours). Needs hourly candles (Binance archive has them), highs vs closes, and a rule for realistic fills on a thin book. Separate experiment.
- Step 4: venture-style selection + momentum combined. Step 5: the locked final test, opened once.
- Rule: no filter is loosened or added after seeing a result. A new idea becomes a new dated step with its variant count.
- Memes: the user wants projects, not memes. The meme list is fixed in momentum_backtest.py before any result and used as a declared split (Table 6), not as a filter chosen after the fact.

## Step 3 - momentum alone (rules locked 2026-10-11, before any result)

Script: momentum_backtest.py (tested offline on synthetic data; results below are filled in after the first real run).

- Universe on a day: listed 60+ days, median traded value 1,000,000+ USDT/day over the last 30 days. Series cut by the Step 2b rule.
- Signal at the close: buy if close is above all closes of the previous 55 days; sell if close is below all closes of the previous 20 days. Fill at the next open.
- Long only, spot. Each position 1/10 of the account, max 10 positions, most liquid first if too many signal on one day. Idle slots stay in cash.
- Delisted coin: sold at its last close. Positions open on 2024-12-31: sold that day with the exit fee.
- Costs: 0.8%, 1.6%, 2.4% round trip, on every buy and sell.
- Period 2020-01-01 to 2024-12-31. 2025-01 onward not loaded (the script refuses to run if it sees it).
- Baselines: BTC buy and hold; equal-weight basket of the same universe (monthly rebalance, cost on turnover); 200 random-coin runs with the same entry days and holding times.
- Stability check only: 30/10 and 100/40.
- Variant count: 3 settings x 3 costs + 3 no-meme runs = 12.
- Judging rule (written now): it counts as a result only if it beats BTC and the basket after 1.6% costs, stays positive at 2.4%, is not carried by its best 5 trades, and the neighbours are not wildly different. If it only works at 0.8%, it is fragile.

### Step 3 results

Run 2026-10-11, 488 coin pieces. VERDICT AGAINST THE RULE WRITTEN BEFORE THE RUN: FAIL.

| Round trip | 55/20 final | BTC buy and hold | Equal-weight basket | Random coins median | Random beating it |
|---|---|---|---|---|---|
| 0.8% | 0.95x | 12.90x | 8.31x | 3.86x | 99.5% |
| 1.6% | 0.67x | 12.80x | 7.53x | 2.62x | 99.5% |
| 2.4% | 0.47x | 12.70x | 6.82x | 1.78x | 99.5% |

- 496 trades, 31.5% winners, median trade 0.87x, best trade 18x (TFUEL, Dec 2020). Worst drop -97%. Average 8.2 of 10 slots filled, even in bear years.
- By year at 1.6%: 2020 +228%, 2021 +242%, 2022 -83%, 2023 +6%, 2024 -68% (BTC: +299%, +60%, -64%, +156%, +120%).
- Neighbours: 30/10 gives 1.24x at 0.8% but 0.64x at 1.6% and 0.33x at 2.4%. 100/40 gives 0.86x / 0.71x / 0.59x. Nothing survives 1.6%.
- Payoff is very skewed: removing the best 5 trades takes 0.67x to 0.21x. A few big winners carry everything.
- Memes are 3% of trades and not the cause (0.65x without them).
- Caveat on the random baseline: it copies the strategy's holding times, which are long in bull phases, so it gets some timing help. The gap to BTC and the basket does not depend on it.
- Not yet verified: that the 2022 and 2024 losses are real and not a bug. Audit planned before Step 4.
- Nothing is tuned after this result (variant count stays 12).

### Step 3 audit (run 2026-10-11 on the real data, read-only)

- No bug found. 12 of 12 random trades re-computed from the raw price files matched, signals confirmed, slot limit respected (never more than 10 positions held at the end of a day).
- The worst drawdown: peak 2021-09-05 at 15.58x, trough 2024-11-04 at 0.47x = -97.0% over 1156 days. Over the same dates BTC +31%, equal-weight basket -80.6%.
- With no fees at all the same window is still -94.9%, so fees are not the main cause of the drawdown. Fees do decide the final result: whole period 1.36x with no fees, 0.95x at 0.8%, 0.67x at 1.6%, 0.47x at 2.4%.
- Cause: from 2021 on the breakouts mostly fail. Winners by entry year: 2020 59.7%, 2021 29.7%, 2022 19.6%, 2023 29.8%, 2024 27.4%. Median trade 0.82x to 0.90x from 2021. About 100 trades a year at 7.7 to 9.4 average positions out of 10: the rule is almost always fully invested, even in bear years, because some coin is always breaking out.
- Fill price vs signal close is 0.0% on average: Binance daily candles start at 00:00 UTC, exactly when the previous one ends, so this is not a flaw, but it assumes you can trade right at 00:00 UTC. Slippage is covered only by the cost levels.
- Conclusion: the plain rule is real but not an edge on this universe. No filter is added to rescue it. Any change (for example a market-trend filter) would be a new dated variant, counted.

## Step 4a - study of the big pumps (run 2026-10-11, descriptive only)

Script: step4a_pump_study.py. Rules were fixed in its header before any result. Universe: listed 90+ days, 100,000+ USDT/day. 10,887 coin-months, 389 coins. A = starts 2020-2021, B = starts 2022-2023. Variant count: 9 traits x 2 periods = 18 looks.

Base rates in this universe:

| Period | Obs | Touched 5x | Ended 5x+ | Failed |
|---|---|---|---|---|
| A 2020-2021 | 3,427 | 32.5% | 16.9% | 19.1% |
| B 2022-2023 | 7,460 | 5.8% | 1.7% | 11.3% |

Anatomy of the pumps (1,548 observations that touched 5x, 214 coins):
- Median 164 days to the first 5x close. The pumps in this data are slow, not one-day events.
- After 365 days the median coin kept only 44% of its peak. 17% ended below 2x, 46% ended at 5x or more. Holding without an exit gives back more than half of the peak.

Traits, ranked within each month (Q5 minus Q1, touched-5x rate, A / B):
- No trait passed the pre-written CONSISTENT rule. Closest: price vs 365-day high, -3.9 / -3.9 pts (coins near their highs touched 5x slightly less often in both periods; just under the 2x-noise bar). 30-day volatility +2.4 / +3.9 pts (more volatile coins touched 5x more often).
- Exploratory, NOT part of the pre-written rule: the failure rate was higher for the top group in both periods for 90-day return (+4.4 / +4.2), 365-day return (+7.3 / +4.9), price vs 365-day high (+4.8 / +5.5) and volatility (+12.1 / +5.0). Strong recent winners and very volatile coins fail more often. This fits the Step 3 result (breakouts lost money) but is not proof.
- Age: the youngest fifth failed more in A (27.0% vs 14.6% for the oldest).

Conclusion: single price and volume traits do not identify the coins that go 5x. The strongest patterns are about avoiding failures, not finding winners. Price and volume alone is a weak base for the discovery hypothesis.

Raw file: data/step4a_obs.csv (every coin-month with its traits and outcome).

## Step 4b - the nine traits together, walk-forward (run 2026-10-11)

Script: step4b_walkforward.py (rules and the SIGNAL test written in its header before the run). Two ridge logistic models (UP: touched 5x; FAIL: failed), refitted each quarter of 2022-2023 on snapshots whose 365-day windows had already finished. 7,460 test coin-months. Limits: 2022-2023 only (the hard period) and Step 4a had already looked at the same outcomes; no trait was chosen or dropped because of it.

| Model | Q5 (highest score) on its own target | Universe | Lift (range) | Months Q5 beat the universe | Verdict |
|---|---|---|---|---|---|
| UP | touched 5x: 4.4% | 5.8% | 0.76 (0.62 to 0.90) | 7 of 24 | no signal |
| FAIL | failed: 11.3% | 11.3% | 1.00 (0.92 to 1.10) | 11 of 24 | no signal |

- The UP model got it backwards out of sample: the coins it ranked highest touched 5x LESS often than average. It had learned 2020-2021 relationships (older, less liquid, less volatile coins went 5x more) that did not hold in 2022-2023. Signs of its weights were stable across the 8 refits (age +0.51 in 8 of 8), so it was stable in training and wrong afterwards: a regime change, not noise.
- The FAIL model has no information (lift 1.00).
- Conclusion: price and volume traits, alone or together, do not find the next 5x out of sample. The discovery hypothesis needs different information (market cap and supply, sector, unlock schedules, point-in-time) or it does not work on this data. Branch recorded as a negative result.
- Raw file: data/step4b_predictions.csv.

## Step 4c - buy every liquid coin, sell at 3x / 5x / 10x (run 2026-10-11)

Script: step4c_target_exit.py. All rules, the three cost meanings, the dead-coin haircut and the pass test were written in its header before the run. 48 monthly cohorts (2020-01 to 2023-12), 8,213 positions, median 195 coins per cohort, 12 overlapping sleeves, buy at the open of the 1st, sell at the next open after a daily close at or above the target, 12-month expiry, dead coins at last close less 30%. Correction recorded: the Step 3 "basket" (7.53x at 1.6%) is equal weight rebalanced monthly, not buy-and-hold. It holds up to dead coins: 7.5x / 7.1x / 6.1x with dead coins sold at last close / less 30% / total loss.

Final account, 1.6% round trip (full period 2020-01 to 2024-12; window = 2020-12 to 2023-12, every sleeve invested):

| Exit rule | Full period | Worst drop | Window return | 20 random coins (median, 5-95%) |
|---|---|---|---|---|
| 3x target | 3.23x | -68.8% | +71.5% | 3.16x (2.71 to 3.88) |
| 5x target | 3.81x | -76.0% | +106.2% | 3.76x (3.12 to 4.70) |
| 10x target | 4.55x | -80.6% | +142.0% | 4.52x (3.46 to 5.75) |
| No target, hold 12 months | 5.12x | -85.3% | +194.0% | 4.94x (3.69 to 6.55) |
| BTC only, same sleeves | 5.97x | -77.0% | +104.4% | |
| Step 3 basket (reference, always invested) | 7.53x | -87.2% | +196.2% | |
| BTC buy and hold (reference, always invested) | 12.80x | -76.6% | +114.7% | |

VERDICT AGAINST THE PRE-WRITTEN TEST: 3x, 5x and 10x all FAIL (they do not beat the hold baseline, do not beat it with dead coins at total loss, and do not beat BTC on the same sleeves).

- The earlier the sale, the lower the result. Average cohort multiple: hold 3.11x, 10x target 2.37x, 5x 1.97x, 3x 1.64x. Median position is 0.66x to 0.69x whatever the rule: two thirds of positions lose money, 11% lose 80% or more. The whole outcome comes from a minority of coins that keep rising after 3x, 5x or 10x. A target cuts those off.
- What the targets do buy: smaller drawdowns (3x -69% vs hold -85%; 2022 calendar year -65% vs -80%), and slightly better results for the weak entry years (2022 cohorts 0.69x vs 0.64x; 2023 cohorts 1.68x vs 1.53x). They lose clearly in 2020 (2.96x vs 8.45x) and 2021 (1.25x vs 1.82x).
- Sleeve schedule note: same-sleeve comparisons are fair; comparisons with the always-invested references are not (sleeves are in cash during the 2020 ramp-up and drift into cash in 2024).
- In the window where every sleeve is invested, the alt basket held 12 months (+194%) beat BTC (+104% to +115%), with deeper drawdowns (-85% vs -77%).
- Practical size: 20 random coins per cohort gives about the same as the full universe (hold 4.94x vs 5.12x), so holding 200 coins is not required. All 100 runs ended above 1.0x, but the result is dominated by 2020-2021 entries.
- Capacity: volume is not the limit for a small account (smallest position reaches 1% of daily volume only at about 3.8M USDT).
- Limits: Binance-listed coins only (Kraken lists fewer), no halal screen, daily candles only, overlapping cohorts (noise understated), about four independent market regimes, locked 2025-2026 period untouched.
- Raw file: data/step4c_positions.csv.

## Step 5 (branch B) - discovery data: what exists (checked 2026-10-11, not yet used)

Goal: information that was known at each past date (market cap, circulating supply and how fast it grows, rank), so discovery can be tested beyond price and volume. Sources checked:

| Source | What it gives | Cost | Point-in-time? | Notes |
|---|---|---|---|---|
| CoinMarketCap weekly historical snapshots (coinmarketcap.com/historical/YYYYMMDD) | Rank, market cap, price, circulating supply, 24h volume, % changes; weekly (Sundays) since 2013 | Free to view | Yes: the page as it was published that week, including coins that later died | Not reachable from the Claude workspace (blocked). I have NOT verified CoinMarketCap's terms on automated downloads: read them first. How many coins each page lists beyond the top ones is unknown until probed. The R package crypto2 reads the same data without a key. |
| CoinGecko API, Analyst plan | Daily price, market cap, volume from 2013 | $129/month ($103 billed yearly) | Probably recomputed, not a stored snapshot (not confirmed). Categories are current only, which would leak the future | Licensed route. Demo plan only covers 1 year. Dead-coin coverage not confirmed. |
| DefiLlama API | Historical TVL, fees and revenue per DeFi protocol; categories | Free, no key | Revised over time (values as computed today) | DeFi tokens only, a subset. No unlock or emission endpoint found. |
| Token unlock schedules, team, funding, sector tags | | Paid or manual | No free point-in-time source found | Not available for this study. |

Plan: probe_cmc.py downloads two snapshot pages (2020-01-05 and 2021-01-03, 2 requests) so we can see the real structure before writing a parser. Nothing is used in a result until a pre-written test exists.

### Step 5 update (2026-10-11): CoinMarketCap snapshots ruled out; no adequate free source

- CoinMarketCap's Terms of Use (section 5, item 4; section 6) prohibit scraping, crawling, and downloading or storing their content, and limit use to personal, non-commercial purposes. The weekly snapshot route is therefore NOT used. Two probe pages (2 requests) were downloaded before the terms were read; they and the probe script were deleted from the repo on 2026-10-11 (they remain in git history).
- What the probe showed, for the record: each snapshot page held 200 coins with circulating supply, total and max supply, market cap, volume, rank and sector tags (tags were sparse in 2020, 44 of 200, and common in 2021, 177 of 200, which suggests they are as of then). The top-200 cut covered 97% (2020) and 87% (2021) of our liquid universe, missing the smaller coins first.
- CoinMarketCap's own API: historical listings back to 2020 need the Professional plan, $699/month. Too expensive.
- Coin Metrics community API (free, no key, Creative Commons): market cap and supply, daily, but only about 135 large assets (SAND, GRT, FTM, ENJ are missing), and its supply for LINK on 2021-01-01 was the full 1,000,000,000, not the circulating amount. Not float-adjusted and too thin for this study.
- CoinGecko Analyst plan ($129/month, $103 billed yearly) remains the only broad licensed candidate. Not confirmed: dead-coin coverage, whether historical market caps are stored or recomputed, and its terms on storing data. Not purchased.
- Decision (user): branch B did not get adequate free data. B can be reopened with a paid source later.


## Step 3c-0 (2026-10-12): census of intraday spikes in the daily data

Script: step3c_census.py (definitions and the gate are in its header, written before the run). Events: data/step3c_events.csv (1,468 rows, high at least 1.5x the previous close). Tested first on a mock world against an independent naive census (events, eligible days, bad rows, fade, next-7-day figure, exclusions, meme flag, lock, empty folder).

Question: how often did a liquid coin's daily high reach 1.5x / 2x / 3x the previous day's close, and did the spike hold or fade? A resting sell order at that level would have been touched on those days.

Eligible coin-days: 367,248. Rows with a high below the open or close (ignored): 0.

### Table 1 - events by year
| Year | Eligible coin-days | High >= 1.5x (events / per 1,000 coin-days) | High >= 2.0x (events / per 1,000 coin-days) | High >= 3.0x (events / per 1,000 coin-days) |
|---|---|---|---|---|
| 2020 | 18,834 | 26 / 1.4 | 1 / 0.1 | 0 / 0.0 |
| 2021 | 74,913 | 667 / 8.9 | 106 / 1.4 | 23 / 0.3 |
| 2022 | 85,949 | 381 / 4.4 | 60 / 0.7 | 11 / 0.1 |
| 2023 | 73,401 | 131 / 1.8 | 15 / 0.2 | 1 / 0.0 |
| 2024 | 114,151 | 263 / 2.3 | 35 / 0.3 | 8 / 0.1 |

### Table 2 - what the spikes look like
| Threshold | Events | Coins | Top-10 coins' share | Biggest year's share | Memes' share | Median day value / 30-day median | Median close / previous close | Median close / high | Closed below previous close | Closed at or above the threshold | Next 7 days' best close at or above the high |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1.5x | 1468 | 325 | 9% | 45% | 1% | 21.5x | 1.38x | 0.81x | 3% | 27% | 25% |
| 2.0x | 217 | 146 | 17% | 49% | 2% | 59.4x | 1.72x | 0.73x | 1% | 29% | 17% |
| 3.0x | 43 | 41 | 28% | 53% | 2% | 125.8x | 2.50x | 0.62x | 0% | 26% | 12% |

### Table 3 - every event with high >= 5x the previous close (look for bad ticks)
| Coin | Date | High / previous close | Close / previous close | Day value / 30-day median |
|---|---|---|---|---|
| PAXUSDT | 2021-07-26 | 999.70x | 1.00x | 3.7x |
| NUUSDT | 2021-10-15 | 9.39x | 4.72x | 486.3x |
| ONGUSDT | 2021-05-20 | 6.40x | 4.72x | 43.4x |
| GXSUSDT | 2021-12-02 | 5.66x | 4.51x | 1026.4x |
| TRUUSDT | 2021-08-05 | 5.54x | 3.44x | 601.2x |
| MTLUSDT | 2021-03-29 | 5.49x | 3.19x | 202.0x |
| PEOPLEUSDT | 2024-01-03 | 5.46x | 1.64x | 183.0x |
| DOGEUSDT | 2021-01-28 | 5.06x | 4.92x | 125.8x |

### Table 4 - gate written before the run (all six must be yes, at 2x)
| Condition | Value | Result |
|---|---|---|
| 1. at least 100 events | 217 | yes |
| 2. at least 30 coins | 146 | yes |
| 3. top-10 coins at most 40% of events | 17% | yes |
| 4. no year above 60% of events | 49% | yes |
| 5. median day value at least 2x normal | 59.4x | yes |
| 6. at least 60 events without memes | 213 | yes |

### Result: gate PASSED (all six conditions, at 2x). Step 3c-1 (hourly candles, realistic fills) is worth doing.

- Spikes are not rare enough to ignore, nor concentrated: at 2x there were 217 events across 146 coins (top-10 coins 17%). Per year at 2x: 1 (2020), 106 (2021), 60 (2022), 15 (2023), 35 (2024). They are a bull-market phenomenon (2021 holds 49%) but they exist in 2022 and 2024 too.
- They are mostly not spike-and-fade on the daily scale. At 2x the median close was 1.72x the previous close and only 1% closed below it. 29% closed at or above the threshold. The median close gave back 27% of the high (close / high 0.73x). In 17% of cases the next 7 days closed above the day's high. So the daily data shows pumps that mostly held through the close. What happened inside the day, and how much volume traded near the high, is exactly what the hourly data is for.
- Event days traded a median 59x the coin's normal daily value at 2x, so these are not thin single prints.
- Rarity: 217 events in 367,248 eligible coin-days (0.06%). Any method built on this holds many coins and waits for touches.
- Data problem found: PAXUSDT on 2021-07-26 shows a high of 999.7x the previous close (PAX is a stablecoin, a bad tick). It is 1 of the 43 events at 3x and 1 of 217 at 2x. It does not change the gate.
- Cleaning gap found (not fixed, to be handled as a declared sensitivity, not a new variant): the study universe still contains non-project bases that the stablecoin filter missed: PAX, SUSD, USDSB, USDS, UST, BKRW (stablecoins), PAXG (gold token), and WBTC, WBETH, BETH, BNSOL (wrapped or liquid-staking tokens). In a spot check of 8 entry dates, 10 of 1,182 eligible coin slots (under 1%) were PAXG, PAX or BETH. Effect on Steps 3-4d is expected to be small. Before anything is called final, re-run the key results without them. Staking derivatives also belong in the halal screen.
- Honest limits: the daily high does not say how much could be sold there; the reference here is the previous close, whereas the Step 4c targets are multiples of the entry price, so 3c-1 must be defined on the entry price; no result here is a trading result.
- Next (3c-1): a limit-sell version of Step 4c. A resting sell at 2x/3x/5x of the entry price fills when the daily high touches it, only if the hourly candle of the touch day shows enough traded value at or above the limit. The list of hourly files to download is produced from the daily data first, so only the needed files are fetched.


## Step 3c-1 (2026-10-12): limit-sell version of Step 4c, rules fixed before any hourly data

Full rules: header of step3c1_needed.py (the pre-registration; step3c1_limit_sell.py, not written yet, must follow it exactly).
Summary: Step 4c unchanged except the exit. A resting limit sell at 2x / 3x / 5x / 10x the entry price. The limit counts as reached only if the daily high trades 1% through it. The first such day is the only fill attempt, decided by hourly candles: filled at the limit if the hours trading at or above the trigger carried at least 20 times the position size (N = 100 USDT main, 1,000 sensitivity); otherwise the Step 4c close rule takes over. Six-condition pass test against the same rung with the close rule alone, the 12-month hold, and 20-coin runs.

Counts (8,213 positions over 48 cohorts, from daily data only, no returns): limit reached in 45.6% of positions at 2x, 27.1% at 3x, 13.7% at 5x, 5.7% at 10x. Distinct first-attempt coin-days to check: 3,729 (253 in 2020, 1,769 in 2021, 242 in 2022, 708 in 2023, 757 in 2024), in 1,852 coin-months. Files: data/step3c1_needed.csv. Hourly files are fetched with fetch_hourly.py (only those days; tested on a mock archive: parsing with and without header, ms and microsecond stamps, bad rows, resume, incomplete days, lock).

Context paper (user's find): Fantazzini and Xiao (2023), "Detecting Pump-and-Dumps with Crypto-Assets: Dealing with Imbalanced Datasets and Insiders' Anticipated Purchases", Econometrics 11(3) (also on MPRA/SSRN). 351 pump signals from 27 Telegram groups on Binance, June 2021 to September 2022; raw trades in 30-second chunks; random forests; flagging up to 60 minutes before the announcement; 5-fold cross-validation (not a chronological hold-out). Reading: it is about detecting coordinated manipulation, needs raw trades and group announcements we do not have, and its headline accuracy rests on random folds, so we do not copy it. What it does tell us: roughly half of the events showed unusual volume inside the hour before the announcement, so some of our spikes may be coordinated pumps. We never try to predict or join a pump (a strategy and halal decision: coordinated pump groups are manipulation). 3c-1 only asks whether a standing sell order would have been filled. Possible later use, defensive: flag likely coordinated pumps so they are not read as normal winners.


## Step 3c-1 results (2026-10-12): resting limit sells, run on the real data

Script: step3c1_limit_sell.py (rules as fixed in the header of step3c1_needed.py before any hourly data). Positions: data/step3c1_positions.csv. Tested first on a mock world, including an independent re-computation of all 2,712 position-variants (fills, no-data days, mismatch days, close-first cases, entry-day attempts, stopped coins), the account chain, the lock and empty folders. Hourly data: 3,673 of 3,729 needed days complete; the other 56 days miss some hours (missing hours count as zero traded value, as pre-registered).

### Table 1 - Fill attempts (first day the high traded 1% through the limit, before any close at or above the target)
| Rung | Positions | Attempts | Filled, N=100 | Fill rate, N=100 | Filled, N=1,000 | Fill rate, N=1,000 | Failed: too thin | Failed: no hourly data | Failed: hourly highs below trigger |
|---|---|---|---|---|---|---|---|---|---|
| 2x | 8213 | 3731 | 3731 | 100.0% | 3731 | 100.0% | 0 | 0 | 0 |
| 3x | 8213 | 2217 | 2217 | 100.0% | 2217 | 100.0% | 0 | 0 | 0 |
| 5x | 8213 | 1119 | 1119 | 100.0% | 1119 | 100.0% | 0 | 0 | 0 |
| 10x | 8213 | 467 | 467 | 100.0% | 467 | 100.0% | 0 | 0 | 0 |

Fill rate (N=100) by entry year
| Rung | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|
| 2x | 100% (557/557) | 100% (1158/1158) | 100% (551/551) | 100% (1465/1465) |
| 3x | 100% (527/527) | 100% (702/702) | 100% (195/195) | 100% (793/793) |
| 5x | 100% (435/435) | 100% (360/360) | 100% (51/51) | 100% (273/273) |
| 10x | 100% (256/256) | 100% (149/149) | 100% (3/3) | 100% (59/59) |

### Table 2 - Compounded account (dead coins sold at last close less 30%)
Full period = 2020-01-01 to 2024-12-31 (cash ramp-up in 2020, drift into cash in 2024). Window = 2020-12 to 2023-12, when every sleeve is invested.
| Exit rule | Round-trip cost | Final account | Worst drop | Days underwater | Window return | Window worst drop | Window days underwater |
|---|---|---|---|---|---|---|---|
| 2x limit sell (N=100) | 0.8% | 2.62x | -52.4% | 1148 | 57.1% | -52.4% | 782 |
| 2x limit sell (N=100) | 1.6% | 2.54x | -52.8% | 1148 | 53.3% | -52.8% | 782 |
| 2x limit sell (N=100) | 2.4% | 2.46x | -53.2% | 1148 | 49.5% | -53.2% | 782 |
| 2x close rule alone | 0.8% | 2.63x | -59.2% | 1148 | 51.2% | -59.2% | 782 |
| 2x close rule alone | 1.6% | 2.55x | -59.6% | 1148 | 47.6% | -59.6% | 782 |
| 2x close rule alone | 2.4% | 2.47x | -59.9% | 1148 | 44.0% | -59.9% | 782 |
| 3x limit sell (N=100) | 0.8% | 3.48x | -64.4% | 1132 | 82.4% | -64.4% | 766 |
| 3x limit sell (N=100) | 1.6% | 3.37x | -64.7% | 1132 | 78.0% | -64.7% | 766 |
| 3x limit sell (N=100) | 2.4% | 3.26x | -65.0% | 1132 | 73.7% | -65.0% | 766 |
| 3x close rule alone | 0.8% | 3.34x | -68.5% | 1132 | 75.8% | -68.5% | 766 |
| 3x close rule alone | 1.6% | 3.23x | -68.8% | 1132 | 71.5% | -68.8% | 766 |
| 3x close rule alone | 2.4% | 3.13x | -69.2% | 1132 | 67.3% | -69.2% | 766 |
| 5x limit sell (N=100) | 0.8% | 4.12x | -73.3% | 1132 | 116.4% | -73.3% | 766 |
| 5x limit sell (N=100) | 1.6% | 3.99x | -73.7% | 1132 | 111.1% | -73.7% | 766 |
| 5x limit sell (N=100) | 2.4% | 3.86x | -74.1% | 1132 | 106.0% | -74.1% | 766 |
| 5x close rule alone | 0.8% | 3.94x | -75.6% | 1132 | 111.3% | -75.6% | 766 |
| 5x close rule alone | 1.6% | 3.81x | -76.0% | 1132 | 106.2% | -76.0% | 766 |
| 5x close rule alone | 2.4% | 3.69x | -76.4% | 1132 | 101.1% | -76.4% | 766 |
| 10x limit sell (N=100) | 0.8% | 5.04x | -78.7% | 1132 | 166.6% | -78.7% | 766 |
| 10x limit sell (N=100) | 1.6% | 4.88x | -79.0% | 1132 | 160.2% | -79.0% | 766 |
| 10x limit sell (N=100) | 2.4% | 4.72x | -79.3% | 1132 | 153.9% | -79.3% | 766 |
| 10x close rule alone | 0.8% | 4.70x | -80.3% | 1132 | 148.0% | -80.3% | 766 |
| 10x close rule alone | 1.6% | 4.55x | -80.6% | 1132 | 142.0% | -80.6% | 766 |
| 10x close rule alone | 2.4% | 4.41x | -80.9% | 1132 | 136.1% | -80.9% | 766 |
| No target (hold 12 months) | 0.8% | 5.29x | -85.1% | 1132 | 201.3% | -85.1% | 766 |
| No target (hold 12 months) | 1.6% | 5.12x | -85.3% | 1132 | 194.0% | -85.3% | 766 |
| No target (hold 12 months) | 2.4% | 4.96x | -85.5% | 1132 | 186.8% | -85.5% | 766 |
| BTC only, same sleeves | 0.8% | 6.17x | -76.8% | 1149 | 109.5% | -76.8% | 783 |
| BTC only, same sleeves | 1.6% | 5.97x | -77.0% | 1149 | 104.4% | -77.0% | 783 |
| BTC only, same sleeves | 2.4% | 5.78x | -77.2% | 1149 | 99.5% | -77.2% | 783 |
| Reference: Step 3 basket (always invested) | 0.8% | 8.31x | -86.7% | 1132 | 214.1% | -86.7% | 766 |
| Reference: Step 3 basket (always invested) | 1.6% | 7.53x | -87.2% | 1132 | 196.2% | -87.2% | 766 |
| Reference: Step 3 basket (always invested) | 2.4% | 6.82x | -87.7% | 1333 | 179.3% | -87.7% | 967 |
| Reference: BTC buy and hold (always invested) | 0.8% | 12.90x | -76.6% | 846 | 114.7% | -76.6% | 783 |
| Reference: BTC buy and hold (always invested) | 1.6% | 12.80x | -76.6% | 846 | 114.7% | -76.6% | 783 |
| Reference: BTC buy and hold (always invested) | 2.4% | 12.70x | -76.6% | 846 | 114.7% | -76.6% | 783 |

### Table 3 - Account return by calendar year (1.6% round trip; 2020 includes the ramp-up, 2024 the drift into cash)
| Exit rule | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|
| 2x limit sell (N=100) | 45.4% | 76.8% | -48.8% | 71.1% | 12.8% |
| 3x limit sell (N=100) | 65.5% | 143.1% | -60.8% | 85.7% | 15.1% |
| 5x limit sell (N=100) | 68.5% | 265.6% | -68.8% | 86.3% | 11.4% |
| 10x limit sell (N=100) | 69.2% | 437.2% | -73.8% | 87.7% | 9.2% |
| 2x close rule alone | 48.5% | 91.4% | -56.1% | 76.9% | 15.2% |
| 3x close rule alone | 64.0% | 166.9% | -65.0% | 83.5% | 14.8% |
| 5x close rule alone | 66.9% | 284.9% | -71.3% | 88.7% | 9.7% |
| 10x close rule alone | 70.4% | 428.6% | -75.3% | 88.4% | 8.9% |
| No target (hold 12 months) | 64.5% | 687.8% | -80.5% | 95.2% | 3.7% |
| BTC only, same sleeves | 194.3% | 57.2% | -64.8% | 151.5% | 45.7% |
| Reference: Step 3 basket | 151.8% | 777.9% | -81.9% | 81.9% | 3.3% |
| Reference: BTC buy and hold | 298.8% | 59.8% | -64.2% | 155.6% | 119.5% |

### Table 4 - Position outcomes at 1.6% round trip (every position, equal weight)
| Exit rule | Positions | Sold on reaching the target | Stopped trading | Mean multiple | Median multiple | Average cohort multiple | Below 1x | Lost 80% or more |
|---|---|---|---|---|---|---|---|---|
| 2x limit sell (N=100) | 8213 | 45.6% | 3.6% | 1.17x | 1.04x | 1.36x | 49.5% | 10.2% |
| 3x limit sell (N=100) | 8213 | 27.1% | 4.2% | 1.24x | 0.73x | 1.60x | 60.5% | 11.1% |
| 5x limit sell (N=100) | 8213 | 13.7% | 4.7% | 1.30x | 0.67x | 1.92x | 65.4% | 11.2% |
| 10x limit sell (N=100) | 8213 | 5.7% | 5.1% | 1.41x | 0.66x | 2.36x | 66.6% | 11.3% |
| 2x close rule alone | 8213 | 39.1% | 4.1% | 1.17x | 0.83x | 1.40x | 54.5% | 10.7% |
| 3x close rule alone | 8213 | 22.8% | 4.6% | 1.23x | 0.69x | 1.64x | 63.1% | 11.2% |
| 5x close rule alone | 8213 | 11.8% | 5.0% | 1.30x | 0.66x | 1.97x | 66.2% | 11.2% |
| 10x close rule alone | 8213 | 4.7% | 5.3% | 1.39x | 0.66x | 2.37x | 66.8% | 11.3% |
| No target (hold 12 months) | 8213 | n/a | 5.3% | 1.64x | 0.66x | 3.11x | 66.9% | 11.3% |

### Table 5 - Sensitivity at 1.6% round trip: final account (limit N=100 / close rule alone / hold)
| Rung | Dead coins at last close | Dead coins at last close less 30% | Dead coins a total loss | Without memes (30%) |
|---|---|---|---|---|
| 2x | 2.59x / 2.61x / 5.39x | 2.54x / 2.55x / 5.12x | 2.43x / 2.41x / 4.52x | 2.53x / 2.53x / 4.84x |
| 3x | 3.45x / 3.32x / 5.39x | 3.37x / 3.23x / 5.12x | 3.18x / 3.02x / 4.52x | 3.34x / 3.17x / 4.84x |
| 5x | 4.12x / 3.95x / 5.39x | 3.99x / 3.81x / 5.12x | 3.70x / 3.50x / 4.52x | 3.90x / 3.70x / 4.84x |
| 10x | 5.07x / 4.76x / 5.39x | 4.88x / 4.55x / 5.12x | 4.44x / 4.09x / 4.52x | 4.68x / 4.33x / 4.84x |

### Table 6 - Practical size: 20 random coins per cohort (100 runs, seed 12345), final account: median (5th to 95th percentile)
| Exit rule | Round-trip cost | Limit sell (N=100) | Close rule alone | Hold 12 months |
|---|---|---|---|---|
| 2x | 0.8% | 2.62x (2.31x to 2.88x) | 2.59x (2.32x to 3.01x) | 5.11x (3.81x to 6.76x) |
| 3x | 0.8% | 3.36x (2.82x to 4.29x) | 3.26x (2.80x to 4.01x) | 5.11x (3.81x to 6.76x) |
| 5x | 0.8% | 4.04x (3.39x to 5.14x) | 3.88x (3.23x to 4.85x) | 5.11x (3.81x to 6.76x) |
| 10x | 0.8% | 4.93x (3.74x to 6.80x) | 4.66x (3.58x to 5.94x) | 5.11x (3.81x to 6.76x) |
| 2x | 1.6% | 2.54x (2.24x to 2.79x) | 2.51x (2.25x to 2.91x) | 4.94x (3.69x to 6.55x) |
| 3x | 1.6% | 3.26x (2.73x to 4.15x) | 3.16x (2.71x to 3.88x) | 4.94x (3.69x to 6.55x) |
| 5x | 1.6% | 3.91x (3.28x to 4.97x) | 3.76x (3.12x to 4.70x) | 4.94x (3.69x to 6.55x) |
| 10x | 1.6% | 4.78x (3.63x to 6.58x) | 4.52x (3.46x to 5.75x) | 4.94x (3.69x to 6.55x) |
| 2x | 2.4% | 2.46x (2.16x to 2.70x) | 2.43x (2.18x to 2.82x) | 4.79x (3.57x to 6.34x) |
| 3x | 2.4% | 3.15x (2.64x to 4.02x) | 3.06x (2.62x to 3.76x) | 4.79x (3.57x to 6.34x) |
| 5x | 2.4% | 3.78x (3.18x to 4.81x) | 3.64x (3.03x to 4.55x) | 4.79x (3.57x to 6.34x) |
| 10x | 2.4% | 4.63x (3.51x to 6.38x) | 4.37x (3.35x to 5.57x) | 4.79x (3.57x to 6.34x) |

### Table 7 - Pass test written before the run (a rung counts only if every line is yes)
| Rung | 1. Beats the close rule alone (full period and window) | 2. Window return above hold's and smaller worst drop than hold's | 3. Above 1.0x at 2.4% | 4. Beats the close rule alone with N=1,000 | 5. At least 60% of attempts filled (N=100) | 6. 20-coin median above 1.0x and above hold's | Verdict |
|---|---|---|---|---|---|---|---|
| 2x | no | no | yes | no | yes | no | FAIL |
| 3x | yes | no | yes | yes | yes | no | FAIL |
| 5x | yes | no | yes | yes | yes | no | FAIL |
| 10x | yes | no | yes | yes | yes | no | FAIL |

### Verdict: FAIL for all four rungs

- The fill test never bound. Every one of 7,534 first attempts was filled at both N = 100 and N = 1,000 (Table 1). The pre-registered rule adds up the traded value of the WHOLE hour whose high reached the trigger, and for coins trading 1M USDT/day or more that hour nearly always carries over 20,000 USDT even if only a sliver traded at the high. So the rule is too weak: it turned "limit reached" into "limit filled". This is a weakness of the rule I wrote, not a bug in the code (the mock test confirmed the rule works as written). It was not changed after seeing the result.
- Consequence: the limit-sell figures are an UPPER BOUND on what resting sells could have achieved. A stricter, realistic fill rule can only lower them.
- Even at that upper bound the limit sells do not beat holding. Window return (2020-12 to 2023-12) at 1.6%: 10x limit 160%, 5x 111%, 3x 78%, 2x 53%, against 194% for the plain 12-month hold. Final account: 10x limit 4.88x, hold 5.12x. In the 20-coin runs the hold median (4.94x) is above every limit rung (2.54x to 4.78x). Condition 2 and condition 6 fail for every rung.
- The limit sell does improve on the close rule at 3x, 5x and 10x (3.37x vs 3.23x, 3.99x vs 3.81x, 4.88x vs 4.55x at 1.6%), because selling at the exact level beats selling at the next open. At 2x it is slightly worse (2.54x vs 2.55x), since prices often kept rising after a 2x close.
- Worst drops stay deep: -53% (2x), -65%, -74%, -79% (10x), against -85% for the hold. Smaller than the hold's, but all large.
- The hold of the whole liquid basket still earned the most of the coin rules (5.12x at 1.6%), with -85% at its worst, while BTC alone on the same sleeves made 5.97x with -77% and BTC buy and hold 12.8x. Position averages show why targets cost money: the hold's average cohort multiple is 3.11x, driven by a small number of very large winners, and any target cuts them off.
- Conclusion for Phase 1 so far: across Steps 3, 4a-4d and 3c-1, no rule built on Binance-listed liquid coins using price, volume, trend filters or sell targets beat plain BTC. 3c as defined in the roadmap is closed. No rung earns the locked test.
- Remaining ideas: Step 4e (features suggested by the user's reading list: higher moments from daily returns, cross-coin and market-wide lagged returns) under the same chronological test as 4b; Step 3b and discovery (needs paid or pre-listing data); the cleaning gap (non-project bases) re-run. Position sizing is moot unless a rule passes.
