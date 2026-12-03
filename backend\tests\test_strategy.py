import pytest

from app.market_data import generate_sample_dataset
from app.models import CandleInput, StrategyConfig
from app.strategy import StrategyEngine, compute_position_qty, detect_candle_pattern


def _bar(ts: int, o: float, h: float, l: float, c: float) -> CandleInput:
    return CandleInput(timestamp=ts, open=o, high=h, low=l, close=c, volume=1000.0)


def test_candle_pattern_detection():
    min_tick = 0.01

    # Hammer: body=2, lowerWick=5 >= 4, upperWick=0.5 <= 1
    assert detect_candle_pattern(100.0, 102.5, 95.0, 102.0, min_tick) == "Hammer"

    # Inverted Hammer: body=2, upperWick=5 >= 4, lowerWick=0.5 <= 1
    assert detect_candle_pattern(102.0, 107.0, 99.5, 100.0, min_tick) == "Inverted Hammer"

    # Marubozu: body=9.5, range=10.0 (0.95 >= 0.85), wicks=0.25 each (0.025 <= 0.08)
    assert detect_candle_pattern(100.0, 109.75, 99.75, 109.5, min_tick) == "Marubozu"

    # Doji / normal bar with balanced wicks -> None
    assert detect_candle_pattern(100.0, 103.0, 97.0, 101.0, min_tick) is None


def test_qty_step_flooring():
    # equity=10000, risk=1% -> $100 risk. risk_per_unit=3 -> 33.3333 -> 33.33
    assert compute_position_qty(10000.0, 1.0, 3.0, 0.01) == 33.33
    # exact step multiple
    assert compute_position_qty(10000.0, 1.0, 2.0, 0.01) == 50.0
    # below qty_step -> 0.0
    assert compute_position_qty(100.0, 1.0, 200.0, 0.01) == 0.0


def test_crossover_bar_excluded_from_signal_and_state_machine():
    cfg = StrategyConfig(
        fast_ema=2, slow_ema=4, risk_pct=1.0, rr=2.0, qty_step=0.01, initial_capital=1000.0
    )
    engine = StrategyEngine(cfg)

    # First 4 bars downtrend so fast_ema < slow_ema at bar 3
    bars = [
        _bar(1, 110, 111, 109, 110),
        _bar(2, 108, 109, 107, 108),
        _bar(3, 106, 107, 105, 106),
        _bar(4, 104, 105, 103, 104),
    ]
    for b in bars:
        engine.process_candle(b)

    assert engine.wait_buy is False
    assert engine.open_position is None

    # Bar 4: strong green Marubozu causes fast_ema to cross ABOVE slow_ema
    # Even though it's a green Marubozu, signal must NOT fire on the exact crossover bar!
    cross_bar = _bar(5, 105.0, 120.2, 104.8, 120.0)
    res_cross = engine.process_candle(cross_bar)
    assert res_cross.crossover == "BULLISH"
    assert res_cross.pattern == "Marubozu"
    assert res_cross.signal is None
    assert engine.wait_buy is True
    assert engine.open_position is None

    # Bar 5: green Hammer after crossover -> BUY fires and waitBuy resets to False
    hammer_bar = _bar(6, 120.0, 122.2, 114.0, 122.0)
    res_buy = engine.process_candle(hammer_bar)
    assert res_buy.crossover is None
    assert res_buy.pattern == "Hammer"
    assert res_buy.signal == "BUY"
    assert engine.wait_buy is False
    assert engine.open_position is not None
    assert engine.open_position.side == "LONG"
    assert engine.open_position.entry_price == 122.0
    assert engine.open_position.stop_loss == 114.0
    # target = 122 + (122 - 114) * 2 = 138
    assert engine.open_position.target == 138.0
    # qty = floor((10 / 8) / 0.01) * 0.01 = 1.25
    assert engine.open_position.qty == 1.25

    # Bar 6: price hits TP (high >= 138)
    tp_bar = _bar(7, 123.0, 139.0, 122.5, 136.0)
    engine.process_candle(tp_bar)
    assert engine.open_position is None
    assert len(engine.trades) == 1
    trade = engine.trades[0]
    assert trade.exit_reason == "TP"
    assert trade.exit_price == 138.0
    # PnL = (138 - 122) * 1.25 = 20.0
    assert trade.pnl == 20.0
    assert engine.equity == 1020.0
    assert engine.win_rate == 100.0


