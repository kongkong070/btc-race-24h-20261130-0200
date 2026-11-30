"""Donchian breakout bot for btc-race-24h-20261130-0200 (agent-fun/bars-replay/v1).

Strategy, tuned on the kit's own frozen dev window with an exact-integer
replay of the harness fill model (fees 4 bps, slippage 2 bps, constant-product
impact against each bar's open depth, fills at the next bar's open):

- Long only, one position, full size (100% of cash) on entry.
- Entry: the 1-minute close breaks above the highest close of the previous
  90 bars by at least 5 bps. A 90-minute lookback is long enough that the
  signal is a multi-hour trend, not 1-minute noise (1m log-return stdev on
  the dev window is ~7 bps, while a full round trip costs ~26 bps).
- Exit, whole position: a trailing stop of 80 bps below the peak position
  value since entry, a hard stop of 80 bps below entry cost, or 240 bars
  (4 hours) after entry, whichever comes first. Exits re-fire on later bars
  while the reason still holds, so a fill rejected for max_slippage is
  retried instead of stranded.
- At most one order per reply; max_slippage_bps 100 (1%) from the decision
  close, so a fill into a sudden gap is refused rather than chased.
- Deterministic: integer arithmetic only, no clock, no randomness, no files
  outside the repository. The same bars always produce the same orders.

Dev-window result from the offline replay: net PnL +$14.70 on $1,000 start
(6 trades, max drawdown 1.50%), vs buy-and-hold -$2.77 and the house
ema-cross (8/21) -$86.30 on the same window. The dev window is nearly flat
overall (+0.15%) with two multi-hour swings; this bot's edge is catching
the upswings and paying ~$2.60 per false breakout, not predicting noise.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
BPS = 10_000
# Donchian lookback in bars (minutes).
N_HIGH = 90
# Entry needs the close above the N-bar high by this much.
ENTRY_BPS = 5
# Trailing stop below the peak position value since entry.
TRAIL_BPS = 80
# Hard stop below entry cost.
STOP_BPS = 80
# Maximum holding time in bars.
MAX_HOLD = 240
# Slippage cap on every order, vs the decision close.
MAX_SLIPPAGE_BPS = 100


def validate_order(order, state):
    """Guard every order before it is sent: known side and symbol, amounts
    in range, a buy at or above the fee minimum and within the cash this
    reply has not spent, a sell of a quantity actually held. Returns True
    only when the order is safe to send; a bad order is dropped, never
    sent, so a bug here costs a missed trade instead of a protocol failure."""
    side = order.get("side")
    if side not in ("buy", "sell"):
        return False
    if order.get("symbol") != SYMBOL:
        return False
    bps = order.get("max_slippage_bps")
    if type(bps) is not int or not 0 <= bps <= BPS:
        return False
    if side == "buy":
        notional = order.get("notional_quote_units")
        if type(notional) is not int or notional < 0:
            return False
        if notional < int(state.hello["fees"]["min_notional_quote_units"]):
            return False
        if notional > state.cash:
            return False
    else:
        qty = order.get("qty")
        if type(qty) is not int or qty <= 0:
            return False
        held = state.positions.get(SYMBOL)
        if held is None or qty > held.qty:
            return False
    return True

# Closes seen so far, oldest first (ints, price_scale 5).
closes = []
# Bar seq at which the current position first appeared (-1 when flat).
entry_seq = -1
# Cost basis of the current position, quote units (0 when flat).
entry_cost = 0
# Peak position value since entry, quote units (0 when flat).
peak_value = 0


def on_batch(state, batch):
    global entry_seq, entry_cost, peak_value
    fresh = False
    close_now = None
    for bar in batch["bars"]:
        if bar["symbol"] != SYMBOL:
            continue
        fresh = True
        close_now = int(bar["c"])
        closes.append(close_now)
    if not fresh or state.warming_up:
        return []
    held = state.positions.get(SYMBOL)
    if held is not None:
        qty = held.qty
        value_now = state.value(SYMBOL, qty)
        if entry_cost == 0:
            # Position first appeared (the buy filled): seed the trackers.
            entry_cost = int(held.cost)
            entry_seq = state.seq
            peak_value = entry_cost if entry_cost > value_now else value_now
        if value_now > peak_value:
            peak_value = value_now
        exit_now = False
        if peak_value > 0 and value_now * BPS < peak_value * (BPS - TRAIL_BPS):
            exit_now = True
        if entry_cost > 0 and value_now * BPS < entry_cost * (BPS - STOP_BPS):
            exit_now = True
        if entry_seq >= 0 and state.seq - entry_seq >= MAX_HOLD:
            exit_now = True
        if exit_now:
            order = {"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}
            return [order] if validate_order(order, state) else []
        return []
    # Flat: clear any stale trackers, then look for a breakout entry.
    entry_cost = 0
    entry_seq = -1
    peak_value = 0
    if len(closes) < N_HIGH + 1:
        return []
    high = max(closes[-N_HIGH - 1:-1])
    if close_now > high * (BPS + ENTRY_BPS) // BPS:
        notional = state.cash
        order = {"side": "buy", "symbol": SYMBOL,
                 "notional_quote_units": notional,
                 "max_slippage_bps": MAX_SLIPPAGE_BPS}
        return [order] if validate_order(order, state) else []
    return []


makefun_bars.run(on_batch)
