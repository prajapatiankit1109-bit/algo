from __future__ import annotations

import asyncio
import contextlib
import threading
import time
from typing import Literal

import httpx

from .live_feed import LiveMarketSnapshot, fetch_live_market_data, fetch_live_ticker
from .market_data import (
    DEFAULT_SYMBOL,
    DEFAULT_TIMEFRAME,
    PAIR_PROFILES,
    TIMEFRAME_SECONDS,
    LiveCandleGenerator,
    PairProfile,
    generate_sample_dataset,
)
from .models import (
    CandleInput,
    ConfigUpdateRequest,
    DashboardResponse,
    MarketTicker,
    PairSummary,
    ProcessedCandle,
    StrategyConfig,
    TradesResponse,
)
from .strategy import StrategyEngine


INITIAL_WARMUP_BARS = 72
FULL_BACKTEST_BARS = 160


class PairSession:
    """Isolated strategy session and data stream for a single trading pair."""

    def __init__(self, profile: PairProfile, initial_warmup: int = INITIAL_WARMUP_BARS) -> None:
        self._lock = threading.RLock()
        self.profile = profile
        self._initial_warmup = initial_warmup
        self.timeframe: str = DEFAULT_TIMEFRAME
        self.feed_mode: Literal["live", "simulated"] = "simulated"
        self.market_source: str = "Simulated"
        self.last_updated_ts: int | None = None
        self.forming_candle: CandleInput | None = None
        self.live_price: float | None = None
        self.ticker: MarketTicker | None = None

        self.algo_running: bool = False
        self.stream_interval_ms: int = 2000
        self._stream_task: asyncio.Task[None] | None = None

        self.config = StrategyConfig(min_tick=profile.min_tick)
        self.engine = StrategyEngine(self.config)
        self._raw_candles: list[CandleInput] = []
        self._sample_queue: list[CandleInput] = []
        self._live_generator: LiveCandleGenerator | None = None

        self.reset_to_warmup()

    def _init_sample_source(self, total_bars: int = FULL_BACKTEST_BARS) -> list[CandleInput]:
        return generate_sample_dataset(
            total_bars=total_bars,
            symbol=self.profile.symbol,
            timeframe=self.timeframe,
        )

    def _ensure_live_generator(self) -> LiveCandleGenerator:
        if self._live_generator is None:
            last = (
                self._raw_candles[-1]
                if self._raw_candles
                else CandleInput(
                    timestamp=1764600000,
                    open=self.profile.base_price,
                    high=self.profile.base_price + self.profile.volatility,
                    low=self.profile.base_price - self.profile.volatility,
                    close=self.profile.base_price,
                    volume=1000.0,
                )
            )
            self._live_generator = LiveCandleGenerator(
                last_candle=last,
                start_index=len(self._raw_candles),
                symbol=self.profile.symbol,
                timeframe=self.timeframe,
            )
        return self._live_generator

    def reset_to_warmup(self) -> None:
        with self._lock:
            self.feed_mode = "simulated"
            self.market_source = "Simulated"
            self.forming_candle = None
            self.live_price = None
            self.ticker = None
            self.last_updated_ts = int(time.time())
            dataset = self._init_sample_source(FULL_BACKTEST_BARS)
            warmup = dataset[: self._initial_warmup]
            self._sample_queue = dataset[self._initial_warmup :]
            self._raw_candles = list(warmup)
            self._live_generator = None
            self.engine.reset(self.config)
            self.engine.process_many(warmup)

    def apply_live_snapshot(
        self, snapshot: LiveMarketSnapshot, force_replay: bool = False
    ) -> list[ProcessedCandle]:
        """Apply a fetched LiveMarketSnapshot safely into this session's StrategyEngine."""
        with self._lock:
            was_simulated = self.feed_mode != "live"
            self.feed_mode = "live"
            self.market_source = snapshot.source
            self.forming_candle = snapshot.forming_candle
            self.live_price = snapshot.live_price
            self.ticker = snapshot.ticker
            self.last_updated_ts = snapshot.fetched_at
            self._sample_queue = []
            self._live_generator = None

            if force_replay or was_simulated or not self._raw_candles:
                self._raw_candles = list(snapshot.closed_candles)
                self.engine.reset(self.config)
                processed = self.engine.process_many(self._raw_candles)
            else:
                last_ts = self._raw_candles[-1].timestamp
                new_bars = [c for c in snapshot.closed_candles if c.timestamp > last_ts]
                processed = []
                for bar in new_bars:
                    self._raw_candles.append(bar)
                    processed.append(self.engine.process_candle(bar))

            # Evaluate intrabar SL/TP and live unrealized PnL at current market price
            self.engine.process_live_tick(snapshot.live_price, snapshot.fetched_at)
            return processed

    async def sync_live_market(
        self,
        force_replay: bool = False,
        client: httpx.AsyncClient | None = None,
    ) -> list[ProcessedCandle]:
        snapshot = await fetch_live_market_data(
            symbol=self.profile.symbol,
            timeframe=self.timeframe,
            limit=FULL_BACKTEST_BARS,
            client=client,
        )
        return self.apply_live_snapshot(snapshot, force_replay=force_replay)

    async def tick_live_price(self, client: httpx.AsyncClient | None = None) -> MarketTicker | None:
        """Fast 1s live quote refresh: updates current price, forming candle, and SL/TP."""
        with self._lock:
            if self.feed_mode != "live":
                return None
            tf = self.timeframe
            dec = self.profile.price_decimals
            forming = self.forming_candle

        # If the forming bar's timeframe bucket has closed, fetch full klines to process the closed bar
        interval = TIMEFRAME_SECONDS.get(tf, 900)
        now_ts = int(time.time())
        if forming is not None and now_ts >= forming.timestamp + interval:
            await self.sync_live_market(force_replay=False, client=client)
            return self.ticker

        ticker = await fetch_live_ticker(self.profile.symbol, client=client)
        with self._lock:
            if self.feed_mode != "live":
                return None
            self.ticker = ticker
            self.live_price = ticker.last_price
            self.last_updated_ts = ticker.updated_at
            if self.forming_candle is not None:
                fc = self.forming_candle
                self.forming_candle = CandleInput(
                    timestamp=fc.timestamp,
                    open=fc.open,
                    high=round(max(fc.high, ticker.last_price), dec),
                    low=round(min(fc.low, ticker.last_price), dec),
                    close=ticker.last_price,
                    volume=fc.volume,
                )
            self.engine.process_live_tick(ticker.last_price, ticker.updated_at)
        return ticker

    async def set_timeframe(self, timeframe: str) -> None:
        if timeframe == self.timeframe:
            return
        with self._lock:
            current_mode = self.feed_mode
            self.timeframe = timeframe
        if current_mode == "live":
            await self.sync_live_market(force_replay=True)
        else:
            self.reset_to_warmup()

    def run_backtest(self) -> list[ProcessedCandle]:
        with self._lock:
            self.feed_mode = "simulated"
            self.market_source = "Simulated"
            self.forming_candle = None
            self.live_price = None
            self.ticker = None
            self.last_updated_ts = int(time.time())
            dataset = self._init_sample_source(FULL_BACKTEST_BARS)
            self._raw_candles = list(dataset)
            self._sample_queue = []
            self._live_generator = None
            self.engine.reset(self.config)
            return self.engine.process_many(dataset)

    def update_config(self, patch: ConfigUpdateRequest) -> StrategyConfig:
        with self._lock:
            merged = self.config.model_dump()
            for key, val in patch.model_dump(exclude={"symbol"}, exclude_none=True).items():
                merged[key] = val
            new_config = StrategyConfig(**merged)
            self.config = new_config
            self.engine.reset(new_config)
            if self._raw_candles:
                self.engine.process_many(self._raw_candles)
            if self.feed_mode == "live" and self.live_price is not None:
                self.engine.process_live_tick(
                    self.live_price, self.last_updated_ts or int(time.time())
                )
            return self.config

    def process_next(self, count: int = 1) -> list[ProcessedCandle]:
        with self._lock:
            self.feed_mode = "simulated"
            self.market_source = "Simulated"
            self.forming_candle = None
            self.live_price = None
            self.ticker = None
            self.last_updated_ts = int(time.time())
            results: list[ProcessedCandle] = []
            for _ in range(count):
                if self._sample_queue:
                    candle = self._sample_queue.pop(0)
                else:
                    candle = self._ensure_live_generator().next_candle()
                self._raw_candles.append(candle)
                results.append(self.engine.process_candle(candle))
            return results

    def process_custom_candles(self, candles: list[CandleInput]) -> list[ProcessedCandle]:
        with self._lock:
            self.forming_candle = None
            self.live_price = candles[-1].close if candles else self.live_price
            self.last_updated_ts = int(time.time())
            results: list[ProcessedCandle] = []
            for candle in candles:
                self._raw_candles.append(candle)
                results.append(self.engine.process_candle(candle))
            self._live_generator = None
            return results

    async def start_algo(self, stream_interval_ms: int = 2000) -> None:
        with self._lock:
            self.stream_interval_ms = stream_interval_ms
            self.algo_running = True
        if self._stream_task is None or self._stream_task.done():
            self._stream_task = asyncio.create_task(self._stream_loop())

    async def stop_algo(self) -> None:
        with self._lock:
            self.algo_running = False
        task = self._stream_task
        self._stream_task = None
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _stream_loop(self) -> None:
        try:
            while True:
                with self._lock:
                    if not self.algo_running:
                        return
                    mode = self.feed_mode
                    interval_sec = (
                        max(self.stream_interval_ms, 2000) / 1000.0
                        if mode == "live"
                        else self.stream_interval_ms / 1000.0
                    )
                await asyncio.sleep(interval_sec)
                with self._lock:
                    if not self.algo_running:
                        return
                    mode = self.feed_mode

                if mode == "live":
                    try:
                        await self.tick_live_price()
                    except Exception:
                        # Keep stream resilient on transient network blips
                        pass
                else:
                    self.process_next(1)
        except asyncio.CancelledError:
            return

    def _current_mark_price(self) -> float | None:
        if self.feed_mode == "live" and self.live_price is not None:
            return self.live_price
        return self.engine.candles[-1].close if self.engine.candles else None

    def _compute_change_pct(self) -> float:
        if len(self.engine.candles) < 2:
            return 0.0
        first_open = self.engine.candles[0].open
        last_close = self._current_mark_price()
        if first_open <= 0 or last_close is None:
            return 0.0
        return round(((last_close - first_open) / first_open) * 100.0, 2)

    def get_summary(self) -> PairSummary:
        with self._lock:
            return PairSummary(
                symbol=self.profile.symbol,
                display_name=self.profile.display_name,
                category=self.profile.category,
                timeframe=self.timeframe,
                price_decimals=self.profile.price_decimals,
                feed_mode=self.feed_mode,
                market_source=self.market_source,
                last_price=self._current_mark_price(),
                change_pct=self._compute_change_pct(),
                algo_running=self.algo_running,
                equity=round(self.engine.equity, 2),
                realized_pnl=round(self.engine.realized_pnl, 2),
                win_rate=self.engine.win_rate,
                total_trades=len(self.engine.trades),
                open_position_side=self.engine.open_position.side if self.engine.open_position else None,
                wait_buy=self.engine.wait_buy,
                wait_sell=self.engine.wait_sell,
            )

    def get_dashboard(self, available_pairs: list[PairSummary]) -> DashboardResponse:
        with self._lock:
            return DashboardResponse(
                symbol=self.profile.symbol,
                display_name=self.profile.display_name,
                category=self.profile.category,
                timeframe=self.timeframe,
                price_decimals=self.profile.price_decimals,
                feed_mode=self.feed_mode,
                market_source=self.market_source,
                last_updated_ts=self.last_updated_ts,
                forming_candle=self.forming_candle,
                ticker=self.ticker,
                change_pct=self._compute_change_pct(),
                algo_running=self.algo_running,
                stream_interval_ms=self.stream_interval_ms,
                config=self.config,
                equity=round(self.engine.equity, 2),
                total_equity=self.engine.total_equity,
                realized_pnl=round(self.engine.realized_pnl, 2),
                unrealized_pnl=round(self.engine.unrealized_pnl, 2),
                win_rate=self.engine.win_rate,
                total_trades=len(self.engine.trades),
                winning_trades=self.engine.winning_trades,
                losing_trades=self.engine.losing_trades,
                wait_buy=self.engine.wait_buy,
                wait_sell=self.engine.wait_sell,
                last_price=self._current_mark_price(),
                candles_processed=len(self.engine.candles),
                open_position=self.engine.open_position,
                candles=list(self.engine.candles),
                signals=list(self.engine.signals),
                trades=list(reversed(self.engine.trades)),
                available_pairs=available_pairs,
            )

    def get_trades(self) -> TradesResponse:
        with self._lock:
            return TradesResponse(
                symbol=self.profile.symbol,
                total_trades=len(self.engine.trades),
                winning_trades=self.engine.winning_trades,
                losing_trades=self.engine.losing_trades,
                win_rate=self.engine.win_rate,
                realized_pnl=round(self.engine.realized_pnl, 2),
                equity=round(self.engine.equity, 2),
                trades=list(reversed(self.engine.trades)),
            )


