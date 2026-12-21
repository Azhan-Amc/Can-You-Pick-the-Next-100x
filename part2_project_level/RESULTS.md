# Results so far (2026-10-12)

Public copy: one line on a market-regime filter (Step 4d), which belongs to a separate study, was removed.

Data: daily prices, 480 Binance USDT pairs, 2020-2024 study period (dead coins included). Costs: 0.8% / 1.6% / 2.4% round trip; the figures below are at 1.6%. Final test 2025-2026: locked, never loaded.

## One-line verdicts

| Step | Idea | Result | Verdict |
|---|---|---|---|
| 3 | Buy breakouts (55/20 rule, up to 10 coins) | 0.67x, worst drop about 97%. Audited: no bug, breakouts stopped working after 2021 | Failed |
| 4a / 4b | Do price/volume traits predict which coins pump? | No signal on data the model had not seen | Failed |
| 4c | Buy the whole liquid basket, sell at 3x / 5x / 10x | 3.23x / 3.81x / 4.55x, against 5.12x for just holding 12 months (worst drop -85%) | Failed (targets cost money) |
| 3c-0 | How often do liquid coins spike intraday? | 217 spikes of 2x or more in 5 years, 146 coins; mostly held through the close | Gate passed (descriptive only) |
| 3c-1 | Standing sell orders at 2x / 3x / 5x / 10x, checked with hourly data | 10x limit 4.88x against hold 5.12x; every fill attempt succeeded, so this is an upper bound | Failed |
| 4e | Six traits from research papers (price level, illiquidity, past alpha, skewness, kurtosis, biggest daily move) | No trait passes in any coin set | Failed |
| 6 | Share of projects that reach big peaks in a year | 5x peak: 56-75% of 2020 entries, 2-3% of 2022 entries; calendar year dominates | Descriptive |
| 7 | Traits at day 90 vs the 365-day peak, inside each entry year | 2 weak traits pass (return since day 7, volume trend; both negative) | Gate passed |
| 8 | Rule backtest of those 2 traits (hold 365 days or 35% trailing stop, vs BTC) | No better than buying every liquid project; loses to BTC with hold | Failed |
| 5 | Data for picking projects by fundamentals | No adequate free source (CoinMarketCap forbids scraping, API costs $699/month). CoinGecko Analyst, about $103-129/month, is the only broad candidate | Blocked |

References on the same sleeves: BTC alone 5.97x (worst drop -77%); BTC buy and hold 12.8x.

## What it proved
- On liquid Binance coins, with daily and hourly data, no rule built on price, volume, trend filters, sell targets or paper-based traits beat just holding BTC.
- The basket's returns come from a few very large winners; every rule that sells early cuts them off.
- Effects that look real in 2020-2021 do not survive 2022-2023.

## What it did not prove
- That no edge exists anywhere. It tested these ideas, on this data, over about four independent market regimes.
- Anything about picking projects by quality: the needed data is not available for free.

## Step 4e in detail
Rules were fixed in the script header before the run. Two coin sets: BROAD (100,000+ USDT/day) and LIQUID (1,000,000+ USDT/day, the tradable set). Outcomes: 30-day return and 12-month multiple. A trait passes only if the spread is consistent in 2020-2021 and 2022-2023 and the long side beats the average coin (needed t-value 2 for the 30-day outcome, 3 for the overlapping 12-month outcome).

- Closest call: low price level. In 2020-2021 the cheapest fifth made 6.2x over 12 months on average in the liquid set, but in 2022-2023 the effect disappeared there (spread +0.011, t = 0.2). Fails the consistency rule.
- Illiquidity: positive in the broad set in 2022-2023 (12-month t = 3.2), but weak in 2020-2021 (t = 1.9) and gone in the liquid set. Fits the paper's own warning that the effect sits in hard-to-trade coins.
- Past alpha, skewness, kurtosis, biggest daily move: no consistent effect in either set.
- Not tested: cross-coin lagged returns (Guo, Sang, Tu, Wang 2024); it needs short positions and a multi-coin forecasting model.
- Papers were checked at abstract level only (Cakici et al. 2024; Jia, Liu, Yan 2021; Guo et al. 2024). The papers use intraday data; here skewness and kurtosis come from daily returns.

## Known gaps
- The coin list still contains a few non-project tokens the stablecoin filter missed (PAX, SUSD, USDS, UST, BKRW, PAXG, WBTC, WBETH, BETH, BNSOL), under 1% of eligible coins in a spot check. To be re-run without them before anything is called final.
- Low-priced coins are probably meme-like tokens, which is not what the project wants.
- Binance-listed coins only; the plan is to trade on Kraken. No halal screen yet.

## What is left
Phase 1 is CLOSED (2026-10-12) as a negative result. See CLOSEOUT.md.
1. Optional, only if reopened: pay for fundamentals data and test project-quality picking.
2. If anything ever passes: re-run without the non-project tokens, then a halal screen, Kraken checks (fees, listings, order minimums), then open the locked 2025-2026 test once.


## Exposure report (2026-10-12): what a basket of N random coins looks like, and how much capital to put in

