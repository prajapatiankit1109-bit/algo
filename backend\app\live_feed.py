from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import httpx

from .market_data import TIMEFRAME_SECONDS, get_pair_profile
from .models import CandleInput, MarketTicker

BINANCE_SYMBOLS: dict[str, str] = {
    "ETH/USDT": "ETHUSDT",
    "BTC/USDT": "BTCUSDT",
    "SOL/USDT": "SOLUSDT",
    "BNB/USDT": "BNBUSDT",
}

YAHOO_SYMBOLS: dict[str, str] = {
    "EUR/USD": "EURUSD=X",
    "XAU/USD": "GC=F",
}

BINANCE_ENDPOINTS = (
    "https://data-api.binance.vision",
    "https://api.binance.com",
)


@dataclass
class LiveMarketSnapshot:
    symbol: str
    timeframe: str
    source: str
    closed_candles: list[CandleInput]
    forming_candle: CandleInput | None
    live_price: float
    ticker: MarketTicker
    fetched_at: int


def _sanitize_candle(
    ts: int,
    open_p: float,
    high_p: float,
    low_p: float,
    close_p: float,
    volume: float,
    decimals: int,
) -> CandleInput:
    o = round(open_p, decimals)
    c = round(close_p, decimals)
    h = round(max(high_p, o, c), decimals)
    l = round(min(low_p, o, c), decimals)
    return CandleInput(
        timestamp=int(ts),
        open=o,
        high=h,
        low=l,
        close=c,
        volume=round(max(0.0, volume), 2),
    )


