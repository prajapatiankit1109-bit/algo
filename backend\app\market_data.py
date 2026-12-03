from __future__ import annotations

import math
import random
from dataclasses import dataclass
from .models import CandleInput


@dataclass(frozen=True)
class PairProfile:
    symbol: str
    display_name: str
    category: str
    base_price: float
    volatility: float
    min_tick: float
    price_decimals: int
    seed: int


PAIR_PROFILES: dict[str, PairProfile] = {
    "ETH/USDT": PairProfile(
        symbol="ETH/USDT",
        display_name="Ethereum / Tether",
        category="Crypto",
        base_price=2420.0,
        volatility=5.5,
        min_tick=0.01,
        price_decimals=2,
        seed=42,
    ),
    "BTC/USDT": PairProfile(
        symbol="BTC/USDT",
        display_name="Bitcoin / Tether",
        category="Crypto",
        base_price=96400.0,
        volatility=115.0,
        min_tick=0.01,
        price_decimals=2,
        seed=108,
    ),
    "SOL/USDT": PairProfile(
        symbol="SOL/USDT",
        display_name="Solana / Tether",
        category="Crypto",
        base_price=218.5,
        volatility=1.25,
        min_tick=0.01,
        price_decimals=2,
        seed=256,
    ),
    "BNB/USDT": PairProfile(
        symbol="BNB/USDT",
        display_name="BNB / Tether",
        category="Crypto",
        base_price=648.0,
        volatility=2.6,
        min_tick=0.01,
        price_decimals=2,
        seed=314,
    ),
    "EUR/USD": PairProfile(
        symbol="EUR/USD",
        display_name="Euro / US Dollar",
        category="Forex",
        base_price=1.0840,
        volatility=0.0014,
        min_tick=0.0001,
        price_decimals=4,
        seed=512,
    ),
    "XAU/USD": PairProfile(
        symbol="XAU/USD",
        display_name="Gold Spot / US Dollar",
        category="Commodity",
        base_price=2645.0,
        volatility=5.8,
        min_tick=0.01,
        price_decimals=2,
        seed=777,
    ),
}

DEFAULT_SYMBOL = "ETH/USDT"
DEFAULT_TIMEFRAME = "15m"

TIMEFRAME_SECONDS: dict[str, int] = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "1h": 3600,
    "4h": 14400,
}


def get_pair_profile(symbol: str) -> PairProfile:
    if symbol not in PAIR_PROFILES:
        raise ValueError(f"Unsupported symbol '{symbol}'. Available: {', '.join(PAIR_PROFILES)}")
    return PAIR_PROFILES[symbol]


def _make_candle(
    ts: int,
    open_p: float,
    close_p: float,
    upper_wick: float,
    lower_wick: float,
    volume: float,
    decimals: int,
) -> CandleInput:
    high_p = round(max(open_p, close_p) + max(0.0, upper_wick), decimals)
    low_p = round(min(open_p, close_p) - max(0.0, lower_wick), decimals)
    return CandleInput(
        timestamp=ts,
        open=round(open_p, decimals),
        high=high_p,
        low=low_p,
        close=round(close_p, decimals),
        volume=round(volume, 2),
    )


