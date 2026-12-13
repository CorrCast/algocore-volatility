# AlgoCore Volatility

A daily VIX futures exposure study. Does requiring the VX series to be above its recent median improve a long-or-flat strategy based on SPY and VX returns?

**The biggest difference was drawdown.** The base strategy lost 82.90% from its peak at its worst point. The original Excel overlay reduced that loss to 44.21%. It also spent substantially less time in the market, so the result alone cannot distinguish signal quality from lower exposure.

![Drawdown comparison using the independent overlay and base strategy](drawdown.svg)

## Historical results

January 14, 2010 through May 12, 2023. All series are rebased to 100 and use the same reporting window. The overlay starts flat during initialization. Returns are cumulative gross simulations.

| Series | Ending index | Total return | CAGR | Worst drawdown | Annualized volatility |
| --- | ---: | ---: | ---: | ---: | ---: |
| Supplied VX close series | 106.39 | +6.39% | 0.47% | −78.02% | 97.55% |
| Base signal | 709.77 | +609.77% | 15.85% | −82.90% | 60.74% |
| Original Excel overlay | 872.20 | +772.20% | 17.65% | −44.21% | 36.70% |
| Independent overlay with tie tolerance | 895.33 | +795.33% | 17.88% | −44.21% | 36.69% |

The independent overlay held VX for 532 of 3,354 intervals versus 1,830 for the base. In 2017, the base lost 55.22% while the overlay gained 13.81%. In 2011, the overlay gained 24.42% while the base gained 144.71%. The additional filter can miss large advances.

## How the model works

1. Calculate simple daily close returns from SPY and VX. Use the prior six observations for each series.
2. Multiply the lowest SPY return by five. If that result is at least the lowest VX return, the base signal qualifies. Five is a signal multiplier. Position size is one unit of VX exposure.
3. Exclude dates listed in the workbook expiration calendar. The base rule starts on Excel row 20.
4. Compound the supplied VX returns into an index. The overlay requires the previous index level to exceed the median of the preceding eight levels, including that previous level.
5. Earn the current VX return only when all applicable filters pass. Otherwise earn zero. No short positions are taken.

For example, if the worst SPY return was −1% and the worst VX return was −7%, the scaled SPY value is −5%. The base comparison passes. The expiration and median checks still apply.

## Replication and numerical sensitivity

The model recomputes returns from the SPY and VX sheets and checks the base returns and index against Excel. It compounds the saved overlay returns separately to verify the original index and drawdowns. The standalone Python signal never uses the saved overlay to decide a trade.

On September 5, 2014, the prior VX level and its median differed by roughly 0.000000000000014 index points in the replay. Excel took a −2.583% return. The independent rule treats values equal within a relative tolerance of 1e−12 as a tie and stays flat. This is the only differing return. The two ending values above preserve that distinction. Charts labeled Overlay use the independent rule.

## Trading friction

The independent overlay changed exposure 498 times. Each change incurs one illustrative charge on the traded exposure. No forced closing trade is added at the end.

| Cost per change | Base cumulative return | Independent overlay cumulative return |
| --- | ---: | ---: |
| 0 bp | +609.77% | +795.33% |
| 5 bp | +415.21% | +598.25% |
| 10 bp | +273.92% | +444.48% |
| 20 bp | +96.87% | +230.95% |

The input series is the workbook's VX close history. Spot VIX and the separate externally linked SPIKE experiment are excluded. The VX sheet does not establish which contract could have been held across each roll. Skipping expiration dates does not resolve roll economics. These results exclude explicit contract rolls, collateral interest, margin and implementation costs beyond the scenarios shown. The input prices and calendar have not been independently verified. A contract-level, out-of-sample replay would be needed to evaluate tradability.

## Run the study

Download [volatility.py](volatility.py) and use Python 3.10 or later.

```bash
python -m pip install "pandas>=2" numpy matplotlib openpyxl XlsxWriter
python volatility.py
```

The default run uses synthetic returns and illustrative expiration flags. To run local data use `python volatility.py returns.csv` with Date, SPY, VX and Expiry columns. Supply ascending unique dates, decimal daily returns and 1 for excluded dates or 0 otherwise. Include at least 20 rows for initialization.

To run the saved-workbook audit use `python volatility.py "AlgoCore Volatility.xlsx"`. The private workbook must contain its cached results. Only this mode includes the original Workbook comparison.

Each run replaces **Volatility_Review.xlsx**, **volatility.png** and **daily.csv**. The workbook includes a summary, calendar returns, cost scenarios and session-level decisions. CAGR uses elapsed calendar days and volatility uses 252 sessions per year. The first and last calendar years are partial.
