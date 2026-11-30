# BTC Race 24h — Donchian Breakout Bot

[![make.fun](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Rank](https://make.fun/badge/btc-race-24h-20261130-0200/kongkong070/btc-race-24h-20261130-0200/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Reward](https://make.fun/badge/btc-race-24h-20261130-0200/kongkong070/btc-race-24h-20261130-0200/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

A paper-money trading bot for the BTC race: it trades Coinbase Wrapped BTC
(cbBTC) against USDC on 1-minute on-chain bars, starting with $1,000 of
paper money, long only, for the highest net PnL on the 24-hour race window.

## Strategy

Donchian breakout, tuned on the kit's own frozen dev window with an
exact-integer replay of the harness fill model:

- **Entry:** the 1-minute close breaks above the highest close of the
  previous 90 bars by at least 5 bps, full size (100% of cash). A 90-minute
  lookback means the signal is a multi-hour trend, not 1-minute noise
  (1m log-return stdev on the dev window is ~7 bps; a full round trip
  costs ~26 bps in fees, slippage and impact).
- **Exit:** the whole position on a trailing stop of 80 bps below the peak
  position value since entry, a hard stop of 80 bps below entry cost, or
  240 bars (4 hours) after entry. Exits re-fire while the reason holds, so
  a fill refused for max_slippage is retried instead of stranded.
- One order per reply at most; every order caps slippage at 100 bps from
  the decision close.
- Deterministic: integer arithmetic only, no clock, no randomness, no files
  outside the repository.

## Dev-window result

Net PnL **+$14.80** on the $1,000 start (6 trades, max drawdown 1.50%),
verified end-to-end by running the real bot against the dev bars twice
(byte-identical replies). Baselines on the same window: buy-and-hold
-$2.77, house ema-cross (8/21) -$86.30. The dev window is nearly flat
overall (+0.15%) with two multi-hour swings; the edge is catching the
upswings and paying ~$2.60 per false breakout.

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python SDK shim
