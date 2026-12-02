import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_vendor = os.path.join(_here, "vendor")
if _vendor not in sys.path:
    sys.path.insert(0, _vendor)

import makefun_bars

SYMBOL = "CBBTC"
FAST_N = 30
SLOW_N = 180
ENTRY_BPS = 20.0
EXIT_BPS = -20.0
TRAIL_FRAC = 0.02
ENTRY_STOP_FRAC = 0.01
COOLDOWN_BARS = 30
MIN_NOTIONAL = 1000000
BUY_SLIP = 100
# Protective exits must fill even on a sharp drop, so the sell cap is wide:
# 300 bps from the latest close still bounds a bad fill while letting the
# stop orders through a fast move instead of being rejected.
SELL_SLIP = 300


class Bot:
    def __init__(self):
        self.fast = None
        self.slow = None
        self.bars_seen = 0
        self.pending = False
        self.entry_price = None
        self.peak_close = None
        self.cooldown = 0
        self.price_scale = 5
        self.order_seq = 0

    def _scale_from_hello(self, state):
        try:
            hello = state.hello or {}
            for sym in hello.get("symbols", []):
                if sym.get("symbol") == SYMBOL:
                    self.price_scale = int(sym.get("price_scale", 5))
                    break
        except Exception:
            pass

    def _to_dollars(self, raw):
        return int(raw) / (10 ** self.price_scale)

    def on_batch(self, state, batch):
        try:
            return self._decide(state, batch)
        except Exception:
            return []

    def _decide(self, state, batch):
        self._scale_from_hello(state)

        bars = batch.get("bars") or []
        fills = batch.get("fills") or []

        bar = None
        for b in bars:
            if b.get("symbol") == SYMBOL:
                bar = b
                break

        close_dollars = None
        if bar is not None:
            close_dollars = self._to_dollars(bar["c"])
            self.bars_seen += 1
            kf = 2.0 / (FAST_N + 1)
            ks = 2.0 / (SLOW_N + 1)
            if self.fast is None:
                self.fast = close_dollars
                self.slow = close_dollars
            else:
                self.fast = self.fast + kf * (close_dollars - self.fast)
                self.slow = self.slow + ks * (close_dollars - self.slow)
            if self.cooldown > 0:
                self.cooldown -= 1

        for f in fills:
            if f.get("symbol") != SYMBOL:
                continue
            self.pending = False
            if f.get("status") == "filled":
                if f.get("side") == "buy":
                    self.entry_price = self._to_dollars(f["price"])
                    if close_dollars is not None:
                        self.peak_close = close_dollars
                    elif self.entry_price is not None:
                        self.peak_close = self.entry_price
                elif f.get("side") == "sell":
                    self.entry_price = None
                    self.peak_close = None

        if bar is None:
            return []

        pos = state.positions.get(SYMBOL)
        holding = pos is not None and int(pos.qty) > 0

        if holding and close_dollars is not None:
            if self.peak_close is None or close_dollars > self.peak_close:
                self.peak_close = close_dollars

        if state.warming_up:
            return []
        if self.pending:
            return []
        if self.fast is None or self.slow is None or self.slow == 0:
            return []

        diff_bps = (self.fast - self.slow) / self.slow * 10000.0

        if holding:
            should_exit = False
            if diff_bps < EXIT_BPS:
                should_exit = True
            if (
                self.peak_close is not None
                and close_dollars is not None
                and close_dollars < self.peak_close * (1.0 - TRAIL_FRAC)
            ):
                should_exit = True
            if (
                self.entry_price is not None
                and close_dollars is not None
                and close_dollars < self.entry_price * (1.0 - ENTRY_STOP_FRAC)
            ):
                should_exit = True
            if should_exit:
                qty = int(pos.qty)
                if qty > 0:
                    self.pending = True
                    self.cooldown = COOLDOWN_BARS
                    self.order_seq += 1
                    return [
                        {
                            "side": "sell",
                            "symbol": SYMBOL,
                            "qty": qty,
                            "max_slippage_bps": SELL_SLIP,
                            "client_id": "s%d" % self.order_seq,
                        }
                    ]
            return []

        if self.bars_seen < SLOW_N:
            return []
        if self.cooldown > 0:
            return []
        if diff_bps > ENTRY_BPS:
            try:
                room = int(state.weight_room(SYMBOL))
            except Exception:
                room = int(state.cash)
            notional = min(int(state.cash), room)
            if notional >= MIN_NOTIONAL:
                self.pending = True
                self.order_seq += 1
                return [
                    {
                        "side": "buy",
                        "symbol": SYMBOL,
                        "notional_quote_units": notional,
                        "max_slippage_bps": BUY_SLIP,
                        "client_id": "b%d" % self.order_seq,
                    }
                ]
        return []


_bot = Bot()


def on_batch(state, batch):
    return _bot.on_batch(state, batch)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