class TradingManager:
    """Multi-pair coordinator managing isolated PairSessions."""

    def __init__(self, initial_warmup: int = INITIAL_WARMUP_BARS) -> None:
        self._lock = threading.RLock()
        self.active_symbol: str = DEFAULT_SYMBOL
        self._sessions: dict[str, PairSession] = {
            symbol: PairSession(profile, initial_warmup=initial_warmup)
            for symbol, profile in PAIR_PROFILES.items()
        }

    def get_session(self, symbol: str | None = None) -> PairSession:
        target = symbol or self.active_symbol
        if target not in self._sessions:
            raise ValueError(f"Unsupported symbol '{target}'. Available: {', '.join(self._sessions)}")
        return self._sessions[target]

    def list_pairs(self) -> list[PairSummary]:
        return [session.get_summary() for session in self._sessions.values()]

    async def sync_all_live_pairs(self) -> dict[str, str]:
        """Concurrently fetch live market data for all pairs; silently keep simulated on error."""
        statuses: dict[str, str] = {}
        async with httpx.AsyncClient(timeout=8.0) as client:
            async def _sync_one(sym: str, sess: PairSession) -> None:
                try:
                    await sess.sync_live_market(force_replay=True, client=client)
                    statuses[sym] = f"live:{sess.market_source}"
                except Exception as exc:
                    statuses[sym] = f"simulated:{exc}"

            await asyncio.gather(*(_sync_one(s, sess) for s, sess in self._sessions.items()))
        return statuses

    async def sync_pair(self, symbol: str | None = None, force_replay: bool = False) -> DashboardResponse:
        session = self.get_session(symbol)
        await session.sync_live_market(force_replay=force_replay)
        return self.get_dashboard(session.profile.symbol)

    async def tick_pair(self, symbol: str | None = None) -> DashboardResponse:
        session = self.get_session(symbol)
        await session.tick_live_price()
        return self.get_dashboard(session.profile.symbol)

    async def set_feed_mode(
        self, feed_mode: Literal["live", "simulated"], symbol: str | None = None
    ) -> DashboardResponse:
        session = self.get_session(symbol)
        await session.stop_algo()
        if feed_mode == "live":
            await session.sync_live_market(force_replay=True)
        else:
            session.reset_to_warmup()
        return self.get_dashboard(session.profile.symbol)

    async def select_pair(self, symbol: str, timeframe: str | None = None) -> DashboardResponse:
        session = self.get_session(symbol)
        self.active_symbol = symbol
        if timeframe is not None and timeframe != session.timeframe:
            await session.stop_algo()
            await session.set_timeframe(timeframe)
        return self.get_dashboard(symbol)

    def reset_to_warmup(self, symbol: str | None = None) -> None:
        if symbol is None:
            self.active_symbol = DEFAULT_SYMBOL
            for s in self._sessions.values():
                s.timeframe = DEFAULT_TIMEFRAME
                s.config = StrategyConfig(min_tick=s.profile.min_tick)
                s.reset_to_warmup()
        else:
            self.get_session(symbol).reset_to_warmup()

    def run_backtest(self, symbol: str | None = None) -> list[ProcessedCandle]:
        return self.get_session(symbol).run_backtest()

    def update_config(self, patch: ConfigUpdateRequest) -> StrategyConfig:
        return self.get_session(patch.symbol).update_config(patch)

    def process_next(self, count: int = 1, symbol: str | None = None) -> list[ProcessedCandle]:
        return self.get_session(symbol).process_next(count=count)

    def process_custom_candles(
        self, candles: list[CandleInput], symbol: str | None = None
    ) -> list[ProcessedCandle]:
        return self.get_session(symbol).process_custom_candles(candles)

    async def start_algo(self, stream_interval_ms: int = 2000, symbol: str | None = None) -> None:
        await self.get_session(symbol).start_algo(stream_interval_ms=stream_interval_ms)

    async def stop_algo(self, symbol: str | None = None) -> None:
        await self.get_session(symbol).stop_algo()

    async def stop_all(self) -> None:
        for session in self._sessions.values():
            await session.stop_algo()

    def get_dashboard(self, symbol: str | None = None) -> DashboardResponse:
        session = self.get_session(symbol)
        return session.get_dashboard(available_pairs=self.list_pairs())

    def get_trades(self, symbol: str | None = None) -> TradesResponse:
        return self.get_session(symbol).get_trades()