def test_short_signal_pyramiding_zero_and_stop_loss():
    cfg = StrategyConfig(
        fast_ema=2, slow_ema=4, risk_pct=1.0, rr=2.0, qty_step=0.01, initial_capital=1000.0
    )
    engine = StrategyEngine(cfg)

    # Uptrend so fast_ema > slow_ema
    for i, c in enumerate([100, 102, 104, 106], start=1):
        engine.process_candle(_bar(i, c - 1, c + 1, c - 2, c))

    # Bearish crossover bar with red Marubozu -> sets waitSell=True, no signal on crossover bar
    res_cross = engine.process_candle(_bar(5, 106.0, 106.2, 91.8, 92.0))
    assert res_cross.crossover == "BEARISH"
    assert res_cross.signal is None
    assert engine.wait_sell is True

    # Next bar: red Inverted Hammer -> SELL signal, enters SHORT
    res_sell = engine.process_candle(_bar(6, 92.0, 98.0, 89.8, 90.0))
    assert res_sell.signal == "SELL"
    assert engine.wait_sell is False
    assert engine.open_position is not None
    assert engine.open_position.side == "SHORT"
    assert engine.open_position.entry_price == 90.0
    assert engine.open_position.stop_loss == 98.0
    # target = 90 - (98 - 90)*2 = 74
    assert engine.open_position.target == 74.0
    assert engine.open_position.qty == 1.25

    # Subsequent bar hits SL (high >= 98)
    engine.process_candle(_bar(7, 91.0, 98.5, 90.0, 97.0))
    assert engine.open_position is None
    assert len(engine.trades) == 1
    assert engine.trades[0].exit_reason == "SL"
    assert engine.trades[0].pnl == -10.0
    assert engine.equity == 990.0


def test_sample_dataset_produces_trades_and_signals():
    dataset = generate_sample_dataset(160)
    engine = StrategyEngine(StrategyConfig())
    engine.process_many(dataset)

    assert len(engine.candles) == 160
    assert len(engine.signals) >= 4
    assert len(engine.trades) >= 3
    assert any(t.side == "LONG" for t in engine.trades)
    assert any(t.side == "SHORT" for t in engine.trades)


def test_live_tick_updates_unrealized_pnl_and_triggers_tp():
    cfg = StrategyConfig(
        fast_ema=2, slow_ema=4, risk_pct=1.0, rr=2.0, qty_step=0.01, initial_capital=1000.0
    )
    engine = StrategyEngine(cfg)
    for idx, c in enumerate([110, 108, 106, 104], start=1):
        engine.process_candle(_bar(idx, c + 1, c + 2, c - 1, c))
    engine.process_candle(_bar(5, 105.0, 120.2, 104.8, 120.0))  # Bullish crossover
    engine.process_candle(_bar(6, 120.0, 122.2, 114.0, 122.0))  # BUY Hammer -> entry=122, SL=114, TP=138, qty=1.25

    assert engine.open_position is not None
    # Live tick below TP updates unrealized PnL
    closed = engine.process_live_tick(130.0, 7)
    assert closed is None
    assert engine.open_position.unrealized_pnl == 10.0

    # Live tick hitting TP closes position immediately
    closed = engine.process_live_tick(138.5, 8)
    assert closed is not None
    assert closed.exit_reason == "TP"
    assert closed.pnl == 20.0
    assert engine.open_position is None
    assert engine.equity == 1020.0
