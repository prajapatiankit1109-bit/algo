from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_FLOOR
from typing import Literal

from .models import (
    CandleInput,
    Position,
    ProcessedCandle,
    SignalEvent,
    StrategyConfig,
    TradeRecord,
)


def detect_candle_pattern(
    open_p: float,
    high_p: float,
    low_p: float,
    close_p: float,
    min_tick: float,
) -> Literal["Hammer", "Inverted Hammer", "Marubozu"] | None:
    """Detect Hammer, Inverted Hammer, or Marubozu on a closed candle."""
    body = abs(close_p - open_p)
    upper_wick = high_p - max(open_p, close_p)
    lower_wick = min(open_p, close_p) - low_p
    safe_body = max(body, min_tick)
    candle_range = max(high_p - low_p, min_tick)

    if lower_wick >= safe_body * 2.0 and upper_wick <= safe_body * 0.5:
        return "Hammer"
    if upper_wick >= safe_body * 2.0 and lower_wick <= safe_body * 0.5:
        return "Inverted Hammer"
    if (
        (body / candle_range >= 0.85)
        and (upper_wick / candle_range <= 0.08)
        and (lower_wick / candle_range <= 0.08)
    ):
        return "Marubozu"
    return None


def compute_position_qty(
    equity: float,
    risk_pct: float,
    risk_per_unit: float,
    qty_step: float,
) -> float:
    """Compute position quantity floored to qty_step using exact Decimal division."""
    if equity <= 0 or risk_pct <= 0 or risk_per_unit <= 0 or qty_step <= 0:
        return 0.0
    risk_amount = Decimal(str(equity)) * Decimal(str(risk_pct)) / Decimal("100")
    raw_qty = risk_amount / Decimal(str(risk_per_unit))
    step_dec = Decimal(str(qty_step))
    steps = int((raw_qty / step_dec).to_integral_value(rounding=ROUND_FLOOR))
    if steps <= 0:
        return 0.0
    return float(Decimal(steps) * step_dec)


@dataclass
class IncrementalEMA:
    """Incremental Pine Script ta.ema(close, length) seeded with SMA."""

    length: int
    _seed_values: list[float] = field(default_factory=list)
    value: float | None = None

    def update(self, price: float) -> float | None:
        if self.value is None:
            self._seed_values.append(price)
            if len(self._seed_values) == self.length:
                self.value = sum(self._seed_values) / self.length
                self._seed_values.clear()
            return self.value

        alpha = 2.0 / (self.length + 1)
        self.value = alpha * price + (1.0 - alpha) * self.value
        return self.value