def _resample_candles(candles: list[CandleInput], bucket_seconds: int) -> list[CandleInput]:
    if not candles:
        return []
    buckets: dict[int, list[CandleInput]] = {}
    for c in candles:
        bucket_ts = (c.timestamp // bucket_seconds) * bucket_seconds
        buckets.setdefault(bucket_ts, []).append(c)

    resampled: list[CandleInput] = []
    for bucket_ts in sorted(buckets):
        group = buckets[bucket_ts]
        resampled.append(
            CandleInput(
                timestamp=bucket_ts,
                open=group[0].open,
                high=max(x.high for x in group),
                low=min(x.low for x in group),
                close=group[-1].close,
                volume=round(sum(x.volume for x in group), 2),
            )
        )
    return resampled


async def _binance_get_json(
    client: httpx.AsyncClient, path: str, params: dict[str, object]
) -> object:
    last_exc: Exception | None = None
    for base_url in BINANCE_ENDPOINTS:
        try:
            resp = await client.get(f"{base_url}{path}", params=params)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
    raise RuntimeError(f"Binance request failed for {path}: {last_exc}")


async def _fetch_binance_ticker(
    client: httpx.AsyncClient, symbol: str
) -> MarketTicker:
    binance_pair = BINANCE_SYMBOLS[symbol]
    dec = get_pair_profile(symbol).price_decimals
    data = await _binance_get_json(client, "/api/v3/ticker/24hr", {"symbol": binance_pair})
    assert isinstance(data, dict)
    now_ts = int(time.time())
    return MarketTicker(
        symbol=symbol,
        last_price=round(float(data["lastPrice"]), dec),
        bid_price=round(float(data["bidPrice"]), dec) if data.get("bidPrice") else None,
        ask_price=round(float(data["askPrice"]), dec) if data.get("askPrice") else None,
        high_24h=round(float(data["highPrice"]), dec) if data.get("highPrice") else None,
        low_24h=round(float(data["lowPrice"]), dec) if data.get("lowPrice") else None,
        change_24h_pct=(
            round(float(data["priceChangePercent"]), 2)
            if data.get("priceChangePercent") is not None
            else None
        ),
        volume_24h=round(float(data["volume"]), 2) if data.get("volume") else None,
        updated_at=now_ts,
    )


async def _fetch_binance_klines(
    client: httpx.AsyncClient,
    symbol: str,
    timeframe: str,
    limit: int,
) -> LiveMarketSnapshot:
    binance_pair = BINANCE_SYMBOLS[symbol]
    profile = get_pair_profile(symbol)
    dec = profile.price_decimals
    now_ms = int(time.time() * 1000)

    raw_klines, ticker = await asyncio.gather(
        _binance_get_json(
            client,
            "/api/v3/klines",
            {"symbol": binance_pair, "interval": timeframe, "limit": limit + 1},
        ),
        _fetch_binance_ticker(client, symbol),
    )
    assert isinstance(raw_klines, list)

    parsed: list[tuple[CandleInput, int]] = []
    for k in raw_klines:
        open_ts = int(k[0]) // 1000
        close_time_ms = int(k[6])
        candle = _sanitize_candle(
            ts=open_ts,
            open_p=float(k[1]),
            high_p=float(k[2]),
            low_p=float(k[3]),
            close_p=float(k[4]),
            volume=float(k[5]),
            decimals=dec,
        )
        parsed.append((candle, close_time_ms))

    live_price = ticker.last_price
    last_candle, last_close_ms = parsed[-1]
    if last_close_ms > now_ms and len(parsed) > 1:
        closed = [c for c, _ in parsed[:-1]][-limit:]
        forming: CandleInput | None = _sanitize_candle(
            ts=last_candle.timestamp,
            open_p=last_candle.open,
            high_p=max(last_candle.high, live_price),
            low_p=min(last_candle.low, live_price),
            close_p=live_price,
            volume=last_candle.volume,
            decimals=dec,
        )
    else:
        closed = [c for c, _ in parsed][-limit:]
        forming = None

    return LiveMarketSnapshot(
        symbol=symbol,
        timeframe=timeframe,
        source="Binance Spot",
        closed_candles=closed,
        forming_candle=forming,
        live_price=live_price,
        ticker=ticker,
        fetched_at=int(time.time()),
    )


async def _fetch_yahoo_klines(
    client: httpx.AsyncClient,
    symbol: str,
    timeframe: str,
    limit: int,
) -> LiveMarketSnapshot:
    yahoo_ticker = YAHOO_SYMBOLS[symbol]
    profile = get_pair_profile(symbol)
    dec = profile.price_decimals

    tf_map = {
        "1m": ("1m", "1d", False),
        "5m": ("5m", "5d", False),
        "15m": ("15m", "5d", False),
        "1h": ("60m", "1mo", False),
        "4h": ("60m", "2mo", True),
    }
    yf_interval, yf_range, needs_4h_resample = tf_map.get(timeframe, ("15m", "5d", False))

    resp = await client.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_ticker}",
        params={"interval": yf_interval, "range": yf_range},
        headers={"User-Agent": "Mozilla/5.0"},
    )
    resp.raise_for_status()
    payload = resp.json()
    result = (payload.get("chart") or {}).get("result")
    if not result:
        raise RuntimeError(f"Yahoo Finance returned empty result for {symbol}")

    chart_data = result[0]
    meta = chart_data.get("meta", {})
    timestamps = chart_data.get("timestamp") or []
    quote = ((chart_data.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    bars: list[CandleInput] = []
    for idx, ts in enumerate(timestamps):
        o = opens[idx] if idx < len(opens) else None
        h = highs[idx] if idx < len(highs) else None
        l = lows[idx] if idx < len(lows) else None
        c = closes[idx] if idx < len(closes) else None
        v = volumes[idx] if idx < len(volumes) else 0.0
        if o is None or h is None or l is None or c is None:
            continue
        if o <= 0 or h <= 0 or l <= 0 or c <= 0:
            continue
        bars.append(
            _sanitize_candle(
                ts=int(ts),
                open_p=float(o),
                high_p=float(h),
                low_p=float(l),
                close_p=float(c),
                volume=float(v or 0.0),
                decimals=dec,
            )
        )

    if needs_4h_resample:
        bars = _resample_candles(bars, TIMEFRAME_SECONDS["4h"])

    if not bars:
        raise RuntimeError(f"No valid OHLCV bars returned by Yahoo Finance for {symbol}")

    market_price_raw = meta.get("regularMarketPrice")
    live_price = round(float(market_price_raw), dec) if market_price_raw else bars[-1].close
    prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
    change_24h = (
        round(((live_price - float(prev_close)) / float(prev_close)) * 100.0, 2)
        if prev_close and float(prev_close) > 0
        else None
    )
    high_day = meta.get("regularMarketDayHigh")
    low_day = meta.get("regularMarketDayLow")
    vol_day = meta.get("regularMarketVolume")

    ticker = MarketTicker(
        symbol=symbol,
        last_price=live_price,
        bid_price=round(live_price - profile.min_tick, dec),
        ask_price=round(live_price + profile.min_tick, dec),
        high_24h=round(float(high_day), dec) if high_day else None,
        low_24h=round(float(low_day), dec) if low_day else None,
        change_24h_pct=change_24h,
        volume_24h=round(float(vol_day), 2) if vol_day else None,
        updated_at=int(time.time()),
    )

    if len(bars) > 1:
        closed = bars[:-1][-limit:]
        last = bars[-1]
        forming = _sanitize_candle(
            ts=last.timestamp,
            open_p=last.open,
            high_p=max(last.high, live_price),
            low_p=min(last.low, live_price),
            close_p=live_price,
            volume=last.volume,
            decimals=dec,
        )
    else:
        closed = bars
        forming = None

    return LiveMarketSnapshot(
        symbol=symbol,
        timeframe=timeframe,
        source="Yahoo Finance",
        closed_candles=closed,
        forming_candle=forming,
        live_price=live_price,
        ticker=ticker,
        fetched_at=int(time.time()),
    )


async def fetch_live_ticker(
    symbol: str,
    client: httpx.AsyncClient | None = None,
) -> MarketTicker:
    """Fast live price & 24h ticker lookup for a supported pair."""
    async def _run(http_client: httpx.AsyncClient) -> MarketTicker:
        if symbol in BINANCE_SYMBOLS:
            return await _fetch_binance_ticker(http_client, symbol)
        if symbol in YAHOO_SYMBOLS:
            snap = await _fetch_yahoo_klines(http_client, symbol, "15m", 10)
            return snap.ticker
        raise ValueError(f"No live market source configured for '{symbol}'")

    if client is not None:
        return await _run(client)

    async with httpx.AsyncClient(timeout=6.0) as owned_client:
        return await _run(owned_client)


async def fetch_live_market_data(
    symbol: str,
    timeframe: str = "15m",
    limit: int = 160,
    client: httpx.AsyncClient | None = None,
) -> LiveMarketSnapshot:
    """Fetch real historical closed candles + current live price & ticker for a supported pair."""
    async def _run(http_client: httpx.AsyncClient) -> LiveMarketSnapshot:
        if symbol in BINANCE_SYMBOLS:
            return await _fetch_binance_klines(http_client, symbol, timeframe, limit)
        if symbol in YAHOO_SYMBOLS:
            return await _fetch_yahoo_klines(http_client, symbol, timeframe, limit)
        raise ValueError(f"No live market source configured for '{symbol}'")

    if client is not None:
        return await _run(client)

    async with httpx.AsyncClient(timeout=8.0) as owned_client:
        return await _run(owned_client)