def generate_sample_dataset(
    total_bars: int = 160,
    seed: int | None = None,
    symbol: str = DEFAULT_SYMBOL,
    timeframe: str = DEFAULT_TIMEFRAME,
) -> list[CandleInput]:
    """Generate realistic multi-regime OHLCV candles calibrated for any supported pair & timeframe."""
    profile = get_pair_profile(symbol)
    bar_interval = TIMEFRAME_SECONDS.get(timeframe, 900)
    tf_scale = math.sqrt(bar_interval / 900.0)
    vol = profile.volatility * tf_scale
    dec = profile.price_decimals

    effective_seed = profile.seed if seed is None else seed
    effective_seed += TIMEFRAME_SECONDS.get(timeframe, 900) // 60
    rng = random.Random(effective_seed)

    start_ts = 1764600000
    candles: list[CandleInput] = []
    price = profile.base_price

    regimes = [
        (0, 18, -0.34, 0.82),
        (18, 42, 0.88, 1.00),
        (42, 68, -0.84, 1.00),
        (68, 92, 0.66, 1.08),
        (92, 118, -0.72, 0.95),
        (118, 160, 0.78, 1.05),
    ]

    def get_regime(idx: int) -> tuple[float, float]:
        for s, e, d_mult, v_mult in regimes:
            if s <= idx < e:
                return d_mult * vol, v_mult * vol
        cycle = (idx // 25) % 2
        return (0.7 * vol if cycle == 0 else -0.65 * vol), vol

    hammer_bull_bars = {24, 75, 126}
    marubozu_bull_bars = {30, 82, 134}
    inv_hammer_bear_bars = {48, 99}
    marubozu_bear_bars = {55, 106}

    min_floor = profile.min_tick * 100.0

    for i in range(total_bars):
        ts = start_ts + i * bar_interval
        drift, regime_vol = get_regime(i)
        open_p = price

        if i in hammer_bull_bars:
            body = vol * rng.uniform(0.58, 0.85)
            close_p = open_p + body
            lower_wick = body * rng.uniform(2.3, 2.9)
            upper_wick = body * rng.uniform(0.1, 0.3)
        elif i in marubozu_bull_bars:
            body = vol * rng.uniform(1.9, 2.6)
            close_p = open_p + body
            upper_wick = body * 0.03
            lower_wick = body * 0.04
        elif i in inv_hammer_bear_bars:
            body = vol * rng.uniform(0.58, 0.85)
            close_p = open_p - body
            upper_wick = body * rng.uniform(2.3, 2.9)
            lower_wick = body * rng.uniform(0.1, 0.3)
        elif i in marubozu_bear_bars:
            body = vol * rng.uniform(1.9, 2.6)
            close_p = open_p - body
            upper_wick = body * 0.04
            lower_wick = body * 0.03
        else:
            wave = math.sin(i * 0.35) * (regime_vol * 0.35)
            delta = drift + wave + rng.gauss(0, regime_vol * 0.55)
            close_p = max(min_floor, open_p + delta)
            body = abs(close_p - open_p)
            wick_floor = max(profile.min_tick * 2, vol * 0.14)
            wick_cap = max(wick_floor * 1.5, body * 0.7)
            upper_wick = rng.uniform(wick_floor, wick_cap)
            lower_wick = rng.uniform(wick_floor, wick_cap)

        rel_move = abs(close_p - open_p) / max(vol, profile.min_tick)
        volume = (850.0 + rel_move * 520.0 + rng.uniform(50.0, 420.0)) * tf_scale
        candle = _make_candle(ts, open_p, close_p, upper_wick, lower_wick, volume, dec)
        candles.append(candle)
        price = candle.close

    return candles


class LiveCandleGenerator:
    """Generates continuous realistic OHLCV bars for any pair and timeframe."""

    def __init__(
        self,
        last_candle: CandleInput,
        start_index: int = 0,
        symbol: str = DEFAULT_SYMBOL,
        timeframe: str = DEFAULT_TIMEFRAME,
    ) -> None:
        self._profile = get_pair_profile(symbol)
        self._bar_interval = TIMEFRAME_SECONDS.get(timeframe, 900)
        self._tf_scale = math.sqrt(self._bar_interval / 900.0)
        self._vol = self._profile.volatility * self._tf_scale
        self._rng = random.Random(self._profile.seed + 1000 + start_index)
        self._last_price = last_candle.close
        self._last_ts = last_candle.timestamp
        self._bar_idx = start_index

    def next_candle(self) -> CandleInput:
        self._bar_idx += 1
        self._last_ts += self._bar_interval
        open_p = self._last_price
        vol = self._vol
        dec = self._profile.price_decimals
        min_floor = self._profile.min_tick * 100.0

        phase = (self._bar_idx // 22) % 2
        drift = (0.68 if phase == 0 else -0.64) * vol
        wave = math.sin(self._bar_idx * 0.4) * (vol * 0.45)

        mod = self._bar_idx % 11
        if phase == 0 and mod == 4:
            body = vol * self._rng.uniform(0.58, 0.85)
            close_p = open_p + body
            lower_wick = body * self._rng.uniform(2.3, 2.8)
            upper_wick = body * 0.25
        elif phase == 0 and mod == 8:
            body = vol * self._rng.uniform(1.85, 2.5)
            close_p = open_p + body
            upper_wick = body * 0.03
            lower_wick = body * 0.04
        elif phase == 1 and mod == 4:
            body = vol * self._rng.uniform(0.58, 0.85)
            close_p = open_p - body
            upper_wick = body * self._rng.uniform(2.3, 2.8)
            lower_wick = body * 0.25
        elif phase == 1 and mod == 8:
            body = vol * self._rng.uniform(1.85, 2.5)
            close_p = open_p - body
            upper_wick = body * 0.04
            lower_wick = body * 0.03
        else:
            delta = drift + wave + self._rng.gauss(0, vol * 0.55)
            close_p = max(min_floor, open_p + delta)
            body = abs(close_p - open_p)
            wick_floor = max(self._profile.min_tick * 2, vol * 0.14)
            wick_cap = max(wick_floor * 1.5, body * 0.72)
            upper_wick = self._rng.uniform(wick_floor, wick_cap)
            lower_wick = self._rng.uniform(wick_floor, wick_cap)

        rel_move = abs(close_p - open_p) / max(vol, self._profile.min_tick)
        volume = (900.0 + rel_move * 500.0 + self._rng.uniform(60.0, 360.0)) * self._tf_scale
        candle = _make_candle(self._last_ts, open_p, close_p, upper_wick, lower_wick, volume, dec)
        self._last_price = candle.close
        return candle