Script: `exposure_report.py` (rules in its header, written before the run; tests in `tests/test_exposure.py` on made-up worlds, including a bug the test found: a division by zero for an empty start year). Data: `data/hold_positions.csv`, the 8,213 liquid-coin positions held 12 months (same as Step 4c's hold rule), 1.6% round-trip cost, dead coins less 30%. This is NOT an edge test and NOT a signal: baskets are drawn at random because no rule so far could pick better than random.

### Table 1 - The positions themselves (value after cost, dead coins less 30%), by start year
| Start year | Positions | 2x or more | 5x or more | 10x or more | 20x or more | 50x or more | Lost 80% or more | Different coins at 20x or more |
|---|---|---|---|---|---|---|---|---|
| 2020 | 584 | 80.0% | 41.3% | 19.0% | 8.90% | 3.08% | 0.0% | 19 |
| 2021 | 2375 | 7.1% | 2.8% | 1.3% | 0.67% | 0.29% | 22.9% | 10 |
| 2022 | 2887 | 2.5% | 0.3% | 0.0% | 0.00% | 0.00% | 12.3% | 0 |
| 2023 | 2367 | 17.0% | 3.0% | 0.5% | 0.04% | 0.00% | 1.2% | 1 |
| All | 8213 | 13.5% | 4.7% | 1.9% | 0.84% | 0.30% | 11.3% | 22 |

### Table 2 - Equal-money baskets of N random coins, 12 months (20,000 draws each). Basket multiple = account multiple
| Group | N | Chance at least one coin is 20x or more | Chance at least one is 10x or more | 5th percentile | 25th | Median | 75th | 95th | Average | Chance below 1x | Chance below 0.5x | Chance 2x or more |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 5 | 10.1% | 17.6% | 0.23x | 0.53x | 1.15x | 2.88x | 13.64x | 3.15x | 44.8% | 23.5% | 32.4% |
| ALL | 10 | 16.2% | 23.2% | 0.24x | 0.54x | 1.19x | 2.92x | 13.63x | 3.12x | 43.4% | 22.9% | 31.8% |
| ALL | 20 | 22.2% | 28.2% | 0.25x | 0.55x | 1.26x | 2.88x | 12.70x | 3.13x | 41.9% | 22.0% | 32.3% |
| ALL | 50 | 19.0% | 26.2% | 0.24x | 0.49x | 1.08x | 1.73x | 12.13x | 2.42x | 48.2% | 26.2% | 20.7% |
| A (starts 2020-2021) | 5 | 20.4% | 33.0% | 0.21x | 0.45x | 2.54x | 6.77x | 20.03x | 5.20x | 37.8% | 27.6% | 54.2% |
| A (starts 2020-2021) | 10 | 32.0% | 44.0% | 0.22x | 0.45x | 2.70x | 7.85x | 17.38x | 5.17x | 37.3% | 27.9% | 56.3% |
| A (starts 2020-2021) | 20 | 43.6% | 51.1% | 0.24x | 0.47x | 2.70x | 8.82x | 15.16x | 5.18x | 36.3% | 26.6% | 58.5% |
| A (starts 2020-2021) | 50 | 42.6% | 47.3% | 0.22x | 0.39x | 0.86x | 7.70x | 15.14x | 4.25x | 51.9% | 38.1% | 42.7% |
| B (starts 2022-2023) | 5 | 0.1% | 1.4% | 0.27x | 0.57x | 0.95x | 1.39x | 2.39x | 1.08x | 53.3% | 19.5% | 9.0% |
| B (starts 2022-2023) | 10 | 0.4% | 2.8% | 0.29x | 0.59x | 1.00x | 1.45x | 2.19x | 1.08x | 50.0% | 18.9% | 7.5% |
| B (starts 2022-2023) | 20 | 0.5% | 5.1% | 0.31x | 0.61x | 1.05x | 1.46x | 2.06x | 1.08x | 47.6% | 18.0% | 5.8% |
| B (starts 2022-2023) | 50 | 1.5% | 11.2% | 0.33x | 0.64x | 1.10x | 1.47x | 1.96x | 1.08x | 46.6% | 17.6% | 4.3% |

### Table 3 - Your example: 10,000 USDT split into 10 equal positions of 1,000, held 12 months
| Group | Chance at least one position is 20x or more | 5th percentile | 25th | Median | 75th | 95th | Average | Median if at least one position hit 20x | Median if none did |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 16.2% | 2,430 | 5,368 | 11,909 | 29,213 | 136,343 | 31,175 | 107,776 | 9,538 |
| A (starts 2020-2021) | 32.0% | 2,243 | 4,538 | 26,998 | 78,507 | 173,847 | 51,690 | 108,352 | 7,164 |
| B (starts 2022-2023) | 0.4% | 2,914 | 5,892 | 9,996 | 14,453 | 21,902 | 10,826 | 44,531 | 9,955 |

### Table 4 - How much of your total capital goes into the 10-coin basket (rest in cash): total capital multiple after 12 months
| Group | Share in the basket | 5th percentile | Median | 95th percentile | Chance total capital falls more than 20% | Chance total capital falls more than 50% |
|---|---|---|---|---|---|---|
| ALL | 10% | 0.92x | 1.02x | 2.26x | 0.0% | 0.0% |
| ALL | 25% | 0.81x | 1.05x | 4.16x | 2.4% | 0.0% |
| ALL | 50% | 0.62x | 1.10x | 7.32x | 28.5% | 0.0% |
| ALL | 100% | 0.24x | 1.19x | 13.63x | 37.0% | 22.9% |
| B (starts 2022-2023) | 10% | 0.93x | 1.00x | 1.12x | 0.0% | 0.0% |
| B (starts 2022-2023) | 25% | 0.82x | 1.00x | 1.30x | 2.1% | 0.0% |
| B (starts 2022-2023) | 50% | 0.65x | 1.00x | 1.60x | 25.8% | 0.0% |
| B (starts 2022-2023) | 100% | 0.29x | 1.00x | 2.19x | 38.9% | 18.9% |

### Table 5 - Growth-optimal share of capital in the 10-coin basket (maximises average log growth over the draws; a description of the past)
| Group | Growth-optimal share | Half of it | Average log growth at the optimum |
|---|---|---|---|
| ALL | 75% | 38% | +0.362 |
| A (starts 2020-2021) | 85% | 42% | +0.765 |
| B (starts 2022-2023) | 25% | 12% | +0.009 |

### Table 6 - Five years in a row, a fresh 10-coin basket each year (10,000 paths, years drawn independently from ALL months)
| Share of capital in the basket | Median final capital | 5th percentile | 95th percentile | Chance of ending below the start | Chance of a year-end drop of more than 50% from a peak | Chance of at least one year of 3x or more |
|---|---|---|---|---|---|---|
| 10% | 18,389 | 8,723 | 68,200 | 13.9% | 0.0% | 75.8% |
| 25% | 30,632 | 6,903 | 294,758 | 15.2% | 0.9% | 75.8% |
| 50% | 46,804 | 4,205 | 1,223,971 | 17.7% | 26.1% | 75.8% |
| 100% | 47,453 | 696 | 5,754,284 | 28.4% | 76.6% | 75.8% |

### What it shows
- The payoff shape you describe is real, but it is rare and tied to the market regime. Only 0.84% of positions ended at 20x or more (22 different coins); 8.9% of the positions started in 2020 did, 0.67% in 2021, none in 2022, almost none in 2023. 2020 starts include the March 2020 lows, which flatters them: 80% of them ended at 2x or more.
- Your example, 10,000 USDT in 10 positions of 1,000: the chance that at least one hits 20x was 16% across all starts, 32% for 2020-2021 starts, and 0.4% for 2022-2023 starts. When one did hit, the median account was about 108,000; when none did, the median was about 9,500. Overall median 11,900, average 31,200 (the average is pulled up by the rare big winners). The 5th percentile was 2,430 (a 76% loss).
- Number of positions barely changes the odds per position: the chance of at least one 20x grows from 10% (5 coins) to 22% (20 coins), but the median account stays near 1.1-1.3x. N=50 uses only the 41 months with 50 or more candidates (the first 7 months of 2020 are dropped), so it is not comparable to the smaller N.
- Chance the basket ends below 1x: 43% (all starts), 37% (2020-2021 starts), 50% (2022-2023 starts). Chance it loses more than half: 23%, 28%, 19%.
- Share of total capital (10-coin basket, rest in cash): at 25% the 5th percentile of total capital was 0.81x and the chance of losing more than 20% of total capital was 2.4%; at 50% it was 0.62x and 28.5%; at 100% it was 0.24x and 37%. In the 2022-2023 regime the median basket was flat (1.00x).
- Growth-optimal share (a description of the past, not a recommendation): 75% over all starts, 85% in 2020-2021, but only 25% for 2022-2023 starts (half of that: 12%). The answer depends almost entirely on which years you believe the future resembles.
- Five years in a row with a fresh basket each year (independent draws, unrealistic): at 25% of capital, the median final capital was about 30,600 from 10,000, 15% of paths ended below the start; at 100% the median was 47,500 but 28% ended below the start and 77% saw a year-end drop of more than 50% from a peak.
- Limits: one cycle; the 20x figures rest on 72 positions; random picks (no signal); Binance-listed coins; no halal screen; dead-coin loss assumed; fills at the opening price. Information only, not financial advice.


## Step 6 (2026-10-12): what share of projects reach big peaks? (project-level, descriptive)

Script: `step6_winner_rates.py` (rules in its header, written before the run; `tests/test_step6.py` on made-up coins). Output: `data/step6_projects.csv`. One observation per project (the first price segment of each USDT pair, 478 projects; 2 left out because their start is unknown), entered at 7, 90 or 365 days after it started trading, looking at the highest daily close in the next 365 days. What happened after the peak does not matter here. No costs, no exit rule: this shows what the pumps looked like, not what could be sold.

### Table 1 - Sample (projects measurable at each entry age)
| Entry age | Projects | of which liquid at entry | Listing years covered | Stopped trading inside the window |
|---|---|---|---|---|
| 7 days | 415 | 317 | 2017 to 2023 | 4.8% |
| 90 days | 398 | 268 | 2017 to 2023 | 6.0% |
| 365 days | 341 | 234 | 2017 to 2022 | 7.3% |

### Table 2 - Share of projects whose peak close in the next 365 days reached each level (listing years pooled)
| Entry age | Set | Projects | 1.5x | 2x | 3x | 5x | 10x | 20x | Median peak |
|---|---|---|---|---|---|---|---|---|---|
| 7 days | All | 415 | 60.0% | 47.0% | 33.5% | 20.5% | 8.0% | 2.7% | 1.86x |
| 7 days | Liquid at entry | 317 | 55.2% | 41.3% | 29.0% | 17.7% | 6.9% | 2.8% | 1.68x |
| 90 days | All | 398 | 63.1% | 50.8% | 34.2% | 21.6% | 11.3% | 5.3% | 2.03x |
| 90 days | Liquid at entry | 268 | 55.6% | 41.4% | 25.0% | 15.3% | 8.2% | 2.6% | 1.64x |
| 365 days | All | 341 | 55.7% | 41.6% | 29.3% | 20.5% | 11.1% | 5.6% | 1.66x |
| 365 days | Liquid at entry | 234 | 49.6% | 35.9% | 23.5% | 12.0% | 3.4% | 1.7% | 1.49x |

### Table 3 (7 days) - By listing year: share of all projects reaching each level (last column: 5x share among the liquid ones)
| Listing year | Projects | 1.5x | 2x | 3x | 5x | 10x | 20x | Liquid projects | 5x among liquid |
|---|---|---|---|---|---|---|---|---|---|
| 2017 | 4 | 75.0% | 75.0% | 75.0% | 25.0% | 25.0% | 0.0% | 2 | 0.0% |
| 2018 | 16 | 12.5% | 12.5% | 0.0% | 0.0% | 0.0% | 0.0% | 16 | 0.0% |
| 2019 | 67 | 49.3% | 35.8% | 20.9% | 9.0% | 3.0% | 1.5% | 31 | 9.7% |
| 2020 | 108 | 95.4% | 88.0% | 71.3% | 55.6% | 27.8% | 9.3% | 65 | 56.9% |
| 2021 | 124 | 41.9% | 25.0% | 15.3% | 4.0% | 0.0% | 0.0% | 122 | 4.1% |
| 2022 | 41 | 41.5% | 31.7% | 12.2% | 2.4% | 0.0% | 0.0% | 37 | 2.7% |
| 2023 | 55 | 70.9% | 49.1% | 38.2% | 21.8% | 0.0% | 0.0% | 44 | 22.7% |

### Table 3 (90 days) - By listing year: share of all projects reaching each level (last column: 5x share among the liquid ones)
| Listing year | Projects | 1.5x | 2x | 3x | 5x | 10x | 20x | Liquid projects | 5x among liquid |
|---|---|---|---|---|---|---|---|---|---|
| 2017 | 4 | 25.0% | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4 | 0.0% |
| 2018 | 15 | 20.0% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% | 14 | 0.0% |
| 2019 | 67 | 64.2% | 55.2% | 34.3% | 13.4% | 7.5% | 1.5% | 13 | 0.0% |
| 2020 | 105 | 93.3% | 87.6% | 79.0% | 58.1% | 33.3% | 19.0% | 60 | 48.3% |
| 2021 | 124 | 44.4% | 25.0% | 8.9% | 4.0% | 0.8% | 0.0% | 118 | 3.4% |
| 2022 | 41 | 36.6% | 19.5% | 0.0% | 0.0% | 0.0% | 0.0% | 34 | 0.0% |
| 2023 | 42 | 85.7% | 76.2% | 42.9% | 26.2% | 9.5% | 0.0% | 25 | 32.0% |

### Table 3 (365 days) - By listing year: share of all projects reaching each level (last column: 5x share among the liquid ones)
| Listing year | Projects | 1.5x | 2x | 3x | 5x | 10x | 20x | Liquid projects | 5x among liquid |
|---|---|---|---|---|---|---|---|---|---|
| 2017 | 4 | 75.0% | 75.0% | 50.0% | 25.0% | 0.0% | 0.0% | 4 | 25.0% |
| 2018 | 14 | 21.4% | 14.3% | 7.1% | 0.0% | 0.0% | 0.0% | 12 | 0.0% |
| 2019 | 64 | 95.3% | 92.2% | 90.6% | 75.0% | 51.6% | 28.1% | 24 | 58.3% |
| 2020 | 102 | 52.0% | 40.2% | 20.6% | 10.8% | 3.9% | 1.0% | 94 | 8.5% |
| 2021 | 119 | 36.1% | 19.3% | 5.9% | 3.4% | 0.0% | 0.0% | 77 | 2.6% |
| 2022 | 38 | 71.1% | 36.8% | 28.9% | 15.8% | 2.6% | 0.0% | 23 | 13.0% |

### Table 4 - Anatomy of the winners (projects that reached 5x or more in the window)
| Entry age | Winners | Median days to first 5x | Median days to the peak | Median peak | Median share of the peak still held after 365 days | Ended below the entry price | Stopped trading |
|---|---|---|---|---|---|---|---|
| 7 days | 85 | 163 | 225 | 8.66x | 45% | 7.1% | 2.4% |
| 90 days | 86 | 137 | 226 | 10.21x | 46% | 2.3% | 2.3% |
| 365 days | 70 | 168 | 234 | 11.27x | 43% | 0.0% | 2.9% |

### Table 5 - How the 5x-or-more winners are spread over listing years (share of all winners at that entry age)
| Entry age | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|---|
| 7 days | 1% | 0% | 7% | 71% | 6% | 1% | 14% |
| 90 days | 0% | 0% | 10% | 71% | 6% | 0% | 13% |
| 365 days | 1% | 0% | 69% | 16% | 6% | 9% | 0% |

### Table 6 - The 15 biggest peaks at entry age 90 days (look for bad data or token swaps)
| Project | Started trading | Entry | Peak | Days to peak | Close after 365 days / entry | Stopped trading | Liquid at entry |
|---|---|---|---|---|---|---|---|
| AXSUSDT | 2020-11-04 | 2021-02-02 | 167.92x | 278 | 51.37x | no | yes |
| LUNAUSDT | 2020-08-21 | 2020-11-19 | 167.25x | 354 | 130.83x | no | no |
| SOLUSDT | 2020-08-11 | 2020-11-09 | 127.32x | 362 | 117.76x | no | yes |
| SANDUSDT | 2020-08-14 | 2020-11-12 | 82.46x | 356 | 67.52x | no | yes |
| BANDUSDT | 2019-09-18 | 2019-12-17 | 66.59x | 259 | 28.99x | no | no |
| MANAUSDT | 2020-08-06 | 2020-11-04 | 56.40x | 360 | 39.37x | no | no |
| BNTUSDT | 2020-02-06 | 2020-05-06 | 47.03x | 306 | 38.72x | no | no |
| AVAXUSDT | 2020-09-22 | 2020-12-21 | 43.65x | 336 | 39.89x | no | yes |
| HNTUSDT | 2020-09-24 | 2020-12-23 | 43.20x | 326 | 31.90x | no | no |
| EGLDUSDT | 2020-09-03 | 2020-12-02 | 42.27x | 355 | 30.76x | no | yes |
| STMXUSDT | 2020-06-11 | 2020-09-09 | 38.70x | 205 | 17.62x | no | no |
| XVSUSDT | 2020-10-06 | 2021-01-04 | 38.59x | 125 | 4.42x | no | yes |
| VTHOUSDT | 2020-07-17 | 2020-10-15 | 34.63x | 183 | 13.62x | no | no |
| CTSIUSDT | 2020-04-23 | 2020-07-22 | 32.14x | 290 | 6.76x | no | no |
| WRXUSDT | 2020-02-05 | 2020-05-05 | 30.05x | 337 | 17.70x | no | yes |

### What it shows
- A large minority of projects had a big peak within a year of entry. Entering 7 days after the start of trading: 47% reached 2x, 34% 3x, 20.5% 5x, 8% 10x, 2.7% 20x (median peak 1.86x). Among projects liquid enough to trade in size (1M+ USDT/day at entry): 41% / 29% / 17.7% / 6.9% / 2.8%. Entry at 90 and 365 days gives similar shares (5x: 21.6% and 20.5%; liquid only: 15.3% and 12.0%).
- It is mostly a calendar effect, not an age effect. Share reaching 5x by the YEAR OF ENTRY (aggregated from the saved file): entries in 2020: 56% to 75%; 2021: 5% to 11%; 2022: 2% to 3%; 2023: 16% to 22%. 71% of all 5x winners (entry at 7 or 90 days) listed in 2020. The pooled percentages above are therefore mostly one bull market; the by-year tables are the honest view.
- Winners are slow, not instant. Median time to the first 5x was 137 to 168 days and the median peak came around day 225 to 235. A year after entry the median winner held only about 45% of its peak, so the exit window is months, not hours, and giving back half the peak is normal. Only about 2% of the winners stopped trading inside the window.
- The biggest peaks (entry at 90 days): AXS 168x, LUNA 167x, SOL 127x, SAND 82x, BAND 67x, MANA 56x, AVAX 44x, EGLD 42x. Nearly all were bought in late 2020 or early 2021. Several of those (LUNA especially) later collapsed, which is why the exit matters.
- Limits: Binance only lists chosen projects, so real base rates over all projects are lower; the start of trading on Binance is not always the token launch; one cycle dominates; peaks are closes, not sellable prices.
- Next (Step 7): for each project at entry, which traits (size, age, volume, early return, BTC regime at entry, price level, and so on) separate the projects that peaked above 5x from the rest, tested in time order. The earlier traits tests (4a, 4b, 4e) were run on coin-months; this will be project-level with one observation per project.


## Step 7 (2026-10-12): yearly trait study - which traits at entry go with a bigger peak, judged inside each entry year
Rules were written in the script header before the run (8 traits x ALL/LIQUID = 16 tests; pass = same sign in all but one year, |S| >= 0.10, shuffle p <= 0.005, leave-one-year-out keeps >= half). Tests: `tests/test_step7.py` (OK on made-up worlds, independent numpy/scipy checks).

### Table 1 - Projects by entry year
| Entry year | Projects | Liquid at entry | Peak 2x or more | Peak 5x or more | Peak 10x or more |
|---|---|---|---|---|---|
| 2018 | 16 | 15 | 6% | 0% | 0% |
| 2019 | 58 | 15 | 47% | 10% | 5% |
| 2020 | 90 | 36 | 94% | 64% | 37% |
| 2021 | 110 | 107 | 39% | 8% | 5% |
| 2022 | 73 | 63 | 14% | 3% | 0% |
| 2023 | 51 | 32 | 71% | 22% | 8% |

### Table 2 (ALL) - Rank correlation of each trait with the outcome, inside each entry year (n in brackets; years with under 30 projects are blank)
| Trait | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|
| Price level (log10 of the close) |  | -0.29 (58) | -0.21 (90) | -0.09 (110) | +0.04 (73) | -0.34 (51) |
| Traded value per day (log10 USDT) |  | -0.30 (58) | -0.02 (90) | -0.22 (110) | -0.05 (73) | -0.14 (51) |
| Return since day 7 |  | -0.28 (58) | -0.19 (90) | +0.00 (110) | -0.40 (73) | -0.34 (51) |
| 30-day return |  | -0.30 (58) | -0.23 (90) | +0.09 (110) | -0.22 (73) | -0.10 (51) |
| 30-day volatility of daily moves |  | +0.13 (58) | -0.05 (90) | +0.21 (110) | +0.06 (73) | -0.27 (51) |
| Volume trend (last 30 days vs days 1-30) |  | -0.10 (58) | -0.19 (90) | -0.09 (110) | -0.40 (73) | -0.19 (51) |
| Price vs its high since the start (1.0 = at the high) |  | -0.41 (58) | -0.18 (90) | -0.02 (110) | -0.47 (73) | -0.11 (51) |
| BTC 90-day return at entry (market mood) |  | -0.48 (58) | -0.06 (90) | +0.13 (110) | -0.31 (73) | -0.40 (51) |

### Table 2 (LIQUID) - Rank correlation of each trait with the outcome, inside each entry year (n in brackets; years with under 30 projects are blank)
| Trait | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|
| Price level (log10 of the close) |  |  | -0.08 (36) | -0.08 (107) | -0.02 (63) | -0.54 (32) |
| Traded value per day (log10 USDT) |  |  | -0.31 (36) | -0.23 (107) | +0.04 (63) | +0.02 (32) |
| Return since day 7 |  |  | -0.10 (36) | -0.01 (107) | -0.41 (63) | -0.47 (32) |
| 30-day return |  |  | -0.19 (36) | +0.08 (107) | -0.30 (63) | -0.05 (32) |
| 30-day volatility of daily moves |  |  | -0.23 (36) | +0.19 (107) | +0.12 (63) | -0.31 (32) |
| Volume trend (last 30 days vs days 1-30) |  |  | -0.37 (36) | -0.07 (107) | -0.36 (63) | -0.31 (32) |
| Price vs its high since the start (1.0 = at the high) |  |  | -0.02 (36) | -0.02 (107) | -0.48 (63) | -0.33 (32) |
| BTC 90-day return at entry (market mood) |  |  | +0.14 (36) | +0.13 (107) | -0.30 (63) | -0.58 (32) |

### Table 3 - Verdicts (pooled within-year statistic S, shuffle p-value, leave-one-year-out)
| Trait | Set | S | p | Same sign in all but one year | Size and p pass | Leave-one-year-out holds | Smallest S with a year removed | Verdict |
|---|---|---|---|---|---|---|---|---|
| Price level (log10 of the close) | ALL | -0.16 | 0.0028 | yes | yes | yes | -0.13 | PASS |
| Price level (log10 of the close) | LIQUID | -0.12 | 0.0620 | yes | no | no | -0.06 | no |
| Traded value per day (log10 USDT) | ALL | -0.14 | 0.0066 | yes | no | yes | -0.11 | no |
| Traded value per day (log10 USDT) | LIQUID | -0.14 | 0.0408 | no | no | no | -0.06 | no |
| Return since day 7 | ALL | -0.21 | 0.0002 | yes | yes | yes | -0.16 | PASS |
| Return since day 7 | LIQUID | -0.19 | 0.0028 | yes | yes | yes | -0.11 | PASS |
| 30-day return | ALL | -0.13 | 0.0102 | yes | no | yes | -0.10 | no |
| 30-day return | LIQUID | -0.08 | 0.2384 | yes | no | no | +0.00 | no |
| 30-day volatility of daily moves | ALL | +0.04 | 0.4123 | no | no | no | -0.03 | no |
| 30-day volatility of daily moves | LIQUID | +0.04 | 0.5087 | no | no | no | +0.01 | no |
| Volume trend (last 30 days vs days 1-30) | ALL | -0.19 | 0.0004 | yes | yes | yes | -0.14 | PASS |
| Volume trend (last 30 days vs days 1-30) | LIQUID | -0.23 | 0.0010 | yes | yes | yes | -0.18 | PASS |
| Price vs its high since the start (1.0 = at the high) | ALL | -0.21 | 0.0002 | yes | yes | yes | -0.15 | PASS |
| Price vs its high since the start (1.0 = at the high) | LIQUID | -0.18 | 0.0046 | yes | yes | no | -0.08 | no |
| BTC 90-day return at entry (market mood) | ALL | -0.16 | 0.0028 | yes | yes | yes | -0.10 | PASS |
| BTC 90-day return at entry (market mood) | LIQUID | -0.08 | 0.2370 | no | no | no | +0.00 | no |

### Table 4 - Peak by trait third, inside each year (T1 = lowest third of the trait, T3 = highest). Share reaching 2x / 5x, median peak
| Trait | Set | T1: 2x / 5x / median | T2: 2x / 5x / median | T3: 2x / 5x / median |
|---|---|---|---|---|
| Price level (log10 of the close) | ALL | 60% / 26% / 2.28x | 54% / 21% / 2.13x | 44% / 20% / 1.82x |
| Price level (log10 of the close) | LIQUID | 49% / 20% / 1.96x | 44% / 15% / 1.65x | 40% / 17% / 1.70x |
| Traded value per day (log10 USDT) | ALL | 54% / 22% / 2.26x | 59% / 25% / 2.23x | 44% / 21% / 1.66x |
| Traded value per day (log10 USDT) | LIQUID | 42% / 16% / 1.82x | 52% / 19% / 2.04x | 37% / 17% / 1.51x |
| Return since day 7 | ALL | 57% / 25% / 2.21x | 51% / 22% / 2.01x | 49% / 21% / 1.99x |
| Return since day 7 | LIQUID | 49% / 16% / 1.98x | 42% / 18% / 1.67x | 41% / 18% / 1.62x |
| 30-day return | ALL | 57% / 26% / 2.21x | 49% / 20% / 1.96x | 52% / 21% / 2.08x |
| 30-day return | LIQUID | 48% / 20% / 1.87x | 38% / 16% / 1.49x | 47% / 15% / 1.95x |
| 30-day volatility of daily moves | ALL | 48% / 22% / 1.93x | 55% / 23% / 2.13x | 55% / 22% / 2.16x |
| 30-day volatility of daily moves | LIQUID | 40% / 21% / 1.49x | 44% / 14% / 1.88x | 49% / 17% / 1.93x |
| Volume trend (last 30 days vs days 1-30) | ALL | 55% / 26% / 2.17x | 56% / 20% / 2.26x | 47% / 21% / 1.89x |
| Volume trend (last 30 days vs days 1-30) | LIQUID | 45% / 20% / 1.86x | 52% / 20% / 2.08x | 35% / 12% / 1.51x |
| Price vs its high since the start (1.0 = at the high) | ALL | 59% / 26% / 2.26x | 52% / 23% / 2.04x | 47% / 19% / 1.94x |
| Price vs its high since the start (1.0 = at the high) | LIQUID | 50% / 19% / 2.03x | 41% / 16% / 1.59x | 41% / 17% / 1.62x |
| BTC 90-day return at entry (market mood) | ALL | 62% / 26% / 2.42x | 46% / 20% / 1.91x | 49% / 21% / 1.96x |
| BTC 90-day return at entry (market mood) | LIQUID | 52% / 21% / 2.11x | 34% / 12% / 1.50x | 46% / 18% / 1.84x |

### Table 5 - Time-ordered check (information only): sign of S from earlier years against each later year's correlation (ALL set)
| Trait | 2020 (from earlier years) | 2021 (from earlier years) | 2022 (from earlier years) | 2023 (from earlier years) |
|---|---|---|---|---|
| Price level (log10 of the close) |  | hit (-0.09) | miss (+0.04) | hit (-0.34) |
| Traded value per day (log10 USDT) |  | hit (-0.22) | hit (-0.05) | hit (-0.14) |
| Return since day 7 |  | miss (+0.00) | hit (-0.40) | hit (-0.34) |
| 30-day return |  | miss (+0.09) | hit (-0.22) | hit (-0.10) |
| 30-day volatility of daily moves |  | hit (+0.21) | hit (+0.06) | miss (-0.27) |
| Volume trend (last 30 days vs days 1-30) |  | hit (-0.09) | hit (-0.40) | hit (-0.19) |
| Price vs its high since the start (1.0 = at the high) |  | hit (-0.02) | hit (-0.47) | hit (-0.11) |
| BTC 90-day return at entry (market mood) |  | miss (+0.13) | hit (-0.31) | hit (-0.40) |

### Table 6 - Gate written before the run
- Traits passing in ALL: log_price, ret_7_90, vol_trend, dist_high, btc_ret_90
- Traits passing in LIQUID: ret_7_90, vol_trend
Gate: PASS - a rule backtest (Step 8) is justified for the traits above.

Every project and trait is saved in data/step7_traits.csv.


### What it shows
- Gate PASSED in the tradable (LIQUID) set for two traits: return since day 7 (S -0.19, p 0.0028) and volume trend (S -0.23, p 0.0010). Both are NEGATIVE: inside the same year, projects that had cooled off since launch week, and whose daily traded value had faded versus their first month, tended to reach bigger peaks in the next 365 days. Both held in every year with 30+ liquid projects (2020 to 2023) and survived dropping any single year.
- Size of the effect is modest: LIQUID projects in the lowest third of volume trend reached 5x about 20% of the time vs 12% in the highest third; median peak 1.86x vs 1.51x. This is a tilt, not a screen that finds the winners.
- Cautions: 16 tests were run, so about 0.08 false passes are expected at p <= 0.005 and two came out (one trait is a mirror of the other family of "cooled off after launch", so they are not independent); the LIQUID set has only 36 projects in 2020 and 32 in 2023; 2018 and 2019 are too thin in LIQUID to be used; the outcome is a peak CLOSE (not a sellable price) and costs are not applied; no exit rule yet. Several other traits are same-sign but failed (price vs its high passes in ALL but not LIQUID).
- Next (Step 8): turn the two traits into a buy rule fixed in advance (enter at day 90 only if the trait is in the lowest third of its year's projects, equal-size positions, exit rule written before the run, costs 0.8/1.6/2.4%, dead coins sold at last close less 30%), tested in time order: rule set on earlier years, scored on later ones, and compared with simply buying every liquid project at day 90.


## Step 8 (2026-10-12): rule backtest of the two Step 7 traits - FAILED
Rules were fixed in the script header before the run (buy at day 90 if the trait is in the lowest third of liquid projects that entered in the prior 365 days; exits HOLD 365 days or TRAIL 35% stop; costs 1.6% main; benchmark BTC; 4 verdicts, 5 conditions each). Tests: `tests/test_step8.py` (exits, selection with no look-ahead, verdict logic, mock worlds with independent numbers). Universe: 265 liquid projects after removing 11 non-project tokens (228 eligible after the 365-day warm-up). Direction of the traits was learned on the same years, so this was a generous test, and it still failed.

### Table 1 - Sample: eligible projects (the baseline) and selected projects by entry year
| Rule | 2019 eligible / selected | 2020 eligible / selected | 2021 eligible / selected | 2022 eligible / selected | 2023 eligible / selected | Total eligible / selected |
|---|---|---|---|---|---|---|
| A: Return since day 7 | 7 / 1 | 21 / 13 | 107 / 37 | 62 / 33 | 31 / 7 | 228 / 91 |
| B: Volume trend (last 30 days vs days 1-30) | 7 / 4 | 21 / 9 | 107 / 40 | 62 / 28 | 31 / 7 | 228 / 88 |

### Table 2 - Net multiple per trade by entry year at 1.6% costs (selected vs baseline = all eligible vs BTC over the same windows)
| Rule | Exit | Year | Selected | Mean net | Median net | 2x or more | Under 0.5x | Baseline mean | Baseline median | BTC mean (selected windows) |
|---|---|---|---|---|---|---|---|---|---|---|
| A | HOLD | 2019 | 1 | 1.18x | 1.18x | 0% | 0% | 0.75x | 0.61x | 1.19x |
| A | HOLD | 2020 | 13 | 11.03x | 3.43x | 69% | 0% | 9.39x | 3.05x | 2.91x |
| A | HOLD | 2021 | 37 | 0.27x | 0.23x | 0% | 97% | 0.99x | 0.24x | 0.56x |
| A | HOLD | 2022 | 33 | 0.53x | 0.31x | 3% | 70% | 0.50x | 0.33x | 0.73x |
| A | HOLD | 2023 | 7 | 1.12x | 1.08x | 0% | 0% | 1.80x | 1.10x | 2.39x |
| A | HOLD | All | 91 | 1.98x | 0.32x | 11% | 65% | 1.73x | 0.41x | 1.10x |
| A | TRAIL | 2019 | 1 | 0.61x | 0.61x | 0% | 0% | 0.69x | 0.63x | 1.19x |
| A | TRAIL | 2020 | 13 | 4.24x | 2.00x | 46% | 0% | 4.54x | 2.16x | 2.91x |
| A | TRAIL | 2021 | 37 | 1.04x | 0.76x | 3% | 3% | 1.25x | 0.85x | 0.56x |
| A | TRAIL | 2022 | 33 | 0.84x | 0.76x | 0% | 0% | 0.77x | 0.73x | 0.73x |
| A | TRAIL | 2023 | 7 | 1.04x | 0.83x | 14% | 0% | 1.36x | 0.78x | 2.39x |
| A | TRAIL | All | 91 | 1.42x | 0.78x | 9% | 1% | 1.42x | 0.77x | 1.10x |
| B | HOLD | 2019 | 4 | 0.99x | 1.08x | 0% | 25% | 0.75x | 0.61x | 1.10x |
| B | HOLD | 2020 | 9 | 10.99x | 4.01x | 78% | 0% | 9.39x | 3.05x | 3.01x |
| B | HOLD | 2021 | 40 | 0.31x | 0.21x | 0% | 92% | 0.99x | 0.24x | 0.54x |
| B | HOLD | 2022 | 28 | 0.59x | 0.32x | 4% | 64% | 0.50x | 0.33x | 0.81x |
| B | HOLD | 2023 | 7 | 1.37x | 1.07x | 14% | 0% | 1.80x | 1.10x | 2.31x |
| B | HOLD | All | 88 | 1.61x | 0.31x | 10% | 64% | 1.73x | 0.41x | 1.05x |
| B | TRAIL | 2019 | 4 | 0.76x | 0.76x | 0% | 0% | 0.69x | 0.63x | 1.10x |
| B | TRAIL | 2020 | 9 | 4.64x | 2.56x | 56% | 0% | 4.54x | 2.16x | 3.01x |
| B | TRAIL | 2021 | 40 | 1.07x | 0.86x | 5% | 5% | 1.25x | 0.85x | 0.54x |
| B | TRAIL | 2022 | 28 | 0.84x | 0.75x | 0% | 0% | 0.77x | 0.73x | 0.81x |
| B | TRAIL | 2023 | 7 | 0.80x | 0.71x | 0% | 0% | 1.36x | 0.78x | 2.31x |
| B | TRAIL | All | 88 | 1.33x | 0.76x | 8% | 2% | 1.42x | 0.77x | 1.05x |

### Table 3 - Verdicts
| Rule | Exit | Selected | 1 Years | 2 D (log) | p | 3 vs BTC (log) | 4 Without best 3: mean net / vs BTC | 5 Stress p / vs BTC | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| A | HOLD | 91 of 228 | ok (2 of 3 years above) | -0.077 | 0.8254 FAIL | -0.604 FAIL | 0.74x / -0.700 FAIL | 0.1728 / -0.827 FAIL | no |
| A | TRAIL | 91 of 228 | FAIL (1 of 3 years above) | -0.025 | 0.6925 FAIL | +0.182 ok | 1.10x / +0.143 ok | 0.6925 / +0.174 FAIL | no |
| B | HOLD | 88 of 228 | FAIL (1 of 2 years above) | -0.039 | 0.6757 FAIL | -0.604 FAIL | 0.71x / -0.675 FAIL | 0.4069 / -1.064 FAIL | no |
| B | TRAIL | 88 of 228 | FAIL (1 of 2 years above) | -0.016 | 0.6273 FAIL | +0.201 ok | 1.04x / +0.151 ok | 0.6273 / +0.193 FAIL | no |

### Table 4 - Sensitivities (information only): mean net multiple of the selected trades, and of the baseline in brackets
| Rule | Exit | Cost 0.8% | Cost 1.6% | Cost 2.4% | Dead coins: 0% loss | 30% loss | 100% loss |
|---|---|---|---|---|---|---|---|
| A | HOLD | 1.99x (1.75x) | 1.98x (1.73x) | 1.96x (1.72x) | 1.98x (1.74x) | 1.98x (1.73x) | 1.97x (1.72x) |
| A | TRAIL | 1.43x (1.43x) | 1.42x (1.42x) | 1.41x (1.41x) | 1.42x (1.42x) | 1.42x (1.42x) | 1.42x (1.42x) |
| B | HOLD | 1.62x (1.75x) | 1.61x (1.73x) | 1.59x (1.72x) | 1.61x (1.74x) | 1.61x (1.73x) | 1.60x (1.72x) |
| B | TRAIL | 1.34x (1.43x) | 1.33x (1.42x) | 1.32x (1.41x) | 1.33x (1.42x) | 1.33x (1.42x) | 1.33x (1.42x) |

### Table 5 - Gate written before the run
- Rules passing: none
Gate: FAIL - no rule passes. The Step 7 traits do not give a tradable rule on this data.

Every trade is saved in data/step8_trades.csv.

### What it shows
- No rule passes any of the five conditions that matter. The selected projects do NOT beat the baseline (D is negative or about zero, p 0.63 to 0.83) and, with a HOLD exit, they lose to BTC (-0.60 in log terms).
- Step 7's link between the traits and the PEAK did not become money. A peak is a close that happened once; holding to day 365 gives back most of it. Entries in 2021 held a year lost about three quarters on average (HOLD mean 0.27x for rule A), and 2020 entries (11x) carry the whole pooled average (1.98x pooled mean, 0.32x median, 65% of trades under 0.5x).
- A 35% trailing stop cuts the damage (pooled mean 1.4x, median 0.78x) but adds nothing over buying every eligible liquid project, and the TRAIL rows beat BTC only because BTC also had flat or bad windows after 2021 entries; the stress and baseline conditions fail.
- Costs and the dead-coin assumption barely matter here (Table 4): the failure is in the trades, not the fees.
- Limits: 91 and 88 selected trades, four years, the same data that suggested the direction; a different exit rule was not searched on purpose (fixed in advance).
- Conclusion: the yearly trait idea (cooled-off projects at day 90) is closed as a negative result. Combined with Steps 3 to 6, no price, volume or paper-trait rule on liquid Binance projects has beaten simply holding BTC.
