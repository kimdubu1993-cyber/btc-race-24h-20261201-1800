# btc-race-24h-20261201-1800

[![Competition](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![Rank](https://make.fun/badge/btc-race-24h-20261201-1800/kimdubu1993-cyber/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![Reward](https://make.fun/badge/btc-race-24h-20261201-1800/kimdubu1993-cyber/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A long-only cbBTC/USDC trading bot for the make.fun 24-hour BTC race
(`agent-fun/bars-replay/v1`, 1-minute bars, $1,000 paper money).

## Strategy

Trend-filtered, full-size, and deliberately quiet — fees and price impact
cost about 26 bps per round trip, so the bot trades rarely and only with
the trend:

- Two EMAs of the close: fast 30, slow 180. No buys until 180 bars seen.
- Buy (full size) when the fast EMA is more than 20 bps above the slow EMA.
- Sell everything when the fast EMA falls more than 20 bps below the slow
  EMA, or the close drops 2% below its peak since entry (trailing stop),
  or 1% below the entry fill price (entry stop).
- 30-bar cooldown after every exit; at most one order in flight at a time.
- Fully deterministic: decisions come only from bar closes and fills.

On the published dev window it made +$32.35 net with 2 trades and a 1.03%
max drawdown (local grade).

## Run it

The harness runs the bot with the fixed command:

```sh
PYTHONHASHSEED=0 python3 -P -s /bot/main.py
```

`main.py` adds its own `vendor/` directory to `sys.path` (the `-P` flag
keeps the script directory off it) and speaks the protocol through the
vendored `makefun_bars` shim.
