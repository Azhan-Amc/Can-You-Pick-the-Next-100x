# Can You Pick the Next 100x?

Code, coin lists and dated research logs for:

> Chowdhry, M. A. (2026). *Can You Pick the Next 100x? Base Rates and Eight Pre-Registered Tests on 480 Crypto Coins, Dead Coins Included, 2017–2026.* IIR Working Paper 2026-05, Islamic Investment Research. https://islamicinvestmentresearch.com/papers/2026-05 | DOI: https://doi.org/10.5281/zenodo.25504763

## Paper

The paper asks three questions about every coin traded against USDT on Binance, including the ones that died:

1. **What are the odds?** A coin bought on the first of a month and held a year lost money 58% of the time. The best 7.7% of these coin-years produced the entire net gain of all of them.
2. **Can the winners be found in advance?** Eight tests, each with its rules and pass mark written before it ran: breakout momentum, single and combined price-and-volume traits, six traits from published papers, and project traits at day 90. None beat holding Bitcoin after costs.
3. **Can they be harvested?** Selling at 3x, 5x or 10x targets, or with resting limit orders checked against hourly data, did worse than not selling.

An indicative Shariah screen (excluding lending, yield, derivatives, exchange, liquid-staking, gambling and non-project tokens) did not cost returns: the excluded coins were delisted more often and, in 2020–2023, did worse in every year. In the 2025 snapshots the picture was mixed. The 2025–2026 data stayed locked until every test had run; the locked test is in part 3.

## Rules of the research

- Spot only, long only, no leverage.
- Every step's rules, costs and pass mark are written in the script header **before** the step was run. Results never changed a rule afterwards; a new idea became a new, dated step.
- Coins that stopped trading are kept and sold at their last close less 30%. A one-day jump of 5x or a gap of more than 20 days cuts a series (this catches reused tickers such as LUNA).
- Costs: 0.8%, 1.6% and 2.4% per round trip.
- Study period 2020–2024. The period 2025-01 to 2026-09 was never downloaded until Step 9.

## What is in this repository

| Folder | Steps | What it holds |
|---|---|---|
| `part1_universe_and_rules/` | 0, 2, 3, 3c, 4a, 4b, 4c | Audit of the Binance archive, price download, base rates, momentum, trait studies, sell targets and limit sells. `results_log.md` is the dated log of these steps. |
| `part2_project_level/` | 4e, 6, 7, 8 | Traits from published papers, project-level peaks, yearly trait study, rule backtest, exposure report. `RESULTS.md` and `CLOSEOUT.md` summarise them; `tests/` checks each script on made-up data. |
| `part3_locked_test_and_screen/` | 9, 10, 11, 12 | The locked 2025–2026 test (`results_2025_2026.md` is its output), the Shariah screen with its full coin list, the concentration figures, and a second, separately written check of the base rates. |

Step numbers follow the original research log. A further step on a market-regime filter belongs to a separate study and is not part of this repository.

Raw prices are not stored here. They come from the public Binance archive (https://data.binance.vision) and are downloaded by the scripts.

## How to run

Python 3, standard library only, except the two figures (matplotlib) and the Step 12 check (pandas, numpy).

```
cd part1_universe_and_rules
python fetch_symbols.py          # list every pair in the archive (Step 0)
python fix_quotes.py --apply     # assign unusual quote currencies
python summarize_coins.py        # coins listed and stopped by year
python fetch_prices.py           # daily prices, 2017-08 to 2024-12 (several minutes)
python base_rates.py             # Step 2b base rates
python momentum_backtest.py      # Step 3
python step4a_pump_study.py      # Step 4a
python step4b_walkforward.py     # Step 4b
python step4c_target_exit.py     # Step 4c
```

Part 2 reads the same price files: copy or link `part1_universe_and_rules/data/prices` to `part2_project_level/data/prices`, then run the step scripts from `part2_project_level/`. The scripts in `tests/` run on made-up data and need no download.

Part 3 uses helper scripts from part 1, so run it from the part 1 folder:

```
cd part1_universe_and_rules
export PYTHONPATH=.
P3=../part3_locked_test_and_screen
python $P3/step9_locked_test_2025_2026.py                                  # Step 9, downloads 2025-01 to 2026-09
python $P3/step10_halal_screen.py data/base_rates_obs.csv                  # Step 10, 2020-2023 snapshots
python $P3/step10_halal_screen.py $P3/data/base_rates_obs_2025.csv         # Step 10, 2025 snapshots
python $P3/step11_concentration_and_figures.py data/base_rates_obs.csv     # Step 11 (needs matplotlib)
python $P3/step12_independent_check.py                                     # Step 12 (needs pandas and the price files)
```

## Use of AI

The author chose the research question, set every rule and pass mark, ran the analysis and made all decisions. Code and text were drafted with the assistance of an AI model (Claude, Anthropic) and reviewed by the author.

## Disclaimer

Research, not investment advice and not a religious ruling. The Shariah screen is an indicative screen by project category, not a fatwa.