class StrategyEngine:
    """Exact execution engine for the EMA Crossover + Candle Pattern strategy."""

    def __init__(self, config: StrategyConfig | None = None) -> None:
        self.config: StrategyConfig = config or StrategyConfig()
        self.reset(self.config)

    def reset(self, config: StrategyConfig | None = None) -> None:
        if config is not None:
            self.config = config
        self._ema_fast = IncrementalEMA(self.config.fast_ema)
        self._ema_slow = IncrementalEMA(self.config.slow_ema)
        self._prev_fast: float | None = None
        self._prev_slow: float | None = None

        self.wait_buy: bool = False
        self.wait_sell: bool = False

        self.equity: float = float(self.config.initial_capital)
        self.realized_pnl: float = 0.0
        self.open_position: Position | None = None
        self.candles: list[ProcessedCandle] = []
        self.signals: list[SignalEvent] = []
        self.trades: list[TradeRecord] = []

        self._trade_seq: int = 0
        self._position_seq: int = 0

    def process_candle(self, candle: CandleInput) -> ProcessedCandle:
        """Process one confirmed/closed OHLCV candle through the strategy."""
        bar_index = len(self.candles)

        # 1. Evaluate SL/TP hits on existing open position from prior bars
        self._check_position_exit(candle, bar_index)

        # 2. Update EMAs
        curr_fast = self._ema_fast.update(candle.close)
        curr_slow = self._ema_slow.update(candle.close)

        # 3. Crossover state machine
        crossover: Literal["BULLISH", "BEARISH"] | None = None
        if (
            self._prev_fast is not None
            and self._prev_slow is not None
            and curr_fast is not None
            and curr_slow is not None
        ):
            if self._prev_fast <= self._prev_slow and curr_fast > curr_slow:
                crossover = "BULLISH"
                self.wait_buy = True
                self.wait_sell = False
            elif self._prev_fast >= self._prev_slow and curr_fast < curr_slow:
                crossover = "BEARISH"
                self.wait_sell = True
                self.wait_buy = False

        crossover_happened = crossover is not None

        # 4. Candle pattern detection
        pattern = detect_candle_pattern(
            open_p=candle.open,
            high_p=candle.high,
            low_p=candle.low,
            close_p=candle.close,
            min_tick=self.config.min_tick,
        )

        # 5. Buy / Sell signals (excluding exact crossover bar)
        signal_label: Literal["BUY", "SELL"] | None = None
        if not crossover_happened and pattern is not None:
            if self.wait_buy and candle.close > candle.open:
                self.wait_buy = False
                signal_label = "BUY"
                event = self._try_enter_position("LONG", candle, bar_index, pattern)
                self.signals.append(event)
            elif self.wait_sell and candle.close < candle.open:
                self.wait_sell = False
                signal_label = "SELL"
                event = self._try_enter_position("SHORT", candle, bar_index, pattern)
                self.signals.append(event)

        # 6. Refresh unrealized PnL if a position remains open
        self._update_unrealized_pnl(candle.close)

        # 7. Persist previous EMA values and processed bar
        self._prev_fast = curr_fast
        self._prev_slow = curr_slow

        processed = ProcessedCandle(
            bar_index=bar_index,
            timestamp=candle.timestamp,
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
            ema_fast=round(curr_fast, 6) if curr_fast is not None else None,
            ema_slow=round(curr_slow, 6) if curr_slow is not None else None,
            pattern=pattern,
            crossover=crossover,
            signal=signal_label,
        )
        self.candles.append(processed)
        return processed

    def process_many(self, candles: list[CandleInput]) -> list[ProcessedCandle]:
        return [self.process_candle(c) for c in candles]

    def _close_open_position(
        self,
        exit_reason: Literal["TP", "SL"],
        exit_price: float,
        exit_bar: int,
        exit_timestamp: int,
    ) -> TradeRecord | None:
        pos = self.open_position
        if pos is None:
            return None

        direction = 1.0 if pos.side == "LONG" else -1.0
        pnl = round((exit_price - pos.entry_price) * pos.qty * direction, 6)
        notional = pos.entry_price * pos.qty
        pnl_pct = round((pnl / notional) * 100.0, 4) if notional > 0 else 0.0

        self.realized_pnl = round(self.realized_pnl + pnl, 6)
        self.equity = round(self.config.initial_capital + self.realized_pnl, 6)
        self._trade_seq += 1

        trade = TradeRecord(
            id=self._trade_seq,
            side=pos.side,
            entry_price=pos.entry_price,
            exit_price=exit_price,
            stop_loss=pos.stop_loss,
            target=pos.target,
            qty=pos.qty,
            entry_bar=pos.entry_bar,
            exit_bar=exit_bar,
            entry_timestamp=pos.entry_timestamp,
            exit_timestamp=exit_timestamp,
            exit_reason=exit_reason,
            pattern=pos.pattern,
            pnl=round(pnl, 2),
            pnl_pct=pnl_pct,
            equity_after=round(self.equity, 2),
        )
        self.trades.append(trade)
        self.open_position = None
        return trade

    def process_live_tick(self, price: float, timestamp: int) -> TradeRecord | None:
        """Check SL/TP hits on a live intrabar price tick and update unrealized PnL."""
        pos = self.open_position
        if pos is None:
            return None

        if pos.side == "LONG":
            sl_hit = price <= pos.stop_loss
            tp_hit = price >= pos.target
        else:
            sl_hit = price >= pos.stop_loss
            tp_hit = price <= pos.target

        if sl_hit or tp_hit:
            exit_reason: Literal["TP", "SL"] = "SL" if sl_hit else "TP"
            exit_price = pos.stop_loss if sl_hit else pos.target
            exit_bar = len(self.candles)
            return self._close_open_position(exit_reason, exit_price, exit_bar, timestamp)

        self._update_unrealized_pnl(price)
        return None

    def _check_position_exit(self, candle: CandleInput, bar_index: int) -> None:
        pos = self.open_position
        if pos is None:
            return

        if pos.side == "LONG":
            sl_hit = candle.low <= pos.stop_loss
            tp_hit = candle.high >= pos.target
        else:
            sl_hit = candle.high >= pos.stop_loss
            tp_hit = candle.low <= pos.target

        if not sl_hit and not tp_hit:
            return

        # Conservative fill priority when both SL and TP sit inside the same bar's range
        exit_reason: Literal["TP", "SL"] = "SL" if sl_hit else "TP"
        exit_price = pos.stop_loss if sl_hit else pos.target
        self._close_open_position(exit_reason, exit_price, bar_index, candle.timestamp)

    def _try_enter_position(
        self,
        side: Literal["LONG", "SHORT"],
        candle: CandleInput,
        bar_index: int,
        pattern: Literal["Hammer", "Inverted Hammer", "Marubozu"],
    ) -> SignalEvent:
        signal_type: Literal["BUY", "SELL"] = "BUY" if side == "LONG" else "SELL"

        if self.open_position is not None:
            return SignalEvent(
                bar_index=bar_index,
                timestamp=candle.timestamp,
                type=signal_type,
                price=candle.close,
                pattern=pattern,
                executed=False,
                reason="Open position exists (Pyramiding = 0)",
            )

        entry = candle.close
        stop_loss = candle.low if side == "LONG" else candle.high
        risk_per_unit = (entry - stop_loss) if side == "LONG" else (stop_loss - entry)

        if risk_per_unit <= self.config.min_tick:
            return SignalEvent(
                bar_index=bar_index,
                timestamp=candle.timestamp,
                type=signal_type,
                price=entry,
                pattern=pattern,
                executed=False,
                reason="Stop distance <= minTick",
            )

        qty = compute_position_qty(
            equity=self.equity,
            risk_pct=self.config.risk_pct,
            risk_per_unit=risk_per_unit,
            qty_step=self.config.qty_step,
        )
        if qty < self.config.qty_step:
            return SignalEvent(
                bar_index=bar_index,
                timestamp=candle.timestamp,
                type=signal_type,
                price=entry,
                pattern=pattern,
                executed=False,
                reason="Calculated quantity < qtyStep",
            )

        target = (
            entry + risk_per_unit * self.config.rr
            if side == "LONG"
            else entry - risk_per_unit * self.config.rr
        )
        self._position_seq += 1
        self.open_position = Position(
            id=self._position_seq,
            side=side,
            entry_price=round(entry, 6),
            stop_loss=round(stop_loss, 6),
            target=round(target, 6),
            qty=qty,
            entry_bar=bar_index,
            entry_timestamp=candle.timestamp,
            pattern=pattern,
            unrealized_pnl=0.0,
            unrealized_pnl_pct=0.0,
        )
        return SignalEvent(
            bar_index=bar_index,
            timestamp=candle.timestamp,
            type=signal_type,
            price=round(entry, 6),
            pattern=pattern,
            executed=True,
            reason=None,
        )

    def _update_unrealized_pnl(self, mark_price: float) -> None:
        pos = self.open_position
        if pos is None:
            return
        direction = 1.0 if pos.side == "LONG" else -1.0
        unrealized = (mark_price - pos.entry_price) * pos.qty * direction
        notional = pos.entry_price * pos.qty
        pos.unrealized_pnl = round(unrealized, 2)
        pos.unrealized_pnl_pct = round((unrealized / notional) * 100.0, 4) if notional > 0 else 0.0

    @property
    def winning_trades(self) -> int:
        return sum(1 for t in self.trades if t.pnl > 0)

    @property
    def losing_trades(self) -> int:
        return sum(1 for t in self.trades if t.pnl <= 0)

    @property
    def win_rate(self) -> float:
        if not self.trades:
            return 0.0
        return round((self.winning_trades / len(self.trades)) * 100.0, 2)

    @property
    def unrealized_pnl(self) -> float:
        return self.open_position.unrealized_pnl if self.open_position else 0.0

    @property
    def total_equity(self) -> float:
        return round(self.equity + self.unrealized_pnl, 2)
